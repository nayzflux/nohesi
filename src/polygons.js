// Convex polygons in the ground plane. A vertex is [x, z, label]; the label
// describes the edge leaving that vertex, so every cut remembers what lies on
// its other side. Outlines turn with positive area in (x, z).
const eps = 1e-6

export function area(p) {
  let sum = 0
  for (let i = 0, j = p.length - 1; i < p.length; j = i++) sum += p[j][0] * p[i][1] - p[i][0] * p[j][1]
  return sum / 2
}

export function centroid(p) {
  let x = 0, z = 0
  for (const v of p) {
    x += v[0]
    z += v[1]
  }
  return [x / p.length, z / p.length]
}

// Drop repeated vertices, keeping the label of the edge that survives.
export function tidy(p) {
  const result = []
  for (let i = 0; i < p.length; i++) {
    const next = p[(i + 1) % p.length]
    if (Math.abs(next[0] - p[i][0]) < 1e-5 && Math.abs(next[1] - p[i][1]) < 1e-5) continue
    result.push(p[i])
  }
  return result.length >= 3 ? result : null
}

export function reversed(p) {
  const n = p.length, result = []
  for (let k = 0; k < n; k++) {
    const v = p[n - 1 - k]
    result.push([v[0], v[1], p[(2 * n - 2 - k) % n][2]])
  }
  return result
}

export function isConvex(p) {
  for (let i = 0; i < p.length; i++) {
    const a = p[i], b = p[(i + 1) % p.length], c = p[(i + 2) % p.length]
    if ((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]) < -1e-7) return false
  }
  return true
}

// A four-sided outline as one or two convex parts with positive area.
export function convexParts(p, inner) {
  p = tidy(p)
  if (!p) return []
  if (area(p) < 0) p = reversed(p)
  if (Math.abs(area(p)) < 1e-5) return []
  if (p.length < 4 || isConvex(p)) return [p]
  const parts = []
  for (const [i, j, k, l] of [[0, 1, 2, 3], [1, 2, 3, 0]]) {
    const first = [p[i], p[j], [p[k][0], p[k][1], inner]]
    const second = [[p[i][0], p[i][1], inner], p[k], p[l]]
    if (area(first) > 1e-5 && area(second) > 1e-5) return [first, second]
  }
  return parts
}

// Both sides of the line through (ox, oz) with normal (nx, nz); "inside" is
// the side the normal points to. New edges take the given labels.
export function split(p, ox, oz, nx, nz, cutIn, cutOut) {
  const n = p.length, d = new Array(n)
  let positive = false, negative = false
  for (let i = 0; i < n; i++) {
    let v = (p[i][0] - ox) * nx + (p[i][1] - oz) * nz
    if (Math.abs(v) < eps) v = 0
    d[i] = v
    if (v > 0) positive = true
    else if (v < 0) negative = true
  }
  if (!negative) return [p, null]
  if (!positive) return [null, p]
  const inside = [], outside = []
  for (let i = 0; i < n; i++) {
    const a = p[i], b = p[(i + 1) % n], da = d[i], db = d[(i + 1) % n]
    if (da >= 0) inside.push([a[0], a[1], da > 0 || db >= 0 ? a[2] : cutIn])
    if (da <= 0) outside.push([a[0], a[1], da < 0 || db <= 0 ? a[2] : cutOut])
    if ((da > 0 && db < 0) || (da < 0 && db > 0)) {
      const t = da / (da - db)
      const x = a[0] + (b[0] - a[0]) * t, z = a[1] + (b[1] - a[1]) * t
      if (da > 0) {
        inside.push([x, z, cutIn])
        outside.push([x, z, a[2]])
      } else {
        outside.push([x, z, cutOut])
        inside.push([x, z, a[2]])
      }
    }
  }
  const keep = q => q.length >= 3 && Math.abs(area(q)) > 1e-5 ? q : null
  return [keep(inside), keep(outside)]
}

// Common part of two convex outlines.
export function clip(p, q) {
  let part = p
  for (let i = 0; i < q.length && part; i++) {
    const a = q[i], b = q[(i + 1) % q.length]
    const len = Math.hypot(b[0] - a[0], b[1] - a[1])
    if (len < 1e-9) continue
    part = split(part, a[0], a[1], -(b[1] - a[1]) / len, (b[0] - a[0]) / len)[0]
  }
  return part
}

// What is left of p outside q, as convex pieces. Edges created along q
// carry the label.
export function subtract(p, q, label) {
  const pieces = []
  let rest = p
  for (let i = 0; i < q.length && rest; i++) {
    const a = q[i], b = q[(i + 1) % q.length]
    const len = Math.hypot(b[0] - a[0], b[1] - a[1])
    if (len < 1e-9) continue
    const [inside, outside] = split(rest, a[0], a[1], -(b[1] - a[1]) / len, (b[0] - a[0]) / len, label, label)
    if (outside) pieces.push(outside)
    rest = inside
  }
  return pieces
}

export function contains(p, x, z, slack = 0) {
  for (let i = 0; i < p.length; i++) {
    const a = p[i], b = p[(i + 1) % p.length]
    const len = Math.hypot(b[0] - a[0], b[1] - a[1])
    if (len < 1e-9) continue
    if (((x - a[0]) * -(b[1] - a[1]) + (z - a[1]) * (b[0] - a[0])) / len < -slack) return false
  }
  return true
}

// Cut along a family of parallel lines every "step" metres, measured from
// the origin. Used to follow a curved surface with flat facets.
export function slices(p, ox, oz, nx, nz, step, label) {
  let low = Infinity, high = -Infinity
  for (const v of p) {
    const d = (v[0] - ox) * nx + (v[1] - oz) * nz
    low = Math.min(low, d)
    high = Math.max(high, d)
  }
  const parts = []
  let rest = p
  for (let k = Math.floor(low / step) + 1; k * step < high - 1e-4 && rest; k++) {
    const d = k * step
    if (d <= low + 1e-4) continue
    const [beyond, before] = split(rest, ox + nx * d, oz + nz * d, nx, nz, label, label)
    if (before) parts.push(before)
    rest = beyond
  }
  if (rest) parts.push(rest)
  return parts
}

// The stretch [t0, t1] of the edge u→v of a positive outline whose far side
// lies within the convex outline p. A cut follows the whole line of the edge
// it was made along, which can run past the corner of what made it.
export function covered(u, v, p, offset = 0.03, slack = 0.005) {
  const ex = v[0] - u[0], ez = v[1] - u[1], len = Math.hypot(ex, ez)
  if (len < 1e-6) return null
  const ox = u[0] + ez / len * offset, oz = u[1] - ex / len * offset
  let t0 = 0, t1 = 1
  for (let i = 0; i < p.length; i++) {
    const a = p[i], b = p[(i + 1) % p.length]
    const size = Math.hypot(b[0] - a[0], b[1] - a[1])
    if (size < 1e-9) continue
    const nx = -(b[1] - a[1]) / size, nz = (b[0] - a[0]) / size
    const start = (ox - a[0]) * nx + (oz - a[1]) * nz + slack
    const slope = ex * nx + ez * nz
    if (Math.abs(slope) < 1e-12) {
      if (start < 0) return null
      continue
    }
    if (slope > 0) t0 = Math.max(t0, -start / slope)
    else t1 = Math.min(t1, -start / slope)
    if (t1 - t0 <= 0) return null
  }
  return (t1 - t0) * len > 0.01 ? [t0, t1] : null
}
