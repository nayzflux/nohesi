import { nearest, nearbySegments, width as roadWidth } from './road.js'
import { landHeight, ground, walkHeight, terrain } from './terrain.js'
import { pathProfiles } from './path-profiles.js'
import { reserve } from './clearance.js'
import { size } from './lyon.js'
import { lanes, pavements, shapes } from './pavement.js'
import { sample, surfaceY, kerb, frame } from './surface.js'
import { slices, convexParts, clip } from './polygons.js'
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

// A vertex a few millimetres across a kerb can sit metres above its
// neighbour. Intersect each ribbon with its support in plan, then lift each
// piece on that support alone. No face can stretch from one level to another.
function drape(outline, box, emit, limit) {
  const planes=outline.map(([x,z],i)=>{
    const [u,v]=outline[(i+1)%outline.length]
    return [x,z,z-v,u-x]
  })
  function triangle(a,b,c) {
    const x=b[0]-a[0], y=b[1]-a[1], z=b[2]-a[2]
    const X=c[0]-a[0], Y=c[1]-a[1], Z=c[2]-a[2]
    const det=x*Z-z*X
    if (Math.abs(det)<1e-5) return
    if ((y*Z-z*Y)**2+(x*Y-y*X)**2>(limit*det)**2) return
    // Clip only the inside half, interpolating the full 3D terrain edge.
    // These are already triangles, so no road lookup or resampling at cuts.
    let part=det>0?[a,b,c]:[a,c,b]
    for (const [u,v,nx,nz] of planes) {
      let prev=part[part.length-1], d=(prev[0]-u)*nx+(prev[2]-v)*nz
      const keep=[]
      for (const p of part) {
        const e=(p[0]-u)*nx+(p[2]-v)*nz
        if ((d>0&&e<0)||(d<0&&e>0)) {
          const t=d/(d-e)
          keep.push([mix(prev[0],p[0],t),mix(prev[1],p[1],t),mix(prev[2],p[2],t)])
        }
        if (e>=0)keep.push(p)
        d=e
        prev=p
      }
      if (keep.length<3)return
      part=keep
    }
    emit(part)
  }
  const [l,r,t,b]=box
  for(let i=Math.floor(l/size);i<=Math.floor(r/size);i++) {
    for(let j=Math.floor(t/size);j<=Math.floor(b/size);j++) {
      const tile=terrain(i*size,j*size)
      if(!tile)continue
      // At the outer streaming limit an adjacent tile may have no street
      // pack yet. Only ask for its cheap base relief, not a blocking remesh.
      if(!tile.tin)landHeight(tile.x0,tile.z0,false)
      const {h,openings,stride}=tile.tin
      const count=size/stride, n=count+1
      const first=Math.max(0,Math.floor((l-tile.x0)/stride))
      const last=Math.min(count-1,Math.floor((r-tile.x0)/stride))
      const top=Math.max(0,Math.floor((t-tile.z0)/stride))
      const end=Math.min(count-1,Math.floor((b-tile.z0)/stride))
      for(let v=top;v<=end;v++)for(let u=first;u<=last;u++){
        const k=v*n+u
        if(openings?.has(k))continue
        const cuts=tile.borders?.get(k)
        if(cuts){
          for(let m=0;m<cuts.length;m+=3)triangle(cuts[m],cuts[m+1],cuts[m+2])
          continue
        }
        const x=tile.x0+u*stride, z=tile.z0+v*stride
        const a=[x,h[k],z],c=[x+stride,h[k+n+1],z+stride]
        triangle(a,[x+stride,h[k+1],z],c)
        triangle(a,c,[x,h[k+n],z+stride])
      }
    }
  }
}

function lay(batch, a, b, half, kind, plain, travel, length, cache) {
  const outlines=convexParts([[a.x-a.nx*half,a.z-a.nz*half],[b.x-b.nx*half,b.z-b.nz*half],
    [b.x+b.nx*half,b.z+b.nz*half],[a.x+a.nx*half,a.z+a.nz*half]])
  const dx=(b.x-a.x)/length, dz=(b.z-a.z)/length
  const mx=(a.x+b.x)/2, mz=(a.z+b.z)/2
  const roads=nearbySegments(mx,mz,half*1.45+length/2+12)
  const possible=roads.filter(q=>{
    const reach=half*1.45+length/2+Math.max(q.width,q.a.half??0,q.b.half??0)+.1
    return Math.abs((mx-q.a.x)*q.dz-(mz-q.a.z)*q.dx)<reach
  })
  const clear=possible.length?reserve(batch,{roads:possible,margin:.035,bottom:.18,top:4.15,tunnelTop:6.05}):batch
  const period=kind==='rail'?1.68:kind==='cycle'?4:3
  const limit=plain?.78:kind==='cycle'?.46:.34
  function emit(piece, road=false) {
    const material=plain?decal:ribbon(road&&kind==='tram'?'groove':kind)
    const points=[],uv=[]
    for(const [x,y,z] of piece) {
      points.push([x,y+.014,z])
      if (plain) continue
      const across=(z-a.z)*dx-(x-a.x)*dz
      // Both sides of a mitred joint use the same texture phase.
      const along=(x-a.x)*a.nz-(z-a.z)*a.nx
      const left=(b.x-x)*b.nz-(b.z-z)*b.nx
      const t=along+left>.00001?along/(along+left):0
      uv.push([.5+across/(2*half),(travel+t*length)/period])
    }
    for(let i=1;i+1<points.length;i++){
      const p=points[0], r=points[i+1], s=points[i]
      const x=r[0]-p[0], y=r[1]-p[1], z=r[2]-p[2]
      const X=s[0]-p[0], Y=s[1]-p[1], Z=s[2]-p[2]
      const det=x*Z-z*X
      // Paint never wraps down a cut bank, a kerb, or a retaining wall.
      if(Math.abs(det)<1e-5 || (y*Z-z*Y)**2+(x*Y-y*X)**2>(limit*det)**2)continue
      clear.face(p,r,s,null,plain||0xffffff,material,1,1,plain?undefined:[...uv[0],...uv[i+1],...uv[i]])
    }
  }
  for(const outline of outlines) {
    const xs=outline.map(p=>p[0]), zs=outline.map(p=>p[1])
    const box=[Math.min(...xs),Math.max(...xs),Math.min(...zs),Math.max(...zs)]
    drape(outline,box,emit,limit)
    // An ordinary footway is already represented by the sidewalk or
    // pedestrian crossing. Only rails and cycle paint continue across it.
    if(plain)continue
    const level=ground(mx,mz)
    for(const q of roads) {
      if(q.bridge||q.tunnel||Math.abs(sample(q,mx,mz).y-level)>2.1)continue
      const {lane,walk}=shapes(q)
      const near=({box:[l,r,t,b]})=>r>=box[0]&&l<=box[1]&&b>=box[2]&&t<=box[3]
      if(!lane.some(near)&&!walk.some(near))continue
      let surface=cache.get(q)
      if(!surface) {
        surface=[lanes(q),pavements(q)]
        cache.set(q,surface)
      }
      for(const parts of surface)for(const {p,shape} of parts) {
        const part=clip(outline,p)
        if(!part)continue
        const road=parts===surface[0]
        const height=(x,z)=>{
          const y=surfaceY(q,x,z)
          if(road)return y
          const s=sample(q,x,z), w=frame(q).walk[shape.side]
          const fall=Math.max(0,Math.abs(s.c)-s.half)/Math.max(.2,mix(w[0],w[1],s.t))
          return y+kerb-.022*Math.min(1,fall)
        }
        for(const strip of slices(part,a.x,a.z,dx,dz,2))emit(strip.map(([x,z])=>[x,height(x,z),z]),road)
      }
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
  const cache=new Map()
  for (const [kind,w,bridge,points,levels] of pathProfiles(tile)) {
    // The survey line follows the old bank above the cut at Gailleton.
    // Its exposed end would duplicate the new roadside retaining wall.
    const p=kind==='retaining_wall' && tile.key===-1996 && points[0]===-2240 && points[1]===10244
      ? points.slice(0,8) : points
    const rail=kind==='rail'||kind==='tram'
    const bank=kind==='bankCycle'||kind==='bankWalk'
    const cycle=kind==='cycleway'||kind==='bankCycle'
    const stairs=kind==='steps'
    const wall=kind==='retaining_wall'||kind==='quay'
    const width=w/10 || (rail?2.75:cycle?2.7:kind==='pedestrian'||bank?4:stairs?2.45:1.75)
    const half=width/2
    const line=controls(p,levels,wall?1.6:stairs?3.2:rail||bank?4:5.5)
    let prev,travel=0
    // Anything that simply lies on the ground follows it facet by facet.
    const flat=!bridge && !levels && !bank && !stairs && !wall
    if(flat){
      const sort=kind==='rail'?'rail':kind==='tram'?'tram':cycle?'cycle':null
      const plain=sort?0:0xd9ccb7
      for(let i=1;i<line.length;i++){
        if(++done%10===0)yield
        const a=line[i-1],b=line[i]
        const length=Math.hypot(b.x-a.x,b.z-a.z)
        if(length<.05)continue
        lay(batch,a,b,half,sort,plain,travel,length,cache)
        travel+=length
      }
      continue
    }
    for(const node of line) {
      if(++done%10===0)yield
      const {x,z,nx,nz}=node
      const natural=ground(x,z)
      let y=levels?node.y:rail?trackHeight(x,z):walkHeight(x,z,natural)
      if(!bridge && bank) y=Math.max(162.85,natural)
      if(wall) {
        const low=landHeight(x,z)
        const left=landHeight(x-nx*.45,z-nz*.45)
        const right=landHeight(x+nx*.45,z+nz*.45)
        node.foot=Math.min(low,left,right)-.55
        y=Math.min(natural,Math.max(low,left,right)+.85)
      }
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
      const clear=roads.length?reserve(batch,{roads,margin:.1,bottom:rail?.045:-.32,top:4.15,tunnelTop:6.05}):batch
      const A=(u,h)=>routePoint(prev,u,h),B=(u,h)=>routePoint(node,u,h)
      const pt=(t,u,h)=>A(u,h).map((v,k)=>mix(v,B(u,h)[k],t))
      function band(l,r,low,high,tint) {
        clear.face(A(l,low),A(r,high),B(r,high),B(l,low),tint)
      }
      // On Galliéni the two tracks, cycleway and footpath share one
      // concrete deck. The vector survey only gives separate centrelines.
      // Extend the south rail's substructure under the neighbouring strips,
      // including across the map tile seam over the motorway.
      const gallieni=bridge && midX>=-269 && midX<-16 &&
        Math.abs(midZ-992-(midX+240)*.455)<11 && Math.abs(dx)>.75*length
      if(gallieni && kind==='tram' && dx>0){
        // One normal through all survey cuts prevents triangular cracks
        // between independently sampled track segments.
        const slab=(point,u,h)=>[point.x-.414*u,point.y+h,point.z+.91*u]
        const side=(a,b,h,k,ink)=>clear.face(slab(prev,a,h),slab(prev,b,k),slab(node,b,k),slab(node,a,h),ink)
        const left=-8.55,right=1.65
        side(left,right,-.24,-.24,0x928977)
        side(left,right,-.55,-.55,0x72695f)
        for(const u of [left,right])side(u,u,-.55,-.24,0x998e7f)
      }
      if(wall){
        // The exposed side of a retaining wall follows the excavation.
        // A fixed two-metre drop used to leave a strip floating on a slope.
        for(const u of [-.11,.11]){
          clear.face(A(u,prev.foot-prev.y),B(u,node.foot-node.y),B(u,.23),A(u,.23),0x958778)
          band(u,u,.23,.31,0xb7a990)
        }
        band(-.11,.11,.31,.31,0xd4c4a8)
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
        // Only the two outside edges and the separation between
        // tramway and cycleway carry a safety railing.
        if(gallieni && (cycle || kind==='tram' && side<0 ||
           kind==='footway' && side*dx>0))continue
        const u=(half-.075)*side
        const adjacent=pt(.5,u+side*.84,0)
        if(!bridge && !stairs && (cycle||adjacent[1]-ground(adjacent[0],adjacent[2])<.76))continue
        // Box-section rails remain visible edge-on and from above. The
        // warm crown on the bronze handrail catches the low afternoon sun.
        for(const y of stairs?[.52,.98]:[.4,.74,1.055]) {
          const r=y>.9?.041:.024
          for(const d of [u-r,u+r])band(d,d,y-r,y+r,0x435355)
          band(u-r,u+r,y+r,y+r,stairs&&y>.9?0xaf8861:0x849292)
        }
        for(let d=Math.ceil(travel/2.1)*2.1-travel;d<length;d+=2.1){
          clear.prop(...pt(d/length,u,.49),.079,1.2,.079,0x54676b,yaw)
          clear.prop(...pt(d/length,u,.058),.16,.11,.16,0x39464a,yaw)
        }
      }
      travel+=length
      prev=node
    }
  }
}
