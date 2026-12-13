import { clamp, playerHalfWidth, playerHalfLength, trafficHalfWidth, trafficHalfLength } from './physics.js'
import { axis, bounds, crossing, locate, road, wrap, trafficPose, segmentAt } from './road.js'

// Work in the road's local frame: x across the lanes, z along the road.
// Angular velocity is positive when the nose moves to the right.
function body(x, z, angle, mass, halfWidth, halfLength, vx, vz, spin) {
  const sin = Math.sin(angle)
  const cos = Math.cos(angle)
  return {
    x, z, vx, vz, spin, halfWidth, halfLength,
    invMass: 1 / mass,
    invInertia: 3 / (mass * (halfWidth ** 2 + halfLength ** 2)),
    right: { x: cos, z: -sin },
    forward: { x: sin, z: cos }
  }
}

function extent(b, x, z) {
  const width = Math.abs(b.right.x * x + b.right.z * z) * b.halfWidth
  const length = Math.abs(b.forward.x * x + b.forward.z * z) * b.halfLength
  return width + length
}

// Separating-axis test. The centre of the shared contact interval gives a
// centred rear impact no spin, while corner impacts produce a yaw moment.
function overlap(a, b) {
  const dx = b.x - a.x
  const dz = b.z - a.z
  let depth = Infinity
  let nx = 0
  let nz = 0
  for (const axis of [a.right, a.forward, b.right, b.forward]) {
    const separation = axis.x * dx + axis.z * dz
    const penetration = extent(a, axis.x, axis.z) + extent(b, axis.x, axis.z) - Math.abs(separation)
    if (penetration <= 0) return null
    if (penetration < depth) {
      depth = penetration
      const side = separation >= 0 ? 1 : -1
      nx = axis.x * side
      nz = axis.z * side
    }
  }
  const along = extent(a, nx, nz) - depth / 2
  const ta = extent(a, -nz, nx)
  const tb = extent(b, -nz, nx)
  const centre = -nz * dx + nx * dz
  const across = (Math.max(-ta, centre - tb) + Math.min(ta, centre + tb)) / 2
  return {
    nx, nz, depth,
    x: a.x + along * nx - across * nz,
    z: a.z + along * nz + across * nx
  }
}

function impulse(a, b, point, nx, nz, bounce, cap) {
  const armA = (point.z - a.z) * nx - (point.x - a.x) * nz
  const armB = (point.z - b.z) * nx - (point.x - b.x) * nz
  const closing = (a.vx - b.vx) * nx + (a.vz - b.vz) * nz + a.spin * armA - b.spin * armB
  const inverse = a.invMass + b.invMass + armA ** 2 * a.invInertia + armB ** 2 * b.invInertia
  const amount = clamp(closing * (1 + bounce) / inverse, cap === Infinity ? 0 : -cap, cap)
  a.vx -= nx * amount * a.invMass
  a.vz -= nz * amount * a.invMass
  b.vx += nx * amount * b.invMass
  b.vz += nz * amount * b.invMass
  a.spin -= armA * amount * a.invInertia
  b.spin += armB * amount * b.invInertia
  return amount
}

function resolve(a, b, point, wall) {
  const { nx, nz, depth } = point
  const normal = impulse(a, b, point, nx, nz, wall ? 0.12 : 0.16, Infinity)
  impulse(a, b, point, -nz, nx, 0, normal * (wall ? 0.29 : 0.46))
  const correction = depth / (a.invMass + b.invMass)
  a.x -= nx * correction * a.invMass
  a.z -= nz * correction * a.invMass
  b.x += nx * correction * b.invMass
  b.z += nz * correction * b.invMass
  return normal * a.invMass
}

// Only a rail, a parapet or a tunnel wall holds a car on the carriageway.
// Elsewhere the kerb is just a kerb, and the pavement can be driven on.
const walled = q => q.fast || q.bridge || q.tunnel

function barrier(b, s) {
  if (!walled(segmentAt(s))) return null
  const corrected = bounds(s, b.x, extent(b, 1, 0))
  const nx = Math.sign(b.x - corrected)
  if (!nx) return null
  // A car that came across country is outside the rail, not inside it.
  if (Math.abs(b.x - corrected) > 1.3) return null
  const edge = road(s, b.x + nx * extent(b, 1, 0))
  if (crossing(edge.x, edge.z, s, 2)) return null
  const nose = clamp(b.forward.x * 12, -1, 1)
  const point = {
    x: b.x + nx * extent(b, 1, 0),
    z: b.z + nx * nose * b.forward.z * b.halfLength,
    nx, nz: 0, depth: Math.abs(b.x - corrected)
  }
  const fixed = body(point.x, point.z, 0, Infinity, 1, 1, 0, 0, 0)
  const severity = resolve(b, fixed, point, true)
  return { point, severity, wall: true }
}

// Project cars from both streets into one frame at a junction.
function trafficBody(t, origin) {
  const pose = trafficPose(t)
  if (Math.abs(pose.y - origin.y) > 1.65) return null
  const dx = pose.x - origin.x
  const dz = pose.z - origin.z
  if (dx * dx + dz * dz > 65 ** 2) return null
  const x = dx * Math.cos(origin.yaw) + dz * Math.sin(origin.yaw)
  const z = dx * Math.sin(origin.yaw) - dz * Math.cos(origin.yaw)
  const turn = pose.yaw - origin.yaw
  const sin = Math.sin(turn)
  const cos = Math.cos(turn)
  const vx = t.sideSpeed * cos + t.direction * t.speed * sin
  const vz = t.direction * t.speed * cos - t.sideSpeed * sin
  const mass = [1370, 1820, 1540, 2360][t.type % 4]
  const b = body(x, z, t.angle + turn, mass, trafficHalfWidth, trafficHalfLength, vx, vz, t.spin)
  return Object.assign(b, { vehicle: t, initialX: x, initialZ: z, sin, cos })
}

function terminal(player, car, s, origin) {
  const route = axis(s)
  if (route.loop || (s > route.start + 0.01 && s < route.end - 0.01)) return null
  if (!walled(segmentAt(s)) || crossing(car.x, car.z, s, 1)) return null
  const nz = s < route.start + 1 ? -1 : 1
  const distance = (car.x - origin.x) * Math.sin(origin.yaw) - (car.z - origin.z) * Math.cos(origin.yaw)
  if (distance * nz <= 0) return null
  const point = { x: player.x, z: 0, nx: 0, nz, depth: Math.abs(distance) }
  const fixed = body(player.x, 0, 0, Infinity, 1, 1, 0, 0, 0)
  return { point, severity: resolve(player, fixed, point, true), wall: true }
}

export function collide(game) {
  const { car, location, traffic } = game
  const angle = car.yaw - location.yaw
  const sin = Math.sin(angle)
  const cos = Math.cos(angle)
  const vx = car.speed * sin + car.lateral * cos
  const vz = car.speed * cos - car.lateral * sin
  const player = body(location.offset, 0, angle, 1450, playerHalfWidth, playerHalfLength, vx, vz, car.yawRate)
  const bodies = [player]
  const origin = road(location.s)
  for (const t of traffic) {
    const other = trafficBody(t, origin)
    if (other) bodies.push(other)
  }

  let impact = terminal(player, car, location.s, origin)
  // Iterate so a car pushed into a rail or the next car can transmit the impulse.
  for (let pass = 0; pass < 3; pass++) {
    for (let i = 0; i < bodies.length; i++) {
      const a = bodies[i]
      for (let j = i + 1; j < bodies.length; j++) {
        const b = bodies[j]
        if (Math.abs(a.z - b.z) > 5 || Math.abs(a.x - b.x) > 5) continue
        const point = overlap(a, b)
        if (!point) continue
        const severity = resolve(a, b, point, false)
        for (const participant of [a, b]) {
          if (!participant.vehicle) continue
          participant.vehicle.cross = null
          if (severity > 0.3) participant.vehicle.stun = Math.min(2.2, 0.4 + severity * 0.08)
        }
        if (i === 0 && (!impact || severity > impact.severity)) {
          impact = { severity, point, wall: false }
        }
      }
      if (i !== 0) continue
      const hit = barrier(a, wrap(location.s + a.z))
      if (i === 0 && hit && (!impact || hit.severity > impact.severity)) impact = hit
    }
  }

  for (const b of bodies.slice(1)) {
    const t = b.vehicle
    const dx = b.x - b.initialX
    const dz = b.z - b.initialZ
    t.s = wrap(t.s + dz * b.cos + dx * b.sin)
    t.offset = bounds(t.s, t.offset + dx * b.cos - dz * b.sin, trafficHalfWidth + 0.05)
    t.sideSpeed = b.vx * b.cos - b.vz * b.sin
    t.speed = (b.vz * b.cos + b.vx * b.sin) * t.direction
    t.spin = clamp(b.spin, -5, 5)
  }
  if (!impact) return null
  const contact = road(location.s + impact.point.z, impact.point.x)
  const side = Math.sign(impact.point.x - location.offset)
  car.speed = player.vz * cos + player.vx * sin
  car.lateral = player.vx * cos - player.vz * sin
  car.yawRate = clamp(player.spin, -5, 5)
  // Apply only the contact displacement. Rebuilding the whole pose from s
  // would teleport the car sideways at sharp bends and at route endpoints.
  const shift = player.x - location.offset
  car.x += shift * Math.cos(location.yaw) + player.z * Math.sin(location.yaw)
  car.z += shift * Math.sin(location.yaw) - player.z * Math.cos(location.yaw)
  Object.assign(location, locate(car, location.s))
  return { ...contact, side, forward: vz, wall: impact.wall, severity: impact.severity, time: game.elapsed }
}
