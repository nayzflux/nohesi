import { nearbySegments, nearest, width, road, wrap, segmentAt } from './road.js'

// Clip the strip centre against each neighbouring road in its own local frame.
// Include height so a road under a bridge never cuts the bridge parapet.
export function clearIntervals(a, b, others, margin) {
  const blocked = []
  for (const q of others) {
    const x = a[0] - q.a.x
    const z = a[2] - q.a.z
    const dx = b[0] - a[0]
    const dz = b[2] - a[2]
    const along = x * q.dx + z * q.dz
    const length = dx * q.dx + dz * q.dz
    const side = z * q.dx - x * q.dz
    const across = dz * q.dx - dx * q.dz
    const height = a[1] - q.a.y - q.grade * along
    const rise = b[1] - a[1] - q.grade * length
    const radius = Math.max(q.a.half ?? q.width, q.b.half ?? q.width) + margin
    let start = 0
    let end = 1
    function clip(origin, delta, min, max) {
      if (Math.abs(delta) < 1e-8) return origin >= min && origin <= max
      const t0 = (min - origin) / delta
      const t1 = (max - origin) / delta
      start = Math.max(start, Math.min(t0, t1))
      end = Math.min(end, Math.max(t0, t1))
      return start < end
    }
    if (!clip(side, across, -radius, radius)) continue
    if (!clip(along, length, -margin, q.len + margin)) continue
    if (!clip(height, rise, -1.65, 1.65)) continue
    blocked.push([start, end])
  }
  blocked.sort((a, b) => a[0] - b[0])
  const clear = []
  let cursor = 0
  for (const [start, end] of blocked) {
    if (start > cursor) clear.push([cursor, start])
    cursor = Math.max(cursor, end)
  }
  if (cursor < 1) clear.push([cursor, 1])
  return clear
}

const crossings = new WeakMap()

function crosswalkPosition(p) {
  // A mapped pedestrian node can be inside an overlapping road mouth. Move
  // the paint back along its own approach until the whole rectangle fits.
  const candidates = nearbySegments(p.segment.a.x, p.segment.a.z, 42)
    .filter(q => q.id !== p.segment.id && Math.abs(q.dx * p.segment.dx + q.dz * p.segment.dz) < 0.9)
  for (const shift of [0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6]) {
    const s = wrap(p.s + shift)
    const q = segmentAt(s)
    if (q.tunnel || q.fast || Math.abs(Math.sin(q.yaw - p.yaw)) > 0.28) continue
    const half = Math.min(width(s), width(s - 1.5), width(s + 1.5)) - 0.18
    const a = road(s, -half)
    const b = road(s, half)
    const spans = clearIntervals([a.x, a.y, a.z], [b.x, b.y, b.z], candidates, 1.55)
    if (spans.length === 1 && spans[0][0] === 0 && spans[0][1] === 1) return { s, half }
  }
  return { s: p.s, half: width(p.s) - 0.2 }
}

export function crosswalks(tile) {
  if (!tile) return []
  if (crossings.has(tile)) return crossings.get(tile)
  const result = []
  for (const [kind, x, z] of tile.points) {
    if (kind !== 'crossing') continue
    const p = nearest(x / 10, z / 10, -1, 13, -1, undefined, q => !q.tunnel && !q.fast)
    if (!p || p.distance > width(p.s) + 1) continue
    const { s, half } = crosswalkPosition(p)
    const centre = road(s)
    if (result.some(c => Math.hypot(c.centre.x - centre.x, c.centre.z - centre.z) < 3.2)) continue
    result.push({
      centre, s, width: 1.5, len: half * 2, grade: 0,
      dx: Math.cos(centre.yaw), dz: Math.sin(centre.yaw),
      a: road(s, -half), b: road(s, half)
    })
  }
  crossings.set(tile, result)
  return result
}

export function paintCrosswalk(crossing, batch) {
  const { centre, dx, dz, len, s } = crossing
  const streets = nearbySegments(centre.x, centre.z, len / 2 + 12)
  // Follow the highest piece of asphalt on this deck. A single tilted box
  // disappears into the crossing street whenever the approaches differ in grade.
  function point(offset, along) {
    const x = centre.x + dx * offset + dz * along
    const z = centre.z + dz * offset - dx * along
    let y = road(wrap(s + along)).y
    for (const q of streets) {
      const advance = (x - q.a.x) * q.dx + (z - q.a.z) * q.dz
      if (advance < 0 || advance > q.len) continue
      const across = (z - q.a.z) * q.dx - (x - q.a.x) * q.dz
      if (Math.abs(across) > width(q.s + advance)) continue
      const surface = q.a.y + advance * q.grade
      if (Math.abs(surface - centre.y) < 0.35) y = Math.max(y, surface)
    }
    return [x, y + 0.035, z]
  }
  const stripes = Math.floor(len / 0.94)
  for (let i = 0; i < stripes; i++) {
    const offset = (i - (stripes - 1) / 2) * 0.94
    for (let j = -2; j < 2; j++) {
      const start = j * 0.73
      const end = start + 0.73
      batch.face(point(offset - 0.235, start), point(offset + 0.235, start),
        point(offset + 0.235, end), point(offset - 0.235, end), 0xf2eee3)
    }
  }
}

export function streetSurface(q, batch, asphalt, crossings = []) {
  const { a, b, dx, dz, len, lanes } = q
  const wa = a.half ?? q.width
  const wb = b.half ?? q.width
  const others = nearbySegments((a.x + b.x) / 2, (a.z + b.z) / 2, len / 2 + Math.max(wa, wb) + 12)
    .filter(other => {
      if (other.id !== q.id) return true
      if (other === q) return false
      if (Math.abs(other.s - q.s) > 40) return true
      return other.dx * dx + other.dz * dz < 0.87
    })

  batch.beginStreet?.(q, others)
  // Interpolate the actual mitered edges. All markings follow the same taper.
  function point(t, fraction, extra = 0, lift = 0) {
    const start = wa * fraction + extra
    const end = wb * fraction + extra
    return [
      (1 - t) * (a.x + (a.nx ?? -dz) * start) + t * (b.x + (b.nx ?? -dz) * end),
      a.y + (b.y - a.y) * t + lift,
      (1 - t) * (a.z + (a.nz ?? dx) * start) + t * (b.z + (b.nz ?? dx) * end)
    ]
  }

  // World-space UVs keep the grain continuous, even on overlapping approaches.
  function pave(vertices) {
    const uv = vertices.flatMap(p => [p[0] / 10, p[2] / 10])
    batch.face(vertices[0], vertices[1], vertices[2], vertices[3], q.tunnel ? 0x99949a : 0xffffff, asphalt, 1, 1, uv)
  }
  pave([point(0, -1), point(0, 1), point(1, 1), point(1, -1)])
  // Separate routes can meet at an angle even at a two-arm continuation.
  for (const endpoint of [a, b]) {
    if (!endpoint.cap) continue
    const radius = endpoint.half ?? q.width
    const centre = [endpoint.x, endpoint.y, endpoint.z]
    function rim(i) {
      const angle = i * Math.PI / 8
      return [endpoint.x + Math.cos(angle) * radius, endpoint.y, endpoint.z + Math.sin(angle) * radius]
    }
    for (let i = 0; i < 16; i++) pave([centre, rim(i), rim(i + 1)])
  }
  // Bevel only the sharp bends where the offset lines would fold back.
  if (a.nx === undefined && a.previous) {
    const prev = a.previous
    const side = Math.sign(prev.dx * dz - prev.dz * dx)
    if (side) {
      const edge = [a.x + prev.dz * wa * side, a.y, a.z - prev.dx * wa * side]
      pave([point(0, 0), edge, point(0, -side)])
    }
  }
  function band(from, to, fraction, left, right, low, high, color) {
    batch.face(point(from, fraction, left, low), point(from, fraction, right, high),
      point(to, fraction, right, high), point(to, fraction, left, low), color)
  }
  const obstacles = [...others]
  for (const crossing of crossings) {
    if (Math.hypot(crossing.centre.x - a.x, crossing.centre.z - a.z) < len + 24) {
      obstacles.push(crossing)
    }
  }
  for (let lane = 1; !batch.physics && lane < lanes; lane++) {
    const fraction = 2 * lane / lanes - 1
    const period = q.fast ? 13 : 7
    const intervals = clearIntervals(point(0, fraction), point(1, fraction), obstacles, 0.8)
    for (const [start, end] of intervals) {
      for (let d = Math.floor((q.s + start * len) / period) * period - q.s; d < end * len; d += period) {
        const from = Math.max(start, d / len)
        const to = Math.min(end, (d + period * 0.42) / len)
        if ((to - from) * len > 0.24) band(from, to, fraction, -0.067, 0.067, 0.024, 0.024, 0xeee9d9)
      }
    }
  }
  for (const side of [-1, 1]) {
    const protectedEdge = q.fast || q.bridge || q.tunnel
    const middle = protectedEdge ? 0.08 : 0.76
    const start = point(0, side, side * middle)
    const end = point(1, side, side * middle)
    const spans = clearIntervals(start, end, others, protectedEdge ? 0.3 : 0.91)
    for (const [from, to] of spans) {
      const clipped = from > 0 || to < 1
      if ((to - from) * len < (clipped ? 1.1 : 0.08)) continue
      function edge(left, right, low, high, color) {
        band(from, to, side, left * side, right * side, low, high, color)
      }
      if (protectedEdge) {
        if (!batch.physics) edge(-0.36, -0.22, 0.026, 0.026, 0xefefdd)
        if (q.tunnel) continue
        const first = point(from, side, side * 0.09)
        const last = point(to, side, side * 0.09)
        const spanX = last[0] - first[0]
        const spanZ = last[2] - first[2]
        const id = ['rail', q.s, side, from].join(':')
        if (batch.fixture?.({
          id, kind: 'rail', side, height: 0.9,
          x: (first[0] + last[0]) / 2,
          y: (first[1] + last[1]) / 2,
          z: (first[2] + last[2]) / 2,
          length: Math.hypot(spanX, spanZ),
          yaw: Math.atan2(spanX, -spanZ),
          pitch: Math.atan2(last[1] - first[1], Math.hypot(spanX, spanZ))
        })) continue
        edge(0.06, 0.1, -0.92, 0.29, 0xb8afa4)
        edge(0.01, 0.17, 0.61, 0.9, 0xadb5bc)
        edge(0, 0.18, 0.9, 0.9, 0xe4e0ce)
        for (let d = Math.ceil((q.s + from * len) / 4) * 4 - q.s; d < to * len; d += 4) {
          batch.prop(...point(d / len, side, side * 0.09, 0.49), 0.15, 0.85, 0.16, 0x756f68, q.yaw)
        }
      } else {
        if (!batch.physics) edge(-0.16, 0, 0.009, 0.009, 0x48474a)
        edge(0, 0.02, -0.65, 0.13, 0xa39a8b)
        edge(0.02, 0.18, 0.13, 0.13, 0xe1d8c6)
        // Remove whole repeats before converting to float32. At city-scale
        // distances the lost precision would turn tile seams into speckles.
        const origin = (q.s % 3.2) / 3.2
        const u = origin + len * from / 3.2
        const v = origin + len * to / 3.2
        const kerb = t => point(t, side, side * 0.18, 0.125)
        const inner = t => point(t, side, side * 1.52, 0.11)
        batch.face(kerb(from), inner(from), inner(to), kerb(to), 0xc3b9a7,
          batch.slabs, 1, 1, [u, 0, u, 0.5, v, 0.5, v, 0])
        edge(1.52, 1.52, 0.11, -0.65, 0xaaa18f)
        for (const t of [from, to]) {
          if ((t === 0 && a.nx !== undefined && !a.cap) || (t === 1 && b.nx !== undefined && !b.cap)) continue
          batch.face(point(t, side, 0, -0.65), point(t, side, side * 1.52, -0.65), point(t, side, side * 1.52, 0.11),
            point(t, side, 0, 0.13), 0xaaa18f)
        }
      }
    }
  }
}
