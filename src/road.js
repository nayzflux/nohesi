import { clamp } from './physics.js'
import { routes } from './lyon.js'

// Use a separate range of distances per axis. The first is a closed peripheral
// route. A spatial index lets the driver leave it and join any intersecting road.
const stride = 100000
const grid = new Map()
const cell = 64
const key = (x, z) => Math.floor(x / cell) * 10000 + Math.floor(z / cell)
const mix = (a, b, t) => a + (b - a) * t
const distance = (a, b) => Math.hypot(b.x - a.x, b.z - a.z)

function interpolate(a, b, t) {
  return { x: mix(a.x, b.x, t), z: mix(a.z, b.z, t) }
}

function buildRoute(sections, id) {
  const start = id * stride
  const loop = id === 0
  const controls = sections.flatMap(([name, ...points]) => points.map(([x, z]) => ({ x, z, name })))
  const points = [controls[0]]
  const names = []
  for (let i = 1; i < controls.length - 1; i++) {
    const p = controls[i]
    const prev = controls[i - 1]
    const next = controls[i + 1]
    const radius = Math.min(id === 0 ? 85 : 12, distance(p, prev) * 0.44, distance(p, next) * 0.44)
    const a = interpolate(p, prev, radius / distance(p, prev))
    const b = interpolate(p, next, radius / distance(p, next))
    points.push({ ...a, name: p.name })
    for (let j = 1; j <= 6; j++) {
      const t = j / 6
      const pt = interpolate(interpolate(a, p, t), interpolate(p, b, t), t)
      points.push({ ...pt, name: t <= 0.5 ? p.name : next.name })
    }
  }
  points.push(controls.at(-1))
  const segments = []
  let s = start
  let nextSample = s
  const samples = []
  for (let i = 1; i < points.length; i++) {
    const a = points[i - 1]
    const b = points[i]
    const len = distance(a, b)
    if (!len) continue
    if (names.at(-1)?.name !== b.name) names.push({ name: b.name, s })
    while (nextSample < s + len) {
      samples.push(interpolate(a, b, (nextSample - s) / len))
      nextSample += 2
    }
    s += len
  }
  samples.push(controls.at(-1))
  const end = s
  const route = { id, start, end, size: end - start, names, samples, segments, loop }
  for (let i = 0; i < samples.length - 1; i++) {
    const a = samples[i]
    const b = samples[i + 1]
    const len = distance(a, b)
    const dx = (b.x - a.x) / len
    const dz = (b.z - a.z) / len
    const s = start + i * 2
    const name = names.findLast(section => section.s <= s).name
    const fast = /^(M[67]|A[47]|Périphérique|Tunnel|Viaduc)/.test(name)
    const segment = {
      id, a, b, dx, dz, len, s, name, fast,
      yaw: Math.atan2(dx, -dz), width: fast ? 12.3 : 8.5,
      tunnel: name.startsWith('Tunnel')
    }
    segments.push(segment)
    const bucket = key(a.x, a.z)
    if (!grid.has(bucket)) grid.set(bucket, [])
    grid.get(bucket).push(segment)
  }
  return route
}

export const network = routes.map(buildRoute)
export const length = network[0].size
export const totalLength = network.reduce((sum, r) => sum + r.size, 0)
export const axis = s => network[Math.round(s / stride)] ?? network[0]

export function wrap(s) {
  const r = axis(s)
  if (r.loop) return (s % length + length) % length
  return clamp(s, r.start, r.end)
}

export function delta(to, from) {
  if (axis(to) !== axis(from)) return Infinity
  if (axis(from).loop) return wrap(to - from + length / 2) - length / 2
  return to - from
}

export function segmentAt(s) {
  const r = axis(s)
  const index = Math.floor((wrap(s) - r.start) / 2)
  return r.segments[Math.min(index, r.segments.length - 1)]
}

export const zone = s => segmentAt(s).name
export const highway = s => segmentAt(s).fast
export const tunnel = s => segmentAt(s).tunnel
export const width = s => segmentAt(s).width
export const lanes = [1.9, 5.7, 9.5]
export const bounds = (s, offset, margin) => clamp(offset, margin - width(s), width(s) - margin)

export function road(s, offset = 0) {
  const segment = segmentAt(s)
  const { a, dx, dz, yaw } = segment
  const advance = wrap(s) - segment.s
  return { x: a.x + dx * advance - dz * offset, z: a.z + dz * advance + dx * offset, yaw }
}

function nearby(x, z, range) {
  const candidates = []
  for (let i = Math.floor((x - range) / cell); i <= Math.floor((x + range) / cell); i++) {
    for (let j = Math.floor((z - range) / cell); j <= Math.floor((z + range) / cell); j++) {
      const bucket = grid.get(i * 10000 + j)
      if (bucket) candidates.push(...bucket)
    }
  }
  return candidates
}

export function nearest(x, z, except = -1, range = 60, only = -1) {
  let best = Infinity
  let result
  for (const segment of nearby(x, z, range)) {
    if (segment.id === except || (only >= 0 && segment.id !== only)) continue
    const { a, dx, dz, len } = segment
    const advance = clamp((x - a.x) * dx + (z - a.z) * dz, 0, len)
    const square = (x - a.x - dx * advance) ** 2 + (z - a.z - dz * advance) ** 2
    if (square < best) {
      best = square
      const offset = (z - a.z) * dx - (x - a.x) * dz
      result = { segment, s: segment.s + advance, offset, yaw: segment.yaw, distance: Math.sqrt(best) }
    }
  }
  return result
}

export function locate(car, previous) {
  // Stay on the same road while going straight across a junction.
  // Switching on proximity alone briefly rotates the contact frame by 90°.
  const current = nearest(car.x, car.z, -1, 24, axis(previous).id)
  const aligned = current && Math.abs(Math.cos(car.yaw - current.yaw)) > 0.79
  const onRoad = aligned && current.distance < current.segment.width - 0.7
  const closest = onRoad ? current : nearest(car.x, car.z)
  if (!closest) return { s: previous, offset: 0, yaw: road(previous).yaw }
  return { s: closest.s, offset: closest.offset, yaw: closest.yaw }
}

// An opening in the kerb must correspond to a real strip of intersecting asphalt.
export function crossing(x, z, s, margin = 0) {
  const next = nearest(x, z, axis(s).id, 28)
  return next && next.distance < next.segment.width + margin ? next : null
}

export function inNetwork(x, z, margin) {
  const point = nearest(x, z, -1, 32)
  return point && point.distance < point.segment.width + margin
}

// Coarse samples for streaming nearby scenery and entering traffic.
export const chunks = network.flatMap(route => {
  const list = []
  for (let start = route.start; start < route.end; start += 120) {
    const end = Math.min(start + 120, route.end)
    list.push({ start, end, ...road((start + end) / 2) })
  }
  return list
})

export const destinations = [
  ['Perrache', -680, 1756], ['Place Bellecour', -170, -96],
  ['Quai du Rhône', -138, 804], ['Cours Gambetta', 644, 238],
  ['Avenue Jean Jaurès', 828, 942], ['Rue Garibaldi', 1328, -1140],
  ['Boulevard des Belges', 1015, -1969], ['Boulevard Stalingrad', 1960, -1643],
  ['Périphérique Est', 5740, 886], ['Périphérique Nord', 2900, -3780],
  ['Fourvière', -1100, 500], ['A43 · Mermoz', 4840, 3170],
  ['M7 · La Mulatière', -1343, 3380], ['A42 · Croix-Luizet', 5000, -3086]
].map(([label, x, z]) => ({ label, s: nearest(x, z, -1, 140).s }))
