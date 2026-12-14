// The terrain is cut below these ribbons. Query the same mitred triangles
// for the wheels, not a second extrapolation of the photogrammetric grid.
import { observedWalk, walkSides } from './paths.js'
import { pathProfiles } from './path-profiles.js'
import { landHeight, terrain } from './terrain.js'
import { size } from './lyon.js'
import { nearbySegments } from './road.js'
import { prism } from './clearance.js'

const empty=[]
const walks=new WeakMap()
const lift=(p,d)=>[p[0],p[1]+d,p[2]]
const mix=(p,q,t)=>p.map((x,i)=>x+t*(q[i]-x))
const increment=8
const bin=(x,z)=>Math.floor(x/increment)*4096+Math.floor(z/increment)
function triangle(cells,a,b,c) {
  const x=b[0]-a[0],z=b[2]-a[2],u=c[0]-a[0],v=c[2]-a[2],det=x*v-z*u
  if(Math.abs(det)<.00001)return
  const p={a,x,z,u,v,det,h:b[1]-a[1],k:c[1]-a[1]}
  const i0=Math.floor(Math.min(a[0],b[0],c[0])/increment)
  const i1=Math.floor(Math.max(a[0],b[0],c[0])/increment)
  const j0=Math.floor(Math.min(a[2],b[2],c[2])/increment)
  const j1=Math.floor(Math.max(a[2],b[2],c[2])/increment)
  for(let i=i0;i<=i1;i++)for(let j=j0;j<=j1;j++){
    const key=i*4096+j
    if(!cells.has(key))cells.set(key,[])
    cells.get(key).push(p)
  }
}
function panel(list,p,r,kind,height=1) {
  const length=Math.hypot(r[0]-p[0],r[2]-p[2])
  if(length<.025)return
  const dx=(r[0]-p[0])/length,dz=(r[2]-p[2])/length
  const side=kind==='rail'
  const radius=side?.045:.061
  for(const q of nearbySegments((p[0]+r[0])/2,(p[2]+r[2])/2,length/2+12)){
    if(prism([p,r,lift(r,height),lift(p,height)],q,.19,-.12,q.tunnel?6.05:4.15))return
  }
  list.push({p,r,len:length,dx,dz,height,radius,foot:-.07,kind})
}

function collect(tile) {
  if(walks.has(tile))return walks.get(tile)
  const cells=new Map(),panels=[]
  for(const path of pathProfiles(tile)){
    const info=observedWalk(tile,path)
    if(!info)continue
    const {line,width,levels,handrail,barriers}=info
    for(let i=1;i<line.length;i++){
      const A=line[i-1],B=line[i]
      if(levels) {
        const [a,b,c,d]=walkSides(A,B,width)
        // Smooth the successive risers for the suspension, keeping the
        // surveyed vertical profile and the landings unchanged.
        triangle(cells,a,b,c)
        triangle(cells,a,c,d)
      }
      if(!handrail)continue
      for(const side of [-1,1]){
        if(handrail!==2&&side!==handrail)continue
        const at=p=>{
          const u=side*((p.half??width*.5)-.085)
          const x=p.x+p.nx*u,z=p.z+p.nz*u
          return [x,levels?p.y+.024:landHeight(x,z),z]
        }
        panel(panels,at(A),at(B),'rail',1.03)
      }
    }
    for(const {x,z,yaw,kind} of barriers??empty){
      let h=landHeight(x,z),best=Infinity,span=width
      for(const p of line){
        const d=Math.hypot(x-p.x,z-p.z)
        if(d>best)continue
        if(levels)h=p.y
        span=p.half*2||width
        best=d
      }
      const dx=Math.cos(yaw),dz=Math.sin(yaw)
      const at=t=>[x+t*dx,h,z+t*dz]
      if(kind==='cycle_barrier'){
        const reach=Math.min(.91,span*.43)
        panel(panels,at(-reach),at(reach),kind,1.05)
      }else if(kind==='gate'){
        // Unknown access cannot be inferred from a survey of the posts.
        // Leave gates open and keep their two fixed posts.
        for(const s of [-1,1]){
          const c=s*Math.max(.52,span*.5-.045)
          panel(panels,at(c-.044),at(c+.044),kind,1.26)
        }
      }else if(kind==='bollard')panel(panels,at(-.04),at(.04),kind,.89)
    }
  }
  const key={cells,panels}
  walks.set(tile,key)
  return key
}

export const walkPanels=tile=>tile?collect(tile).panels:empty

export function walkSurface(x,z,h,level) {
  const key=bin(x,z)
  let y
  for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++){
    const tile=terrain(x+i*size,z+j*size)
    if(!tile)continue
    const near=collect(tile).cells.get(key)
    if(!near)continue
    for(const s of near){
      const X=x-s.a[0],Z=z-s.a[2]
      const b=(X*s.v-Z*s.u)/s.det,c=(Z*s.x-X*s.z)/s.det
      if(b<-.00001||c<-.00001||b+c>1.00001)continue
      const floor=s.a[1]+s.h*b+s.k*c+.023
      if(level!==undefined && (level<floor-1.6||level>floor+5.25))continue
      if(h>floor+1.5)continue
      if(y===undefined||floor>y)y=floor
    }
  }
  return y??h
}

export function drawWalkPanels(tile,batch) {
  const metal=0x485555,band=0xd7d8c8
  for(const {p,r,kind,height,dx,dz,len} of walkPanels(tile)){
    const angle=Math.atan2(dx,-dz)
    function post(t,h,width,col){
      const q=mix(p,r,t)
      batch.prop(...lift(q,h/2-.038),width,h+.08,width,col,angle)
      batch.prop(...lift(q,.045),width+.068,.094,width+.068,metal,angle)
      if(kind!=='rail')
        batch.prop(...lift(q,h-.145),width+.008,.088,width+.008,band,angle)
    }
    function bar(h,b,col){
      const at=(p,s,k)=>[p[0]-s*b*dz,p[1]+h+k*b,p[2]+s*b*dx]
      for(const s of [-1,1]){
        batch.face(at(p,s,-1),at(r,s,-1),at(r,s,1),at(p,s,1),col)
        batch.face(at(p,-1,s),at(r,-1,s),at(r,1,s),at(p,1,s),col)
      }
    }
    if(kind==='rail'){
      const count=Math.ceil(len/2.28)
      for(let k=0;k<count;k++)post(k/count,height,.063,metal)
      bar(height,.039,0x69716c)
      bar(.53,.022,metal)
    }else if(kind==='cycle_barrier'){
      post(0,height,.088,metal);post(1,height,.088,metal)
      bar(height,.048,0x9b4435)
      bar(.4,.032,metal)
      for(const t of [.12,.88])
        batch.prop(...lift(mix(p,r,t),height),.103,.103,.18,0xf5ebca,angle)
    }else post(.5,height,kind==='gate'?.16:.125,kind==='gate'?0x586358:metal)
  }
}
