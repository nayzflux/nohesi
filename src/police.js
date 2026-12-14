import { trap } from './radars.js'
import { trafficPose, nearest, width } from './road.js'
import { clamp } from './physics.js'

// A speed camera sends patrol cars after the player. They follow the line the
// player drove, so they can go wherever the player went: across a square, down
// a ramp or through a gap in the traffic. They corner and brake like a fast
// saloon, which is what lets a quicker car shake them off.
const kept = 700, top = 72, grip = 10.5, braking = 11, thrust = 6.5
// A patrol joins the chase flat out, faster than any car it is after, until it
// is on the driver's tail; from then on it is an ordinary fast saloon.
const rush = 18, surge = 15
const lostAt = 300, lostFor = 6, caughtFor = 2.2

export function newPatrol() {
  return {
    trail: [], cars: [], chase: false, since: 0, far: 0, held: 0, near: Infinity,
    due: 0, wait: 0, backup: false, calm: 0, flash: null, outcome: null, memory: {}
  }
}

// Trail points are never changed once written, so a copy of the list is enough.
export function copyPatrol(p) {
  return { ...p, trail: p.trail.slice(), cars: p.cars.map(c => ({ ...c, close: [] })), memory: { ...p.memory } }
}

function record(p, car) {
  const { trail } = p
  const y = car.groundY ?? car.y
  const v = Math.hypot(car.speed, car.lateral)
  const last = trail.at(-1)
  if (!last) {
    trail.push({ x: car.x, y, z: car.z, d: 0, k: 0, v })
    return
  }
  const step = Math.hypot(car.x - last.x, car.z - last.z)
  if (step > 40) {
    // Put back on the road somewhere else: nothing leads from the old line to here.
    p.due += p.chase ? p.cars.length : 0
    p.cars = []
    trail.length = 0
    trail.push({ x: car.x, y, z: car.z, d: last.d + 1000, k: 0, v })
    return
  }
  if (step < 3) return
  // Bend of the line over the last dozen metres: a twitch of the wheel or a
  // brush with a barrier is not a corner.
  const mid = trail.at(-2), before = trail.at(-4)
  let k = 0
  if (before) {
    const ax = mid.x - before.x, az = mid.z - before.z, bx = car.x - mid.x, bz = car.z - mid.z
    k = Math.abs(Math.atan2(ax * bz - az * bx, ax * bx + az * bz)) / Math.hypot(bx, bz)
  }
  trail.push({ x: car.x, y, z: car.z, d: last.d + step, k, v })
  if (trail[0].d < last.d - kept - 60) trail.splice(0, 20)
}

function at(trail, d) {
  let lo = 0, hi = trail.length - 1
  while (lo + 1 < hi) {
    const m = (lo + hi) >> 1
    if (trail[m].d <= d) lo = m
    else hi = m
  }
  const a = trail[lo], b = trail[hi]
  const span = b.d - a.d || 1
  const t = clamp((d - a.d) / span, 0, 1)
  return {
    i: lo, x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t, z: a.z + (b.z - a.z) * t,
    yaw: hi > lo ? Math.atan2(b.x - a.x, a.z - b.z) : undefined, slope: (b.y - a.y) / span
  }
}

function dispatch(game, p) {
  const { trail } = p
  const head = trail.at(-1)
  if (head.d - trail[0].d < 70) return false
  const d = Math.max(trail[0].d, head.d - 130 - 45 * p.cars.length)
  const pose = at(trail, d)
  p.cars.push({
    d, x: pose.x, y: pose.y, z: pose.z, yaw: pose.yaw ?? game.car.yaw, slope: pose.slope,
    speed: Math.max(25, Math.hypot(game.car.speed, game.car.lateral)),
    side: p.cars.length ? 1.3 : 0, shift: 0, lane: 0, close: [], rush, stun: 0, look: 0, turn: 0, cap: Infinity, parked: false
  })
  return true
}

// What the patrol driver sees ahead. Traffic going the same way is asked to
// pull over. The driver then picks the clearest of five lines across the road
// (the one the chase took, and one or two car widths to either side), which
// is what makes the car weave through traffic, and slows only for what still
// blocks that line.
const lines = [0, -1.7, 1.7, -3.3, 3.3]
function scan(game, p, unit) {
  const sin = Math.sin(unit.yaw), cos = Math.cos(unit.yaw)
  const off = unit.side + unit.shift
  // Room on the road either side of the line the chase took.
  const street = nearest(unit.x, unit.z, -1, 14, -1, unit.y)
  let left = -1.8, right = 1.8
  if (street) {
    const way = Math.cos(street.yaw - unit.yaw) < 0 ? -1 : 1
    const room = width(street.s) - 1.1, line = street.offset * way - off
    left = Math.min(0, -room - line)
    right = Math.max(0, room - line)
  }
  const seen = []
  unit.close = []
  for (const t of game.traffic) {
    const q = trafficPose(t)
    const dx = q.x - unit.x, dz = q.z - unit.z
    if (Math.abs(dx) > 85 || Math.abs(dz) > 85 || Math.abs(q.y - unit.y) > 3) continue
    const ahead = dx * sin - dz * cos, across = dx * cos + dz * sin
    if (ahead < -6) continue
    if (ahead < 14 && Math.abs(across) < 6) unit.close.push(t)
    const same = Math.cos(q.yaw + (t.direction < 0 ? Math.PI : 0) - unit.yaw)
    if (same > 0.5 && ahead > 3 && ahead < 85 && Math.abs(across) < 5.5) t.yield = 7
    seen.push({ ahead, line: across + off, speed: Math.max(0, t.speed * same) })
  }
  let best = -Infinity, chosen = 0
  for (const line of lines) {
    if (line < left - 0.05 || line > right + 0.05) continue
    let clear = 85
    for (const car of seen) if (Math.abs(car.line - line) < 2.05) clear = Math.min(clear, car.ahead - 4)
    // Prefer the chase line, and the line already taken: no dithering between two gaps.
    const score = clear - 2.2 * Math.abs(line) - 1.6 * Math.abs(line - unit.lane)
    if (score > best) {
      best = score
      chosen = line
    }
  }
  unit.lane = chosen
  let cap = Infinity
  for (const car of seen) {
    if (car.ahead > 2 && car.ahead < 36 && Math.abs(car.line - off) < 1.8) cap = Math.min(cap, car.speed + Math.max(0, car.ahead - 7) * 0.9)
  }
  // The car it is after and the other patrol are not to be run into either,
  // wherever the chase line has them: after a spin the line crosses itself.
  for (const other of [game.car, ...p.cars]) {
    if (other === unit) continue
    const dx = other.x - unit.x, dz = other.z - unit.z
    const ahead = dx * sin - dz * cos
    if (ahead < 2 || ahead > 36 || Math.abs(dx * cos + dz * sin) > 1.9 || Math.abs(other.y - unit.y) > 3) continue
    cap = Math.min(cap, Math.max(0, other.speed * Math.cos(other.yaw - unit.yaw)) + Math.max(0, ahead - 8) * 0.9)
  }
  return cap
}

// Metal against metal with a car of the traffic: it is knocked aside and
// stunned as it would be by the player, and the patrol car loses speed.
function bump(game, unit) {
  const usin = Math.sin(unit.yaw), ucos = Math.cos(unit.yaw)
  for (const t of unit.close) {
    const q = trafficPose(t)
    const turn = q.yaw + (t.angle ?? 0) + (t.direction < 0 ? Math.PI : 0)
    const tsin = Math.sin(turn), tcos = Math.cos(turn)
    let depth = 0, nx = 0, nz = 0
    for (const a of [-1.05, 0, 1.05]) {
      for (const b of [-1.05, 0, 1.05]) {
        const dx = q.x + tsin * a - unit.x - usin * b, dz = q.z - tcos * a - unit.z + ucos * b
        const gap = Math.hypot(dx, dz)
        if (1.56 - gap > depth) {
          depth = 1.56 - gap
          nx = dx / (gap || 1)
          nz = dz / (gap || 1)
        }
      }
    }
    if (!depth || Math.abs(q.y - unit.y) > 2) continue
    // From the patrol car towards the other: how fast they are closing along that line.
    const closing = (usin * unit.speed - tsin * t.speed) * nx + (-ucos * unit.speed + tcos * t.speed) * nz
    unit.x -= nx * depth * 0.5
    unit.z -= nz * depth * 0.5
    if (closing <= 0.5) continue
    const lane = Math.cos(q.yaw), cross = Math.sin(q.yaw)
    t.sideSpeed += (nx * lane + nz * cross) * (1.5 + closing * 0.45)
    t.speed = Math.max(0, t.speed + (nx * tsin - nz * tcos) * closing * 0.5)
    t.spin = clamp(t.spin + (nx * tcos + nz * tsin) * closing * 0.12, -4, 4)
    t.stun = Math.max(t.stun, Math.min(2, 0.5 + closing * 0.08))
    t.cross = null
    unit.speed = Math.max(0, unit.speed - closing * 0.5)
    if (closing > 7) unit.stun = Math.max(unit.stun, 0.35)
  }
}

// The player doubled back past a patrol car: it turns round instead of
// driving to the far end of the loop.
function turnRound(p, unit) {
  const { trail } = p
  for (let i = trail.length - 1; i >= 0 && trail[i].d > unit.d + 30; i--) {
    const q = trail[i]
    if (Math.abs(q.y - unit.y) < 2.5 && Math.hypot(q.x - unit.x, q.z - unit.z) < 7) {
      unit.d = q.d
      unit.speed *= 0.3
      return
    }
  }
}

// A patrol car is driven, not pulled along a rail: it aims at a point a
// little way up the chase line, shifted onto the line it has picked through
// the traffic, and turns towards it no faster than its tyres allow.
function drive(game, p, unit, index, dt) {
  const { trail } = p
  const head = trail.at(-1)
  const pace = Math.hypot(game.car.speed, game.car.lateral)
  const leader = p.cars[index - 1]
  const goal = leader ? leader.d - 10 : head.d - 11.5 - 0.16 * pace
  const gap = goal - unit.d
  // Close the gap no faster than the brakes can take back on arrival.
  const closing = gap > 0 ? Math.min(0.8 * gap, Math.sqrt(14 * gap)) : 1.6 * gap
  const hurry = unit.rush > 0
  let want = clamp((leader ? leader.speed : pace) + closing, 0, hurry ? Math.max(top, pace + surge) : top)
  unit.rush = gap > 4 ? Math.max(0, unit.rush - dt) : 0
  // Slow down in time for the bends ahead.
  const here = at(trail, unit.d)
  const sight = 20 + unit.speed * unit.speed / (2 * braking)
  for (let i = here.i + 1; i < trail.length; i++) {
    const d = trail[i].d - unit.d
    if (d > sight) break
    // A patrol car takes a bend at what its tyres allow, or a little under
    // what the driver ahead showed was possible there.
    const corner = Math.max(grip / Math.max(trail[i].k, 1e-4), ((hurry ? 1.06 : 0.92) * trail[i].v) ** 2)
    want = Math.min(want, Math.sqrt(corner + 2 * braking * Math.max(0, d - 4)))
  }
  unit.look -= dt
  if (unit.look <= 0) {
    unit.look = 0.1
    unit.cap = scan(game, p, unit)
    if (head.d - unit.d > 45) turnRound(p, unit)
  }
  bump(game, unit)
  unit.stun = Math.max(0, unit.stun - dt)
  if (unit.stun || unit.parked) want = 0
  want = Math.min(want, unit.cap)
  unit.speed = Math.max(0, unit.speed + clamp(want - unit.speed, -braking * dt, (hurry ? 10 : thrust) * dt))
  unit.shift += clamp(unit.lane - unit.shift, -7 * dt, 7 * dt)

  // Aim further ahead the faster it goes.
  const aim = at(trail, Math.min(head.d, unit.d + 5 + 0.32 * unit.speed))
  const along = aim.yaw ?? here.yaw ?? unit.yaw
  const off = unit.side + unit.shift
  const tx = aim.x + Math.cos(along) * off - unit.x, tz = aim.z + Math.sin(along) * off - unit.z
  if (unit.speed > 0.4 && tx * tx + tz * tz > 1) {
    const turn = Math.atan2(Math.sin(Math.atan2(tx, -tz) - unit.yaw), Math.cos(Math.atan2(tx, -tz) - unit.yaw))
    const limit = Math.min(2.8, grip * 1.3 / Math.max(unit.speed, 4))
    unit.turn = clamp(turn * 5, -limit, limit)
    unit.yaw += unit.turn * dt
  } else unit.turn = 0
  unit.x += Math.sin(unit.yaw) * unit.speed * dt
  unit.z -= Math.cos(unit.yaw) * unit.speed * dt
  // How far it has come along the chase line: its own place, measured on that line.
  const way = here.yaw ?? unit.yaw
  const sx = Math.sin(way), sz = -Math.cos(way)
  unit.d = Math.min(head.d, Math.max(unit.d, unit.d + (unit.x - here.x) * sx + (unit.z - here.z) * sz))
  const pose = at(trail, unit.d)
  // Thrown far off the line by a blow or a hairpin: back onto it.
  if (Math.hypot(unit.x - pose.x, unit.z - pose.z) > 11) {
    unit.x = pose.x
    unit.z = pose.z
    unit.yaw = pose.yaw ?? unit.yaw
  }
  unit.slope += (pose.slope - unit.slope) * Math.min(1, dt * 8)
  unit.y = pose.y
}

// Bodywork against bodywork, each car as three discs along its length.
function contact(game, unit) {
  const { car } = game
  if (Math.abs(car.x - unit.x) > 6 || Math.abs(car.z - unit.z) > 6 || Math.abs(car.y - unit.y) > 2) return null
  const sin = Math.sin(car.yaw), cos = Math.cos(car.yaw)
  const usin = Math.sin(unit.yaw), ucos = Math.cos(unit.yaw)
  let depth = 0, nx = 0, nz = 0, arm = 0
  for (const a of [-1.15, 0, 1.15]) {
    const ax = car.x + sin * a, az = car.z - cos * a
    for (const b of [-1.05, 0, 1.05]) {
      const dx = ax - unit.x - usin * b, dz = az - unit.z + ucos * b
      const gap = Math.hypot(dx, dz)
      if (1.65 - gap > depth) {
        depth = 1.65 - gap
        nx = dx / (gap || 1)
        nz = dz / (gap || 1)
        arm = a
      }
    }
  }
  if (!depth) return null
  car.x += nx * depth
  car.z += nz * depth
  let vx = sin * car.speed + cos * car.lateral, vz = -cos * car.speed + sin * car.lateral
  const closing = -((vx - usin * unit.speed) * nx + (vz + ucos * unit.speed) * nz)
  if (closing <= 0) return null
  // Two cars of much the same weight share the blow.
  vx += nx * closing * 0.62
  vz += nz * closing * 0.62
  unit.speed = Math.max(0, unit.speed - (nx * usin - nz * ucos) * closing * 0.62)
  if (closing > 3) unit.stun = 0.7
  const across = nx * cos + nz * sin
  car.speed = vx * sin - vz * cos
  car.lateral = vx * cos + vz * sin
  car.yawRate = clamp((car.yawRate ?? 0) - arm * across * closing * 0.13, -5, 5)
  if (closing < 0.6) return null
  return {
    x: car.x, y: car.y, z: car.z, yaw: car.yaw, grade: 0, side: across < 0 ? 1 : -1,
    forward: car.speed, wall: true, severity: closing * 1.1, time: game.elapsed
  }
}

function announce(score, message, time = 2.4) {
  score.message = message
  score.flash = time
}

function finish(game, p, type) {
  const { score } = game
  p.chase = false
  p.due = 0
  p.far = p.held = 0
  p.outcome = { type, time: game.elapsed }
  if (type === 'escaped') {
    p.cars = []
    score.total += 1500
    score.record = Math.max(score.record, score.total)
    announce(score, 'Police semée  +1 500')
  } else {
    // Pulled over: the combo is lost and the fine comes off the score.
    for (const unit of p.cars) unit.parked = true
    p.calm = game.elapsed + 12
    score.total = Math.max(0, score.total - 2000)
    score.pending = 0
    score.multiplier = 1
    score.time = 0
    announce(score, 'Interpellé  −2 000')
  }
}

// Advance the patrol by one step of the simulation. Returns the blow when the
// player's car and a patrol car touch.
export function patrol(game, dt) {
  const p = game.police ??= newPatrol()
  const { car } = game
  record(p, car)
  // Patrols are part of free driving only: the caller turns them on.
  if (!game.patrols || game.sharedTraffic) {
    if (p.chase || p.cars.length) Object.assign(p, { chase: false, cars: [], due: 0, far: 0, held: 0 })
    return null
  }
  const caught = !game.splash && game.elapsed >= p.calm && trap(p.memory, car)
  if (caught) {
    p.flash = { time: game.elapsed, radar: caught.radar, speed: caught.speed }
    announce(game.score, 'Flashé  ' + Math.round(caught.speed) + ' km/h', 2.2)
    // A second camera during the chase calls another car.
    if (!p.chase) Object.assign(p, { chase: true, since: game.elapsed, far: 0, held: 0, due: 1, wait: 1.2, backup: false, outcome: null })
    else if (p.cars.length + p.due < 2) p.due++
    p.calm = game.elapsed + 4
  }
  if (!p.chase && !p.cars.length) return null

  let impact = null
  p.near = Infinity
  p.cars = p.cars.filter(unit => p.trail.at(-1).d - unit.d < 520 && unit.d >= p.trail[0].d)
  p.cars.forEach((unit, index) => {
    // After an arrest each car brakes to a stop and stays there.
    if (!unit.parked || unit.speed > 0) drive(game, p, unit, index, dt)
    const blow = !game.splash && contact(game, unit)
    if (blow && (!impact || blow.severity > impact.severity)) impact = blow
    p.near = Math.min(p.near, Math.hypot(unit.x - car.x, unit.z - car.z))
  })
  if (!p.chase) {
    // After an arrest the patrol stays where it stopped until the player has gone.
    if (p.near > 150 || game.elapsed - p.outcome.time > 25) p.cars = []
    return impact
  }
  if (!p.backup && game.elapsed - p.since > 30) {
    p.backup = true
    if (p.cars.length + p.due < 2) p.due++
  }
  p.wait -= dt
  if (p.due > 0 && p.wait <= 0 && dispatch(game, p)) {
    p.due--
    p.wait = 1.5
  }
  // Out of reach for long enough, with no other car on its way: the patrol gives up.
  p.far = p.near > lostAt && !p.due ? p.far + dt : Math.max(0, p.far - 2 * dt)
  p.held = p.near < 17 && Math.abs(car.speed) < 2 && !game.splash ? p.held + dt : 0
  if (p.held > caughtFor) finish(game, p, 'busted')
  else if (p.far > lostFor) finish(game, p, 'escaped')
  return impact
}

// How close the player is to losing the patrol, from 0 to 1.
export const losing = p => clamp(p.far / lostFor, 0, 1)
