import { nearest, nearbySegments, width as roadWidth } from './road.js'
import { landHeight, ground, walkHeight } from './terrain.js'
import { reserve } from './clearance.js'
import { groundAt } from './ground.js'
import { slices, area, reversed } from './polygons.js'
import { texture } from './graphics.js'
import { decal } from './map-mesh.js'
import * as T from 'three'

// Ribbons laid on the ground: a tramway, a cycle track, a path, a railway.
// Their paint is one small picture each, so the rails and lines can never
// part from the bed they are drawn on.
const laid = new Map()
function ribbon(kind) {
  if (laid.has(kind)) return laid.get(kind)
  const map = texture(64, 256, (ctx, w, h) => {
    const bar = (x, width, color) => {
      ctx.fillStyle = color
      ctx.fillRect(x * w, 0, width * w, h)
    }
    ctx.clearRect(0, 0, w, h)
    if (kind === 'rail') {
      bar(0, 1, '#77726a')
      ctx.fillStyle = '#5b4d40'
      for (let y = 0; y < h; y += 32) ctx.fillRect(w * .07, y + 10, w * .86, 12)
    } else if (kind === 'tram') bar(0, 1, '#7d8964')
    else if (kind === 'cycle') {
      bar(0, 1, '#a66050')
      bar(0, .03, '#f2e5c7')
      bar(.97, .03, '#f2e5c7')
      ctx.fillStyle = '#f3ebcd'
      ctx.fillRect(w * .485, 0, w * .03, h * .31)
    }
    if (kind === 'rail' || kind === 'tram' || kind === 'groove') for (const x of [.24, .76]) {
      bar(x - .031, .062, '#363c40')
      bar(x - .014, .028, '#a2a6a6')
    }
  })
  map.wrapT = T.RepeatWrapping
  const material = new T.MeshLambertMaterial({ map, vertexColors: true, side: T.DoubleSide,
    alphaTest: kind === 'groove' ? .5 : 0, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -8 })
  laid.set(kind, material)
  return material
}

const diagonal = Math.SQRT1_2

// One stretch of ribbon, cut along the facets of whatever it lies on so that
// it follows the ground exactly instead of spanning it in a straight line.
function lay(batch, a, b, half, kind, plain, travel, length) {
  let outline = [[a.x - a.nx * half, a.z - a.nz * half], [b.x - b.nx * half, b.z - b.nz * half],
    [b.x + b.nx * half, b.z + b.nz * half], [a.x + a.nx * half, a.z + a.nz * half]]
  if (area(outline) < 0) outline = reversed(outline)
  if (Math.abs(area(outline)) < 1e-4) return
  const dx = (b.x - a.x) / length, dz = (b.z - a.z) / length
  const streets = nearbySegments((a.x + b.x) / 2, (a.z + b.z) / 2, half + length / 2 + 4).length > 0
  // Where it runs: open ground only, streets and pavements only, or both.
  let open = 5
  if (streets) {
    open = 0
    for (const [x, z] of [...outline, [(a.x + b.x) / 2, (a.z + b.z) / 2]]) {
      if (groundAt(x, z, ground(x, z) + 1, .5, 2.8).land) open++
    }
    // A footpath along a street is the pavement that is already there.
    if (plain && !open) return
  }
  let pieces = [outline]
  const cut = (nx, nz, step) => {
    pieces = pieces.flatMap(p => slices(p, 0, 0, nx, nz, step))
  }
  if (open) {
    cut(1, 0, 4)
    cut(0, 1, 4)
    cut(diagonal, -diagonal, 4 * diagonal)
  }
  if (streets) pieces = pieces.flatMap(p => slices(p, a.x, a.z, dx, dz, 2))
  const period = kind === 'rail' ? 1.68 : kind === 'cycle' ? 4 : 3
  for (const piece of pieces) {
    let onRoad = false
    let paved = 0
    const top = piece.map(([x, z]) => {
      let y
      if (streets) {
        const level = ground(x, z)
        const under = groundAt(x, z, level + 1, .5, 2.8)
        y = under.y + (under.land ? .03 : .02)
        if (under.q && !under.walk) onRoad = true
        if (!under.land) paved++
      } else y = landHeight(x, z) + .03
      const along = (x - a.x) * dx + (z - a.z) * dz, across = (z - a.z) * dx - (x - a.x) * dz
      return [x, y, z, .5 + across / (2 * half), (travel + along) / period]
    })
    if (plain && paved === piece.length) continue
    // Across a carriageway a tramway keeps its rails and gives up its bed.
    const material = plain ? decal : ribbon(onRoad && kind === 'tram' ? 'groove' : kind)
    for (let i = 1; i + 1 < top.length; i++) {
      const [p, r, s] = [top[0], top[i + 1], top[i]]
      batch.face(p.slice(0, 3), r.slice(0, 3), s.slice(0, 3), null, plain || 0xffffff, material, 1, 1,
        plain ? undefined : [p[3], p[4], r[3], r[4], s[3], s[4]])
    }
  }
}

const mix=(a,b,t)=>a+(b-a)*t
const clamp=(v,b)=>Math.max(-b,Math.min(v,b))

// At a level crossing the embedded track and the tram use the same height as
// the carriageway. Beneath an elevated road, keep the lower track independent.
export function trackHeight(x,z) {
  const h=ground(x,z)
  const p=nearest(x,z,-1,14,-1,undefined,q=>!q.tunnel && Math.abs(q.a.y-h)<2.1)
  if (p && p.distance<=roadWidth(p.s)+.38) return p.y+.012
  return walkHeight(x,z,h)+.035
}

function controls(points,levels,spacing) {
  const line=[]
  for(let i=0;i<points.length-2;i+=2){
    const x=points[i]/10,z=points[i+1]/10
    const dx=points[i+2]/10-x,dz=points[i+3]/10-z
    const len=Math.hypot(dx,dz)
    if(len<.05)continue
    const n=Math.ceil(len/spacing)
    for(let j=0;j<n;j++){
      const t=j/n
      line.push({x:x+dx*t,z:z+dz*t,dx:dx/len,dz:dz/len,
        y:levels && mix(levels[i/2],levels[i/2+1],t)/10})
    }
  }
  if(!line.length)return []
  line.push({...line.at(-1),x:points.at(-2)/10,z:points.at(-1)/10,y:levels?.at(-1)/10})
  for(let i=0;i<line.length;i++){
    const a=line[Math.max(0,i-1)],b=line[i]
    const norm=Math.max(1.04,1+a.dx*b.dx+a.dz*b.dz)
    b.nx=-(a.dz+b.dz)/norm
    b.nz=(a.dx+b.dx)/norm
  }
  return line
}

function routePoint(r,d,h=0){
  return [r.x+r.nx*d,r.y+h+r.slope*d,r.z+r.nz*d]
}

export function paths(tile,batch) {
  for(const step of pathSteps(tile,batch));
}

export function* pathSteps(tile,batch) {
  let done=0
  for (const [kind,w,bridge,p,levels] of tile.paths) {
    if(done++%3===2)yield
    const rail=kind==='rail'||kind==='tram'
    const bank=kind==='bankCycle'||kind==='bankWalk'
    const cycle=kind==='cycleway'||kind==='bankCycle'
    const stairs=kind==='steps'
    const wall=kind==='retaining_wall'||kind==='quay'
    const width=w/10 || (rail?2.75:cycle?2.7:kind==='pedestrian'||bank?4:stairs?2.45:1.75)
    const half=width/2
    const line=controls(p,levels,stairs?3.2:rail||bank||wall?4:5.5)
    let prev,travel=0
    // Anything that simply lies on the ground follows it facet by facet.
    const flat=!bridge && !levels && !bank && !stairs && !wall
    if(flat){
      const sort=kind==='rail'?'rail':kind==='tram'?'tram':cycle?'cycle':null
      const plain=sort?0:0xd9ccb7
      for(let i=1;i<line.length;i++){
        const a=line[i-1],b=line[i]
        const length=Math.hypot(b.x-a.x,b.z-a.z)
        if(length<.05)continue
        lay(batch,a,b,half,sort,plain,travel,length)
        travel+=length
      }
      continue
    }
    for(const node of line) {
      const {x,z,nx,nz}=node
      const natural=ground(x,z)
      let y=levels?node.y:rail?trackHeight(x,z):walkHeight(x,z,natural)
      if(!bridge && bank) y=Math.max(162.85,natural)
      if(wall)y=natural
      node.y=y+(bridge?.045:rail?0:bank?.069:.026)
      node.slope=0
      if(!rail && !stairs && !bridge && !wall) {
        const a=landHeight(x-nx*half,z-nz*half),b=landHeight(x+nx*half,z+nz*half)
        node.slope=clamp((b-a)/width,.034)
      }
      if(!prev){prev=node;continue}
      const dx=x-prev.x,dz=z-prev.z
      const length=Math.hypot(dx,dz)
      if (length<.05){prev=node;continue}
      const yaw=Math.atan2(dx,-dz)
      const midX=x-dx/2, midZ=z-dz/2
      const roads=nearbySegments(midX,midZ,half+length/2+12)
      const clear=roads.length?reserve(batch,{roads,margin:.1,bottom:rail?.045:-.32,top:4.15}):batch
      const A=(u,h)=>routePoint(prev,u,h),B=(u,h)=>routePoint(node,u,h)
      const pt=(t,u,h)=>A(u,h).map((v,k)=>mix(v,B(u,h)[k],t))
      function band(l,r,low,high,tint) {
        clear.face(A(l,low),A(r,high),B(r,high),B(l,low),tint)
      }
      if(wall){
        band(-.09,.09,-2.1,.29,0x958778)
        band(-.09,.14,.29,.29,0xd4c4a8)
      } else if (stairs) {
        const n=Math.max(1,Math.min(Math.ceil(length/.18),Math.round(Math.abs(node.y-prev.y)/.164)))
        for(let i=0;i<n;i++){
          const t=(i+.5)/n
          const height=Math.min(.38,Math.abs(node.y-prev.y)/n)+.13
          clear.prop(...pt(t,0,.056-height/2),width,height,length/n+.025,0xbdb6a4,yaw)
        }
      } else {
        const tint=rail?(kind==='tram'?0x7d8964:0x716e67):cycle?0xa66050:bank?0xd4bd94:bridge?0xb7af9f:0xd9ccb7
        // At crossings a green tram bed gives way to asphalt. Keep only the
        // two rails, flush with the road paint, not a step or a full slab.
        if(rail) reserve(batch,{roads,margin:.04,bottom:-.42,top:4.15})
          .face(A(-half),A(half),B(half),B(-half),tint)
        else band(-half,half,0,0,tint)
        if(rail) {
          for(const d of [-.72,.72]) {
            band(d-.085,d+.085,.007,.007,0x363c40)
            band(d-.04,d+.04,.017,.017,0x929696)
          }
          if (kind==='rail')for(let d=Math.ceil(travel/.84)*.84-travel;d<length;d+=.84) {
            clear.prop(...pt(d/length,0,-.055),2.37,.11,.21,0x665747,yaw)
          }
        }
        if(bank || cycle) {
          for(const side of [-1,1]) band(half*side,(half-.082)*side,.012,.012,0xf2e5c7)
          if(cycle)for(let d=Math.ceil(travel/4)*4-travel;d<length-.24;d+=4){
            const t=d/length,r=Math.min(1,(d+1.23)/length)
            clear.face(pt(t,-.042,.016),pt(t,.042,.016),pt(r,.042,.016),pt(r,-.042,.016),0xf3ebcd)
          }
        }
        if(bridge || bank || Math.abs(node.y-prev.y)>.25){
          for(const side of [-1,1]){
            const u=side*half,a=A(u),b=B(u)
            const low=p=>bridge?p[1]-.52:Math.min(p[1]-.05,landHeight(p[0],p[2])-.27)
            clear.face(a,b,[b[0],low(b),b[2]],[a[0],low(a),a[2]],bank?0xa99177:0x998e7f)
          }
          if(bridge)band(-half,half,-.52,-.52,0x72695f)
        }
      }
      if(stairs||bridge||bank) for(const side of [-1,1]) {
        const u=(half-.075)*side
        const adjacent=pt(.5,u+side*.84,0)
        if(!bridge && !stairs && (cycle||adjacent[1]-ground(adjacent[0],adjacent[2])<.76))continue
        for(const y of [.5,1.04])band(u-.037,u+.037,y,y+.07,0x526265)
        for(let d=Math.ceil(travel/2.1)*2.1-travel;d<length;d+=2.1){
          clear.prop(...pt(d/length,u,.49),.079,1.2,.079,0x54676b,yaw)
        }
      }
      travel+=length
      prev=node
    }
  }
}
