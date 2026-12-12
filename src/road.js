import { clamp } from './physics.js'
import { unpack, tileId } from './lyon.js'
import data from './map/streets.js'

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

function buildRoute(parts, loop) {
  const id = network.length
  const start = id * stride
  const samples = [], segments = []
  let s = start
  let a
  for (const [name, w, flags, lanes, pts] of parts) {
    for (let i = 0; i < pts.length; i += 3) {
      const p = { x: pts[i] / 10, z: pts[i + 1] / 10, y: pts[i + 2] / 10 }
      if (!a) {
        samples.push(a = p)
        continue
      }
      const from = a
      const length = Math.hypot(p.x - a.x, p.z - a.z)
      if (length < 0.05 || (loop && length < .6)) continue
      const count = Math.ceil(length / (loop ? 5 : 20))
      const dx = (p.x - a.x) / length, dz = (p.z - a.z) / length
      for (let j = 1; j <= count; j++) {
        const t = j / count
        const b = j === count ? p : { x: mix(from.x,p.x,t), z: mix(from.z,p.z,t), y: mix(from.y,p.y,t) }
        const seg = {
          id, s, a, b, dx, dz, len: length / count, name, lanes,
          width: w / 10, yaw: Math.atan2(dx,-dz), one: !!(flags & 1), fast: !!(flags & 2),
          bridge: !!(flags & 4), tunnel: !!(flags & 8), major: !!(flags & 16), private: !!(flags & 32)
        }
        segments.push(seg)
        samples.push(b)
        s += seg.len
        a = b
      }
    }
  }
  if (!segments.length) return
  const route = { id, start, end: s, size: s - start, samples, segments, loop }
  network.push(route)
  for(let i=0;i<segments.length;i++){
    const prev=i?segments[i-1]:loop?segments.at(-1):segments[i]
    const q=segments[i],node=q.a
    node.half=(prev.width+q.width)/2
    // Intersect the two offset lines. Limit the miter on hairpins and
    // very short links so the outer curb cannot fold across the next one.
    const denom=1+prev.dx*q.dx+prev.dz*q.dz
    const stretch=Math.abs(prev.dx*q.dz-prev.dz*q.dx)*node.half
    if(denom>.6 && stretch<denom*.49*Math.min(prev.len,q.len)){
      node.nx=-(prev.dz+q.dz)/denom
      node.nz=(prev.dx+q.dx)/denom
    }
  }
  if(loop)Object.assign(samples.at(-1),{half:samples[0].half,nx:samples[0].nx,nz:samples[0].nz})
  // Limit isolated spikes in the source profile, preserving graph nodes whenever possible.
  for (let pass = 0; pass < 2; pass++) {
    for (let i = 1; i < samples.length - 1; i++) {
      const left = segments[i-1], right = segments[i]
      const y = mix(left.a.y, right.b.y, left.len / (left.len + right.len))
      const margin = Math.min(left.len,right.len) * (left.fast ? 0.018 : 0.06)
      samples[i].y = clamp(samples[i].y, y-margin, y+margin)
    }
  }
  for (const seg of segments) {
    const x = (seg.a.x + seg.b.x) / 2, z = (seg.a.z + seg.b.z) / 2
    seg.grade = (seg.b.y - seg.a.y) / seg.len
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

function buildNetwork() {
  const [ways, ring] = unpack(data)
  const used = new Set(ring.map(([id]) => id))
  const parts = ring.map(([id, direction]) => {
    const way = ways[id]
    if (direction > 0) return way
    const points = []
    for (let i = way[4].length-3; i >= 0; i -= 3) points.push(...way[4].slice(i,i+3))
    return [...way.slice(0,4), points]
  })
  buildRoute(parts, true)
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
    buildRoute(chain,false)
  }
}
buildNetwork()

// Junction index: every vertex shared by two routes, or met twice by one.
// "end" is -1 at the start of a route, 1 at its end and 0 along the way.
export const junctions = new Map()
{
  const code = p => (Math.round(p.x * 10) + 100000) * 262144 + Math.round(p.z * 10) + 100000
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
      if (seen.get(code(q.a)) > 1) insert(junctions, code(q.a), { id: route.id, s: q.s, end: first ? -1 : 0, y: q.a.y, x: q.a.x, z: q.a.z })
      if (i === route.segments.length - 1 && !route.loop && seen.get(code(q.b)) > 1) {
        insert(junctions, code(q.b), { id: route.id, s: route.end, end: 1, y: q.b.y, x: q.b.x, z: q.b.z })
      }
    })
  }
  for (const route of network) {
    route.nodes = []
    for (const q of route.segments) if (junctions.has(code(q.a))) route.nodes.push({ s: q.s, key: code(q.a) })
    if (!route.loop && junctions.has(code(route.segments.at(-1).b))) route.nodes.push({ s: route.end, key: code(route.segments.at(-1).b) })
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
export const width = s => segmentAt(s).width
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
  return q.width * (q.one ? 2*k-1 : direction*k)
}
export function road(s,offset=0) {
  const {a,dx,dz,yaw,grade,s:start,len} = segmentAt(s)
  const d = clamp(wrap(s)-start,0,len)
  return {x:a.x+dx*d-dz*offset, z:a.z+dz*d+dx*offset, y:a.y+d*grade, yaw, grade}
}

export function nearest(x,z,except=-1,range=60,only=-1,level,filter) {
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
        const y = a.y + grade*along
        if (level!==undefined && Math.abs(y-level)>1.65) continue
        best = square
        result = {segment, s:segment.s+along, offset:(z-a.z)*dx-(x-a.x)*dz,
          yaw:segment.yaw, distance:Math.sqrt(best), y}
      }
    }
  }
  return result
}

export function locate(car, previous) {
  const prevY=road(previous).y
  const current = nearest(car.x,car.z,-1,22,axis(previous).id,prevY)
  const aligned = current && Math.abs(Math.cos(car.yaw-current.yaw))>0.79
  const interior = current && current.distance<current.segment.width-.5
  const end = current && Math.abs(current.offset)+.15<current.distance
  const p = aligned && interior && !end ? current :
    nearest(car.x,car.z,-1,18,-1,current?.y ?? prevY) ?? current
  if (!p) return {s:previous,offset:0,yaw:road(previous).yaw}
  return {s:p.s,offset:p.offset,yaw:p.yaw}
}

export function crossing(x,z,s,margin=0) {
  const next=nearest(x,z,axis(s).id,22,-1,road(s).y)
  return next && next.distance<next.segment.width+margin ? next : null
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
  ['Tunnel de Fourvière',-1600,12,/Tunnel de Fourvière/]
].map(([label,x,z,re,reverse=false]) => {
  const point=nearest(x,z,-1,240,-1,undefined,q=>re.test(q.name)&&!q.private) ?? nearest(x,z)
  return {label,s:point.s,reverse}
})
