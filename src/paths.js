import { cycleStyle, cycleClearance } from './cycle-survey.js'
import { cyclePaintSteps, cyclePeriod, cycleMaterial, cycleU } from './cycle-markings.js'
import { walkClearance, walkNear } from './walk-openings.js'
import { walkSurvey } from './walk-survey.js'
import { pavingMaterial, stoneSpan } from './setts.js'
import { quatreVentsPath } from './fourviere.js'
import { isGardenPath } from './gardens.js'
import { isLugdunumPath } from './lugdunum.js'
import { nearest, nearbySegments, width as roadWidth } from './road.js'
import { landHeight, ground, walkHeight, terrain } from './terrain.js'
import { isRhonePoolPath } from './rhone-pool.js'
import { pathProfiles, pathMeasurement } from './path-profiles.js'
import { bankSample } from './quays.js'
import { retains } from './retaining-backs.js'
import { reserve } from './clearance.js'
import { size } from './lyon.js'
import { lanes, pavements, shapes } from './pavement.js'
import { sample, surfaceY, kerb, frame, roadAt } from './surface.js'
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

// Walks cut into a steep stone bank must have a tread, not disconnected
// paint on whichever terrain triangles happen to meet the slope cutoff.
// Both ways into a joint use the same height at its centre and cheek.
function quayWalk(a,b,half,batch,roads) {
  const measured=n=>(bankSample(Math.round(n.x/2)*2,Math.round(n.z/2)*2)>>>14)===3
  if(!(measured(a)&&measured(b)))return false
  const end=n=>{
    const edge=d=>{
      const x=n.x+n.nx*d,z=n.z+n.nz*d
      return [x,landHeight(x,z,false),z]
    }
    const middle=edge(0)[1]
    const left=edge(-half),right=edge(half)
    const y=Math.max(left[1],right[1],middle)+.045
    return {left,right,y,rise:Math.abs(left[1]-right[1])}
  }
  const start=end(a),finish=end(b)
  if(Math.max(start.rise,finish.rise)<.18 || Math.max(start.rise,finish.rise)>2.35 ||
      Math.abs(start.y-finish.y)>.27*Math.hypot(a.x-b.x,a.z-b.z))return false
  const out=roads.length?reserve(batch,{roads,margin:.1,bottom:-.32,top:4.15,tunnelTop:6.05}):batch
  const at=(p,h)=>[p[0],h,p[2]]
  const base=(p,h)=>at(p,Math.min(h-.12,p[1]-.28))
  // The uphill edge can cross several terrain facets in one path segment.
  // Fit intermediate cross sections too, or the hillside pierces the walk.
  let al=at(start.left,start.y),ar=at(start.right,start.y)
  let l=base(start.left,start.y),r=base(start.right,start.y)
  out.face(al,ar,r,l,0xa29580)
  const count=Math.ceil(Math.hypot(a.x-b.x,a.z-b.z)/.7)
  for(let i=1;i<=count;i++){
    const t=i/count
    const row=i===count?finish:end({x:mix(a.x,b.x,t),z:mix(a.z,b.z,t),
      nx:mix(a.nx,b.nx,t),nz:mix(a.nz,b.nz,t)})
    const y=Math.max(mix(start.y,finish.y,t),row.y)
    const bl=at(row.left,y),br=at(row.right,y)
    const L=base(row.left,y),R=base(row.right,y)
    out.face(al,ar,br,bl,0xc9bea8)
    out.face(al,bl,L,l,0xa29580)
    out.face(ar,br,R,r,0xa29580)
    al=bl;ar=br;l=L;r=R
  }
  out.face(al,ar,r,l,0xa29580)
  return true
}

function lay(batch, a, b, half, kind, plain, travel, length, cache, surface, style='plain') {
  const ha=a.half??half,hb=b.half??half
  half=Math.max(ha,hb)
  const outlines=convexParts([[a.x-a.nx*ha,a.z-a.nz*ha],[b.x-b.nx*hb,b.z-b.nz*hb],
    [b.x+b.nx*hb,b.z+b.nz*hb],[a.x+a.nx*ha,a.z+a.nz*ha]])
  const stone=plain&&pavingMaterial(surface)
  const dx=(b.x-a.x)/length, dz=(b.z-a.z)/length
  const mx=(a.x+b.x)/2, mz=(a.z+b.z)/2
  const roads=nearbySegments(mx,mz,half*1.45+length/2+12)
  const possible=roads.filter(q=>{
    const reach=half*1.45+length/2+Math.max(q.width,q.a.half??0,q.b.half??0)+.1
    return Math.abs((mx-q.a.x)*q.dz-(mz-q.a.z)*q.dx)<reach
  })
  if(plain && half<=1.8 && quayWalk(a,b,half,batch,possible))return
  const clear=possible.length?reserve(batch,{roads:possible,margin:.035,bottom:kind==='cycle'?-.42:.18,top:4.15,tunnelTop:6.05}):batch
  const period=kind==='rail'?1.68:kind==='cycle'?cyclePeriod:3
  const limit=plain?.78:kind==='cycle'?.46:.34
  function emit(piece, road=false) {
    const material=kind==='cycle'?cycleMaterial:stone|| (plain?decal:ribbon(road&&kind==='tram'?'groove':kind))
    const points=[],uv=[]
    for(const [x,y,z] of piece) {
      // Parallel OSM footways and bike tracks often share part of their
      // widths. Give cycle paint priority over the walking surface, even
      // when both decals originate from the exact same terrain triangle.
      points.push([x,y+(plain?.007:kind==='cycle'?.021:.014),z])
      if(stone)uv.push([x/stoneSpan,z/stoneSpan])
      if (plain) continue
      const across=(z-a.z)*dx-(x-a.x)*dz
      // Both sides of a mitred joint use the same texture phase.
      const along=(x-a.x)*a.nz-(z-a.z)*a.nx
      const left=(b.x-x)*b.nz-(b.z-z)*b.nx
      const t=along+left>.00001?along/(along+left):0
      const u=.5+across/(2*half)
      uv.push([kind==='cycle'?cycleU(style,u):u,(travel+t*length)/period])
    }
    for(let i=1;i+1<points.length;i++){
      const p=points[0], r=points[i+1], s=points[i]
      const x=r[0]-p[0], y=r[1]-p[1], z=r[2]-p[2]
      const X=s[0]-p[0], Y=s[1]-p[1], Z=s[2]-p[2]
      const det=x*Z-z*X
      // Paint never wraps down a cut bank, a kerb, or a retaining wall.
      if(Math.abs(det)<1e-5 || (y*Z-z*Y)**2+(x*Y-y*X)**2>(limit*det)**2)continue
      clear.face(p,r,s,null,stone?0xffffff:plain||0xffffff,material,1,1,plain&&!stone?undefined:[...uv[0],...uv[i+1],...uv[i]])
    }
  }
  for(const outline of outlines) {
    const xs=outline.map(p=>p[0]), zs=outline.map(p=>p[1])
    const box=[Math.min(...xs),Math.max(...xs),Math.min(...zs),Math.max(...zs)]
    drape(outline,box,emit,limit)
    // An ordinary footway is already represented by the sidewalk or
    // pedestrian crossing. Keep cycle surfacing off the carriageway and its stripes.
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
        if(kind==='cycle' && parts===surface[0])continue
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

function controls(points,levels,spacing,widths) {
  const line=[]
  for(let i=0;i<points.length-2;i+=2){
    const x=points[i]/10,z=points[i+1]/10
    const dx=points[i+2]/10-x,dz=points[i+3]/10-z
    const len=Math.hypot(dx,dz)
    if(len<.05)continue
    const n=Math.max(1,Math.ceil(len/spacing))
    for(let j=0;j<n;j++){
      const t=j/n
      line.push({x:x+dx*t,z:z+dz*t,dx:dx/len,dz:dz/len,
        half:widths?mix(widths[i/2],widths[i/2+1],t)/2:undefined,
        y:levels && mix(levels[i/2],levels[i/2+1],t)/10})
    }
  }
  if(!line.length)return []
  line.push({...line.at(-1),x:points.at(-2)/10,z:points.at(-1)/10,y:levels?levels.at(-1)/10:undefined,half:widths?widths.at(-1)/2:undefined})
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

// Most PCRS step edges carry only XY. Anchor them to the surface used by
// the walking paths. A measured descent to another floor (metro, parking)
// must never pull a surface path below the street.
export function stairProfile(data, stairs, trimmed=true) {
  const [x,z,X,Z]=data.points.map(dm=>dm/10)
  const length=Math.hypot(X-x,Z-z)
  if(length<.055)return
  let a=walkHeight(x,z,undefined,trimmed), b=walkHeight(X,Z,undefined,trimmed)
  if(data.levels.length){
    const [lo,hi]=data.levels.map(cm=>cm/100)
    if(!data.laser && (Math.abs(lo-a)>1.2 || Math.abs(hi-b)>1.2))return
    a=lo
    b=hi
  }
  const grade=Math.abs(b-a)/length
  if(!stairs && !data.landing && (grade<.018 || grade>.16))return
  if(grade>.81)return
  const measured=stairs && data.cuts.length>0
  const positions=measured?[0,...data.cuts.map(cm=>cm/100),length]:[0,length]
  const rise=[0]
  for(let i=1;i<positions.length;i++){
    const d=positions[i]-positions[i-1]
    // Wide gaps in a regular flight are level landings.
    rise.push(rise.at(-1)+(d<.72?1:0))
  }
  const count=rise.at(-1)
  const regular=measured && count>0 && Math.abs(b-a)<.285*count
  const coordinates=[], heights=[]
  for(const [i,t] of positions.entries()){
    const u=t/length
    const px=mix(x,X,u),pz=mix(z,Z,u)
    const y=mix(a,b,regular?rise[i]/count:u)
    coordinates.push(10*px,10*pz)
    heights.push(10*y)
  }
  const line=controls(coordinates,heights,measured?4:2)
  if(data.laser)return {line,width:data.width,regular,laser:true,landing:data.landing}
  // The river bank can rise faster than the endpoint chord. Solve an
  // ascending sequence on the playable ground, keeping the landings level.
  // Reject incompatible profiles instead of lifting a flight over a tunnel.
  if(a>b)line.reverse()
  for(let i=0;i<line.length;i++){
    const n=line[i]
    n.floor=landHeight(n.x,n.z,trimmed)
    n.y=Math.max(n.floor,n.y,line[i-1]?.y??-Infinity)
  }
  for(let i=line.length-2;i>=0;i--){
    const n=line[i],next=line[i+1]
    const d=Math.hypot(n.x-next.x,n.z-next.z)
    const rise=regular?(d<.72?.26:0):d*(stairs?.8:.16)
    n.y=Math.max(n.y,next.y-rise)
  }
  if(a>b)line.reverse()
  if(Math.abs(line[0].y-a)>.7 || Math.abs(line.at(-1).y-b)>.7 ||
      line.some(n=>n.y-n.floor>1.45))return
  return {line,width:data.width,regular}
}

// Resolve the flight once, against ground BEFORE the stair excavation.
// Both sides of a tile boundary must see the same tread heights.
const flights=new WeakMap()
export function stairFlight(path){
  if(flights.has(path))return flights.get(path)
  const [,w,,points,,,survey]=path
  let flight=survey&&stairProfile(pathMeasurement(path)??survey,true,false)
  if(!flight){
    const line=controls(points,null,3.2)
    for(const node of line)node.y=walkHeight(node.x,node.z,undefined,false)
    flight={line,width:w/10||2.45,regular:false}
  }
  flights.set(path,flight)
  return flight
}

// Shared profile for surveyed pedestrian links. Width and altitude vary
// independently at every PCRS station, so the two sides can meet a kerb
// without changing the grade of the adjacent lane.
const measured=new WeakMap()
export function observedWalk(tile,path){
  if(tile?.key===undefined)return
  if(measured.has(path))return measured.get(path)
  const survey=walkSurvey(tile,path)
  const profile=pathMeasurement(path)
  let result
  if(survey){
    const line=controls(survey.points,survey.levels,4,survey.widths)
    if(line.length>=2){
      if(survey.levels){
        // A DTM fitted to the footpath may differ by one kerb from the
        // actual triangulation of the pavement. Join at the outside edge and taper
        // the residual, without changing an overpass or moving a landing.
        for(const [start,dir] of [[0,1],[line.length-1,-1]]){
          const p=line[start],road=roadAt(p.x,p.z,p.y,.41,.41)
          if(!road||road.q.bridge||road.q.tunnel)continue
          const delta=road.y-p.y-.011
          let d=0
          for(let i=start;line[i]&&d<3.8;i+=dir){
            const a=line[i],b=line[i+dir]
            a.y+=delta*(1-d/3.8)
            if(!b)break
            d+=Math.hypot(a.x-b.x,a.z-b.z)
          }
        }
        line[0].start=true
        line.at(-1).end=true
      }
      result={...survey,line}
    }
  }else if(profile?.laser){
    const flight=path[0]==='steps'?stairFlight(path):stairProfile(profile,false,false)
    if(flight)result={...flight,levels:profile.levels,stairs:path[0]==='steps'}
  }
  measured.set(path,result)
  return result
}

export function walkSides(a,b,width) {
  function edge(p,d){
    const u=d*(p.half??width*.5)
    return [p.x+p.nx*u,p.y,p.z+p.nz*u]
  }
  return [edge(a,-1),edge(a,1),edge(b,1),edge(b,-1)]
}

function surveyedRun(A,B,walk,clear) {
  const [a,b,c,d]=walkSides(A,B,walk.width)
  const stone=pavingMaterial(walk.surface)
  const tint=stone?0xffffff:walk.surface==='asphalt'?0x77777b:0xcabda6
  const uv=stone?[a,b,c,d].flatMap(p=>[p[0]/stoneSpan,p[2]/stoneSpan]):undefined
  clear.face(a,b,c,d,tint,stone||undefined,1,1,uv)
  const sides=[[a,d],[b,c]]
  if(A.start||walk.landing)sides.push([a,b])
  if(B.end||walk.landing)sides.push([c,d])
  for(const [p,q] of sides){
    const support=v=>[v[0],Math.max(v[1]-4.9,Math.min(v[1]-.055,landHeight(v[0],v[2])-.08)),v[2]]
    const middle=mix(p[1],q[1],.5)-landHeight((p[0]+q[0])*.5,(p[2]+q[2])*.5)
    const P=support(p),Q=support(q)
    if(middle>.05){
      P[1]=Math.min(P[1],p[1]-Math.min(middle+.08,4.9))
      Q[1]=Math.min(Q[1],q[1]-Math.min(middle+.08,4.9))
    }
    clear.face(p,q,Q,P,0x9d9385)
  }
}

export function paths(tile,batch) {
  for(const step of pathSteps(tile,batch));
}

export function* pathSteps(tile,batch) {
  let done=0
  const cache=new Map()
  const strips=cycleClearance(tile,batch)
  for (const path of pathProfiles(tile)) {
    const [kind,w,bridge,points,levels,deck,survey]=path
    if(isRhonePoolPath(kind,points)||quatreVentsPath(bridge,kind,points))continue
    if(isLugdunumPath(kind,points)||isGardenPath(kind,points))continue
    const rail=kind==='rail'||kind==='tram'
    const bank=kind==='bankCycle'||kind==='bankWalk'
    const cycle=kind==='cycleway'||kind==='bankCycle'
    const stairs=kind==='steps'
    const wall=kind==='retaining_wall'||kind==='quay'
    const observed=observedWalk(tile,path)
    const flight=stairs&&!bridge&&!levels?stairFlight(path):null
    const fitted=flight??(observed?.levels?observed:survey&&stairProfile(survey,stairs))
    const width=observed?.width || fitted?.width || w/10 || (rail?2.75:cycle?2.7:kind==='pedestrian'||bank?4:stairs?2.45:1.75)
    const half=width/2
    const line=observed?observed.line.map(p=>({...p})):flight?flight.line.map(p=>({...p})):fitted?.line??controls(points,levels,wall?1.6:stairs?3.2:rail||bank?4:5.5)
    let prev,travel=0
    // Anything that simply lies on the ground follows it facet by facet.
    const flat=!bridge && !levels && !bank && !stairs && !wall && !fitted
    if(flat){
      const sort=kind==='rail'?'rail':kind==='tram'?'tram':cycle?'cycle':null
      const style=cycleStyle(tile,path)
      const plain=sort?0:observed?.surface==='asphalt'?0x77777b:0xd9ccb7
      for(let i=1;i<line.length;i++){
        if(++done%10===0)yield
        const a=line[i-1],b=line[i]
        const length=Math.hypot(b.x-a.x,b.z-a.z)
        if(length<.05)continue
        lay(cycle?strips:batch,a,b,half,sort,plain,travel,length,cache,observed?.surface,style)
        if(style==='walk')lay(strips,a,b,half,'cycle',0,travel,length,cache,null,style)
        travel+=length
      }
      continue
    }
    for(const node of line) {
      if(++done%10===0)yield
      const {x,z,nx,nz}=node
      const natural=ground(x,z)
      let y=levels||fitted?node.y:rail?trackHeight(x,z):walkHeight(x,z,natural)
      if(!bridge && bank) y=Math.max(162.85,natural)
      if(wall) {
        const low=landHeight(x,z)
        const left=landHeight(x-nx*.45,z-nz*.45)
        const right=landHeight(x+nx*.45,z+nz*.45)
        node.foot=Math.min(low,left,right)-.55
        node.relief=Math.abs(left-right)
        y=Math.min(natural,Math.max(low,left,right)+.85)
      }
      node.y=y+(bridge?.045:rail?0:bank?.069:.026)
      node.slope=0
      if(!rail && !stairs && !bridge && !wall && !fitted) {
        const a=landHeight(x-nx*half,z-nz*half),b=landHeight(x+nx*half,z+nz*half)
        node.slope=clamp((b-a)/width,.034)
      }
      if(!prev){prev=node;continue}
      const dx=x-prev.x,dz=z-prev.z
      const length=Math.hypot(dx,dz)
      if (length<.05){prev=node;continue}
      const yaw=Math.atan2(dx,-dz)
      const midX=x-dx/2, midZ=z-dz/2
      const roads=nearbySegments(midX,midZ,Math.max(half,deck?.[3]??0,prev.half??0,node.half??0)+length/2+12)
      let clear=roads.length?reserve(batch,{roads,margin:.1,bottom:rail?.045:-.32,top:4.15,tunnelTop:6.05}):batch
      if(wall)clear=walkClearance(clear,walkNear(midX,midZ,length/2+1),.01,.012,9)
      const A=(u,h)=>routePoint(prev,u,h),B=(u,h)=>routePoint(node,u,h)
      const pt=(t,u,h)=>A(u,h).map((v,k)=>mix(v,B(u,h)[k],t))
      function band(l,r,low,high,tint) {
        clear.face(A(l,low),A(r,high),B(r,high),B(l,low),tint)
      }
      // One shared normal and width across all joined survey ways. The
      // outer track alone carries the slab, even at a tile boundary.
      if(deck?.length===4){
        const [,nx,nz,right]=deck
        const slab=(point,u,h)=>[point.x+nx*u,point.y+h,point.z+nz*u]
        const side=(a,b,h,k,ink)=>clear.face(slab(prev,a,h),slab(prev,b,k),slab(node,b,k),slab(node,a,h),ink)
        const left=-half-.2
        side(left,right,-.24,-.24,0x928977)
        side(left,right,-.55,-.55,0x72695f)
        for(const u of [left,right])side(u,u,-.55,-.24,0x998e7f)
      }
      if(wall){
        // Survey lines on the lip of an excavated bank can duplicate
        // the reconstructed face. Keep quays and separate upper tiers.
        if(kind==='retaining_wall'&&Math.max(node.relief,prev.relief)<.24&&
          nearbySegments(midX,midZ,23).some(q=>{
          const s=sample(q,midX,midZ)
          if(!s.inside||!retains(q,Math.sign(s.c)))return false
          const gap=Math.abs(s.c)-s.half
          return gap>0&&gap<17&&Math.abs(q.dx*dx+q.dz*dz)>.8*length&&
            Math.min(node.foot,prev.foot)<s.y+5
        })){prev=node;continue}
        // The exposed side of a retaining wall follows the excavation.
        // A fixed two-metre drop used to leave a strip floating on a slope.
        for(const u of [-.11,.11]){
          clear.face(A(u,prev.foot-prev.y),B(u,node.foot-node.y),B(u,.23),A(u,.23),0x958778)
          band(u,u,.23,.31,0xb7a990)
        }
        band(-.11,.11,.31,.31,0xd4c4a8)
      } else if(observed?.levels && !stairs){
        surveyedRun(prev,node,observed,clear)
      } else if (stairs && fitted?.regular) {
        // One horizontal tread per surveyed interval, with a darker riser
        // and a limestone nosing. Close both cheeks down to the bank.
        const up=node.y>prev.y
        const top=Math.max(node.y,prev.y)+.043
        const low=Math.min(node.y,prev.y)-.10
        const surface=(t,d,y)=>{const p=pt(t,d,0);p[1]=y;return p}
        const lip=Math.min(.042/length,.25)
        const start=up?lip:0,end=up?1:1-lip
        const stone=(a,b,tint)=>clear.face(surface(a,-half,top),surface(a,half,top),
          surface(b,half,top),surface(b,-half,top),tint)
        stone(start,end,0xbdb6a4)
        stone(up?0:end,up?start:1,0xe3d7bc)
        const face=up?0:1
        clear.face(surface(face,-half,low),surface(face,half,low),
          surface(face,half,top),surface(face,-half,top),0x9c9384)
        for(const side of [-half,half]){
          const a=surface(0,side,top),b=surface(1,side,top)
          const base=p=>Math.max(low-(fitted.laser?5.5:1.6),Math.min(low,landHeight(p[0],p[2])-.08))
          clear.face(a,b,surface(1,side,base(b)),surface(0,side,base(a)),0xa29988)
        }
      } else if (stairs) {
        const n=Math.max(1,Math.min(Math.ceil(length/.18),Math.round(Math.abs(node.y-prev.y)/.164)))
        // Use the mitred outline at both ends. Rectangular instances
        // otherwise separate in a bend. Return both cheeks to the cut bed.
        for(let i=0;i<n;i++){
          const start=i/n,end=(i+1)/n,up=node.y>prev.y
          const high=mix(prev.y,node.y,up?end:start)+.043
          const low=mix(prev.y,node.y,up?start:end)-.08
          const tread=(t,u,y)=>{const p=pt(t,u,0);p[1]=y;return p}
          const a=tread(start,-half,high),b=tread(start,half,high)
          const c=tread(end,half,high),d=tread(end,-half,high)
          clear.face(a,b,c,d,0xbdb6a4)
          const side=up?start:end
          clear.face(tread(side,-half,low),tread(side,half,low),
            tread(side,half,high),tread(side,-half,high),0x9c9384)
          for(const [l,r] of [[a,d],[b,c]]){
            const base=p=>[p[0],Math.max(low-1.6,Math.min(low,landHeight(p[0],p[2])-.08)),p[2]]
            clear.face(l,r,base(r),base(l),0x9b9385)
          }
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
      if(stairs||bridge||bank||fitted&&!observed) for(const side of [-1,1]) {
        // Only the two outside edges and the separation between
        // tramway and cycleway carry a safety railing.
        if(deck && side!==deck[0])continue
        const u=(half-.075)*side
        const adjacent=pt(.5,u+side*.84,0)
        if(!bridge && !stairs && !fitted && (cycle||adjacent[1]-ground(adjacent[0],adjacent[2])<.76))continue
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
  yield* cyclePaintSteps(tile,batch)
}
