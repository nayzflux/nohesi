// One road surface per level. Every carriageway that reaches a point of the
// plan contributes its own longitudinal profile; the surface is their
// weighted mean. Weights fade to zero where a street stops (beyond the
// pavement, past a dead end), so the result is continuous wherever streets
// meet, whatever their widths, angles or gradients. Streets on another level
// (a bridge, a trémie) are left out by their height, not by a hand-made list.
import { nearbySegments, walkWidth, axis, junctions } from './road.js'

const mix = (a, b, t) => a + (b - a) * t
export const kerb = 0.13
const apart = 1.6, joined = 0.6
// Streets that join close by are given more room before they count as two
// levels: the survey often has a slip road a metre off the road it enters.
const wideApart = 3.2, wideJoined = 1.2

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
    // Fade beyond both round and square ends. Only round caps carry tyres.
    openA: !!(a.cap || a.previous || a.terminal), openB: !!(b.cap || b.previous || b.terminal),
    // A motorway has no pavement to spread a merging slip road over.
    margin: q.fast ? 2.8 : 1.2,
    // The far cross-section belongs to the next section when they share it.
    shared: b.nx !== undefined && !b.previous && !b.cap && !b.terminal,
    walk: [[walkWidth(q, -1, 0), walkWidth(q, -1, 1)], [walkWidth(q, 1, 0), walkWidth(q, 1, 1)]]
  }
  f.reachA = wa + Math.max(f.walk[0][0], f.walk[1][0]) + f.margin
  f.reachB = wb + Math.max(f.walk[0][1], f.walk[1][1]) + f.margin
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
  // Clipping the same cross-section from opposite sides introduces tiny
  // rounding errors. Use a half-open interval for all external queries.
  const slack = own ? 1e-6 : 1e-8
  if (sa < -slack) along = f.openA ? Math.max(0, 1 + sa / f.reachA) : 0
  else if (sb < -slack) along = f.openB ? Math.max(0, 1 + sb / f.reachB) : 0
  else if (!own && f.shared && sb <= slack) along = 0
  const half = mix(f.wa, f.wb, t)
  const side = c < 0 ? 0 : 1
  const beyond = Math.abs(c) - half
  let across = 1
  if (beyond > 0) {
    const fade = mix(f.walk[side][0], f.walk[side][1], t) + f.margin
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
  const low = Math.min(a.y, b.y) - wideApart, high = Math.max(a.y, b.y) + wideApart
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

// Hard exclusions. A road crossing in plan cannot borrow the extra
// blending range of a nearby junction unless the two axes actually meet.
export function separateLevels(q, other, gap) {
  const d = Math.abs(gap)
  return d >= wideApart || (d >= apart && !linked(q, other))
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

function fade(d, lo, hi) {
  const t = Math.max(0, Math.min(1, (hi - d) / (hi - lo)))
  return t * t * (3 - 2 * t)
}

// Distance along both axes to a confirmed same-level junction. Using
// stations rather than the beginning of each segment keeps the weight
// continuous across mitres, including at the end of the search radius.
function mergeWeight(q, r, s, t) {
  if (q.id === r.id) return 1
  let weight = 0
  const other = junctionsNear(r)
  for (const key of junctionsNear(q)) {
    if (!other.has(key)) continue
    const entries = junctions.get(key)
    for (const a of entries) {
      if (a.id !== q.id || Math.abs(a.s - s) >= 70) continue
      for (const b of entries) {
        if (b.id !== r.id || Math.abs(a.y - b.y) > .3) continue
        const d = Math.max(Math.abs(a.s - s), Math.abs(b.s - t))
        weight = Math.max(weight, fade(d, 60, 70) + fade(d, 22, 36))
      }
    }
  }
  return weight
}

const probe = { t: 0, c: 0, w: 0, y: 0, inside: false }
const stations = [], weights = [], levels = [], direct = [], present = []

// Pairwise, symmetric weights. Close to a junction two clipped streets
// may differ by 2 m at the overlap centre and more at either end. Allow
// this extra tolerance only as the actual merge approaches.
function affinity(i, j) {
  const d = Math.abs(levels[i] - levels[j])
  if (d <= wideJoined) return 1
  const a = present[i], b = present[j]
  if (separateLevels(a, b, d)) return 0
  const join = linked(a, b) ? mergeWeight(a, b, stations[i], stations[j]) : 0
  const approach = fade(d, 2, 2.85)
  return join < 1 ? mix(fade(d, wideJoined, apart), approach, join)
    : mix(approach, fade(d, 2.3, wideApart), join - 1)
}

// Height of the common surface at (x, z), seen from section q.
export function surfaceY(q, x, z) {
  let own = sample(q, x, z, probe)
  // Polygon clipping may run a few millimetres past the mitre. The point
  // then belongs to the neighbouring section, which was deliberately
  // excluded from this section's partner list to avoid double counting.
  if (!own.inside && !own.w && Math.abs(own.c) < own.half + .05) {
    for (const other of adjacent(q)) {
      const p = sample(other, x, z, probe)
      if (p.inside && Math.abs(p.c) <= p.half + .05) {
        q = other
        break
      }
    }
    own = sample(q, x, z, probe)
  }
  const base = own.y
  const beyond = Math.abs(own.c) - own.half
  const list = partners(q)
  if (!list.length) return base
  let count = 1
  weights[0] = Math.max(own.w, 1e-3)
  levels[0] = base
  stations[0] = q.s + q.len * own.t
  present[0] = q
  for (const other of list) {
    const p = sample(other, x, z, probe, false)
    if (p.w <= 0 || Math.abs(p.y - base) >= wideApart) continue
    let weight = p.w
    // A terminal ramp has an open-ended influence rectangle, sometimes
    // extending six metres past its end. At the outer edge of a parallel
    // pavement its weight would swamp the pavement's own small weight,
    // digging the lip down to the lower driveway. Fade that extrapolation
    // only off the carriageway, never on a real ramp, cap or crossing.
    if (!p.inside && beyond > .25 && base-p.y > wideJoined) {
      const start = p.along < 0
      const end = start ? other.a : other.b
      const parallel = Math.abs(q.dx*other.dx + q.dz*other.dz)
      if (end.terminal && !end.cap && parallel > .75) {
        const f = other.frame
        const past = start ? -p.along : (x-end.x)*f.nbz - (z-end.z)*f.nbx
        const keep = 1 - (1-fade(base-p.y,wideJoined,apart)) * (1-fade(parallel,.75,.94)) *
          (1-fade(beyond,.25,2)) * Math.min(1,Math.max(0,past/2.75))
        // Ease the relative contribution, not the raw weight. Otherwise
        // a wide pavement drops almost vertically at the end of the fade.
        weight *= keep * weights[0] / (weights[0]+(1-keep)*weight)
        if (weight <= 0) continue
      }
    }
    weights[count] = weight
    stations[count] = other.s + other.len * p.t
    present[count] = other
    levels[count++] = p.y
  }
  if (count === 1) return base
  for (let i = 1; i < count; i++) direct[i] = affinity(0, i)
  let total = weights[0], sum = 0
  for (let i = 1; i < count; i++) {
    // At a fork two arms may share a third street but not each other.
    // Relay at most once and only through a near-duplicate profile, so
    // an intermediate ramp cannot pull two separate decks together.
    let strength = direct[i]
    for (let j = 1; strength < 1 && j < count; j++) {
      const relay = Math.min(1, weights[j] * 2) * direct[j]
      if (relay <= strength) continue
      if (Math.abs(base - levels[j]) > joined && Math.abs(levels[i] - levels[j]) > joined) continue
      strength = Math.max(strength, relay * affinity(i, j))
    }
    const w = strength * weights[i]
    sum += w * (levels[i] - base)
    total += w
  }
  return base + sum / total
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
    if (p.w <= 0) continue
    const beyond = Math.abs(p.c) - p.half
    const pavement = p.inside && beyond > 0
    if (pavement) {
      const f = q.frame, side = p.c < 0 ? 0 : 1
      const width = mix(f.walk[side][0], f.walk[side][1], p.t)
      if (width < .2 || beyond > width) continue
    } else if (!p.inside) {
      const n = p.along < 0 ? q.a : q.b
      if (!n.cap || Math.hypot(x - n.x, z - n.z) > p.half) continue
    }
    // Test the deck the wheel actually touches. The raw survey of a ramp
    // can still be over a metre above the common surface at a merge.
    const y = surfaceY(q, x, z)
    if (level !== undefined && (y > level + rise || y < level - drop)) continue
    if (pavement) {
      if (y > walkY) {
        walk = q
        walkY = y
      }
      continue
    }
    // Paint priority only breaks ties on one surface. Where the roof of
    // an emerging tunnel and the adjoining street still overlap, keep
    // the tyre on its own level until the two profiles actually meet.
    if (lane && Math.abs(y - laneY) < .03) {
      if (!before(q, lane)) continue
    } else if (lane && level !== undefined && Math.min(Math.abs(y - level), Math.abs(laneY - level)) < .12) {
      if (Math.abs(y - level) >= Math.abs(laneY - level)) continue
    } else if (y <= laneY) continue
    laneY = y
    lane = q
  }
  if (lane && laneY > walkY - 1) return { q: lane, y: laneY, walk: false }
  if (walk) return { q: walk, y: walkY + kerb, walk: true }
}
