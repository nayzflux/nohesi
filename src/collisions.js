import { clamp, playerHalfWidth, playerHalfLength, trafficHalfWidth, trafficHalfLength } from './physics.js'
import { bounds, locate, wrap, trafficPose } from './road.js'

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

function resolve(a, b, point) {
  const { nx, nz, depth } = point
  const normal = impulse(a, b, point, nx, nz, 0.16, Infinity)
  impulse(a, b, point, -nz, nx, 0, normal * 0.46)
  const correction = depth / (a.invMass + b.invMass)
  a.x -= nx * correction * a.invMass
  a.z -= nz * correction * a.invMass
  b.x += nx * correction * b.invMass
  b.z += nz * correction * b.invMass
  return normal * a.invMass
}

// Project cars from both streets into one frame at a junction.
function trafficBody(t, origin) {
  const pose = trafficPose(t)
  if (Math.abs(pose.y - origin.y) > 5) return null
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
  return Object.assign(b, { vehicle: t, y: pose.y, initialX: x, initialZ: z, sin, cos })
}

export function collide(game, proxies) {
  const { car, location, traffic } = game
  const angle = car.yaw - location.yaw
  const sin = Math.sin(angle)
  const cos = Math.cos(angle)
  const vx = car.speed * sin + car.lateral * cos
  const vz = car.speed * cos - car.lateral * sin
  const player = body(0, 0, angle, 1450, playerHalfWidth, playerHalfLength, vx, vz, car.yawRate)
  player.y = car.y
  const bodies = [player]
  const origin = { x: car.x, z: car.z, y: car.y, yaw: location.yaw }
  for (const t of traffic) {
    const other = trafficBody(t, origin)
    if (other) bodies.push(other)
  }

  let impact = null
  // Propagate the impact into the next vehicle in a queue.
  for (let pass = 0; pass < 3; pass++) {
    for (let i = 0; i < bodies.length; i++) {
      const a = bodies[i]
      for (let j = i + 1; j < bodies.length; j++) {
        const b = bodies[j]
        if (Math.abs(a.z - b.z) > 5 || Math.abs(a.x - b.x) > 5) continue
        if (Math.abs(a.y - b.y) > 1.65) continue
        if (i === 0 && proxies?.get(b.vehicle)?.contact3D) continue
        const point = overlap(a, b)
        if (!point) continue
        const severity = resolve(a, b, point)
        for (const participant of [a, b]) {
          if (!participant.vehicle) continue
          participant.vehicle.cross = null
          if (severity > 0.3) participant.vehicle.stun = Math.min(2.2, 0.4 + severity * 0.08)
        }
        if (i === 0 && (!impact || severity > impact.severity)) {
          impact = { severity, point, wall: false }
        }
      }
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
  const contact = {
    x: car.x + impact.point.x * Math.cos(origin.yaw) + impact.point.z * Math.sin(origin.yaw),
    yaw: car.yaw,
    y: car.y,
    z: car.z + impact.point.x * Math.sin(origin.yaw) - impact.point.z * Math.cos(origin.yaw)
  }
  const side = Math.sign(impact.point.x)
  car.speed = player.vz * cos + player.vx * sin
  car.lateral = player.vx * cos - player.vz * sin
  car.yawRate = clamp(player.spin, -5, 5)
  // Apply only the contact displacement. Rebuilding the whole pose from s
  // would teleport the car sideways at sharp bends and at route endpoints.
  const shift = player.x
  car.x += shift * Math.cos(location.yaw) + player.z * Math.sin(location.yaw)
  car.z += shift * Math.sin(location.yaw) - player.z * Math.cos(location.yaw)
  Object.assign(location, locate(car, location.s))
  return { ...contact, side, forward: vz, wall: impact.wall, severity: impact.severity, time: game.elapsed }
}
