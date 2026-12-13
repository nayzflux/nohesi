// One road surface per level. Every carriageway that reaches a point of the
// plan contributes its own longitudinal profile; the surface is their
// weighted mean. Weights fade to zero where a street stops (beyond the
// pavement, past a dead end), so the result is continuous wherever streets
// meet, whatever their widths, angles or gradients. Streets on another level
// (a bridge, a trémie) are left out by their height, not by a hand-made list.
import { nearbySegments, walkWidth, axis } from './road.js'

const mix = (a, b, t) => a + (b - a) * t
export const kerb = 0.13
const margin = 1.2
const apart = 1.6, joined = 0.6
// Streets that join close by are given more room before they count as two
// levels: the survey often has a slip road a metre off the road it enters.
const wideApart = 2.2, wideJoined = 1.2

// Local frame of a section of road between its two cross-sections. A mitred
// cross-section is shared with the neighbouring section, so a point of the
// plan lies between exactly one pair of them along a route.
export function frame(q) {
  if (q.frame) return q.frame
  const { a, b, dx, dz } = q
  const wa = a.half ?? q.width, wb = b.half ?? q.width
  const f = {
    wa, wb,
    nax: a.nx ?? -dz, naz: a.nz ?? dx,
    nbx: b.nx ?? -dz, nbz: b.nz ?? dx,
    // Past a rounded end the street keeps its level and fades out.
    openA: !!(a.cap || a.previous), openB: !!(b.cap || b.previous),
    // The far cross-section belongs to the next section when they share it.
    shared: b.nx !== undefined && !b.previous && !b.cap && !b.terminal,
    walk: [[walkWidth(q, -1, 0), walkWidth(q, -1, 1)], [walkWidth(q, 1, 0), walkWidth(q, 1, 1)]]
  }
  f.reachA = wa + Math.max(f.walk[0][0], f.walk[1][0]) + margin
  f.reachB = wb + Math.max(f.walk[0][1], f.walk[1][1]) + margin
  q.frame = f
  return f
}

const out = { t: 0, c: 0, w: 0, y: 0, inside: false }

// Position of (x, z) in the frame of q, its own height there and its weight.
// A street asking about itself counts its whole outline, edges included;
// asked by another, a cross-section shared by two sections counts once.
export function sample(q, x, z, result = out, own = true) {
  const f = frame(q)
  const { a, b, dx, dz } = q
  const px = x - a.x, pz = z - a.z
  const sa = px * f.naz - pz * f.nax
  const sb = -((x - b.x) * f.nbz - (z - b.z) * f.nbx)
  const c = pz * dx - px * dz
  const span = sa + sb
  const t = span > 1e-6 ? Math.max(0, Math.min(1, sa / span)) : sa > 0 ? 1 : 0
  let along = 1
  const slack = own ? 1e-6 : 0
  if (sa < -slack) along = f.openA ? Math.max(0, 1 + sa / f.reachA) : 0
  else if (sb < -slack) along = f.openB ? Math.max(0, 1 + sb / f.reachB) : 0
  else if (!own && f.shared && sb <= 0) along = 0
  const half = mix(f.wa, f.wb, t)
  const side = c < 0 ? 0 : 1
  const beyond = Math.abs(c) - half
  let across = 1
  if (beyond > 0) {
    const fade = mix(f.walk[side][0], f.walk[side][1], t) + margin
    across = beyond >= fade ? 0 : 1 - beyond / fade
  }
  result.t = t
  result.c = c
  result.half = half
  result.along = sa
  result.inside = sa >= -slack && sb >= -slack && along > 0
  result.w = along * along * across * across
  result.y = a.y + (b.y - a.y) * t
  return result
}

// Convex outline of everything a section can influence.
function reach(q) {
  if (q.reach) return q.reach
  const f = frame(q)
  const { a, b, dx, dz } = q
  const ea = f.openA ? f.reachA : 0, eb = f.openB ? f.reachB : 0
  q.reach = [
    [a.x - f.nax * f.reachA - dx * ea, a.z - f.naz * f.reachA - dz * ea],
    [a.x + f.nax * f.reachA - dx * ea, a.z + f.naz * f.reachA - dz * ea],
    [b.x + f.nbx * f.reachB + dx * eb, b.z + f.nbz * f.reachB + dz * eb],
    [b.x - f.nbx * f.reachB + dx * eb, b.z - f.nbz * f.reachB + dz * eb]
  ]
  return q.reach
}

// Separating axis test for two convex outlines, with a little tolerance so
// streets that merely touch still agree on their common edge.
export function overlap(p, r, slack = 0.02) {
  for (const [u, v] of [[p, r], [r, p]]) {
    for (let i = 0, j = u.length - 1; i < u.length; j = i++) {
      const nx = u[i][1] - u[j][1], nz = u[j][0] - u[i][0]
      const len = Math.hypot(nx, nz)
      if (len < 1e-9) continue
      let lo = Infinity, hi = -Infinity, LO = Infinity, HI = -Infinity
      for (const [x, z] of u) {
        const d = (x * nx + z * nz) / len
        lo = Math.min(lo, d)
        hi = Math.max(hi, d)
      }
      for (const [x, z] of v) {
        const d = (x * nx + z * nz) / len
        LO = Math.min(LO, d)
        HI = Math.max(HI, d)
      }
      if (lo > HI + slack || LO > hi + slack) return false
    }
  }
  return true
}

// A mitred neighbour on the same route only ever touches this section.
function continuous(q, other) {
  if (other.id !== q.id) return false
  return (other.b === q.a && q.a.nx !== undefined && !q.a.previous) ||
    (other.a === q.b && q.b.nx !== undefined && !q.b.previous)
}

function around(q) {
  if (q.around) return q.around
  const f = frame(q)
  const { a, b } = q
  const area = reach(q)
  const low = Math.min(a.y, b.y) - wideApart - 1, high = Math.max(a.y, b.y) + wideApart + 1
  const partners = [], adjacent = []
  const radius = q.len / 2 + Math.max(f.reachA, f.reachB) * 2 + 14
  for (const other of nearbySegments((a.x + b.x) / 2, (a.z + b.z) / 2, radius)) {
    if (other === q) continue
    if (continuous(q, other)) {
      adjacent.push(other)
      continue
    }
    if (Math.min(other.a.y, other.b.y) > high || Math.max(other.a.y, other.b.y) < low) continue
    if (overlap(area, reach(other))) partners.push(other)
  }
  q.around = { partners, adjacent }
  return q.around
}

// Sections that can share ground with q: same level, overlapping reach.
export const partners = q => around(q).partners
// The mitred neighbours before and after q along its own route.
export const adjacent = q => around(q).adjacent

// Junctions within a short drive of a section, along its own route.
function junctionsNear(q) {
  if (q.links) return q.links
  q.links = new Set()
  for (const node of axis(q.s).nodes) {
    if (node.s > q.s - 70 && node.s < q.s + q.len + 70) q.links.add(node.key)
  }
  return q.links
}

// Two streets that join close by are one piece of road even where the survey
// has them a metre apart: a slip road is not a flyover.
export function linked(q, other) {
  q.ties ??= new Map()
  let tied = q.ties.get(other)
  if (tied === undefined) {
    tied = false
    if (q.id === other.id) tied = Math.abs(q.s - other.s) < 120
    else {
      const mine = junctionsNear(q)
      for (const key of junctionsNear(other)) if (mine.has(key)) tied = true
    }
    q.ties.set(other, tied)
  }
  return tied
}

// Layer order is only local: at the end of a bridge the ramp and the
// street really do meet. Away from the joint, use the fitted height at the
// query point, not the height of the nearest vertex or the ground raster.
// In particular an intermediate ramp must never pull two decks together.
export function separateLevels(q,other,gap) {
  const d=Math.abs(gap)
  if(d>=wideApart)return true
  if(d<apart || q.order===other.order)return false
  return !linked(q,other)
}

// Sorted physical surfaces under a point. Only coincident strips belonging
// to the same level are combined. Keep the contributing road IDs so a
// retaining face can distinguish its own shoulder from an overhead ramp.
export function roadLevels(roads,x,z,margin=0) {
  const stack=[]
  for(const q of roads) {
    const s=sample(q,x,z)
    if(!s.inside || Math.abs(s.c)>s.half+margin)continue
    stack.push({q,y:s.y,offset:s.c,half:s.half})
  }
  stack.sort((a,b)=>a.y-b.y||a.q.s-b.q.s)
  const layers=[]
  for(const strip of stack) {
    const level=layers.at(-1)
    if(!level||strip.y-level.low>joined)
      layers.push({low:strip.y,high:strip.y,strips:[strip]})
    else {
      level.high=strip.y
      level.strips.push(strip)
    }
  }
  return layers
}

const probe = { t: 0, c: 0, w: 0, y: 0, inside: false }
const weights = [], levels = [], near = [], far = [], present = []

// Height of the common surface at (x, z), seen from section q. Streets within
// reach pull the surface towards their own profile; one that is clearly on
// another level does not. The estimate is refined from its own result, so two
// streets that share a point settle on the same height whichever asks.
export function surfaceY(q, x, z) {
  const own = sample(q, x, z, probe)
  const base = own.y
  const list = partners(q)
  if (!list.length) return base
  let count = 1
  weights[0] = Math.max(own.w, 1e-3)
  levels[0] = base
  present[0] = q
  for (const other of list) {
    const p = sample(other, x, z, probe, false)
    if (p.w <= 0 || separateLevels(q,other,p.y-base)) continue
    weights[count] = p.w
    present[count] = other
    levels[count++] = p.y
  }
  if (count === 1) return base
  // How far apart two profiles may be and still be one road depends only on
  // the streets present, never on which of them is asking.
  for (let i = 0; i < count; i++) {
    let close = false
    for (let j = 0; j < count && !close; j++) close = i !== j && linked(present[i], present[j])
    near[i] = close ? wideJoined : joined
    far[i] = close ? wideApart : apart
  }
  let y = base
  for (let pass = 0; pass < 8; pass++) {
    let total = 0, sum = 0
    for (let i = 0; i < count; i++) {
      const gap = Math.abs(levels[i] - y)
      if (gap >= far[i]) continue
      const w = gap <= near[i] ? weights[i] : weights[i] * (far[i] - gap) / (far[i] - near[i])
      total += w
      sum += w * levels[i]
    }
    if (!total) return base
    const next = sum / total
    if (Math.abs(next - y) < 5e-4) return next
    y = next
  }
  return y
}

// Streets are drawn in a fixed order of precedence where they overlap. A
// total order gives every point of the plan exactly one owner.
const grade = q => (q.fast ? 4 : 0) + (q.major ? 2 : 0) + (q.tunnel ? 0 : 1)
export function before(q, other) {
  const a = grade(q), b = grade(other)
  if (a !== b) return a > b
  const w = Math.round(q.width * 100), v = Math.round(other.width * 100)
  if (w !== v) return w > v
  return q.s < other.s
}

// What a wheel at (x, z) stands on: the highest carriageway or pavement it
// can reach from "level" (a kerb or a ramp up, any drop down), so a car under
// a bridge stays on the street below and one on the bridge stays on its deck.
export function roadAt(x, z, level, rise = 0.35, drop = 60) {
  let lane, laneY = -Infinity, walk, walkY = -Infinity
  for (const q of nearbySegments(x, z, 9)) {
    const p = sample(q, x, z, probe)
    if (level !== undefined && (p.y > level + rise || p.y < level - drop)) continue
    const beyond = Math.abs(p.c) - p.half
    if (p.inside) {
      if (beyond <= 0) {
        if (p.y > laneY + 1 || (p.y > laneY - 1 && before(q, lane))) {
          laneY = Math.max(laneY, p.y)
          lane = q
        }
      } else {
        const f = q.frame, side = p.c < 0 ? 0 : 1
        const width = mix(f.walk[side][0], f.walk[side][1], p.t)
        if (width >= 0.2 && beyond <= width && p.y > walkY) {
          walk = q
          walkY = p.y
        }
      }
    } else if (p.w > 0) {
      const n = p.along < 0 ? q.a : q.b
      if (n.cap && Math.hypot(x - n.x, z - n.z) <= p.half && (p.y > laneY + 1 || (p.y > laneY - 1 && before(q, lane)))) {
        laneY = Math.max(laneY, p.y)
        lane = q
      }
    }
  }
  if (lane && laneY > walkY - 1) return { q: lane, y: surfaceY(lane, x, z), walk: false }
  if (walk) return { q: walk, y: surfaceY(walk, x, z) + kerb, walk: true }
}
