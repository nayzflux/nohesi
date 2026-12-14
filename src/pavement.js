import { observedIntervals } from './roadpaint.js'
import { walkNear, walkClearance } from './walk-openings.js'
import { pavingMaterial, stoneSpan } from './setts.js'
import { roadPaving } from './walk-survey.js'
import { tileId } from './lyon.js'
import { hasGrates } from './equipment.js'
import { refineCrosswalks, paintSurvey } from './ortho.js'
import { nearbySegments, nearest, width, road, wrap, segmentAt } from './road.js'
import { reserve } from './clearance.js'
import { decal } from './map-mesh.js'
import { frame, sample, partners, adjacent, surfaceY, kerb, before, linked } from './surface.js'
import { area, centroid, convexParts, isConvex, tidy, split, clip, subtract, covered, slices } from './polygons.js'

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
  refineCrosswalks(tile, result)
  crossings.set(tile, result)
  return result
}

export function paintCrosswalk(crossing, batch) {
  if(paintSurvey(crossing,batch))return
  const { centre, dx, dz, len, s } = crossing
  const owner = segmentAt(s)
  // The stripes lie on the common surface of the junction, whichever street
  // owns each square metre of it.
  function point(offset, along) {
    const x = centre.x + dx * offset + dz * along
    const z = centre.z + dz * offset - dx * along
    return [x, surfaceY(owner, x, z) + 0.02, z]
  }
  const stripes = Math.floor(len / 0.94)
  for (let i = 0; i < stripes; i++) {
    const offset = (i - (stripes - 1) / 2) * 0.94
    for (let j = -2; j < 2; j++) {
      const start = j * 0.73
      const end = start + 0.73
      batch.face(point(offset - 0.235, start), point(offset + 0.235, start),
        point(offset + 0.235, end), point(offset - 0.235, end), 0xf2eee3, decal)
    }
  }
}

const SIDE = [{ k: 'side', s: 0 }, { k: 'side', s: 1 }]
const END = [{ k: 'end', n: 0 }, { k: 'end', n: 1 }]
const RIM = { k: 'rim' }, INNER = { k: 'in' }, KERB = { k: 'kerb' }, OUT = { k: 'out' }

function box(p) {
  let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity
  for (const v of p) {
    x0 = Math.min(x0, v[0])
    x1 = Math.max(x1, v[0])
    z0 = Math.min(z0, v[1])
    z1 = Math.max(z1, v[1])
  }
  return [x0, x1, z0, z1]
}

// Outlines of one section: the carriageway between its two cross-sections,
// rounded ends where a route stops or turns too sharply for a mitre, the
// pavements and their rounded returns. All convex, so they can be cut
// against one another exactly.
export function shapes(q) {
  if (q.shapes) return q.shapes
  const f = frame(q)
  const { a, b, dx, dz } = q
  const A = d => [a.x + f.nax * d, a.z + f.naz * d]
  const B = d => [b.x + f.nbx * d, b.z + f.nbz * d]
  const lane = [], walk = []
  const add = (list, outline, sub, side) => {
    list.push({ p: outline, q, sub, side, box: box(outline) })
  }
  // A rounded end never reaches past the other end of its own section,
  // into ground that belongs to the next one along the route.
  const own = (outline, end) => {
    const n = end ? a : b, nx = end ? f.nax : f.nbx, nz = end ? f.naz : f.nbz
    const forward = end ? 1 : -1
    return split(outline, n.x, n.z, nz * forward, -nx * forward, INNER, INNER)[0]
  }
  const quad = convexParts([[...A(-f.wa), SIDE[0]], [...B(-f.wb), END[1]], [...B(f.wb), SIDE[1]], [...A(f.wa), END[0]]], INNER)
  quad.forEach((part, i) => add(lane, part, i))
  const base = Math.atan2(dz, dx)
  const arc = (n, r, from, to) => [n.x + Math.cos(from) * r, n.z + Math.sin(from) * r,
    n.x + Math.cos(to) * r, n.z + Math.sin(to) * r]
  // A ring of pavement around a rounded end, in the same facets as the end.
  function ring(n, r, end, from, to, sub) {
    const middle = (from + to) / 2
    const side = Math.sin(middle - base) < 0 ? 0 : 1
    const depth = f.walk[side][end]
    if (depth < 0.2) return
    const [x0, z0, x1, z1] = arc(n, r, from, to)
    const [X0, Z0, X1, Z1] = arc(n, r + depth, from, to)
    add(walk, [[x0, z0, INNER], [X0, Z0, OUT], [X1, Z1, INNER], [x1, z1, KERB]], sub, side)
  }
  if (a.previous) {
    const prev = a.previous
    const turn = Math.sign(prev.dx * dz - prev.dz * dx)
    if (turn) {
      const start = Math.atan2(-prev.dx * turn, prev.dz * turn)
      const end = Math.atan2(-dx * turn, dz * turn)
      let sweep = Math.atan2(Math.sin(end - start), Math.cos(end - start))
      const from = sweep < 0 ? end : start
      sweep = Math.abs(sweep)
      const steps = Math.max(1, Math.ceil(sweep / 0.44))
      const fan = [[a.x, a.z, INNER]]
      for (let k = 0; k <= steps; k++) {
        const angle = from + sweep * k / steps
        fan.push([a.x + Math.cos(angle) * f.wa, a.z + Math.sin(angle) * f.wa, k < steps ? RIM : INNER])
      }
      const elbow = area(fan) > 1e-4 && own(fan, 0)
      if (elbow) {
        add(lane, elbow, 2)
        for (let k = 0; k < steps; k++) ring(a, f.wa, 0, from + sweep * k / steps, from + sweep * (k + 1) / steps, 10 + k)
      }
    }
  }
  for (const [n, r, end] of [[a, f.wa, 0], [b, f.wb, 1]]) {
    if (!n.cap) continue
    const disc = []
    for (let k = 0; k < 12; k++) disc.push([n.x + Math.cos(base + k * Math.PI / 6) * r, n.z + Math.sin(base + k * Math.PI / 6) * r, RIM])
    const cap = own(disc, end)
    if (cap) add(lane, cap, 3 + end)
    // Only the half beyond the end: the rest is the street's own pavement.
    const first = end ? -3 : 3
    for (let k = 0; k < 6; k++) {
      ring(n, r, end, base + (first + k) * Math.PI / 6, base + (first + k + 1) * Math.PI / 6, 30 + end * 10 + k)
    }
  }
  if (!q.fast && !q.tunnel) for (const side of [0, 1]) {
    const sign = side ? 1 : -1
    const [wa, wb] = f.walk[side]
    if (Math.max(wa, wb) < 0.2) continue
    // On the inside of a bend a wide pavement would fold over itself.
    for (const k of [1, 0.6, 0.36, 0.2]) {
      const ka = A(sign * f.wa), kb = B(sign * f.wb)
      const oa = A(sign * (f.wa + wa * k)), ob = B(sign * (f.wb + wb * k))
      let outline = side
        ? [[...ka, KERB], [...kb, END[1]], [...ob, OUT], [...oa, END[0]]]
        : [[...ka, END[0]], [...oa, OUT], [...ob, END[1]], [...kb, KERB]]
      outline = tidy(outline)
      if (!outline || area(outline) < 1e-4 || !isConvex(outline)) continue
      add(walk, outline, side, side)
      break
    }
  }
  q.shapes = { lane, walk }
  return q.shapes
}

const apartBoxes = (a, b) => a[0] > b[1] || b[0] > a[1] || a[2] > b[3] || b[2] > a[3]

// A portal can open halfway through a segment. Even if the overlap
// centre is still on two levels, remove the coincident end of the strips.
// Bisect only the two edges crossing the point of contact, retaining
// the full carriageway beneath the upper one before the merge.
function sharedEnd(common, q, other) {
  const joined = ([x, z]) => Math.abs(surfaceY(q, x, z) - surfaceY(other.q, x, z)) < .001
  const side = common.map(joined)
  const inside = common[side.indexOf(true)]
  if (!inside) return null
  if (side.every(Boolean)) return other.p
  const ends = []
  for (let i = 0, j = common.length - 1; i < common.length; j = i++) {
    if (side[i] === side[j]) continue
    let a = common[side[i] ? i : j], b = common[side[i] ? j : i]
    for (let n = 0; n < 12; n++) {
      const m = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]
      if (joined(m)) a = m
      else b = m
    }
    ends.push(a)
  }
  if (ends.length !== 2) return null
  const [[x, z], [u, v]] = ends
  const nx = z - v, nz = u - x
  const scale = Math.sign((inside[0] - x) * nx + (inside[1] - z) * nz) / Math.hypot(nx, nz)
  if (!Number.isFinite(scale) || !scale) return null
  return split(other.p, x, z, nx * scale, nz * scale, INNER, INNER)[0]
}

// Remove from each outline of "mine" whatever a stronger outline covers on
// the same level, and remember along each cut which street lies beyond it.
function carve(mine, cutters, kind, limit) {
  const result = []
  for (const shape of mine) {
    let pieces = [shape.p]
    for (const other of cutters(shape)) {
      if (apartBoxes(shape.box, other.box)) continue
      const next = []
      let label
      for (const piece of pieces) {
        const common = clip(piece, other.p)
        if (!common || Math.abs(area(common)) < 2e-4) {
          next.push(piece)
          continue
        }
        const [x, z] = centroid(common)
        const above = sample(shape.q, x, z).y - sample(other.q, x, z).y
        // Streets that join close by are cut as one level a little further.
        const reach = kind !== 'road' && linked(shape.q, other.q) ? 2 : 1
        let cutter = other.p
        if (above <= -limit[0] * reach || above >= limit[1] * reach) {
          cutter = kind === 'cut' && Math.abs(above) < 1.6 ? sharedEnd(common, shape.q, other) : null
          if (!cutter) {
            next.push(piece)
            continue
          }
        }
        if (label?.p !== cutter) label = { k: kind, q: other.q, p: cutter }
        next.push(...subtract(piece, cutter, label))
      }
      pieces = next
      if (!pieces.length) break
    }
    // Shavings a few centimetres across are not worth a triangle.
    for (const piece of pieces) if (Math.abs(area(piece)) > 0.002) result.push({ p: piece, shape })
  }
  return result
}

const strongerLane = (y, x) => y.q !== x.q ? before(y.q, x.q) : y.sub < x.sub && !(x.sub < 2 && y.sub < 2)

// Carriageway of q that no stronger street claims.
export function lanes(q) {
  const { partners: near, adjacent: beside } = { partners: partners(q), adjacent: adjacent(q) }
  const mine = shapes(q)
  return carve(mine.lane, function* (shape) {
    for (const other of mine.lane) if (strongerLane(other, shape)) yield other
    for (const j of near) for (const other of shapes(j).lane) if (before(j, q)) yield other
    // A mitred neighbour only shares an edge, except for its rounded ends.
    for (const j of beside) for (const other of shapes(j).lane) {
      if (!(shape.sub < 2 && other.sub < 2) && before(j, q)) yield other
    }
  }, 'cut', [1, 1])
}

// Pavement of q clear of every carriageway and of stronger pavements.
export function pavements(q) {
  const near = partners(q), beside = adjacent(q)
  const mine = shapes(q)
  const clear = carve(mine.walk, function* (shape) {
    for (const j of near) yield* shapes(j).lane
    for (const j of beside) for (const other of shapes(j).lane) {
      if (!(shape.sub < 2 && other.sub < 2)) yield other
    }
    if (shape.sub >= 2) for (const other of mine.lane) if (other.sub < 2) yield other
    // Nothing may hang in the headroom of a carriageway either.
  }, 'road', [1.6, 4.15])
  const result = []
  for (const { p, shape } of clear) {
    const rest = carve([{ ...shape, p, box: box(p) }], function* () {
      for (const other of mine.walk) if (other.sub < shape.sub && !(other.sub < 2 && shape.sub < 2)) yield other
      for (const j of near) for (const other of shapes(j).walk) if (before(j, q)) yield other
      for (const j of beside) for (const other of shapes(j).walk) {
        if (!(shape.sub < 2 && other.sub < 2) && before(j, q)) yield other
      }
    }, 'walk', [1, 1])
    for (const piece of rest) result.push({ p: piece.p, shape })
  }
  return result
}

const keys = new Map()
const code = (x, z) => (Math.round(x * 1000) + 8e6) * 16777216 + Math.round(z * 1000) + 8e6

export function streetNeighbours(q) {
  const { a, b, dx, dz, len } = q
  const {wa,wb}=frame(q)
  const nearby = nearbySegments((a.x + b.x) / 2, (a.z + b.z) / 2, len / 2 + Math.max(wa, wb) + 18)
  const others = nearby.filter(other => {
      if (other.id !== q.id) return true
      if (other === q) return false
      if (Math.abs(other.s - q.s) > 40) return true
      return other.dx * dx + other.dz * dz < 0.87
    })
  return {nearby,others}
}

export function streetSurface(q, batch, asphalt, crossings = [], landHeight) {
  const { a, b, dx, dz, len, lanes: count } = q
  const f = frame(q)
  const wa = f.wa, wb = f.wb
  const {nearby,others}=streetNeighbours(q)
  // Where other streets share this ground the surface is no longer a plane.
  const shared = partners(q).length > 0
  keys.clear()
  function height(x, z) {
    if (!shared) return sample(q, x, z).y
    const key = code(x, z)
    let y = keys.get(key)
    if (y === undefined) keys.set(key, y = surfaceY(q, x, z))
    return y
  }
  const lift = (x, z, extra = 0) => [x, height(x, z) + extra, z]

  // Interpolate the actual mitered edges. All markings follow the same taper.
  function point(t, fraction, extra = 0, rise = 0) {
    const start = wa * fraction + extra
    const end = wb * fraction + extra
    return lift((1 - t) * (a.x + f.nax * start) + t * (b.x + f.nbx * end),
      (1 - t) * (a.z + f.naz * start) + t * (b.z + f.nbz * end), rise)
  }
  const cobbles = pavingMaterial(roadPaving(q))
  const scale = cobbles ? stoneSpan : 10
  const tint = q.tunnel ? 0x99949a : cobbles ? 0xffffff : q.section?.[3]===2 ? 0xfff9e9 : 0xffffff
  // Embed the road in the actual cut terrain. A curb of fixed depth leaves
  // a daylight gap across trenches, sloping crossroads and parking ramps.
  const exposed = reserve(batch,{roads:nearby,margin:-.065,bottom:.095,top:4.15})
  // A crest may sit tens of metres above a portal. Cut even an otherwise
  // valid vertical return against every road below, including other parts
  // of this very route. Keep the kerb where roads share the same level.
  const under=nearby.filter(j=>j!==q)
  const deep=under.filter(j=>Math.max(j.a.y,j.b.y)<Math.min(a.y,b.y)-1.8)
  const lining=deep.length ? reserve(batch,{roads:deep,margin:.31,bottom:-.27,top:4.28,tunnelTop:6.1}) : batch
  let support=reserve(lining,{roads:under,margin:.025,bottom:.165,top:4.28,tunnelTop:6.1})
  function skirt(p,r,shade=0x9b9186) {
    if (!landHeight) return
    const span = Math.hypot(p[0]-r[0],p[2]-r[2])
    if (span < .015) return
    const steps = Math.max(1,Math.ceil(span/2))
    const lower = a => q.bridge ? a[1]-1.12 : Math.min(a[1]-.12,landHeight(a[0],a[2])-.27)
    let a=p,bottom=lower(a)
    for (let i=1;i<=steps;i++) {
      const b=i===steps?r:p.map((v,k)=>v+(r[k]-v)*i/steps)
      const end=lower(b)
      const low=Math.min(bottom,end,lower([(a[0]+b[0])/2,(a[1]+b[1])/2,(a[2]+b[2])/2]))
      support.face(a,b,[b[0],low,b[2]],[a[0],low,a[2]],shade)
      bottom=end
      a=b
    }
  }
  // Facets small enough to follow the shared surface of a junction.
  function facets(outline) {
    if (!shared) return [outline]
    let worst = 0, mean = 0
    for (let i = 0; i < outline.length; i++) {
      const u = outline[i], v = outline[(i + 1) % outline.length]
      const y = height(u[0], u[1])
      mean += y / outline.length
      worst = Math.max(worst, Math.abs(height((u[0] + v[0]) / 2, (u[1] + v[1]) / 2) - (y + height(v[0], v[1])) / 2))
    }
    const [cx, cz] = centroid(outline)
    worst = Math.max(worst, Math.abs(height(cx, cz) - mean))
    if (worst < .008) return [outline]
    const step = worst > .08 ? 1.6 : worst > .03 ? 2.4 : 4
    const cells = []
    for (const strip of slices(outline, a.x, a.z, dx, dz, step, INNER)) {
      cells.push(...slices(strip, a.x, a.z, -dz, dx, step * 1.25, INNER))
    }
    if (worst < .025) return cells
    // At a slip road a metre-wide triangle can still bridge a curved
    // shoulder. Bisect only edges that miss the actual surface by >2 cm.
    // The test uses both endpoints symmetrically so adjacent triangles
    // agree. Only the original boundary carries a kerb, skirt or cut.
    const fine = []
    const inner = p => [p[0], p[1], INNER]
    function refine(tri, depth) {
      let cut = -1, error = .02
      if (depth < 7) for (let i = 0; i < 3; i++) {
        const u = tri[i], v = tri[(i + 1) % 3]
        if ((u[0] - v[0]) ** 2 + (u[1] - v[1]) ** 2 < .0625) continue
        const mid = height((u[0] + v[0]) / 2, (u[1] + v[1]) / 2)
        const gap = Math.abs(mid - (height(u[0], u[1]) + height(v[0], v[1])) / 2)
        if (gap > error) { cut = i; error = gap }
      }
      if (cut < 0) return fine.push(tri)
      const u = tri[cut], v = tri[(cut + 1) % 3], w = tri[(cut + 2) % 3]
      const mid = [(u[0] + v[0]) / 2, (u[1] + v[1]) / 2, u[2]]
      refine([u, inner(mid), w], depth + 1)
      refine([mid, v, inner(w)], depth + 1)
    }
    for (const cell of cells) for (let i = 1; i + 1 < cell.length; i++) {
      refine([i === 1 ? cell[0] : inner(cell[0]), cell[i],
        i + 2 === cell.length ? cell[i + 1] : inner(cell[i + 1])], 0)
    }
    return fine
  }
  const edges = (cell, visit) => {
    for (let i = 0; i < cell.length; i++) visit(cell[i], cell[(i + 1) % cell.length], cell[i][2])
  }
  // A cut only borders the other street along the part that street covers.
  // Visit that stretch and whatever is left open on either side of it.
  function stretches(u, v, p, r, label, visit) {
    const span = label.p ? covered(u, v, label.p) : null
    const at = t => [[u[0] + (v[0] - u[0]) * t, u[1] + (v[1] - u[1]) * t], p.map((c, k) => c + (r[k] - c) * t)]
    const len = Math.hypot(v[0] - u[0], v[1] - u[1])
    const part = (from, to, facing) => {
      if ((to - from) * len < .01) return
      const [a, top] = at(from), [b, end] = at(to)
      visit(a, b, top, end, facing)
    }
    if (!span) return part(0, 1, false)
    part(0, span[0], false)
    part(span[0], span[1], true)
    part(span[1], 1, false)
  }

  const bare = [Math.max(...f.walk[0]) < .2 || q.fast || q.tunnel, Math.max(...f.walk[1]) < .2 || q.fast || q.tunnel]
  for (const { p: outline } of lanes(q)) {
    const cells = facets(outline)
    for (const cell of cells) {
      const top = cell.map(v => lift(v[0], v[1]))
      const uv = i => [top[i][0] / scale, top[i][2] / scale]
      for (let i = 1; i + 1 < top.length; i++) {
        batch.face(top[0], top[i + 1], top[i], null, tint, cobbles || asphalt, 1, 1,
          [...uv(0), ...uv(i + 1), ...uv(i)])
      }
      edges(cell, (u, v, label) => {
        const p = lift(u[0], u[1]), r = lift(v[0], v[1])
        if (label.k === 'side') {
          // A pavement closes its own side with a kerb. Without one the
          // edge of the carriageway goes down to the ground.
          if (bare[label.s]) skirt(p, r, q.bridge ? 0x797470 : 0x9e958a)
        } else if (label.k === 'end') {
          const n = label.n ? b : a
          if (n.terminal && !n.cap) skirt(p, r)
        } else if (label.k === 'rim') {
          if (landHeight && landHeight(u[0], u[1]) < p[1] - .42) skirt(p, r)
        } else if (label.k === 'cut') {
          stretches(u, v, p, r, label, (u, v, p, r, facing) => {
            if (!facing) return skirt(p, r, q.bridge ? 0x797470 : 0x9e958a)
            // Two streets that part vertically keep a wall between them;
            // where they agree a short apron hides the seam of their facets.
            const low = [surfaceY(label.q, u[0], u[1]), surfaceY(label.q, v[0], v[1])]
            const step = Math.max(Math.abs(low[0] - p[1]), Math.abs(low[1] - r[1]))
            if (step > .012) support.face(p, r, [r[0], low[1], r[2]], [p[0], low[0], p[2]], step > .25 ? 0x8a8379 : 0x55565a)
            else if (cells.length > 1) support.face(p, r, [r[0], r[1] - .05, r[2]], [p[0], p[1] - .05, p[2]], 0x55565a)
          })
        }
      })
    }
  }

  function band(from, to, fraction, left, right, low, high, color) {
    // Paint follows the surface in short pieces where it is not a plane.
    const pieces = shared ? Math.max(1, Math.ceil((to - from) * len / 2.5)) : 1
    for (let i = 0; i < pieces; i++) {
      const u = from + (to - from) * i / pieces, v = from + (to - from) * (i + 1) / pieces
      batch.face(point(u, fraction, left, low), point(u, fraction, right, high),
        point(v, fraction, right, high), point(v, fraction, left, low), color, decal)
    }
  }
  const obstacles = [...others]
  for (const crossing of crossings) {
    if (Math.hypot(crossing.centre.x - a.x, crossing.centre.z - a.z) < len + 24) {
      obstacles.push(crossing)
    }
  }
  const plane = (t, fraction) => {
    const start = wa * fraction, end = wb * fraction
    return [(1 - t) * (a.x + f.nax * start) + t * (b.x + f.nbx * end), a.y + (b.y - a.y) * t,
      (1 - t) * (a.z + f.naz * start) + t * (b.z + f.nbz * end)]
  }
  for (let lane = 1; lane < count; lane++) {
    if(!q.one && count===2 && q.width<2.78 && !q.major)continue
    const fraction = 2 * lane / count - 1
    const period = q.fast ? 13 : 7
    const intervals = clearIntervals(plane(0, fraction), plane(1, fraction), obstacles, 0.8)
    for (const [start, end] of observedIntervals(q, lane, intervals, band)) {
      for (let d = Math.floor((q.s + start * len) / period) * period - q.s; d < end * len; d += period) {
        const from = Math.max(start, d / len)
        const to = Math.min(end, (d + period * 0.42) / len)
        if ((to - from) * len > 0.24) band(from, to, fraction, -0.067, 0.067, 0.012, 0.012, 0xeee9d9)
      }
    }
  }
  const bus = q.one && q.section?.[4] && count >= 2 && !q.fast && !q.tunnel
  if (bus && batch.stencils && len > 2.4) {
    const fraction = 1-1/count
    const spans=clearIntervals(plane(0,fraction),plane(1,fraction),obstacles,1.8)
    for (const [from,to] of spans) {
      // Only a whole, unobstructed marking fits here.
      if ((to-from)*len<4 || (q.s+from*len)%55+(to-from)*len<55) continue
      const centre=(from+to)/2,dt=1.77/len
      batch.face(point(centre-dt,fraction,-1.03,.026),point(centre-dt,fraction,1.03,.026),
        point(centre+dt,fraction,1.03,.026),point(centre+dt,fraction,-1.03,.026),0xffffff,
        batch.stencils,1,1,[0,0,.5,0,.5,1,0,1])
    }
  }
  for (const side of [-1, 1]) {
    const [walkA, walkB] = f.walk[side < 0 ? 0 : 1]
    const walk=t=>walkA+(walkB-walkA)*t
    const start = plane(0,side), end = plane(1,side)
    const spans = clearIntervals(start,end,others,q.fast?.34:.17)
    for (const [from,to] of spans) {
      if ((to-from)*len<.065)continue
      // Breakable guards are drawn separately from the baked deck.
      if(q.fast || q.tunnel) {
        band(from,to,side,-.36*side,-.22*side,.012,.012,0xefefdd)
        continue
      }
      if(Math.max(walkA,walkB)<.2)continue
      for(let d=Math.ceil((q.s+from*len+.25)/28)*28-q.s;d<to*len-.25;d+=28){
        const t=d/len
        if(walk(t)<.66)continue
        const [gx,,gz]=point(t,side,.39*side)
        if(hasGrates(tileId(gx,gz)))continue
        // Flush cast-iron storm grate.
        exposed.prop(...point(t,side,.39*side,.129),.35,.02,.46,0x665f58,q.yaw)
        for(let i=-2;i<=2;i++)
          exposed.prop(...point(t+i*.074/len,side,.39*side,.143),.27,.011,.035,0x312f30,q.yaw)
      }
    }
  }

  // Carve only the upper footway, with enough headroom for the measured
  // approach below it. A vehicle lane or bridge deck is never part of this cut.
  if(!q.bridge&&!q.tunnel){
    const paths=walkNear((q.a.x+q.b.x)/2,(q.a.z+q.b.z)/2,q.len*.5+q.width+7)
    support=walkClearance(support,paths,.04,.078,3.8)
  }
  // Pavements: a stone kerb along every carriageway they meet, slabs behind.
  const probe = { t: 0, c: 0, w: 0, y: 0 }
  for (const { p: outline, shape } of pavements(q)) {
    const depth = t => Math.max(.2, f.walk[shape.side][0] + (f.walk[shape.side][1] - f.walk[shape.side][0]) * t)
    function top(x, z) {
      const s = sample(q, x, z, probe)
      const beyond = Math.max(0, Math.abs(s.c) - s.half)
      const fall = .022 * Math.min(1, beyond / depth(s.t))
      const u = (q.s % 3.2 + s.along) / 3.2, v = beyond / 3.2
      return [x, height(x, z) + kerb - fall, z, u, v]
    }
    const stones = []
    let slabs = outline
    edges(outline, (u, v, label) => {
      if (!slabs || (label.k !== 'kerb' && label.k !== 'road')) return
      const ex = v[0] - u[0], ez = v[1] - u[1], n = Math.hypot(ex, ez)
      if (n < 1e-4) return
      const [inner, strip] = split(slabs, u[0] - ez / n * .17, u[1] + ex / n * .17, -ez / n, ex / n, INNER, INNER)
      if (strip) stones.push(strip)
      slabs = inner
    })
    const parts = stones.map(p => [p, true])
    if (slabs) parts.push([slabs, false])
    for (const [part, stone] of parts) for (const cell of facets(part)) {
      const pts = cell.map(v => top(v[0], v[1]))
      for (let i = 1; i + 1 < pts.length; i++) {
        const [p, r, s] = [pts[0], pts[i + 1], pts[i]]
        if (stone || !batch.slabs) support.face(p.slice(0, 3), r.slice(0, 3), s.slice(0, 3), null, stone ? 0xe1d8c6 : 0xc9c1b5)
        else support.face(p.slice(0, 3), r.slice(0, 3), s.slice(0, 3), null, 0xc9c1b5, batch.slabs, 1, 1,
          [p[3], p[4], r[3], r[4], s[3], s[4]])
      }
      edges(cell, (u, v, label) => {
        const i = cell.indexOf(u)
        const p = pts[i].slice(0, 3), r = pts[(i + 1) % cell.length].slice(0, 3)
        const kind = label.k
        if (kind === 'in') return
        if (kind === 'end') {
          const n = label.n ? b : a
          if (n.nx === undefined || n.cap || n.previous) skirt(p, r, 0xaaa18f)
          return
        }
        if (kind === 'out') return skirt(p, r, 0xaaa18f)
        stretches(u, v, p, r, label, (u, v, p, r, facing) => {
          if (kind === 'kerb' || (kind === 'road' && facing)) {
            // Granite face down to the gutter of the carriageway alongside.
            const road = kind === 'kerb' ? q : label.q
            const gutter = [surfaceY(road, u[0], u[1]), surfaceY(road, v[0], v[1])]
            const low = [Math.min(gutter[0], p[1]) - .17, Math.min(gutter[1], r[1]) - .17]
            support.face(p, r, [r[0], low[1], r[2]], [p[0], low[0], p[2]], 0xa39a8b)
            const ex = v[0] - u[0], ez = v[1] - u[1], n = Math.hypot(ex, ez) || 1
            const ox = ez / n * .16, oz = -ex / n * .16
            batch.face([u[0], gutter[0] + .006, u[1]], [v[0], gutter[1] + .006, v[1]],
              [v[0] + ox, gutter[1] + .006, v[1] + oz], [u[0] + ox, gutter[0] + .006, u[1] + oz], 0x48474a, decal)
          } else if (kind === 'walk' && facing) {
            support.face(p, r, [r[0], r[1] - .08, r[2]], [p[0], p[1] - .08, p[2]], 0xaaa18f)
          } else {
            skirt(p, r, 0xaaa18f)
          }
        })
      })
    }
  }
}
