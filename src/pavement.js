import { nearbySegments, nearest, width, road, wrap, segmentAt, walkWidth } from './road.js'

import { reserve } from './clearance.js'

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
  const paint = reserve(batch,{roads:streets,margin:.04,bottom:.092,top:3.98})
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
      paint.face(point(offset - 0.235, start), point(offset + 0.235, start),
        point(offset + 0.235, end), point(offset - 0.235, end), 0xf2eee3)
    }
  }
}

export function streetSurface(q, batch, asphalt, crossings = [], landHeight) {
  const { a, b, dx, dz, len, lanes } = q
  const wa = a.half ?? q.width
  const wb = b.half ?? q.width
  const nearby = nearbySegments((a.x + b.x) / 2, (a.z + b.z) / 2, len / 2 + Math.max(wa, wb) + 18)
  const others = nearby.filter(other => {
      if (other.id !== q.id) return true
      if (other === q) return false
      if (Math.abs(other.s - q.s) > 40) return true
      return other.dx * dx + other.dz * dz < 0.87
    })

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
    const cobbles = q.section?.[3] === 1 && batch.slabs
    const scale = cobbles ? 1.14 : 10
    const uv = vertices.flatMap(p => [p[0] / scale, p[2] / scale])
    const tint = q.tunnel ? 0x99949a : cobbles ? 0x8c8580 : q.section?.[3]===2 ? 0xfff9e9 : 0xffffff
    batch.face(vertices[0], vertices[1], vertices[2], vertices[3], tint, cobbles||asphalt, 1, 1, uv)
  }
  pave([point(0, -1), point(0, 1), point(1, 1), point(1, -1)])
  // Embed the road in the actual cut terrain. A curb of fixed depth leaves
  // a daylight gap across trenches, sloping crossroads and parking ramps.
  const exposed = reserve(batch,{roads:nearby,margin:-.065,bottom:.095,top:4.15})
  function skirt(p,r,tint=0x9b9186) {
    if (!landHeight) return
    const span = Math.hypot(p[0]-r[0],p[2]-r[2])
    if (span < .015) return
    const steps = Math.max(1,Math.ceil(span/4))
    const lower = a => q.bridge ? a[1]-1.12 : Math.min(a[1]-.12,landHeight(a[0],a[2])-.27)
    let a=p,bottom=lower(a)
    for (let i=1;i<=steps;i++) {
      const b=i===steps?r:p.map((v,k)=>v+(r[k]-v)*i/steps)
      const end=lower(b)
      const low=Math.min(bottom,end)
      exposed.face(a,b,[b[0],low,b[2]],[a[0],low,a[2]],tint)
      bottom=end
      a=b
    }
  }
  for(const t of [0,1]) {
    const n=t===0?a:b
    if(n.terminal&&!n.cap)skirt(point(t,-1),point(t,1))
  }
  // Separate routes can meet at an angle even at a two-arm continuation.
  for (const endpoint of [a, b]) {
    if (!endpoint.cap) continue
    const radius = endpoint.half ?? q.width
    const centre = [endpoint.x, endpoint.y, endpoint.z]
    function rim(i) {
      const angle = i * Math.PI / 8
      return [endpoint.x + Math.cos(angle) * radius, endpoint.y, endpoint.z + Math.sin(angle) * radius]
    }
    for (let i = 0; i < 16; i++) {
      pave([centre, rim(i), rim(i + 1)])
      if(landHeight && landHeight(endpoint.x,endpoint.z)<endpoint.y-.42)skirt(rim(i),rim(i+1))
    }
  }
  // Bevel only the sharp bends where the offset lines would fold back.
  if (a.nx === undefined && a.previous) {
    const prev = a.previous
    const side = Math.sign(prev.dx * dz - prev.dz * dx)
    if (side) {
      const edge = [a.x + prev.dz * wa * side, a.y, a.z - prev.dx * wa * side]
      pave([point(0, 0), edge, point(0, -side)])
      skirt(edge,point(0,-side))
    }
  }
  function band(from, to, fraction, left, right, low, high, color) {
    exposed.face(point(from, fraction, left, low), point(from, fraction, right, high),
      point(to, fraction, right, high), point(to, fraction, left, low), color)
  }
  const obstacles = [...others]
  for (const crossing of crossings) {
    if (Math.hypot(crossing.centre.x - a.x, crossing.centre.z - a.z) < len + 24) {
      obstacles.push(crossing)
    }
  }
  for (let lane = 1; lane < lanes; lane++) {
    if(!q.one && lanes===2 && q.width<2.78 && !q.major)continue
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
  const bus = q.one && q.section?.[4] && lanes >= 2 && !q.fast && !q.tunnel
  if (bus && batch.stencils && len > 2.4) {
    const f = 1-1/lanes
    const spans=clearIntervals(point(0,f),point(1,f),obstacles,1.8)
    for (const [from,to] of spans) {
      // Only a whole, unobstructed marking fits here.
      if ((to-from)*len<4 || (q.s+from*len)%55+(to-from)*len<55) continue
      const centre=(from+to)/2,dt=1.77/len
      exposed.face(point(centre-dt,f,-1.03,.026),point(centre-dt,f,1.03,.026),
        point(centre+dt,f,1.03,.026),point(centre+dt,f,-1.03,.026),0xffffff,
        batch.stencils,1,1,[0,0,.5,0,.5,1,0,1])
    }
  }
  for (const side of [-1, 1]) {
    const walkA=walkWidth(q,side,0),walkB=walkWidth(q,side,1)
    const walk=t=>walkA+(walkB-walkA)*t
    // Close the edge even where the sidewalk stops. The gap below an elevated
    // deck remains open and the reserve clips the wall at any lower road.
    skirt(point(0,side),point(1,side),q.bridge?0x797470:0x9e958a)
    const start = point(0,side,side*.08), end = point(1,side,side*.08)
    const spans = clearIntervals(start,end,others,q.fast?.34:.17)
    for (const [from,to] of spans) {
      if ((to-from)*len<.065)continue
      const edge = (left,right,low,high,color) => {
        exposed.face(point(from,side,left*side,low),point(from,side,right*side,high),
          point(to,side,right*side,high),point(to,side,left*side,low),color)
      }
      if(q.fast || q.tunnel) {
        band(from,to,side,-.36*side,-.22*side,.026,.026,0xefefdd)
        if(q.tunnel) continue
        if ((to-from)*len<.48) continue
        // Concrete toe, steel rail, top return and small retroreflectors.
        edge(.04,.13,-.82,.29,0xa29d94)
        edge(.04,.07,.29,.59,0x897f74)
        edge(.02,.13,.59,.78,0xabb2b9)
        edge(.13,.04,.78,.89,0xc3c8c9)
        edge(.04,.21,.89,.89,0xe4e0ce)
        for(let d=Math.ceil((q.s+from*len)/4)*4-q.s;d<to*len;d+=4) {
          exposed.prop(...point(d/len,side,side*.17,.49),.14,.91,.16,0x756f68,q.yaw)
          if(Math.round(d+q.s)%16===0)
            exposed.prop(...point(d/len,side,side*.025,.72),.04,.105,.23,side<0?0xff9949:0xe9f3ea,q.yaw)
        }
        continue
      }
      if(Math.max(walkA,walkB)<.2) {
        if (q.bridge) edge(0,.14,-.83,1.04,0xb7b4ab)
        continue
      }
      const kerb = t => point(t,side,side*.17,.128)
      const outside = t => point(t,side,side*Math.max(.2,walk(t)),.108)
      const origin = (q.s%3.2)/3.2
      const u=origin+len*from/3.2,v=origin+len*to/3.2
      // Stone curb and channel cast a narrow contact shadow around the block.
      band(from,to,side,-.16*side,0,.009,.009,0x48474a)
      edge(0,.016,-.17,.13,0xa39a8b)
      edge(.016,.17,.13,.13,0xe1d8c6)
      const A=outside(from),B=outside(to)
      exposed.face(kerb(from),A,B,kerb(to),0xc9c1b5,batch.slabs,1,1,
        [u,0,u,(walk(from)-.17)/3.2,v,(walk(to)-.17)/3.2,v,0])
      skirt(A,B,0xaaa18f)
      for (const t of [from,to]) {
        const n=t===0?a:t===1?b:null
        if (n?.nx!==undefined && !n.cap)continue
        skirt(point(t,side,0,.126),outside(t),0xaaa18f)
      }
      for(let d=Math.ceil((q.s+from*len+.25)/28)*28-q.s;d<to*len-.25;d+=28){
        const t=d/len
        if(walk(t)<.66)continue
        // Flush cast-iron storm grate.
        exposed.prop(...point(t,side,.39*side,.129),.35,.02,.46,0x665f58,q.yaw)
        for(let i=-2;i<=2;i++)
          exposed.prop(...point(t+i*.074/len,side,.39*side,.143),.27,.011,.035,0x312f30,q.yaw)
      }
      if (q.bridge) {
        const rail=(t,y)=>point(t,side,side*(walk(t)-.08),y)
        exposed.face(rail(from,.07),rail(to,.07),rail(to,.33),rail(from,.33),0xada595)
        for (const y of [.53,1.09]) {
          exposed.face(rail(from,y),rail(to,y),rail(to,y+.085),rail(from,y+.085),0x4b6061)
        }
        for(let d=Math.ceil((q.s+from*len)/1.95)*1.95-q.s;d<to*len;d+=1.95) {
          exposed.prop(...rail(d/len,.65),.09,1.06,.12,0x556b6b,q.yaw)
        }
      }
    }
  }
}
