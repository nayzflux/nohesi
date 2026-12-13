import { unpack } from './lyon.js'
import { stationTracks } from './stations.js'
import rails from './map/tram.js'
import { terrain, ground } from './terrain.js'
import { trackHeight } from './paths.js'
import { laneCount, laneOffset, nearest, road } from './road.js'
import { clamp } from './physics.js'

// The same rigid bodies are sampled at the physics tick and at draw time.
// Each tram section includes half the flexible gangway on either end.
export const tramLength = 9.16, busLength = 11.5
const tramParts = ['cab', 'middle', 'tail']
export let liveVehicles = []
export function updateTransit(vehicles, stamp = performance.now()) {
  const old = new Map(liveVehicles.map(v => [v.id, v]))
  liveVehicles = vehicles.map(v => {
    const prev = old.get(v.id)
    const distance = prev ? Math.hypot(prev.x - v.x, prev.z - v.z) : Infinity
    const from = distance < 220 ? prev : v
    return { ...v, stamp, fromX: from.x, fromZ: from.z }
  })
}

// Long continuous OSM sections used by the offline timetable.
const sections = unpack(rails).map((flat, i) => {
  const points = []
  let length = 0
  for (let j = 0; j < flat.length; j += 2) {
    const x = flat[j] / 10, z = flat[j + 1] / 10
    if (j) length += Math.hypot(x - points.at(-1).x, z - points.at(-1).z)
    points.push({ x, z, s: length })
  }
  const xs = points.map(p => p.x), zs = points.map(p => p.z)
  return { points, length, phase: i * 117.3,
    left: Math.min(...xs), right: Math.max(...xs), top: Math.min(...zs), bottom: Math.max(...zs) }
})

function sample(track, s) {
  const i = track.points.findIndex(p => p.s >= s)
  const a = track.points[i - 1], b = track.points[i]
  const t = (s - a.s) / (b.s - a.s)
  return { x: a.x + (b.x - a.x) * t, z: a.z + (b.z - a.z) * t }
}

// A road crossing can split a bridge into two height-tagged ways, with
// a short untagged connector between them. Interpolate only if both ends
// meet the elevated track exactly, never across adjacent parallel rails.
const railsByTile = new WeakMap()
function tramTracks(tile) {
  if (railsByTile.has(tile)) return railsByTile.get(tile)
  const tracks = stationTracks(tile).filter(p => p.kind === 'tram')
  const heights = new Map()
  const key = p => Math.round(p.x * 10) * 200000 + Math.round(p.z * 10)
  for (const p of tracks) if (p.y != null) {
    heights.set(key(p.a), p.y)
    heights.set(key(p.b), p.y + p.rise)
  }
  const result = tracks.map(p => {
    if (p.y != null || p.len > 25) return p
    const y = heights.get(key(p.a)), end = heights.get(key(p.b))
    return Math.abs(y - end) < p.len * .12 ? { ...p, y, rise: end - y } : p
  })
  railsByTile.set(tile, result)
  return result
}

function onRail(x, z, yaw, range) {
  const tile = terrain(x, z)
  const c = Math.cos(yaw), s = Math.sin(yaw)
  let best = range ** 2, match
  if (tile) for (const p of tramTracks(tile)) {
    const t = clamp((x - p.a.x) * p.dx + (z - p.a.z) * p.dz, 0, p.len)
    const u = p.a.x + t * p.dx, v = p.a.z + t * p.dz
    const cost = (u - x) ** 2 + (v - z) ** 2 + 5 * (c * p.dx + s * p.dz) ** 2
    if (cost >= best) continue
    best = cost
    match = { x: u, z: v, yaw: Math.atan2(p.dx, -p.dz) + (p.dx * s - p.dz * c < 0 ? Math.PI : 0),
      y: p.y == null ? undefined : p.y + p.rise * t / p.len }
  }
  return match
}

function tram(result, speed, line, point) {
  let a = point(tramLength / 2)
  for (let i = 0; i < tramParts.length; i++) {
    const b = point(-(i + .5) * tramLength)
    const dx = a.x - b.x, dz = a.z - b.z
    result.push({ x: (a.x + b.x) / 2, z: (a.z + b.z) / 2, y: (a.y + b.y) / 2,
      yaw: Math.atan2(dx, -dz), pitch: Math.atan2(a.y - b.y, Math.hypot(dx, dz)),
      kind: tramParts[i], line, speed, halfWidth: 1.21, halfLength: tramLength / 2 })
    a = b
  }
}

function live(result, v, x, z, speed) {
  const yaw = v.bearing * Math.PI / 180
  if (v.tram) {
    const head = onRail(x, z, yaw, 18) ?? { x, z, yaw }
    // Trace backwards from the cab. The same hinge joins both sections,
    // including where the broadcast position lies between two OSM nodes.
    let prev = head, last = 0
    tram(result, speed, v.line, distance => {
      const u = prev.x + Math.sin(prev.yaw) * (distance - last)
      const w = prev.z - Math.cos(prev.yaw) * (distance - last)
      prev = onRail(u, w, prev.yaw, 3) ?? { x: u, z: w, yaw: prev.yaw }
      prev.y ??= trackHeight(prev.x, prev.z)
      last = distance
      return prev
    })
    return
  }
  const q = nearest(x, z, -1, 16, -1, undefined, s => !s.tunnel && Math.abs(Math.cos(s.yaw - yaw)) > .78)
  const direction = q && Math.cos(q.yaw - yaw) < 0 ? -1 : 1
  const pose = q && road(q.s, laneOffset(q.s, laneCount(q.s) - 1, direction))
  result.push({ x: pose?.x ?? x, z: pose?.z ?? z, y: pose?.y ?? ground(x, z),
    yaw: pose ? pose.yaw + (direction < 0 ? Math.PI : 0) : yaw, pitch: Math.atan((pose?.grade ?? 0) * direction),
    kind: 'bus', line: v.line, speed, halfWidth: 1.24, halfLength: busLength / 2 })
}

export function transitNear(center, time, radius, now = performance.now()) {
  const result = []
  if (liveVehicles.length) {
    for (const v of liveVehicles) {
      const t = clamp((now - v.stamp) / 15000, 0, 1)
      const dx = v.x - v.fromX, dz = v.z - v.fromZ
      const x = v.fromX + dx * t, z = v.fromZ + dz * t
      const reach = radius + (v.tram ? 42 : 24)
      if ((center.x - x) ** 2 + (center.z - z) ** 2 > reach ** 2) continue
      live(result, v, x, z, t < 1 ? Math.hypot(dx, dz) / 15 : 0)
    }
    return result
  }
  const reach = radius + 2 * tramLength
  for (const track of sections) {
    if (center.x < track.left - reach || center.x > track.right + reach ||
        center.z < track.top - reach || center.z > track.bottom + reach) continue
    const distance = (time * 8 + track.phase) % (track.length + 150)
    if (distance < 29 || distance > track.length - tramLength / 2) continue
    const head = sample(track, distance)
    if ((center.x - head.x) ** 2 + (center.z - head.z) ** 2 > reach ** 2) continue
    tram(result, 8, 'TCL', offset => {
      const p = sample(track, distance + offset)
      const q = sample(track, distance + offset - 1)
      const rail = onRail(p.x, p.z, Math.atan2(p.x - q.x, q.z - p.z), 1)
      p.y = rail?.y ?? trackHeight(p.x, p.z)
      return p
    })
  }
  return result
}
