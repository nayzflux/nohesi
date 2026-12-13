import { nearest, road, width } from './road.js'
import { clamp } from './physics.js'
import { terrain } from './terrain.js'
import { size } from './lyon.js'

// Horizontal section of the real triangles. Never span a courtyard or an arch
// just because the two pieces of masonry happen to be in the same plane.
export function section(wall, y) {
  const segments = []
  for (const triangle of wall.triangles) {
    const cuts = []
    for (let i = 0; i < 3; i++) {
      const a = triangle[i]
      const b = triangle[(i + 1) % 3]
      if ((a[1] > y) === (b[1] > y)) continue
      const t = (y - a[1]) / (b[1] - a[1])
      const x = a[0] + (b[0] - a[0]) * t
      const z = a[2] + (b[2] - a[2]) * t
      cuts.push(x * wall.dx + z * wall.dz)
    }
    if (cuts.length === 2) segments.push(cuts.sort((a, b) => a - b))
  }
  const spans = []
  for (const [left, right] of segments.sort((a, b) => a[0] - b[0])) {
    const previous = spans.at(-1)
    if (previous && previous[1] + 0.02 >= left) previous[1] = Math.max(previous[1], right)
    else spans.push([left, right])
  }
  return spans
}

export function registerFronts(fronts, wall) {
  const { left, right, base, top, dx, dz, plane } = wall
  if (right - left < 2.6 || top - base < 3.2) return
  const mid = (left + right) / 2
  const x = mid * dx - plane * dz
  const z = mid * dz + plane * dx
  const street = nearest(x, z, -1, 26, -1, undefined, q => !q.tunnel && !q.fast)
  if (!street || Math.abs(street.y - base) > 2.8) return
  const at = road(street.s)
  const normal = (at.z - z) * dx - (at.x - x) * dz
  if (Math.abs(normal) < width(street.s) + 0.45) return
  const side = Math.sign(normal)
  const y = Math.max(street.y + 0.1, base - 0.4)
  if (top < y + 3.3) return
  let spans = [[left, right]]
  if (wall.triangles) {
    for (const h of [0.55, 2.4, 3.15]) {
      const slice = section(wall, y + h)
      const common = []
      for (const [u, v] of spans) {
        for (const [start, end] of slice) {
          const lo = Math.max(u, start)
          const hi = Math.min(v, end)
          if (hi - lo >= 2.6) common.push([lo, hi])
        }
      }
      spans = common
    }
  }
  for (const [start, end] of spans) {
    fronts.push({ start, end, dx, dz, plane, y, side, street: street.segment.id })
  }
}

// Buildings are indexed by their centroid, shops by their OSM point.
export function shopLocations(tile) {
  const fronts = []
  for (let i = -1; i <= 1; i++) {
    for (let j = -1; j <= 1; j++) {
      const neighbour = terrain(tile.x0 + i * size, tile.z0 + j * size)
      if (neighbour?.fronts) fronts.push(...neighbour.fronts)
    }
  }
  const shops = []
  for (const [kind, X, Z, text] of tile.points) {
    if (kind !== 'shop' || !text) continue
    const px = X / 10
    const pz = Z / 10
    const street = nearest(px, pz, -1, 30, -1, undefined, q => !q.tunnel && !q.fast)
    if (!street) continue
    let best
    for (const wall of fronts) {
      const { dx, dz, plane, y, side, start, end } = wall
      const depth = pz * dx - px * dz - plane
      if (Math.abs(depth) > 18 || depth * side > 3.5) continue
      const half = Math.min(2.3, (end - start) / 2 - 0.12)
      const u = clamp(px * dx + pz * dz, start + half + 0.1, end - half - 0.1)
      const x = u * dx - plane * dz
      const z = u * dz + plane * dx
      const score = Math.hypot(x - px, z - pz) + (wall.street === street.segment.id ? 0 : 4)
      if (score > 18 || score >= (best?.score ?? Infinity)) continue
      if (shops.some(s => Math.hypot(s.x - x, s.z - z) < s.half + half)) continue
      const yaw = Math.atan2(dz * side, dx * side)
      // Check the whole projecting sign at a corner, not only its centre.
      const offset = 0.99
      const clear = [-half, 0, half].every(distance => {
        const a = x + dx * distance - dz * side * offset
        const b = z + dz * distance + dx * side * offset
        return !nearest(a, b, -1, 13, -1, y, undefined, 0.05)
      })
      if (clear) best = { x, z, y, yaw, half, text, score, wall }
    }
    if (best) shops.push(best)
  }
  return shops
}

export function storefront(shop, prop, board) {
  const { x, y, z, yaw, half, text } = shop
  const dx = Math.cos(yaw)
  const dz = Math.sin(yaw)
  const index = Math.abs(Math.round(x * 10 + z * 10)) % 5
  const frame = [0x88392e, 0x26554c, 0x26374a, 0x965227, 0x53303b][index]
  const color = '#' + frame.toString(16)
  const span = 2 * half
  function add(u, h, out, w, height, depth, tint, pitch = 0) {
    prop(x + dx * u - dz * out, y + h, z + dz * u + dx * out,
      w, height, depth, tint, yaw, 'box', pitch)
  }
  // The backing extends into the wall. Outward distances are normal to it.
  add(0, -0.61, 0.29, span, 1.24, 0.67, 0xb9a892)
  add(0, -0.71, 0.73, span, 1.14, 0.26, 0xcbb99c)
  add(0, 1.4, 0.1, span, 3.25, 0.26, frame)
  add(0, 1.31, 0.25, span - 0.22, 2.12, 0.08, 0x284152)
  add(0, 1.95, 0.3, span - 0.24, 0.66, 0.03, 0x536d78)
  for (const u of [-half + 0.08, -0.46, 0.46, half - 0.08]) {
    add(u, 1.21, 0.33, 0.1, 2.47, 0.13, frame)
  }
  add(0, 0.16, 0.28, 0.84, 0.32, 0.12, 0x284152)
  add(0.33, 1.05, 0.36, 0.032, 0.48, 0.05, 0xd7b88b)
  add(0, 2.72, 0.19, span, 0.69, 0.4, frame)
  add(0, 3.1, 0.22, span, 0.08, 0.5, 0xcbb994)
  if (index % 2 === 0) {
    add(0, 2.36, 0.53, span, 0.07, 0.84, frame, 0.18)
    add(0, 2.24, 0.94, span, 0.13, 0.04, frame)
    const stripes = Math.round(span / 0.44)
    for (let i = 0; i < stripes; i++) {
      const u = (i + 0.5) * span / stripes - half
      add(u, 2.408, 0.53, 0.13, 0.016, 0.84, 0xf1dfbb, 0.18)
    }
  }
  board(text, color, x - dz * 0.405, y + 2.74, z + dx * 0.405, yaw, span - 0.1, 0.54)
}
