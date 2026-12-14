// Convex recesses for the entrance and its fanlight, cut into each
// supporting triangle, in the same frame as the measured window shader.
// The back is always clad. A porte cochère is not a new drivable passage.
const eps=1e-7
const sd=([u,v,du,dv],p)=>du*(p[4]-v)-dv*(p[3]-u)
const area=(a,b,c)=>(b[3]-a[3])*(c[4]-a[4])-(b[4]-a[4])*(c[3]-a[3])

export function entranceProfile(q) {
  const x=q.x,a=x-q.w/2,b=x+q.w/2,y=q.y,top=y+q.h
  const rise=Math.min(((q.shape??0)&15)*.1,.53*q.w,.46*q.h)
  const path=[[a,y],[b,y],[b,top-rise]]
  if(rise>.08) {
    const n=rise>.7?10:6
    for(let i=1;i<n;i++) {
      const t=Math.PI*i/n
      path.push([x+q.w*.5*Math.cos(t),top-rise+rise*Math.sin(t)])
    }
  }
  path.push([a,top-rise])
  const edges=path.map(([u,v],i)=>{
    const [s,t]=path[(i+1)%path.length]
    const len=Math.hypot(s-u,t-v)
    return [u,v,(s-u)/len,(t-v)/len]
  })
  // An oblique mesh can partly close over the jamb. Keep a little depth
  // even where only its silhouette, not the inner pane, was surveyed.
  const measured=(q.depth&15)*.05
  const fallback=q.h>4.1?.35:(q.code&3)===1?.23:.15
  const d=measured?Math.min(.46,Math.max(.085,measured)):fallback
  return {a,b,y,top,d,edges}
}

export function entranceProfiles(wall,occupied) {
  const {dx,dz,plane,left,right,base,top,record,bands}=wall
  const result=[]
  const side=record?.scan?.side
  if(!bands||!side||wall.inclined||top-base<2.35)return result
  const street=Math.max(0,(wall.street??base)-base)
  for(const row of bands)for(const q of row){
    if(!(q.code&3)||q.code&128||q.y>street+1.24||q.h<1.6||q.w<.66||q.w>8.6)continue
    const cut=entranceProfile(q)
    if(cut.a<.08||cut.b>right-left-.08||cut.top>top-base-.02)continue
    if(result.some(p=>p.b+.04>cut.a && p.a<cut.b+.04))continue
    // Do not extrude into the neighbour, the back of a one-sided billboard
    // or an annexe in front of this doorway. Test outside the old eave.
    if(occupied) {
      const u=left+q.x, y=base+Math.max(street,q.y)+.94
      const x=u*dx-plane*dz,z=u*dz+plane*dx
      const out=.41+Math.abs(wall.recess??0)
      if(occupied(x-dz*side*out,z+dx*side*out,y,.035,.28) ||
         !occupied(x+dz*side*cut.d,z-dx*side*cut.d,y,.035,.28))continue
    }
    q.reveal=true
    result.push(cut)
  }
  return result.sort((a,b)=>a.a-b.a)
}

// Split shared triangles with identical edge interpolation. Keeping the
// original XYZ (not a projected rectangle) preserves a sloping end wall
// and all its seams with the adjoining roofs and pavement.
function split(poly,edge,outside) {
  let a=poly.at(-1),d=sd(edge,a)
  const inside=[]
  for(const b of poly) {
    const e=sd(edge,b)
    if((d< -eps&&e>eps)||(d>eps&&e< -eps)){
      const t=d/(d-e)
      const p=a.map((v,j)=>v+(b[j]-v)*t)
      outside.push(p)
      inside.push(p)
    }
    if(e<=eps)outside.push(b)
    if(e>=-eps)inside.push(b)
    a=b
    d=e
  }
  return inside
}

function draw(poly,emit) {
  if(poly.length<3)return
  const xyz=p=>[p[0],p[1],p[2]]
  if(poly.length===4 && Math.abs(area(poly[0],poly[1],poly[2]))>eps &&
      Math.abs(area(poly[0],poly[2],poly[3]))>eps) {
    emit(poly.map(xyz))
    return
  }
  for(let i=1;i<poly.length-1;i++)
    if(Math.abs(area(poly[0],poly[i],poly[i+1]))>eps)
      emit([xyz(poly[0]),xyz(poly[i]),xyz(poly[i+1])])
}

export function entranceFaces(wall,points,emit,jamb) {
  const {dx,dz,left,base,record,entrances}=wall
  const side=record.scan.side
  const uv=([x,y,z])=>[x,y,z,x*dx+z*dz-left,y-base]
  const first=points.map(uv)
  let pending=[first]
  for(const {a,b,y,top,d,edges} of entrances) {
    const next=[]
    for(const poly of pending) {
      if(poly.every(p=>p[3]<=a+eps)||poly.every(p=>p[3]>=b-eps)||
         poly.every(p=>p[4]<=y+eps)||poly.every(p=>p[4]>=top-eps)){
        next.push(poly)
        continue
      }
      let part=poly
      for(const edge of edges) {
        const outside=[]
        part=split(part,edge,outside)
        if(outside.length>=3)next.push(outside)
        if(part.length<3)break
      }
      if(part.length<3)continue
      const back=part.map(([x,h,z,u,v])=>[x+dz*d*side,h,z-dx*d*side,u,v])
      draw(back,emit)
      // Only contour edges get a return. A diagonal between two triangles
      // runs through the glass and must not acquire an opaque divider.
      for(let j=0;j<part.length;j++){
        const k=(j+1)%part.length
        if(!edges.some(edge=>Math.abs(sd(edge,part[j]))<eps && Math.abs(sd(edge,part[k]))<eps))continue
        jamb(part[j].slice(0,3),part[k].slice(0,3),back[k].slice(0,3),back[j].slice(0,3))
      }
    }
    pending=next
  }
  for(const face of pending)draw(face,emit)
}
