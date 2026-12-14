import data from './map/piers.js'
import { nearbySegments } from './road.js'
import { polygon } from './map-mesh.js'
import { volume, obstructs } from './clearance.js'

const supported=new Map(), replace=new Set()
const sample=(q,x,z)=>{
  const t=Math.max(0,Math.min(q.len,(x-q.a.x)*q.dx+(z-q.a.z)*q.dz))
  return {d:Math.hypot(x-q.a.x-t*q.dx,z-q.a.z-t*q.dz),y:q.a.y+q.grade*t}
}

// The surveyed polygon is a footprint, not an altitude for the deck. Select
// the lowest compatible overhead deck and assign each pile to a single owner.
function associate(){
  for(const [gid,u,v,bed,...coords] of data){
    const x=u/100,z=v/100,points=[]
    for(let i=0;i<coords.length;i+=2)points.push([coords[i]/100,coords[i+1]/100])
    const xs=points.map(p=>p[0]),zs=points.map(p=>p[1])
    const w=Math.max(...xs)-Math.min(...xs),d=Math.max(...zs)-Math.min(...zs)
    const roads=nearbySegments(x,z,24+Math.max(w,d))
    let owner,cost=Infinity,top
    const base=bed/100-.75
    for(const q of roads){
      if(!q.bridge||q.tunnel)continue
      const {d:offset,y}=sample(q,x,z)
      if(offset>q.width+.25||y-base<3||y-base>35)continue
      const score=y-base+offset*.24
      if(score>=cost)continue
      const roof=y-.79
      const box=volume(Math.min(...xs)+w/2,(roof+base)/2,Math.min(...zs)+d/2,w,roof-base,d,0)
      if(obstructs(box,.32,-.28,4.45,roads))continue
      owner=q
      cost=score
      top=roof
    }
    if(!owner)continue
    if(!supported.has(owner))supported.set(owner,[])
    supported.get(owner).push({gid,points,x,z,base,top})
    for(const q of roads){
      if(!q.bridge||Math.abs(q.dx*owner.dx+q.dz*owner.dz)<.82)continue
      const {y,d}=sample(q,x,z)
      if(Math.abs(y-top-.79)<1.9&&d<19)replace.add(q)
    }
  }
}

export function pierSurvey(){
  if(!initialized){associate();initialized=true}
  return supported
}
let initialized=false

function drawPile(batch,{points,x,z,base,top}){
  const at=(p,level,r=1)=>[x+(p[0]-x)*r,level,z+(p[1]-z)*r]
  for(let i=0;i<points.length;i++){
    const a=points[i],b=points[(i+1)%points.length]
    const strip=(lo,hi,r,s,tint)=>batch.face(at(a,lo,r),at(b,lo,r),at(b,hi,s),at(a,hi,s),tint)
    strip(base,base+.86,1,1,0x897d72)
    strip(base+.86,top-.48,1,1,0xa69b8a)
    strip(top-.48,top-.2,1,1.04,0x958977)
    strip(top-.2,top,1.04,1.04,0xb7ac9a)
  }
  polygon([points.flatMap(([u,v])=>[10*u,10*v])],(a,b,c)=>{
    const point=p=>at([p.x,p.y],top,1.04)
    batch.face(point(a),point(c),point(b),null,0xb7ac9a)
  })
}

export function bridgePiers(q,batch,landHeight,streets) {
  const {a,b,dx,dz,width,len,grade}=q
  const piers=pierSurvey().get(q)
  if(piers)for(const pier of piers)drawPile(batch,pier)
  if(replace.has(q))return
  // Use procedural supports only on unsurveyed spans, with the same
  // obstruction test in physics and in the baked mesh.
  const at=(d,o=0,y=0)=>[a.x+dx*d-dz*o,a.y+grade*d+y,a.z+dz*d+dx*o]
  for (let d=Math.ceil(q.s/42)*42-q.s;d<len;d+=42) {
    const [x,y,z]=at(d)
    const low=landHeight(x,z)-.85
    const h=y-low-.95
    if(h<2.1)continue
    streets??=nearbySegments((a.x+b.x)/2,(a.z+b.z)/2,len/2+width+14)
    if(obstructs(volume(x,low+h/2,z,Math.max(width*1.65,width*.96+1.68),h,2.15,q.yaw),.54,.02,4.8,streets))continue
    const tone=0xa39381
    batch.prop(x,low+h/2,z,width*.96,h,1.66,tone,q.yaw)
    for (const side of [-1,1])
      batch.prop(...at(d,side*width*.48,low+h/2-y),1.68,h,1.66,tone,q.yaw,'drum')
    batch.prop(x,y-1.22,z,width*1.65,.71,2.15,0xb7ac9a,q.yaw)
    batch.prop(x,low+.77,z,width*1.14,1.55,2.08,0x897d72,q.yaw)
  }
}
