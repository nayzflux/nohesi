// Shared between the in-memory lobby and the browser. Keep the map and all
// render dependencies out of the server process.
import { tripChassis } from './chassis.js'
import { clamp, playerHalfWidth, playerHalfLength } from './physics.js'

const invInertia = 3 / (playerHalfWidth ** 2 + playerHalfLength ** 2)

function body(player, now) {
  const { x, y, z, yaw, speed, lateral = 0 } = player.pose
  const c = Math.cos(yaw), s = Math.sin(yaw)
  const vx = s * speed + c * lateral, vz = -c * speed + s * lateral
  // Compare the two samples at a common time, up to one polling interval.
  const dt = clamp((now - (player.poseAt ?? player.last)) / 1000, 0, 0.12)
  return { player, x:x + vx * dt, y, z:z + vz * dt, c, s, vx, vz, time:now }
}

function jumped(a, prev) {
  const dt = (a.time - prev.time) / 1000
  const speed = Math.max(Math.hypot(a.vx, a.vz), Math.hypot(prev.vx, prev.vz))
  return dt > 0.45 || Math.hypot(a.x - prev.x, a.z - prev.z) > 2.5 + speed * dt * 1.4 ||
    Math.abs(a.y - prev.y) > 1.5 + speed * dt * 0.5
}

function extent(a, x, z) {
  return Math.abs(a.c * x + a.s * z) * playerHalfWidth +
    Math.abs(a.s * x - a.c * z) * playerHalfLength
}

// Sweep oriented footprints between samples. On each separating axis find
// the interval during which the projections overlap. The last axis to enter
// determines the impact normal, even if the cars have already crossed.
function sweep(a, b, prev) {
  const dx = b.x - a.x, dz = b.z - a.z
  const px = prev ? prev.b.x - prev.a.x : dx
  const pz = prev ? prev.b.z - prev.a.z : dz
  let enter = 0, exit = 1, depth = Infinity, nx, nz, nearX, nearZ
  for (const [x, z] of [[a.c,a.s], [a.s,-a.c], [b.c,b.s], [b.s,-b.c]]) {
    const radius = extent(a,x,z) + extent(b,x,z)
    const start = px * x + pz * z
    const end = dx * x + dz * z
    const penetration = radius - Math.abs(end)
    if (penetration < depth) {
      depth = penetration
      nearX = x * Math.sign(end)
      nearZ = z * Math.sign(end)
    }
    const delta = end - start
    if (Math.abs(delta) < 1e-8) {
      if (Math.abs(start) > radius) exit = -1
      continue
    }
    const side = -Math.sign(delta)
    const t = (side * radius - start) / delta
    if (t >= enter) {
      enter = t
      nx = side * x
      nz = side * z
    }
    exit = Math.min(exit, (-side * radius - start) / delta)
  }
  const clear = depth < -0.3
  // A turn can itself bring a corner into contact. In this case the new
  // orientation overlaps even at the previous centre, with no entry axis.
  if (prev?.armed && nx === undefined && depth > 0) {
    nx = nearX
    nz = nearZ
    enter = 1
  }
  if (nx === undefined || exit < enter) return { clear, depth }
  const py = prev.b.y - prev.a.y
  if (Math.abs(py + (b.y - a.y - py) * enter) > 1.35) return { clear, depth }
  const centre = -(px + (dx-px)*enter) * nz + (pz + (dz-pz)*enter) * nx
  return { clear, nx, nz, depth, centre }
}

function enqueue(player, nx, nz, push, impulse, arm) {
  const queue = player.impacts ??= []
  player.impactSeq = (player.impactSeq ?? 0) + 1
  queue.push({
    seq:player.impactSeq, dx:nx * push, dz:nz * push,
    dvx:nx * impulse, dvz:nz * impulse, severity:impulse,
    spin:clamp(arm * impulse * invInertia, -1.8, 1.8)
  })
  if (queue.length > 8) queue.splice(0, queue.length - 8)
}

function resolve(a, b, { nx, nz, depth, centre }) {
  const closing = (a.vx-b.vx) * nx + (a.vz-b.vz) * nz
  if (closing < 0.35) return
  // Midpoint of the common contact patch. Offset hits induce yaw, while
  // equal and opposite impulses preserve tangential speed and momentum.
  const ta = extent(a,-nz,nx), tb = extent(b,-nz,nx)
  const armA = (Math.max(-ta, centre-tb) + Math.min(ta, centre+tb)) / 2
  const armB = armA - centre
  const impulse = Math.min(65, 1.12 * closing / (2 + (armA**2 + armB**2) * invInertia))
  // Never rewind a car to its stale position or through scenery.
  const push = clamp(depth * 0.5, 0, 0.065)
  enqueue(a.player, -nx, -nz, push, impulse, armA)
  enqueue(b.player, nx, nz, push, impulse, -armB)
}

export function contacts(room, now) {
  const cars = []
  for (const player of room.players.values()) {
    if (player.pose && now - (player.poseAt ?? player.last) <= 450) cars.push(body(player, now))
  }
  const next = new Map()
  for (let i = 0; i < cars.length; i++) for (let j = i + 1; j < cars.length; j++) {
    const a = cars[i], b = cars[j]
    const key = a.player.id + '/' + b.player.id
    const prev = room.contacts?.get(key)
    const hit = sweep(a, b, prev)
    let until = prev?.until ?? 0
    // Spawn stacks, teleports and repeated updates of a single contact
    // stay ghosted until both cars have driven apart.
    const active = prev?.armed && !jumped(a,prev.a) && !jumped(b,prev.b)
    if (active && hit.nx !== undefined) {
      resolve(a, b, hit)
      until = now + 400
    }
    const armed = now >= until && (hit.clear || (active && hit.depth < 0))
    next.set(key, { a, b, armed, until })
  }
  room.contacts = next
}

// The caller acknowledges and deduplicates seq. Reproject onto the current
// chassis axes, since the driver may have turned during the round trip.
export function applyContact(game, impact) {
  const { car } = game
  const { dx, dz, dvx, dvz, spin, severity } = impact
  const c = Math.cos(car.yaw), s = Math.sin(car.yaw)
  const forward = car.speed, lateral = car.lateral
  const side = -Math.sign(c * dvx + s * dvz)
  car.speed += s * dvx - c * dvz
  car.lateral += c * dvx + s * dvz
  if(car.wheels)tripChassis(car,forward,lateral,{severity,wall:false})
  car.yawRate = clamp(car.yawRate + spin, -5, 5)
  car.x += dx
  car.z += dz
  if (game.score && (game.cooldown <= 0 || game.score.pending)) {
    Object.assign(game.score, { message:'Collision', flash:1.5, pending:0, time:0, multiplier:1 })
    game.lastPass = null
  }
  if (!game.impact || game.elapsed - game.impact.time > 0.16 || severity > game.impact.severity) {
    const scale = playerHalfWidth / Math.max(0.01, Math.hypot(dvx,dvz))
    game.impact = { x:car.x - dvx*scale, y:car.y, z:car.z - dvz*scale,
      yaw:car.yaw, grade:0, side, forward, wall:false, severity, time:game.elapsed }
  }
  game.cooldown = 0.8
}
