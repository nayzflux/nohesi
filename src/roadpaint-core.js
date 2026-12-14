// Positions in metres and altitude in the game frame. Angles run from
// +X towards +Z. One shared stencil for the survey check and the renderer.
import { nearest, nearbySegments, width } from './road.js'
import { sample } from './surface.js'

export function stencil(kind) {
  const straight=kind&1
  const tip=straight?2:2.25
  const shape=[[[-.075,0],[.075,0],[.075,tip],[-.075,tip]]]
  if(straight)shape.push([[-.35,2],[.35,2],[0,4]])
  const bend=straight?.85:2.25
  for(const sign of [-1,1]) {
    if(!(kind&(sign<0?2:4)))continue
    shape.push([[-.075,0],[.5,.89],[.5,.56],[.075,-.18]].map(([x,y])=>[x*sign,bend+y]))
    shape.push([[.5,-.25],[.78,.75],[.5,1.75]].map(([x,y])=>[x*sign,bend+y]))
  }
  return shape
}

export function paintShape(row) {
  const [kind,X,Z,A,N,P,W]=row
  const x=X/100,z=Z/100,angle=A/1000
  const dx=Math.cos(angle),dz=Math.sin(angle)
  if(kind) {
    const k=N/100
    const polys=stencil(kind).map(poly=>poly.map(([u,t])=>[x+k*(t*dx-u*dz),z+k*(t*dz+u*dx)]))
    return {kind,x:x+2*k*dx,z:z+2*k*dz,dx,dz,polys}
  }
  const polys=[]
  for(let i=0;i<N;i++){
    const t=(i-(N-1)/2)*P/100
    polys.push([[-1,-1],[1,-1],[1,1],[-1,1]].map(([a,b])=>
      [x+t*dx+(a*dx-b*dz)*W/200,z+t*dz+(a*dz+b*dx)*W/200]))
  }
  return {kind,x,z,dx,dz,polys}
}

export const publicLane=q=>!q.tunnel&&!q.private&&!q.divider
export function axisFor(mark,id=-1,level) {
  const {kind,x,z,dx,dz}=mark
  const axis=nearest(x,z,-1,12,id,level,q=>{
    if(!publicLane(q))return false
    const along=q.dx*dx+q.dz*dz
    return kind?(q.one?along:Math.abs(along))>.963:Math.abs(along)<.41
  },-.12)
  if(!axis)return
  const q=axis.segment
  if(kind){
    if(!q.one && (q.dx*dx+q.dz*dz)*axis.offset<.22)return
    if(q.one&&q.section?.[4]&&q.lanes>1&&axis.offset>width(axis.s)*(1-2/q.lanes)-.7)return
  }
  return axis
}

export function upperSurface(mark,axis) {
  const id=axis.segment.id
  // Only a visible, physically fitting stencil may transfer to the street.
  // An orthophoto never describes the lane in the shadow of a flyover.
  const others=nearbySegments(mark.x,mark.z,18).filter(q=>!q.tunnel&&
    Math.max(q.a.y,q.b.y)>axis.y+.55)
  for(const poly of mark.polys){
    for(let i=0;i<poly.length;i++) {
      const [x,z]=poly[i],[u,v]=poly[(i+1)%poly.length]
      const n=Math.max(1,Math.ceil(Math.hypot(u-x,v-z)/.64))
      for(let j=0;j<n;j++){
        const X=x+(u-x)*j/n,Z=z+(v-z)*j/n
        const hit=nearest(X,Z,-1,13,id,axis.y,publicLane,-.085)
        if(!hit||Math.abs(hit.y-axis.y)>.8)return false
        const q=hit.segment
        const s=sample(q,X,Z)
        if(!s.inside && (s.t===0?q.a:q.b).terminal)return false
        if(mark.kind) {
          // Reject arrows straddling a simulated separator. The measured
          // silhouette must be readable from the actual driving corridor.
          for(let k=1;k<q.lanes;k++){
            const mid=(2*k/q.lanes-1)*width(hit.s)
            if(Math.abs(mid-hit.offset)<.205)return false
          }
        }
        for(const deck of others){
          const above=sample(deck,X,Z)
          if(above.inside&&Math.abs(above.c)<above.half+.5&&above.y>hit.y+.88)return false
        }
      }
    }
  }
  return true
}

export function clearOfCrossings(mark,y,crossings) {
  for(const c of crossings){
    const x=mark.x-c.centre.x,z=mark.z-c.centre.z
    if(Math.abs(y-c.centre.y)>1.5||Math.abs(x)>19||Math.abs(z)>19)continue
    for(const poly of mark.polys){
      const xy=poly.map(([u,v])=>[u-c.centre.x,v-c.centre.z])
      if(xy.every(([u,v])=> u*c.dx+v*c.dz>c.len*.5+.2)||
         xy.every(([u,v])=>-u*c.dx-v*c.dz>c.len*.5+.2)||
         xy.every(([u,v])=> u*c.dz-v*c.dx>c.width+.22)||
         xy.every(([u,v])=>-u*c.dz+v*c.dx>c.width+.22))continue
      return false
    }
  }
  return true
}

// A route may be reprofiled or renumbered since extraction. Do not retain
// old paint (or remove its fallback) when its support changed.
const fingerprints=new WeakMap()
export function routeStamp(route){
  if(fingerprints.has(route))return fingerprints.get(route)
  let h=2166136261
  for(const q of route.segments){
    for(const n of [q.a.x,q.a.z,q.a.y,q.b.x,q.b.z,q.b.y,q.a.half??q.width,
      q.b.half??q.width,q.lanes,Number(q.tunnel),Number(q.bridge)]){
      h=Math.imul(h^Math.round(n*100),16777619)
    }
  }
  fingerprints.set(route,h>>>0)
  return h>>>0
}
