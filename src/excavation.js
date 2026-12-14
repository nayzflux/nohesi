// Cut a sloping flight into the existing triangles. Each half-space is
// affine on a triangle, so the complete XY domain remains covered. The
// lower support and the two steep cheeks meet at shared vertices.
import { terrain, ground, walkHeight } from './terrain.js'
import { stairFlight, observedWalk, walkSides } from './paths.js'
import { pathProfiles } from './path-profiles.js'
import { bankSample, bankHeight, coastCells } from './quays.js'
import { nearbySegments } from './road.js'
import { clip } from './polygons.js'
import { shapes } from './pavement.js'

function halves(ring, distance, keepTies=false) {
  const values=ring.map(p=>{
    const d=distance(p)
    return Math.abs(d)<1e-8?0:d
  })
  if(keepTies && values.every(d=>d===0))return [ring,null]
  if(values.every(d=>d<=0))return [null,ring]
  if(values.every(d=>d>=0))return [ring,null]
  const above=[],below=[]
  for(let i=0,j=ring.length-1;i<ring.length;j=i++){
    const a=ring[j],b=ring[i],u=values[j],v=values[i]
    if(u*v<0){
      const f=u/(u-v)
      const p=a.map((w,k)=>w+f*(b[k]-w))
      above.push(p)
      below.push(p)
    }
    if(v>=0)above.push(b)
    if(v<=0)below.push(b)
  }
  return [above,below]
}

function append(out,ring,height){
  const point=height?p=>[p[0],height(p),p[2]]:p=>p
  const a=point(ring[0])
  for(let i=1;i+1<ring.length;i++){
    const b=point(ring[i]),c=point(ring[i+1])
    if(Math.abs((b[0]-a[0])*(c[2]-a[2])-(b[2]-a[2])*(c[0]-a[0]))>1e-9)out.push(a,b,c)
  }
}

// Take min(original, max(cutting planes)). The guard plane fades the cut
// before it reaches a higher storey: a staircase in a subway cannot flatten
// the pavement or the roofs of the tubes that cross it.
export function excavate(triangles,planes,direction=1) {
  const out=[]
  let changed=false
  for(let m=0;m<triangles.length;m+=3){
    const tri=triangles.slice(m,m+3)
    const rest=[]
    let middle=tri
    for(const plane of planes){
      const [inside,outside]=halves(middle,p=>direction*(p[1]-plane(p)))
      middle=inside
      if(!inside)break
      if(outside)rest.push(outside)
    }
    if(!middle){out.push(...tri);continue}
    changed=true
    for(const other of rest)append(out,other)
    // Two coincident supports own the same projected area only once.
    for(let i=0;i<planes.length;i++){
      const plane=planes[i]
      let side=middle
      for(let j=0;j<planes.length;j++){
        if(i===j)continue
        side=halves(side,p=>direction*(plane(p)-planes[j](p)),j>i)[0]
        if(!side)break
      }
      if(side)append(out,side,plane)
    }
  }
  return changed?out:triangles
}

// At a turn the visible treads share the bisector, not two perpendicular
// end planes. Express both ends in the local (along, cross) frame of a
// run. Limit the extension for a folded-back or degenerate survey line.
function mitre(point,dx,dz){
  if(point.nx===undefined)return 0
  const across=point.nz*dx-point.nx*dz
  if(across<.4)return 0
  const skew=(point.nx*dx+point.nz*dz)/across
  return Math.abs(skew)<1e-6?0:Math.min(1,Math.max(-1,skew))
}

export function stairPlanes(a,b,half){
  const length=Math.hypot(b.x-a.x,b.z-a.z)
  if(length<.1||Math.abs(b.y-a.y)>.9*length+.2)return
  const dx=(b.x-a.x)/length,dz=(b.z-a.z)/length
  const along=p=>(p[0]-a.x)*dx+(p[2]-a.z)*dz
  const cross=p=>(p[2]-a.z)*dx-(p[0]-a.x)*dz
  const start=mitre(a,dx,dz),end=mitre(b,dx,dz)
  // The actual tread is level across the turn. Keep even the uphill
  // corner of the inclined support below that horizontal nosing.
  const rise=Math.max(Math.abs(start),Math.abs(end))*half*Math.abs(b.y-a.y)/length
  const drop=Math.max(.135,Math.min(.75,rise+.035))
  const floor=p=>a.y+(b.y-a.y)*along(p)/length-drop
  return [floor,p=>floor(p)+8*(cross(p)-half),p=>floor(p)-8*(cross(p)+half),
    p=>floor(p)+8*(along(p)-length-end*cross(p)-.08),
    p=>floor(p)-8*(along(p)-start*cross(p)+.08),
    p=>2*p[1]-floor(p)-5.8]
}

// Use the reverse envelope on a surveyed quay terrace. The shoulder
// remains at the measured upper level even when a slip road descends
// alongside it. Only a parallel path confirmed by the DEM can claim it.
function shelfLevel(x,z){
  const u=Math.round(x/2)*2,v=Math.round(z/2)*2
  let sum=0,count=0
  for(let i=u-2;i<=u+2;i+=2)for(let j=v-2;j<=v+2;j+=2){
    const reading=bankSample(i,j)
    if(!(reading&8192))continue
    const d=(i-x)**2+(j-z)**2
    if(d>5.76)continue
    const w=1/(.4+d)
    sum+=w*bankHeight(reading)
    count+=w
  }
  if(!count)return
  const h=sum/count
  if(Math.abs(h-ground(x,z))<=1.2)return h-.025
}

function terrace(a,b,half){
  const length=Math.hypot(b.x-a.x,b.z-a.z)
  if(length<.1||Math.abs(b.y-a.y)>.23*length)return
  const dx=(b.x-a.x)/length,dz=(b.z-a.z)/length
  const point=(u,v)=>[a.x+u*dx-v*dz,a.z+u*dz+v*dx]
  // With the vertical guard below the largest possible fill is 3 m.
  // Include its full battered footprint in the lane exclusion.
  const end=.55,r=half+.42
  const outline=[point(-end,-r),point(length+end,-r),point(length+end,r),point(-end,r)]
  for(const q of nearbySegments((a.x+b.x)/2,(a.z+b.z)/2,length/2+r+14)){
    if(shapes(q).lane.some(s=>clip(s.p,outline)))return
  }
  const along=p=>(p[0]-a.x)*dx+(p[2]-a.z)*dz
  const cross=p=>(p[2]-a.z)*dx-(p[0]-a.x)*dz
  const floor=p=>a.y+(b.y-a.y)*along(p)/length
  return [floor,p=>floor(p)-8*(cross(p)-half),p=>floor(p)+8*(cross(p)+half),
    p=>floor(p)-8*(along(p)-length-.13),p=>floor(p)+8*(along(p)+.13),
    p=>2*p[1]-floor(p)+6]
}

function* terraces(points,width) {
  const line=[]
  for(let i=2;i<points.length;i+=2){
    const x=points[i-2]/10,z=points[i-1]/10
    const dx=points[i]/10-x,dz=points[i+1]/10-z
    const parts=Math.max(1,Math.ceil(Math.hypot(dx,dz)/3.6))
    for(let j=i===2?0:1;j<=parts;j++){
      const u=x+dx*j/parts,v=z+dz*j/parts
      line.push({x:u,z:v,y:shelfLevel(u,v)})
    }
  }
  const half=width/2+.065
  // An isolated missed return between two shelf measurements is common
  // beside stairs or a short break in the quay survey. Use the same slope
  // and DEM constraints as a measured run. Never extend a dead end.
  for(let i=1;i+1<line.length;i++){
    const a=line[i-1],p=line[i],b=line[i+1]
    if(p.y!==undefined||a.y===undefined||b.y===undefined)continue
    const d=Math.hypot(p.x-a.x,p.z-a.z),e=Math.hypot(b.x-p.x,b.z-p.z)
    if(d+e<.1||Math.abs(b.y-a.y)>.12*(d+e))continue
    const y=a.y+(b.y-a.y)*d/(d+e)
    if(Math.abs(y-ground(p.x,p.z))<.8)p.y=y
  }
  let chain=[]
  function* finish(){
    if(chain.length<2)return
    // Sub-centimetre kinks on one surveyed landing otherwise leave
    // needle triangles between adjacent overlapping end planes.
    for(const [a,b] of runs(chain,100,.015)){
      const planes=terrace(a,b,half)
      if(planes)yield extent(a,b,half+.8,planes,-1)
      else{
        // A longer chord can reach a lane at the outside of a bend.
        // Retain the original, individually cleared spans in that case.
        for(let i=chain.indexOf(a);chain[i]!==b;i++){
          const p=chain[i],q=chain[i+1],safe=terrace(p,q,half)
          if(safe)yield extent(p,q,half+.8,safe,-1)
        }
      }
    }
  }
  for(let i=0;i<line.length;i++){
    const p=line[i]
    if(p.y===undefined){yield* finish();chain=[];continue}
    if(line[i-1]?.y===undefined || line[i+1]?.y===undefined)
      p.y=Math.min(p.y,walkHeight(p.x,p.z,undefined,false))
    chain.push(p)
  }
  yield* finish()
}

function extent(a,b,r,planes,direction){
  return {left:Math.min(a.x,b.x)-r,right:Math.max(a.x,b.x)+r,
    near:Math.min(a.z,b.z)-r,far:Math.max(a.z,b.z)+r,planes,direction}
}

// Merge adjacent surveyed risers only along the same straight run. Preserve
// landings, changes of direction and the actual profile under the tread.
function* runs(line,maxSquared=23,tolerance=.07) {
  for(let i=0;i<line.length-1;){
    const a=line[i]
    let j=i+1
    while(j+1<line.length){
      const b=line[j+1],dx=b.x-a.x,dz=b.z-a.z
      const d=dx*dx+dz*dz
      if(d<.01||d>maxSquared)break
      let aligned=true
      for(let k=i+1;k<=j;k++){
        const p=line[k]
        const t=((p.x-a.x)*dx+(p.z-a.z)*dz)/d
        if(t<0||t>1||Math.abs(p.y-a.y-(b.y-a.y)*t)>tolerance||
           Math.hypot(a.x+t*dx-p.x,a.z+t*dz-p.z)>.035){aligned=false;break}
      }
      if(!aligned)break
      j++
    }
    yield [a,line[j]]
    i=j
  }
}

// A measured sloping path carries its own local grade. Lower only the
// overlapping triangle fragments, with independently tapered sides. The
// mitres use exactly the same endpoint normals as the visible paving.
function walkBed(a,b,width){
  const orientation=Math.hypot(b.x-a.x,b.z-a.z)
  if(orientation<.055||Math.abs(b.y-a.y)>.48*orientation+.12)return
  const dx=(b.x-a.x)/orientation,dz=(b.z-a.z)/orientation
  const along=p=>(p[0]-a.x)*dx+(p[2]-a.z)*dz
  const corners=walkSides(a,b,width)
  const edges=[]
  let radius=0,drop=.027
  const grade=(b.y-a.y)/orientation
  for(let i=0;i<4;i++){
    const p=corners[i],q=corners[(i+1)%4]
    const len=Math.hypot(q[0]-p[0],q[2]-p[2])
    if(len<.01)return
    let x=(p[2]-q[2])/len,z=(q[0]-p[0])/len
    const signed=v=>(v[0]-p[0])*x+(v[2]-p[2])*z
    if(signed(corners[(i+2)%4])<0){x=-x;z=-z}
    if(signed(corners[(i+3)%4])<-.002)return
    edges.push(signed)
    const o=i<2?a:b
    radius=Math.max(radius,Math.hypot(o.x-p[0],o.z-p[2]))
    drop=Math.max(drop,a.y+grade*along(p)-p[1]+.027)
  }
  const floor=p=>a.y+grade*along(p)-drop
  const planes=[floor,...edges.map(sign=>p=>floor(p)-8*(sign(p)+.014)),p=>2*p[1]-floor(p)-5.8]
  return extent(a,b,radius+.8,planes,1)
}

const cache=new WeakMap()
function beds(t) {
  if(cache.has(t))return cache.get(t)
  const list=[]
  for(const path of pathProfiles(t)){
    if(path[2]||path[4])continue
    if(path[0]==='cycleway'&&path[1]<55){
      list.push(...terraces(path[3],path[1]/10||2.7))
      continue
    }
    if(path[0]!=='steps'){
      const walk=observedWalk(t,path)
      if(!walk?.levels||walk.width>12)continue
      const {line,width}=walk
      for(let j=1;j<line.length;j++){
        const bed=walkBed(line[j-1],line[j],width)
        if(bed)list.push(bed)
      }
      continue
    }
    const {line,width}=stairFlight(path)
    if(!line.length||width>12)continue
    for(const [a,b] of runs(line)){
      const radius=width/2+.11
      const planes=stairPlanes(a,b,radius)
      if(!planes)continue
      const mitred=radius*Math.max(1,Math.hypot(a.nx,a.nz),Math.hypot(b.nx,b.nz))
      list.push(extent(a,b,mitred+.9,planes,1))
    }
  }
  cache.set(t,list)
  return list
}

export function pathBeds(tile,h,cuts,openings,bores) {
  const {x0,z0}=tile
  const coast=coastCells(tile)
  for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++){
    const other=terrain(x0+240*i,z0+240*j)
    if(!other)continue
    for(const {left,right,near,far,planes,direction} of beds(other)){
      const l=Math.max(0,Math.floor((left-x0)/2)),r=Math.min(119,Math.floor((right-x0)/2))
      const t=Math.max(0,Math.floor((near-z0)/2)),b=Math.min(119,Math.floor((far-z0)/2))
      for(let v=t;v<=b;v++)for(let u=l;u<=r;u++){
        const k=121*v+u
        if(coast.has(k)||bores.has(k)||openings?.has(k))continue
        const x=x0+2*u,z=z0+2*v
        const a=[x,h[k],z],c=[x+2,h[k+122],z+2]
        const tris=cuts.get(k)??[a,[x,h[k+121],z+2],c,a,c,[x+2,h[k+1],z]]
        if(!tris.length)continue
        // A protected neighbour keeps its entire boundary. Let the cut
        // narrow over its last few centimetres instead of exposing a seam.
        let guards
        function guard(id,plane){
          if(coast.has(id)||bores.has(id)||openings?.has(id))(guards??=[]).push(plane)
        }
        if(u>0)guard(k-1,p=>p[1]-direction*8*(p[0]-x))
        if(u<119)guard(k+1,p=>p[1]-direction*8*(x+2-p[0]))
        if(v>0)guard(k-121,p=>p[1]-direction*8*(p[2]-z))
        if(v<119)guard(k+121,p=>p[1]-direction*8*(z+2-p[2]))
        const updated=excavate(tris,guards?planes.concat(guards):planes,direction)
        if(updated!==tris)cuts.set(k,updated)
      }
    }
  }
}
