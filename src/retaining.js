// The DEM is single-valued. In an open approach to a tunnel the lower
// sidewalk and the upper parallel road may occupy the same survey cell.
// Connect them with an upright wall shared by the renderer and collisions.
import { walkClearance, walkNear } from './walk-openings.js'
import { network, nearbySegments, roadTiles } from './road.js'
import { frame, sample, surfaceY } from './surface.js'
import { landHeight } from './terrain.js'
import { prism, reserve } from './clearance.js'
import { tileId } from './lyon.js'
import { abutmentWalls, bankWalls, retains } from './retaining-backs.js'

const approaches=new Set(), cache=new Map(),contacts=new Map()
for(const {segments} of network){
  for(let i=0;i<segments.length;i++){
    if(!segments[i].tunnel)continue
    for(const dir of [-1,1]){
      let reach=0
      for(let j=i+dir;j>=0&&j<segments.length&&reach<100;j+=dir){
        const q=segments[j]
        if(q.tunnel||q.bridge)break
        approaches.add(q)
        reach+=q.len
      }
    }
  }
}

function edge(q,side,end){
  const f=frame(q),p=end?q.b:q.a
  const walk=f.walk[side<0?0:1][end]
  const across=side*((end?f.wb:f.wa)+Math.max(.22,walk-.035))
  const x=p.x+(end?f.nbx:f.nax)*across, z=p.z+(end?f.nbz:f.naz)*across
  const y=surfaceY(q,x,z)
  let cap=-Infinity, best=Infinity
  for(const other of nearbySegments(x,z,17)){
    if(other.tunnel || other.bridge || Math.abs(q.dx*other.dx+q.dz*other.dz)<.75) continue
    const u=other.a.x-x,v=other.a.z-z
    const t=Math.max(0,Math.min(other.len,-u*other.dx-v*other.dz))
    const dx=u+t*other.dx,dz=v+t*other.dz
    if((dz*q.dx-dx*q.dz)*side<.1)continue
    const height=other.a.y+t*other.grade
    const gap=Math.hypot(dx,dz)-other.width
    if(gap>3.7 || gap>=best || height-y<.75 || height-y>7.5) continue
    best=gap
    cap=height-.05
  }
  return {x,z,y,cap}
}

export function retainingWalls(key){
  if(cache.has(key))return cache.get(key)
  const walls=[]
  cache.set(key,walls)
  for(const q of roadTiles.get(key)??[]){
    if(!approaches.has(q)) continue
    for(const side of [-1,1]){
      if(retains(q,side))continue
      const a=edge(q,side,0),b=edge(q,side,1)
      if(!Number.isFinite(a.cap+b.cap)||Math.max(a.cap-a.y,b.cap-b.y)<1.55)continue
      const dx=b.x-a.x,dz=b.z-a.z, len=Math.hypot(dx,dz)
      if(len<.1||len>q.len*1.6)continue
      const points=[[a.x,a.y-.32,a.z],[b.x,b.y-.32,b.z],[b.x,b.cap,b.z],[a.x,a.cap,a.z]]
      const roads=nearbySegments((a.x+b.x)/2,(a.z+b.z)/2,len/2+14)
      if(roads.some(other=>prism(points,other,.025,.01,4.2)))continue
      walls.push({a,b,dx:dx/len,dz:dz/len,len,side,q})
    }
  }
  abutmentWalls(key,walls)
  bankWalls(key,walls)
  // An interchange can contain hundreds of short cut panels. Index the
  // footprint once, expanded by the car's half-length and contact radius.
  for(const wall of walls) {
    const {a,b}=wall
    const left=Math.floor((Math.min(a.x,b.x)-3)/32),right=Math.floor((Math.max(a.x,b.x)+3)/32)
    const near=Math.floor((Math.min(a.z,b.z)-3)/32),far=Math.floor((Math.max(a.z,b.z)+3)/32)
    for(let i=left;i<=right;i++)for(let j=near;j<=far;j++) {
      const cell=i*10000+j
      if(!contacts.has(cell))contacts.set(cell,[])
      contacts.get(cell).push(wall)
    }
  }
  return walls
}

export function drawRetaining(key,batch){
  const clear=reserve(batch,{margin:.31,bottom:-.1,top:4.28,tunnelTop:6.1})
  for(const {a,b,q,side,abutment,bank,median} of retainingWalls(key)){
    const band=(low,high,color)=>batch.face([a.x,low(a),a.z],[b.x,low(b),b.z],
      [b.x,high(b),b.z],[a.x,high(a),a.z],color)
    if(bank) {
      // The top edge has a real width, with shared mitres around curves.
      // Never wrap trim around the artificial diagonal of a clipped face.
      const f=frame(q)
      const cross=p=>{
        const t=sample(q,p.x,p.z).t
        const nx=side*(f.nax+(f.nbx-f.nax)*t),nz=side*(f.naz+(f.nbz-f.naz)*t)
        const point=(d,y)=>[p.x+nx*d,y,p.z+nz*d]
        const lip=point(.29,p.cap),rear=point(.29,p.y)
        const run=median?1.25:3.6
        const toe=point(run,0)
        toe[1]=Math.min(p.cap-.21,landHeight(toe[0],toe[2],false)-.16)
        return [point(0,p.cap),lip,point(.29,p.cap-.18),toe,rear]
      }
      const l=cross(a),r=cross(b)
      const neck=p=>Math.max(p.y,p.cap-.16)
      const base=p=>Math.min(neck(p),p.y+2.55)
      band(p=>p.y,base,0x897e70)
      band(base,neck,0xaca394)
      band(neck,p=>p.cap,0xd1c4ae)
      clear.face(l[0],r[0],r[1],l[1],0xd1c4ae)
      clear.face(l[1],r[1],r[4],l[4],0xa69b8a)
      // Fade the earth return to the sides of each measured opening.
      const ped=walkNear((a.x+b.x)/2,(a.z+b.z)/2,Math.hypot(a.x-b.x,a.z-b.z)*.5+5)
      walkClearance(clear,ped,.08,.008,12).face(l[2],r[2],r[3],l[3],0x88965e)
      continue
    }
    if(abutment) {
      band(p=>p.y,p=>p.cap,0xaaa18f)
      continue
    }
    band(p=>p.y-.32,p=>p.y+.36,0x776e62)
    band(p=>p.y+.36,p=>p.cap-.28,0xab9d8b)
    band(p=>p.cap-.28,p=>p.cap-.2,0x786e62)
    band(p=>p.cap-.2,p=>p.cap,0xc0b19b)
  }
}

// Load the neighbouring cells before the car reaches a new tile.
export function hitRetaining(car,strike){
  const key=tileId(car.x,car.z),sin=Math.sin(car.yaw),cos=Math.cos(car.yaw)
  for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++)retainingWalls(key+i*1000+j)
  const cell=Math.floor(car.x/32)*10000+Math.floor(car.z/32)
  for(const {a,dx,dz,b,len,abutment,bank} of contacts.get(cell)??[]){
    if(Math.abs(a.x-car.x)>len+3||Math.abs(a.z-car.z)>len+3)continue
    for(const arm of [1.32,0,-1.32]){
      const x=car.x+sin*arm-a.x,z=car.z-cos*arm-a.z
      const d=Math.min(len,Math.max(0,x*dx+z*dz)),t=d/len
      // On a steep deck the front and rear probes share the chassis height
      // even though their tyres lie at different heights. Test at bumper
      // height on abutments so an uphill probe never hits its own deck.
      if(car.y+(abutment||bank ? .58 : .1)>=a.cap+(b.cap-a.cap)*t||car.y+1.3<a.y+(b.y-a.y)*t)continue
      const u=x-d*dx,v=z-d*dz,r=Math.hypot(u,v)
      if(r>=.9||r<1e-6)continue
      car.x+=u/r*(.9-r)
      car.z+=v/r*(.9-r)
      strike(u/r,v/r,arm,.1)
    }
  }
}
