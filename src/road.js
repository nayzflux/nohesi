import { clamp } from './physics.js'
import { unpack, tileId } from './lyon.js'
import data from './map/streets.js'
import decks from './map/decks.js'
import margins from './map/margins.js'
import kerbs from './map/kerbs.js'
import constraints from './map/clearances.js'
import { align } from './alignment.js'

const adjusted = decks && unpack(decks)
const stride = 100000
const grid = new Map()
const cell = 32
const mix = (a, b, t) => a + (b - a) * t
export const network = []
export const roadTiles = new Map()
export const chunks = []

function insert(map, key, item) {
  if (!map.has(key)) map.set(key, [])
  map.get(key).push(item)
}

// Give narrow city streets more room while preserving motorway medians.
function halfWidth(w, flags, lanes, section) {
  const width = w / 10
  // Métropole records the moving lanes separately from parking. IGN
  // sometimes has only the number of lanes for the same section.
  if (section?.[5] > 0) {
    const minWidth = lanes === 1 ? (section[2]===10?1.55:1.88) : lanes * 1.18
    return Math.max(minWidth, section[5] / 20)
  }
  if (flags & 2) return width + 0.12
  const extra = lanes === 1 ? 0.32 : 0.42
  return width + Math.min(extra, width * 0.15)
}

// Width of sidewalk on each side, in the direction of the IGN way.
// A measured zero is different from a missing observation.
export function sidewalk(q, side) {
  if (q.tunnel || q.fast) return 0
  const dm = q.section?.[side < 0 ? 0 : 1]
  if (dm === 0) return 0
  if (dm > 0) return clamp(dm / 10, .45, q.bridge ? 4.8 : 6.4)
  return q.private ? .64 : q.bridge ? 1.65 : q.major ? 1.95 : 1.52
}

export function walkWidth(q, side, t) {
  const key = side < 0 ? 'leftWalk' : 'rightWalk'
  return mix(q.a[key] ?? sidewalk(q,side), q.b[key] ?? sidewalk(q,side), t)
}

function buildRoute(parts, loop, mouths, anchor) {
  const id = network.length
  const start = id * stride
  const samples = [], segments = []
  let s = start
  let a
  for (const [name, w, flags, lanes, pts, section, order] of parts) {
    const level = order ?? (flags & 4 ? 1 : flags & 8 ? -1 : 0)
    for (let i = 0; i < pts.length; i += 3) {
      const p = { x: pts[i] / 10, z: pts[i + 1] / 10, y: pts[i + 2] / 10 }
      // The IGN may put a survey point at exactly the XY crossing of a
      // ramp and a deck. Only the ends of the way are actual connectors.
      if (level && i && i < pts.length-3) p.layer = level
      if (!a) {
        samples.push(a = p)
        continue
      }
      const from = a
      const length = Math.hypot(p.x - a.x, p.z - a.z)
      if (length < 0.05 || (loop && length < .6)) continue
      // Add a cross-section at either end of the junction table.
      const cuts = []
      const startRadius = mouths.get(nodeKey(a))
      const endRadius = mouths.get(nodeKey(p))
      if (startRadius && length > 4) cuts.push(Math.min(length * 0.38, startRadius))
      if (endRadius && length > 4) cuts.push(length - Math.min(length * 0.38, endRadius))
      cuts.push(length)
      const distances = []
      let last = 0
      for (const cut of cuts) {
        const count = Math.ceil((cut - last) / (loop ? 5 : 20))
        for (let j = 1; j <= count; j++) distances.push(last + (cut - last) * j / count)
        last = cut
      }
      const dx = (p.x - a.x) / length, dz = (p.z - a.z) / length
      let previous = 0
      for (const distance of distances) {
        const t = distance / length
        const b = distance === distances.at(-1) ? p : { x: mix(from.x,p.x,t), z: mix(from.z,p.z,t), y: mix(from.y,p.y,t) }
        if (b !== p && level) b.layer = level
        const seg = {
          id, s, a, b, dx, dz, len: distance - previous, name, lanes, section,
          order: level,
          width: halfWidth(w, flags, lanes, section), yaw: Math.atan2(dx,-dz), one: !!(flags & 1), fast: !!(flags & 2),
          bridge: !!(flags & 4), tunnel: !!(flags & 8), major: !!(flags & 16), private: !!(flags & 32)
        }
        previous = distance
        segments.push(seg)
        samples.push(b)
        s += seg.len
        a = b
      }
    }
  }
  if (!segments.length) return
  s=align(segments,samples,start,loop,anchor)
  // Refit frames and arc length before any spatial indices, mitres or
  // collision shapes are built. Never move a connected portal endpoint.
  const offsets=adjusted?.offsets?.[id]
  if(offsets){
    for(const [index,x,z] of offsets) {
      const p=samples[index]
      if(!p||!segments[index]?.tunnel||!segments[index-1]?.tunnel)throw Error('Stale portal survey')
      p.x+=x
      p.z+=z
    }
    s=start
    for(const q of segments){
      const x=q.b.x-q.a.x,z=q.b.z-q.a.z
      q.len=Math.hypot(x,z)
      q.dx=x/q.len
      q.dz=z/q.len
      q.yaw=Math.atan2(x,-z)
      q.s=s
      s+=q.len
    }
  }
  const route = { id, start, end: s, size: s - start, samples, segments, loop }
  if (!loop) {
    samples[0].terminal = true
    samples.at(-1).terminal = true
  }
  network.push(route)
  for(let i=0;i<segments.length;i++){
    const prev=i?segments[i-1]:loop?segments.at(-1):segments[i]
    const q=segments[i],node=q.a
    node.half=(prev.width+q.width)/2
    if (q.section !== prev.section || q.fast !== prev.fast || q.bridge !== prev.bridge) {
      node.leftWalk=(sidewalk(prev,-1)+sidewalk(q,-1))/2
      node.rightWalk=(sidewalk(prev,1)+sidewalk(q,1))/2
    }
    // Intersect the two offset lines. Limit the miter on hairpins and
    // very short links so the outer curb cannot fold across the next one.
    const denom=1+prev.dx*q.dx+prev.dz*q.dz
    const stretch=Math.abs(prev.dx*q.dz-prev.dz*q.dx)*node.half
    if(denom>.6 && stretch<denom*.49*Math.min(prev.len,q.len)){
      node.nx=-(prev.dz+q.dz)/denom
      node.nz=(prev.dx+q.dx)/denom
    } else {
      node.previous = { dx: prev.dx, dz: prev.dz }
    }
  }
  if(loop)Object.assign(samples.at(-1),{half:samples[0].half,nx:samples[0].nx,nz:samples[0].nz,
    leftWalk:samples[0].leftWalk,rightWalk:samples[0].rightWalk})
  for (const seg of segments) {
    const x = (seg.a.x + seg.b.x) / 2, z = (seg.a.z + seg.b.z) / 2
    insert(grid, Math.floor(x / cell) * 10000 + Math.floor(z / cell), seg)
    insert(roadTiles,tileId(x,z),seg)
  }
  if (route.size > 85 && !segments[0].private) {
    for (let pos = start; pos < s; pos += 120) {
      const end = Math.min(pos + 120, s)
      const p = segments.find(seg => seg.s + seg.len >= (pos + end) / 2)
      if (p && (p.major || route.size > 170)) chunks.push({ start: pos, end, x: p.a.x, z: p.a.z })
    }
  }
}

function nodeKey(p) {
  return Math.round(p.x * 10) * 262144 + Math.round(p.z * 10) + (p.layer??0)*2**36
}

function sourceKey(points,i,flags,order) {
  const layer = i && i < points.length - 3 ? (order ?? (flags & 4 ? 1 : flags & 8 ? -1 : 0)) : 0
  return points[i] * 262144 + points[i + 1] + layer * 2**36
}

function buildNetwork() {
  const [ways, ring] = unpack(data)
  const mouths = new Map()
  const endpoints = new Map()
  for (const [, w, flags, lanes, points, section, order] of ways) {
    for (let i = 0; i < points.length; i += 3) {
      const key = sourceKey(points,i,flags,order)
      const entry = endpoints.get(key) ?? { count: 0, radius: 0 }
      entry.count++
      entry.radius = Math.max(entry.radius, halfWidth(w, flags, lanes, section) + 0.65)
      endpoints.set(key, entry)
      if (entry.count >= 2) mouths.set(key, Math.min(5, entry.radius))
    }
  }
  // A short stub before the actual joint should not hide the next approach.
  for (const [, , flags, , points, , order] of ways) {
    for (let i = 0; i < points.length; i += 3) {
      const key = sourceKey(points,i,flags,order)
      if (endpoints.get(key).count < 2) continue
      for (const j of [i - 3, i + 3]) {
        if (j < 0 || j >= points.length) continue
        if (Math.hypot(points[i] - points[j], points[i + 1] - points[j + 1]) < 35) {
          const stub = sourceKey(points,j,flags,order)
          if (!mouths.has(stub)) mouths.set(stub, 2.5)
        }
      }
    }
  }
  const used = new Set(ring.map(([id]) => id))
  const parts = ring.map(([id, direction]) => {
    const way = ways[id]
    if (direction > 0) return way
    const points = []
    for (let i = way[4].length-3; i >= 0; i -= 3) points.push(...way[4].slice(i,i+3))
    const section = way[5]
    return [...way.slice(0,4), points, section && [section[1],section[0],...section.slice(2)], way[6]]
  })
  const anchor=p=>(endpoints.get(nodeKey(p))?.count??0)>1
  buildRoute(parts, true, mouths, anchor)
  // Join consecutive named ways for traffic without joining across different decks.
  const starts = new Map(), ends = new Map()
  const key = (w, i) => [w[0], w[2]&1, w[4].at(i), w[4].at(i+1), w[4].at(i+2)].join('/')
  for (let i = 0; i < ways.length; i++) {
    if (used.has(i)) continue
    insert(starts,key(ways[i],0),i)
    insert(ends,key(ways[i],-3),i)
  }
  for (let i = 0; i < ways.length; i++) {
    if (used.has(i)) continue
    const chain = [ways[i]]
    used.add(i)
    for (const forward of [true,false]) {
      while (chain.length < 200) {
        const k = forward ? key(chain.at(-1),-3) : key(chain[0],0)
        if (starts.get(k)?.length !== 1 || ends.get(k)?.length !== 1) break
        const next = (forward ? starts : ends).get(k)[0]
        if (used.has(next)) break
        used.add(next)
        if (forward) chain.push(ways[next])
        else chain.unshift(ways[next])
      }
    }
    buildRoute(chain, false, mouths, anchor)
  }
}
buildNetwork()

// Junction index: every vertex shared by two routes, or met twice by one.
// "end" is -1 at the start of a route, 1 at its end and 0 along the way.
export const junctions = new Map()
{
  const code = nodeKey
  const seen = new Map()
  for (const route of network) {
    route.segments.forEach((q, i) => {
      seen.set(code(q.a), (seen.get(code(q.a)) || 0) + 1)
      if (i === route.segments.length - 1 && !route.loop) seen.set(code(q.b), (seen.get(code(q.b)) || 0) + 1)
    })
  }
  for (const route of network) {
    route.segments.forEach((q, i) => {
      const first = i === 0 && !route.loop
      if (seen.get(code(q.a)) > 1) insert(junctions, code(q.a), { id: route.id, s: q.s, end: first ? -1 : 0, point: q.a, y: q.a.y, x: q.a.x, z: q.a.z })
      if (i === route.segments.length - 1 && !route.loop && seen.get(code(q.b)) > 1) {
        insert(junctions, code(q.b), { id: route.id, s: route.end, end: 1, point: q.b, y: q.b.y, x: q.b.x, z: q.b.z })
      }
    })
  }
  for (const route of network) {
    route.nodes = []
    for (const q of route.segments) if (junctions.has(code(q.a))) route.nodes.push({ s: q.s, key: code(q.a) })
    if (!route.loop && junctions.has(code(route.segments.at(-1).b))) route.nodes.push({ s: route.end, key: code(route.segments.at(-1).b) })
  }
}

// Keep a single elevation per connected deck. Relax the grade on short links
// before flattening the mouths, so the step is not pushed onto the next street.
export function junctionTable(route,i) {
  const q = route.segments[i]
  const prev = route.segments[i-1], next = route.segments[i+1]
  const nearStub = (prev?.len < 3.5 && prev.a.radius) || (next?.len < 3.5 && next.b.radius)
  return !!(q.a.radius || q.b.radius || nearStub) && q.len<=5.01
}

function settleNetwork() {
  const constrained = []
  const medians = []
  // Smooth isolated profile noise before linking roads at the same elevation.
  if (!adjusted?.heights) for (const route of network) {
    for (let i = 1; i < route.segments.length; i++) {
      const left = route.segments[i - 1]
      const right = route.segments[i]
      if (junctions.has(nodeKey(right.a))) continue
      const y = mix(left.a.y, right.b.y, left.len / (left.len + right.len))
      const margin = Math.min(left.len, right.len) * (left.fast ? 0.018 : 0.06)
      right.a.y = clamp(right.a.y, y - margin, y + margin)
    }
  }
  for (const entries of junctions.values()) {
    const decks = []
    for (const entry of entries) {
      let deck = decks.find(d => Math.abs(d.y - entry.y) < 1.65)
      if (!deck) {
        deck = { y: entry.y, entries: [] }
        decks.push(deck)
      }
      deck.entries.push(entry)
    }
    for (const deck of decks) {
      if (deck.entries.length < 2) continue
      const arms = deck.entries.reduce((n, e) => n + (e.end ? 1 : 2), 0)
      let radius = 0
      for (const e of deck.entries) radius = Math.max(radius, segmentAt(e.s).width + 0.65)
      for (const e of deck.entries) {
        e.point.level = deck
        if (arms >= 3 || e.end) e.point.radius = radius
        if (e.end && !e.point.cap) e.point.cap = true
      }
    }
  }
  if (!adjusted?.heights) for (const route of network) {
    if (route.loop) {
      const first = route.samples[0]
      const last = route.samples.at(-1)
      last.level = first.level ?? first
      last.radius = first.radius
    }
    for (let i = 0; i < route.segments.length; i++) {
      const q = route.segments[i]
      const a = q.a.level ?? q.a
      const b = q.b.level ?? q.b
      const flat = junctionTable(route,i)
      const limit = flat ? 0 : q.len * (q.fast ? 0.072 : 0.165)
      constrained.push({ a, b, limit, maxRise: q.len * (flat ? 0.008 : q.fast ? 0.08 : 0.17) })

      // Parallel carriageways can overlap by a few centimetres after widening.
      // Match their crossfall without pulling a bridge down to the road below.
      if (!q.one || q.tunnel || q.bridge || q.fast) continue
      const candidates = nearbySegments(q.a.x, q.a.z, q.width + 10)
      for (const other of candidates) {
        if (other.tunnel || other.bridge || other.name !== q.name) continue
        if (other.dx * q.dx + other.dz * q.dz > -0.94) continue
        const x = q.a.x - other.a.x
        const z = q.a.z - other.a.z
        const t = (x * other.dx + z * other.dz) / other.len
        if (t < 0 || t > 1) continue
        const gap = Math.abs(x * other.dz - z * other.dx) - q.width - other.width
        if (gap > 1.6 || gap < -2.5) continue
        if (Math.abs(q.a.y - mix(other.a.y, other.b.y, t)) > 2.4) continue
        medians.push({ a, left: other.a.level ?? other.a, right: other.b.level ?? other.b, t })
      }
    }
  }
  for (let pass = 0; pass < 14; pass++) {
    for (const { a, left, right, t } of medians) {
      const correction = (mix(left.y, right.y, t) - a.y) / 2
      a.y += correction
      left.y -= correction * (1 - t)
      right.y -= correction * t
    }
    for (const { a, b, limit } of constrained) {
      const rise = b.y - a.y
      if (Math.abs(rise) <= limit) continue
      const correction = (rise - clamp(rise, -limit, limit)) / 2
      a.y += correction
      b.y -= correction
    }
  }
  // Propagate the hard grade bound on hills where a flat table is impossible.
  let changed = true
  while (changed) {
    changed = false
    for (const { a, b, maxRise } of constrained) {
      if (a.y > b.y + maxRise) {
        a.y = b.y + maxRise
        changed = true
      } else if (b.y > a.y + maxRise) {
        b.y = a.y + maxRise
        changed = true
      }
    }
  }
  let serial = 0, index = 0, y = 0
  for (const route of network) {
    for (const p of route.samples) {
      if (p.level) p.y = p.level.y
      p.level = undefined
      if (adjusted?.heights) {
        y += adjusted.heights[index++]
        p.y = y / 1e7
      } else if (adjusted && adjusted[index] === serial) {
        p.y = adjusted[index+1] / 1e7
        index += 2
      }
      serial++
    }
    for (const q of route.segments) q.grade = (q.b.y - q.a.y) / q.len
  }
  if (adjusted && index !== (adjusted.heights??adjusted).length) throw Error('Rebuild Lyon deck profiles')
  for (const entries of junctions.values()) {
    for (const entry of entries) {
      entry.y = entry.point.y
      delete entry.point
    }
  }
}

export const length = network[0].size
export const totalLength = network.reduce((sum,r) => sum+r.size,0)
export const axis = s => network[Math.round(s/stride)] ?? network[0]
export function wrap(s) {
  const r = axis(s)
  return r.loop ? (s%length+length)%length : clamp(s,r.start,r.end)
}
export function delta(to,from) {
  if (axis(to) !== axis(from)) return Infinity
  return axis(to).loop ? wrap(to-from+length/2)-length/2 : to-from
}
export function segmentAt(s) {
  const { segments } = axis(s)
  s = wrap(s)
  let lo = 0, hi = segments.length
  while (lo+1 < hi) {
    const m = (lo+hi)>>1
    if (segments[m].s <= s) lo = m
    else hi = m
  }
  return segments[lo]
}
export const zone = s => segmentAt(s).name
export const highway = s => segmentAt(s).fast
export const tunnel = s => segmentAt(s).tunnel
export function width(s) {
  const q = segmentAt(s)
  const t = clamp((wrap(s) - q.s) / q.len, 0, 1)
  return mix(q.a.half ?? q.width, q.b.half ?? q.width, t)
}
export const bounds = (s, offset, margin) => {
  const limit = Math.max(0,width(s)-margin)
  return clamp(offset,-limit,limit)
}
export function laneCount(s) {
  const q = segmentAt(s)
  return q.one ? q.lanes : Math.max(1,Math.floor(q.lanes/2))
}
export function laneOffset(s,lane,direction=1) {
  const q = segmentAt(s), n = laneCount(s)
  if (q.lanes === 1) return 0
  const k = (Math.min(lane,n-1)+0.5)/n
  return width(s) * (q.one ? 2*k-1 : direction*k)
}
export function road(s,offset=0) {
  const {a,dx,dz,yaw,grade,s:start,len} = segmentAt(s)
  const d = clamp(wrap(s)-start,0,len)
  return {x:a.x+dx*d-dz*offset, z:a.z+dz*d+dx*offset, y:a.y+d*grade, yaw, grade}
}

// Sample lane centres at regular distances, independent of the survey's
// uneven spacing. Extend the tangent at dead ends and wrap around the ring.
const stations = new Map()
function laneStation(route, index, step) {
  const s = route.start + index * step
  if (stations.has(s)) return stations.get(s)
  const p = road(s)
  const over = route.loop ? 0 : s - wrap(s)
  p.x += over * Math.sin(p.yaw)
  p.z -= over * Math.cos(p.yaw)
  // Spread a rotation over neighbouring stations. A raw offset at a
  // hairpin can otherwise fold the inside lane back on itself.
  const before = segmentAt(s - step).yaw - p.yaw
  const after = segmentAt(s + step).yaw - p.yaw
  let heading = p.yaw
  if (Math.cos(before) < 0.8 || Math.cos(after) < 0.8) {
    heading += 0.25 * (
      Math.atan2(Math.sin(before), Math.cos(before)) +
      Math.atan2(Math.sin(after), Math.cos(after))
    )
  }
  p.nx = Math.cos(heading)
  p.nz = Math.sin(heading)
  stations.set(s, p)
  return p
}

// A quadratic B-spline has a continuous tangent even at a sharp seam.
// The derivative gives the distance travelled in the lane per metre
// along the street axis, which differs on the inside and outside of a bend.
function lanePath(s, offset = 0) {
  const route = axis(s)
  const step = route.loop ? route.size / Math.round(route.size / 4) : 4
  const station = (s - route.start) / step
  const i = Math.round(station)
  const u = station - i + 0.5
  const a = laneStation(route, i - 1, step)
  const b = laneStation(route, i, step)
  const c = laneStation(route, i + 1, step)
  const p = road(s, offset)
  const straight = Math.abs(a.yaw - b.yaw) + Math.abs(c.yaw - b.yaw) < 1e-8
  const parallel = Math.abs(a.nx - b.nx) + Math.abs(c.nx - b.nx) +
    Math.abs(a.nz - b.nz) + Math.abs(c.nz - b.nz) < 1e-8
  if (straight && (!offset || parallel)) return p

  const ax = a.x + offset * a.nx
  const az = a.z + offset * a.nz
  const bx = b.x + offset * b.nx
  const bz = b.z + offset * b.nz
  const cx = c.x + offset * c.nx
  const cz = c.z + offset * c.nz
  const dx = mix(bx - ax, cx - bx, u)
  const dz = mix(bz - az, cz - bz, u)
  const first = 0.5 * (1 - u) ** 2
  const last = 0.5 * u ** 2
  p.x = bx + first * (ax - bx) + last * (cx - bx)
  p.z = bz + first * (az - bz) + last * (cz - bz)
  p.yaw = Math.atan2(dx, -dz)
  p.scale = Math.hypot(dx, dz) / step
  return p
}

// Connect two lane tangents before entering the junction. The endpoints
// stay fixed even if the driver has to stop halfway through the turn.
export function junctionPath(entry, exit, span) {
  const a = lanePath(entry.s, entry.offset)
  const b = lanePath(exit.s, exit.offset)
  const hairpin = Math.cos(b.yaw - a.yaw) * entry.dir * exit.dir < -0.5
  const chord = Math.hypot(b.x - a.x, b.z - a.z)
  const handle = hairpin ? Math.min(span * 1.1, chord * 0.78) : chord * 0.4
  const c = {
    x: a.x + entry.dir * Math.sin(a.yaw) * handle,
    z: a.z - entry.dir * Math.cos(a.yaw) * handle
  }
  const d = {
    x: b.x - exit.dir * Math.sin(b.yaw) * handle,
    z: b.z + exit.dir * Math.cos(b.yaw) * handle
  }
  return { entry, exit, span, a, b, c, d }
}

function junctionPose(t) {
  const { entry, exit, span, a, b, c, d } = t.join
  const progress = t.blend > 0 ? 1 + delta(t.s, exit.s) * exit.dir / (2 * span)
    : delta(t.s, entry.s) * entry.dir / (2 * span)
  const u = clamp(progress, 0, 1)
  const v = 1 - u
  const dx = v ** 2 * (c.x - a.x) + 2 * u * v * (d.x - c.x) + u ** 2 * (b.x - d.x)
  const dz = v ** 2 * (c.z - a.z) + 2 * u * v * (d.z - c.z) + u ** 2 * (b.z - d.z)
  return {
    x: v ** 3 * a.x + 3 * u * v * (v * c.x + u * d.x) + u ** 3 * b.x,
    z: v ** 3 * a.z + 3 * u * v * (v * c.z + u * d.z) + u ** 3 * b.z,
    y: mix(a.y, b.y, u),
    yaw: Math.atan2(dx * t.direction, -dz * t.direction),
    grade: mix(a.grade * entry.dir, b.grade * exit.dir, u) * t.direction,
    scale: 3 * Math.hypot(dx, dz) / (2 * span)
  }
}

// Use the same path for collision detection, traffic planning and display.
export function trafficPose(t) {
  if (t.join) return junctionPose(t)
  const pose = lanePath(t.s, t.offset)
  if (t.blend > 0) {
    const k = t.blend * t.blend * (3 - 2 * t.blend)
    pose.x = mix(pose.x, t.bx, k)
    pose.y = mix(pose.y, t.by, k)
    pose.z = mix(pose.z, t.bz, k)
    const heading = pose.yaw + t.angle + (t.direction < 0 ? Math.PI : 0)
    const delta = t.byaw - heading
    pose.yaw += Math.atan2(Math.sin(delta), Math.cos(delta)) * k
    pose.grade = mix(pose.grade, t.bgrade * t.direction, k)
  }
  return pose
}

export function trafficTravel(t, dt) {
  const scale = Math.max(0.45, trafficPose(t).scale ?? 1)
  const distance = t.speed * dt
  if (t.join) {
    // Spend only the remaining part of the curve at its local scale.
    // The rest of the step already follows the outgoing lane.
    const { exit, b } = t.join
    const left = delta(exit.s, t.s) * t.direction
    if (left >= 0 && distance > left * scale) {
      return left + (distance - left * scale) / Math.max(0.45, b.scale ?? 1)
    }
  }
  return distance / scale
}

// Candidate streets close enough to intersect a short strip of sidewalk or paint.
export function nearbySegments(x, z, radius) {
  const segments = []
  const r = radius + 10
  for (let i = Math.floor((x - r) / cell); i <= Math.floor((x + r) / cell); i++) {
    for (let j = Math.floor((z - r) / cell); j <= Math.floor((z + r) / cell); j++) {
      const bucket = grid.get(i * 10000 + j)
      if (!bucket) continue
      for (const q of bucket) {
        const d = clamp((x - q.a.x) * q.dx + (z - q.a.z) * q.dz, 0, q.len)
        if ((q.a.x + d * q.dx - x) ** 2 + (q.a.z + d * q.dz - z) ** 2 <= radius ** 2) {
          segments.push(q)
        }
      }
    }
  }
  return segments
}

export function nearest(x,z,except=-1,range=60,only=-1,level,filter,margin,heading) {
  let best = range*range, result
  const r = range+10
  for (let i=Math.floor((x-r)/cell); i<=Math.floor((x+r)/cell); i++) {
    for (let j=Math.floor((z-r)/cell); j<=Math.floor((z+r)/cell); j++) {
      const bucket = grid.get(i*10000+j)
      if (!bucket) continue
      for (const segment of bucket) {
        if (segment.id===except || (only>=0 && segment.id!==only) || (filter && !filter(segment))) continue
        const {a,dx,dz,len,grade} = segment
        const along = clamp((x-a.x)*dx+(z-a.z)*dz,0,len)
        const square = (x-a.x-dx*along)**2+(z-a.z-dz*along)**2
        if (square>=best) continue
        if (margin !== undefined && square > (width(segment.s + along) + margin) ** 2) continue
        const y = a.y + grade*along
        if (level!==undefined && Math.abs(y-level)>1.65) continue
        let score = square
        if (heading !== undefined) {
          score += 3 * Math.sin(segment.yaw - heading) ** 2
          if (score >= best) continue
        }
        best = score
        result = {segment, s:segment.s+along, offset:(z-a.z)*dx-(x-a.x)*dz,
          yaw:segment.yaw, distance:Math.sqrt(square), y}
      }
    }
  }
  return result
}

export function locate(car, previous) {
  // A car that has a height of its own is looked up at that height: it may
  // be on a pavement, in a park, or back from them onto another street.
  const prevY=car.y ?? road(previous).y
  const current = nearest(car.x,car.z,-1,22,axis(previous).id,prevY)
  const aligned = current && Math.abs(Math.cos(car.yaw-current.yaw))>0.79
  const interior = current && current.distance < width(current.s) - 0.5
  const end = current && Math.abs(current.offset)+.15<current.distance
  let p = current
  const leavingLane = current && current.distance > Math.min(1.2, width(current.s) * 0.45) && Math.abs(Math.sin(car.yaw - current.yaw)) > 0.16
  if (!aligned || !interior || end || leavingLane) {
    // At a fork, unrelated roads (e.g. a car park ramp) can pass even closer
    // than the exit. Prefer branches connected at the current junction.
    const options = new Set([axis(previous).id])
    for (const node of axis(previous).nodes) {
      if (Math.abs(delta(node.s, previous)) > 18) continue
      for (const entry of junctions.get(node.key)) {
        if (Math.abs(entry.y - prevY) >= 1.65) continue
        options.add(entry.id)
        // A service access can be the first arm of the same junction.
        // Include the parallel exit across a short connector, otherwise a
        // turning car sticks to the access until it hits its outside kerb.
        if (entry.id === axis(previous).id) continue
        for (const branch of network[entry.id].nodes) {
          if (branch.key === node.key || Math.abs(delta(branch.s, entry.s)) > 7) continue
          for (const link of junctions.get(branch.key)) {
            if (Math.abs(link.y - prevY) < 1.65) options.add(link.id)
          }
        }
      }
    }
    const connected = q => options.has(q.id)
    p = nearest(car.x, car.z, -1, 18, -1, prevY, connected, 0.4, car.yaw)
      ?? nearest(car.x, car.z, -1, 18, -1, prevY, undefined, 0.4)
      ?? current
  }
  // Away from the street it was on, take the nearest one at its level.
  p ??= nearest(car.x, car.z, -1, 70, -1, prevY)
  if (!p) return {s:previous,offset:0,yaw:road(previous).yaw,lost:true}
  return {s:p.s,offset:p.offset,yaw:p.yaw}
}

// The road centreline can switch by a few decimetres on a sloped junction.
// Limit vertical movement by distance travelled, with a slow settling speed at rest.
export function followSurface(car, s, dt) {
  const targetY = road(s).y
  const maxRise = (Math.hypot(car.speed, car.lateral) * 0.18 + 0.35) * dt
  car.y += clamp(targetY - car.y, -maxRise, maxRise)
}

export function crossing(x,z,s,margin=0) {
  return nearest(x, z, axis(s).id, 22, -1, road(s).y, undefined, margin) ?? null
}

settleNetwork()

// Preserve axis lengths, grades and junction identity. The CityGML survey
// can only narrow a cross-section. Adjacent spans share the same node.
for (const [id, profile] of Object.entries(constraints)) {
  const route=network[id]
  if(!route || route.samples.length!==profile[0])continue
  const {segments,samples}=route
  samples.at(-1).half=segments.at(-1).width
  for(let k=1;k<profile.length;k+=2){
    const i=profile[k]
    const protectedRoad=q=>q&&(q.bridge||q.fast||q.tunnel||q.major)
    if(protectedRoad(segments[i-1])||protectedRoad(segments[i]))continue
    samples[i].half=Math.min(samples[i].half,profile[k+1]/100)
  }
  for(const q of segments)q.width=Math.min(q.width,(q.a.half+q.b.half)/2)
}

// Parallel tunnel axes can be closer than the sum of the IGN widths.
// Reserve space for both liners, even where one bore bends in the middle
// of a longer opposing segment. Collect first, then apply symmetrically.
const tubeWidths=new Map()
for(const route of network)for(const q of route.segments){
  if(!q.one||!q.tunnel)continue
  for(const p of [q.a,q.b]){
    for(const other of nearbySegments(p.x,p.z,q.width+13)){
      if(!other.one||!other.tunnel||q.dx*other.dx+q.dz*other.dz>-.87)continue
      const x=p.x-other.a.x,z=p.z-other.a.z
      const d=clamp(x*other.dx+z*other.dz,0,other.len)
      if(Math.abs(p.y-other.a.y-d*other.grade)>1.5)continue
      const apart=Math.hypot(x-d*other.dx,z-d*other.dz)
      const w=p.half??q.width, span=w+other.width
      if(apart>=span+.32||apart<span*.72)continue
      const factor=(apart-.32)/span
      for(const [node,base] of [[p,w],[other.a,other.width],[other.b,other.width]]){
        const half=node.half??base
        const target=Math.min(half,Math.max(half-.88,2.38,base*factor))
        tubeWidths.set(node,Math.min(target,tubeWidths.get(node)??Infinity))
      }
    }
  }
}
for(const [node,w] of tubeWidths)node.half=w
for(const route of network)for(const q of route.segments){
  if(q.tunnel && (tubeWidths.has(q.a)||tubeWidths.has(q.b)))
    q.width=((q.a.half??q.width)+(q.b.half??q.width))*.5
}
tubeWidths.clear()

// Sparse deltas in centimetres, measured after fitting facades and decks.
// Each row changes one shared interior vertex. Keep the centreline, junction
// tables and the raw deck survey independent of this refinement.
if (adjusted?.heights && kerbs.data) {
  for (const [id, profile] of Object.entries(unpack(kerbs.data))) {
    const route = network[id]
    if (!route || route.samples.length !== profile[0]) throw Error('Rebuild Lyon kerb profiles')
    const {samples,segments} = route
    for (let k=1; k<profile.length; k+=4) {
      const i=profile[k], p=samples[i], q=segments[i]
      p.half += profile[k+1]/100
      if (profile[k+2]) p.leftWalk = walkWidth(q,-1,0) + profile[k+2]/100
      if (profile[k+3]) p.rightWalk = walkWidth(q,1,0) + profile[k+3]/100
    }
    for (const q of segments) q.width=Math.min(q.width, ((q.a.half??q.width)+(q.b.half??q.width))*.5)
  }
}

// Where the opposing edge of a bend lies in another road's headroom,
// reserve a tapered margin on both profiles before building any meshes.
if (adjusted?.heights && kerbs.data && margins.data) {
  for (const [id, profile] of Object.entries(unpack(margins.data))) {
    const route = network[id]
    if (!route || route.samples.length !== profile[0]) throw Error('Rebuild Lyon margins')
    const {samples,segments} = route
    for (let k=1; k<profile.length; k+=2) {
      const i=profile[k], p=samples[i]
      // Portal detection must see the same approaching ribbons as the
      // offline fitter, even after it has separated their shoulders.
      p.preMarginHalf = p.half ?? segments.at(-1).width
      p.half = Math.min(p.preMarginHalf,profile[k+1]/100)
    }
    for (const q of segments) {
      q.preMarginWidth = q.width
      q.width = Math.min(q.width, ((q.a.half??q.width)+(q.b.half??q.width))*.5)
    }
  }
}

export const destinations = [
  // The car park at the end of the square, facing back towards the city.
  ['Jardin des Curiosités',-1017,301,/Abbé Larue/,true],
  ['Perrache',-680,1756,/M7/], ['Place Bellecour',-170,-96,/Bellecour/],
  ['Quai du Rhône',-138,804,/Gailleton/], ['Cours Gambetta',644,238,/Gambetta/],
  ['Avenue Jean Jaurès',828,942,/Jaurès/], ['Rue Garibaldi',1328,-1140,/Garibaldi/],
  ['Boulevard des Belges',1015,-1969,/Belges/], ['Boulevard Stalingrad',1960,-1643,/Stalingrad/],
  ['Périphérique Est',5740,886,/Bonnevay/], ['Périphérique Nord',2900,-3780,/Périphérique/],
  ['Fourvière',-921,-542,/Place de Fourvière/], ['A43 · Mermoz',4840,3170,/A43|Mermoz/],
  ['M7 · La Mulatière',-1343,3380,/M7/], ['A42 · Croix-Luizet',5000,-3086,/A42/],
  ['Confluence',-1239,2627,/Charlemagne/], ['Part-Dieu',1357,-391,/Dunoir/],
  ['Croix-Rousse',-325,-2260,/Croix-Rousse/], ['Vieux Lyon',-514,-174,/Romain Rolland|Adolphe Max|Saône/],
  ['Terreaux · Opéra',140,-1140,/Puits Gaillot|Joseph Serlin|République/],
  ['Tunnel de Fourvière',-1600,12,/Tunnel de Fourvière/],
  ['Perrache · échangeur',-309,1170,/M7/],
  ['Perrache · sous le centre',-465,946,/^M6$/],
  ['Perrache · côté Saône',-744,793,/M6/],
  ['Perrache · gare',-686,1014,/Verdun|Perrache|Suchet/],
  ['Berges du Rhône',474,306,/Claude Bernard|Augagneur/],
  ['Rue des Farges · épingle',-897,10,/Rue des Farges/]
].map(([label,x,z,re,reverse=false]) => {
  const point=nearest(x,z,-1,240,-1,undefined,q=>re.test(q.name)&&!q.private) ?? nearest(x,z)
  return {label,s:point.s,reverse}
})

// A reproducible start remains optional. The map audit links a particular
// carriageway, so travelling to a report does not select the bridge above it.
export function departureFrom(search) {
  const query = new URLSearchParams(search)
  const name = query.get('depart')
  if (name==='farges') return destinations.find(d=>d.label.startsWith('Rue des Farges'))
  if (name==='perrache') return {s:1480,reverse:false,label:'Perrache · échangeur'}
  if (name==='perrache-tunnel') return {s:1800,reverse:false,label:'Perrache · sous le centre'}
  const pin = Number(name)
  if (Number.isInteger(pin) && destinations[pin-1]) return destinations[pin-1]
  if (query.has('s')) {
    const s = Number(query.get('s'))
    const route = network[Math.floor(s/stride)]
    if (Number.isFinite(s) && route && s>=route.start && s<=route.end)
      return {s,reverse:query.get('reverse')==='1',label:zone(s)}
  }
  // Original M7 start on the Rhône, facing Perrache. Leave numbered pins intact.
  return {s:500,reverse:false,label:zone(500)}
}
