import { clamp } from './physics.js'
import { decode, text } from './data.js'
import packed from './map/roads.js'

// The whole drivable network of Lyon, built by scripts/geo/roads.py from
// OpenStreetMap ways and the LiDAR terrain model. Every axis is a 3D polyline
// with its own range of distances; stations are resampled every two metres.
export const stride = 100000
const step = 2
const cell = 32
const level = 3.4
const data = decode(packed)
const names = text(data.names).split('\n')
const count = data.axis_points.length

// Section tables: one entry per stretch with constant name, lanes and structure.
const sec = {
  name: data.sec_name, kind: data.sec_class, forward: data.sec_lf, backward: data.sec_lb,
  half: data.sec_half, flags: data.sec_flags, speed: data.sec_speed
}

let total = 0
const lengths = []
{
  let p = 0
  for (let a = 0; a < count; a++) {
    let x = 0, z = 0, length = 0
    for (let i = 0; i < data.axis_points[a]; i++, p++) {
      const nx = x + data.px[p], nz = z + data.pz[p]
      if (i) length += Math.hypot(nx - x, nz - z) / 100
      x = nx
      z = nz
    }
    lengths.push(length)
    total += Math.floor(length / step - 1e-6) + 2
  }
}

export const PX = new Float32Array(total)
export const PZ = new Float32Array(total)
export const PY = new Float32Array(total)
export const HW = new Float32Array(total)
export const SEC = new Uint32Array(total)
const AX = new Uint16Array(total)
export const network = []
{
  let p = 0, k = 0, g = 0
  for (let a = 0; a < count; a++) {
    const n = data.axis_points[a]
    const cx = new Float64Array(n), cz = new Float64Array(n), cy = new Float64Array(n), cs = new Float64Array(n)
    let x = 0, z = 0, y = 0
    for (let i = 0; i < n; i++, p++) {
      x += data.px[p]
      z += data.pz[p]
      y += data.py[p]
      cx[i] = x / 100
      cz[i] = z / 100
      cy[i] = y / 100
      if (i) cs[i] = cs[i - 1] + Math.hypot(cx[i] - cx[i - 1], cz[i] - cz[i - 1])
    }
    const size = cs[n - 1]
    const stations = Math.floor(size / step - 1e-6) + 2
    const sections = data.axis_sections[a]
    const starts = []
    for (let j = 0; j < sections; j++) starts.push(cs[Math.min(n - 1, data.sec_point[k + j])])
    let c = 0, section = 0
    for (let i = 0; i < stations; i++, g++) {
      const s = Math.min(size, i * step)
      while (c < n - 2 && cs[c + 1] < s) c++
      const t = (s - cs[c]) / (cs[c + 1] - cs[c] || 1)
      PX[g] = cx[c] + (cx[c + 1] - cx[c]) * t
      PZ[g] = cz[c] + (cz[c + 1] - cz[c]) * t
      PY[g] = cy[c] + (cy[c + 1] - cy[c]) * t
      while (section < sections - 1 && starts[section + 1] <= s + 0.01) section++
      SEC[g] = k + section
      HW[g] = sec.half[k + section] / 10
      AX[g] = a
    }
    const first = g - stations
    // Ease the carriageway width where two sections meet.
    for (let pass = 0; pass < 3; pass++) {
      let previous = HW[first]
      for (let i = first + 1; i < g - 1; i++) {
        const value = (previous + HW[i] * 2 + HW[i + 1]) / 4
        previous = HW[i]
        HW[i] = value
      }
    }
    network.push({
      id: a, start: a * stride, end: a * stride + size, size, loop: data.axis_loop[a] === 1,
      first, count: stations, section: k, sections
    })
    k += sections
  }
}

export const axisOf = g => network[AX[g]]
export const totalLength = network.reduce((sum, r) => sum + r.size, 0)
export const axis = s => network[Math.round(s / stride)] ?? network[0]

export function wrap(s) {
  const r = axis(s)
  if (r.loop) return r.start + ((s - r.start) % r.size + r.size) % r.size
  return clamp(s, r.start, r.end)
}

export function delta(to, from) {
  const r = axis(from)
  if (axis(to) !== r) return Infinity
  if (r.loop) return ((to - from + r.size / 2) % r.size + r.size) % r.size - r.size / 2
  return to - from
}

// Index of the two-metre segment holding s.
export function segment(s) {
  const r = axis(s)
  return r.first + Math.min(Math.floor((wrap(s) - r.start) / step), r.count - 2)
}

const flags = s => sec.flags[SEC[segment(s)]]
export const zone = s => names[sec.name[SEC[segment(s)]]] || 'Rue sans nom'
export const kind = s => sec.kind[SEC[segment(s)]]
export const highway = s => sec.kind[SEC[segment(s)]] < 2
export const tunnel = s => (flags(s) & 3) === 2
export const bridge = s => (flags(s) & 3) === 1
export const width = s => HW[segment(s)]
export const limit = s => sec.speed[SEC[segment(s)]] / 3.6
export const bounds = (s, offset, margin) => clamp(offset, margin - width(s), width(s) - margin)
export const section = g => {
  const k = SEC[g]
  return {
    name: names[sec.name[k]], kind: sec.kind[k], forward: sec.forward[k], backward: sec.backward[k],
    structure: sec.flags[k] & 3, roundabout: (sec.flags[k] & 4) > 0, link: (sec.flags[k] & 8) > 0,
    lit: (sec.flags[k] & 16) > 0, passage: (sec.flags[k] & 32) > 0, speed: sec.speed[k]
  }
}

// Lanes open to a direction of travel: +1 follows the axis, -1 runs against it.
export function lanes(s, direction) {
  const k = SEC[segment(s)]
  return direction > 0 ? sec.forward[k] : sec.backward[k]
}

// Lane 0 is next to the centre line (or the left edge of a one-way street).
export function laneOffset(s, lane, direction) {
  const g = segment(s)
  const k = SEC[g]
  const forward = sec.forward[k], backward = sec.backward[k]
  const size = 2 * HW[g] / Math.max(1, forward + backward)
  const centre = backward * size - HW[g]
  return centre + direction * (lane + 0.5) * size
}

export function road(s, offset = 0) {
  const r = axis(s)
  const local = wrap(s) - r.start
  const i = Math.min(Math.floor(local / step), r.count - 2)
  const g = r.first + i
  const ax = PX[g], az = PZ[g]
  const len = Math.hypot(PX[g + 1] - ax, PZ[g + 1] - az) || 1e-6
  const dx = (PX[g + 1] - ax) / len
  const dz = (PZ[g + 1] - az) / len
  const advance = local - i * step
  const grade = (PY[g + 1] - PY[g]) / len
  return {
    x: ax + dx * advance - dz * offset, z: az + dz * advance + dx * offset,
    y: PY[g] + grade * Math.min(advance, len), yaw: Math.atan2(dx, -dz), grade
  }
}

// Spatial index of segments, stored as one flat list per 32 m cell.
const minX = -4800, minZ = -6400, columns = 368, rows = 432
const cellOf = (x, z) => clamp(Math.floor((x - minX) / cell), 0, columns - 1) + clamp(Math.floor((z - minZ) / cell), 0, rows - 1) * columns
const cellStart = new Uint32Array(columns * rows + 1)
const cellItems = new Uint32Array(total)
{
  const last = g => g + 1 >= total || AX[g + 1] !== AX[g]
  for (let g = 0; g < total; g++) if (!last(g)) cellStart[cellOf(PX[g], PZ[g]) + 1]++
  for (let i = 0; i < columns * rows; i++) cellStart[i + 1] += cellStart[i]
  const fill = cellStart.slice()
  for (let g = 0; g < total; g++) if (!last(g)) cellItems[fill[cellOf(PX[g], PZ[g])]++] = g
}

// Closest segment. With a height, roads on another level (a bridge over a
// quay, a tunnel under a square) are ignored.
export function nearest(x, z, except = -1, range = 60, only = -1, y) {
  let best = Infinity
  let found = -1, along = 0
  const i0 = clamp(Math.floor((x - range - minX) / cell), 0, columns - 1)
  const i1 = clamp(Math.floor((x + range - minX) / cell), 0, columns - 1)
  const j0 = clamp(Math.floor((z - range - minZ) / cell), 0, rows - 1)
  const j1 = clamp(Math.floor((z + range - minZ) / cell), 0, rows - 1)
  for (let j = j0; j <= j1; j++) {
    for (let i = i0; i <= i1; i++) {
      const c = i + j * columns
      for (let n = cellStart[c]; n < cellStart[c + 1]; n++) {
        const g = cellItems[n]
        const id = AX[g]
        if (id === except || (only >= 0 && id !== only)) continue
        if (y !== undefined && Math.abs(PY[g] - y) > level) continue
        const ax = PX[g], az = PZ[g]
        let dx = PX[g + 1] - ax, dz = PZ[g + 1] - az
        const len = Math.hypot(dx, dz) || 1e-6
        dx /= len
        dz /= len
        const advance = clamp((x - ax) * dx + (z - az) * dz, 0, len)
        const square = (x - ax - dx * advance) ** 2 + (z - az - dz * advance) ** 2
        if (square < best) {
          best = square
          found = g
          along = advance
        }
      }
    }
  }
  if (found < 0 || best > range * range) return undefined
  const g = found
  const len = Math.hypot(PX[g + 1] - PX[g], PZ[g + 1] - PZ[g]) || 1e-6
  const dx = (PX[g + 1] - PX[g]) / len
  const dz = (PZ[g + 1] - PZ[g]) / len
  const r = network[AX[g]]
  return {
    segment: g, id: r.id, s: r.start + (g - r.first) * step + along,
    offset: (z - PZ[g]) * dx - (x - PX[g]) * dz, yaw: Math.atan2(dx, -dz),
    distance: Math.sqrt(best), width: HW[g], y: PY[g] + (PY[g + 1] - PY[g]) * along / len,
    grade: (PY[g + 1] - PY[g]) / len
  }
}

export function locate(car, previous) {
  // Stay on the same road while going straight across a junction.
  // Switching on proximity alone briefly rotates the contact frame by 90°.
  const y = car.y ?? road(previous).y
  const current = nearest(car.x, car.z, -1, 24, axis(previous).id, y)
  const aligned = current && Math.abs(Math.cos(car.yaw - current.yaw)) > 0.79
  const onRoad = aligned && current.distance < current.width - 0.7
  const closest = onRoad ? current : nearest(car.x, car.z, -1, 60, -1, y)
  if (!closest) return { s: previous, offset: 0, yaw: road(previous).yaw, y, grade: 0 }
  return { s: closest.s, offset: closest.offset, yaw: closest.yaw, y: closest.y, grade: closest.grade }
}

// An opening in the kerb must correspond to a real strip of intersecting asphalt at the same level.
export function crossing(x, z, s, margin = 0, y = PY[segment(s)]) {
  const next = nearest(x, z, axis(s).id, 28, -1, y)
  return next && next.distance < next.width + margin ? next : null
}

export function inNetwork(x, z, margin, y) {
  const point = nearest(x, z, -1, 32, -1, y)
  return point && point.distance < point.width + margin
}

// Coarse pieces for streaming nearby scenery and entering traffic, indexed by 256 m tile.
export const tile = 256
export const tileKey = (x, z) => Math.floor(x / tile) + 512 + (Math.floor(z / tile) + 512) * 1024
export const chunks = []
export const chunkTiles = new Map()
for (const route of network) {
  const pieces = Math.max(1, Math.round(route.size / 64))
  for (let i = 0; i < pieces; i++) {
    const start = route.start + route.size * i / pieces
    const end = route.start + route.size * (i + 1) / pieces
    const first = route.first + Math.floor((start - route.start) / step)
    const last = i === pieces - 1 ? route.first + route.count - 1 : route.first + Math.floor((end - route.start) / step)
    const chunk = { start, end, first, last, ...road((start + end) / 2) }
    chunks.push(chunk)
    const key = tileKey(chunk.x, chunk.z)
    if (!chunkTiles.has(key)) chunkTiles.set(key, [])
    chunkTiles.get(key).push(chunk)
  }
}

export function chunksNear(x, z, radius) {
  const out = []
  for (let i = Math.floor((x - radius) / tile); i <= Math.floor((x + radius) / tile); i++) {
    for (let j = Math.floor((z - radius) / tile); j <= Math.floor((z + radius) / tile); j++) {
      const list = chunkTiles.get(i + 512 + (j + 512) * 1024)
      if (list) out.push(...list)
    }
  }
  return out
}

// Departure points: the stretch of the named street closest to each landmark.
function find(name, x, z) {
  const wanted = new Uint8Array(sec.name.length)
  sec.name.forEach((n, k) => { wanted[k] = names[n].includes(name) ? 1 : 0 })
  let best = Infinity, found = -1
  for (let g = 0; g < total - 1; g++) {
    if (!wanted[SEC[g]] || AX[g + 1] !== AX[g]) continue
    const d = (PX[g] - x) ** 2 + (PZ[g] - z) ** 2
    if (d < best) {
      best = d
      found = g
    }
  }
  if (found < 0) return nearest(x, z, -1, 220).s
  const r = network[AX[found]]
  return r.start + (found - r.first) * step
}

export const destinations = [
  ['Place Bellecour', 'Place Bellecour', -14, -89], ['Part-Dieu', 'Boulevard Vivier-Merle', 1963, -346],
  ['Fourvière', 'Place de Fourvière', -909, -468], ['Vieux Lyon', 'Quai Romain Rolland', -372, -458],
  ['Hôtel de Ville', 'Quai Jean Moulin', 330, -1000], ['Croix-Rousse', 'Boulevard de la Croix-Rousse', -171, -1851],
  ['Berges du Rhône', 'Quai Claude Bernard', 470, 633], ['Pont de la Guillotière', 'Pont de la Guillotière', 400, 120],
  ['Perrache', 'Cours de Verdun', -527, 934], ['Confluence', 'Cours Charlemagne', -1115, 2500],
  ['Gerland', 'Avenue Tony Garnier', -210, 3464], ['Parc de la Tête d’Or', 'Boulevard des Belges', 1152, -1900],
  ['Cité Internationale', 'Quai Charles de Gaulle', 1668, -2949], ['Gratte-Ciel', 'Cours Émile Zola', 3572, -1328],
  ['Montée de Choulans', 'Montée de Choulans', -1284, 452], ['Tunnel de Fourvière', 'Tunnel de Fourvière', -1100, 500],
  ['Tunnel de la Croix-Rousse', 'Tunnel de la Croix-Rousse', -479, -1733],
  ['Périphérique Est', 'Boulevard Laurent Bonnevay', 5799, 729]
].map(([label, name, x, z]) => ({ label, s: find(name, x, z), x, z }))
