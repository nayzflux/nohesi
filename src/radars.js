import { network } from './road.js'
import { groundAt, blockAt } from './ground.js'

// Speed cameras stand beside the main roads: motorways, the ring roads and
// avenues with two lanes each way. They are placed by rule from the surveyed
// network, so every such road gets its share without a hand-made list.
const fastSpacing = 2400, avenueSpacing = 5200, apart = 700

function limitOf(q) {
  return q.section?.[2] || (q.fast ? 90 : 50)
}

function watched(q) {
  if (q.tunnel || q.bridge || q.private || /^(Bretelle|Rond-point|Route à)/.test(q.name ?? '')) return false
  if (limitOf(q) < 50) return false
  return q.fast ? q.lanes >= 2 : q.major && q.lanes >= (q.one ? 2 : 4)
}

// A place for the mast: clear of every carriageway and building, level with
// the road, on the right of the traffic when there is room.
function stand(q, d) {
  const x = q.a.x + q.dx * d, z = q.a.z + q.dz * d, y = q.a.y + q.grade * d
  const from = q.a.half ?? q.width, to = q.b.half ?? q.width
  const half = from + (to - from) * d / q.len
  for (const side of [1, -1]) {
    const reach = half + (q.fast ? 2.3 : 1.5)
    const px = x - q.dz * side * reach, pz = z + q.dx * side * reach
    const ground = groundAt(px, pz, y)
    if ((ground.q && !ground.walk) || Math.abs(ground.y - y) > 1.2 || blockAt(px, pz, ground.y, 0.6, 4)) continue
    return {
      x: px, y: ground.y, z: pz, yaw: q.yaw, side,
      // The line across the carriageway where the speed is measured.
      rx: x, ry: y, rz: z, tx: q.dx, tz: q.dz, half,
      limit: limitOf(q), fast: !!q.fast, one: !!q.one, name: q.name
    }
  }
  return null
}

let list
export function radars() {
  if (list) return list
  list = []
  for (const route of network) {
    let run = 0, next
    for (const q of route.segments) {
      if (!watched(q)) continue
      const spacing = q.fast ? fastSpacing : avenueSpacing
      // Start each road at its own distance, so short sections get their share too.
      next ??= spacing * ((route.id * 0.6180339887 + 0.382) % 1)
      while (next < run + q.len) {
        const d = next - run
        const x = q.a.x + q.dx * d, z = q.a.z + q.dz * d
        if (list.some(r => Math.hypot(r.rx - x, r.rz - z) < apart)) {
          next += 120
          continue
        }
        const radar = stand(q, d)
        if (radar) list.push(radar)
        next += radar ? spacing : 35
      }
      run += q.len
    }
  }
  return list
}

// France allows 5 km/h up to 100 km/h, then 5 %.
export const tolerated = limit => limit <= 100 ? limit + 5 : limit * 1.05

// Call on every step with the same memory. Returns the camera whose line the
// car has just crossed too fast, with the speed it measured.
export function trap(memory, car) {
  let near = null, best = 60
  for (const r of radars()) {
    const d = Math.abs(car.x - r.rx) + Math.abs(car.z - r.rz)
    if (d < best) {
      best = d
      near = r
    }
  }
  if (!near) {
    memory.radar = null
    return null
  }
  const dx = car.x - near.rx, dz = car.z - near.rz
  const along = dx * near.tx + dz * near.tz
  const before = memory.radar === near ? memory.along : along
  memory.radar = near
  memory.along = along
  if (before === along || before * along > 0) return null
  if (Math.abs(dz * near.tx - dx * near.tz) > near.half + 0.6 || Math.abs(car.y - near.ry) > 3) return null
  const speed = Math.hypot(car.speed, car.lateral) * 3.6
  return speed > tolerated(near.limit) ? { radar: near, speed } : null
}

// The next camera on the road ahead, for the warning on the dashboard.
export function radarAhead(car, range = 450) {
  const fx = Math.sin(car.yaw), fz = -Math.cos(car.yaw)
  let found = null
  for (const radar of radars()) {
    const dx = radar.rx - car.x, dz = radar.rz - car.z
    const distance = dx * fx + dz * fz
    if (distance < 0 || distance > range || Math.abs(car.y - radar.ry) > 6) continue
    if (Math.abs(dx * fz - dz * fx) > 9 + distance * 0.1) continue
    // A camera on a one-way carriageway only concerns the cars going its
    // way: the one across the central reserve is not announced.
    const along = fx * radar.tx + fz * radar.tz
    if ((radar.one ? along : Math.abs(along)) < 0.8) continue
    // Nor is one whose line the car would pass beside: it has to be on this carriageway.
    if (Math.abs(dz * radar.tx - dx * radar.tz) > radar.half + 1.5 + distance * 0.025) continue
    if (!found || distance < found.distance) found = { radar, distance }
  }
  return found
}
