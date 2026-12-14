import { unpack } from './lyon.js'
import { recessData } from './building-data.js'
import { supportedSpans } from './storefronts.js'

// PCRS and scan returns describe the foot of the facade, whereas a CityGML
// mesh can follow the eave right down to the road. Only move a continuous
// wall *into* the existing volume. Neither the roof nor a street is moved.
const lookup=new WeakMap()
const contacts=new WeakMap()

export function setback(tile,id,count,slot,wall) {
  const packed=recessData(tile)
  if(!packed)return
  let entries=lookup.get(tile)
  if(!entries) {
    entries=new Map()
    for(const [model,n,j,w,d,q,s=0] of unpack(packed)){
      const key=model*65536+j
      entries.set(key,{count:n,width:w*.05,depth:d*.01,quality:q,slope:s*.0001})
    }
    lookup.set(tile,entries)
  }
  const v=entries.get(id*65536+slot)
  if(v && v.count===count && Math.abs(wall.right-wall.left-v.width)<.034)return v
}

export function resetRecesses(owner) {
  contacts.delete(owner)
}

export function applyRecess(wall,reading,owner,base) {
  if(!reading || !owner)return false
  const {dx,dz,plane,left,right,top}=wall
  const {depth,quality,slope=0}=reading
  const d=Math.abs(depth), side=Math.sign(depth)
  if(!(d>=.1 && d<=1.18 && quality>=159) || right-left<5*d ||
     top-base<3.12 || Math.abs(wall.base-base)>1.25 || wall.inclined)return false
  // Leave tunnels, colonnades, stepped gables and partial upper floors
  // alone if this is only an observation of the ground floor.
  const a=wall.base+.08,b=Math.min(wall.top-.08,wall.base+3)
  const spans=supportedSpans(wall,a,b,right-left-.24)
  if(!spans.length)return false
  const [u,v]=spans[0]
  if(v-u<right-left-.24)return false
  // Use the signed centre distance and gradient in the original frame.
  // This is a rotation about the middle of THIS wall, not the tile origin.
  const length=Math.hypot(1,slope),mid=.5*(left+right)
  if(d-Math.abs(slope)*(right-left)*.5<.04 || Math.abs(slope)>.053)return false
  const p=plane-depth
  const along=t=>(t-slope*(p-slope*(t-mid)))/length
  wall.original={dx,dz,plane,left,right,triangles:wall.triangles}
  wall.recess=depth
  wall.dx=(dx+slope*dz)/length
  wall.dz=(dz-slope*dx)/length
  wall.plane=(p+slope*mid)/length
  wall.left=along(left)
  wall.right=along(right)
  if(wall.triangles)wall.triangles=wall.triangles.map(tri=>tri.map(vertex=>wallPoint(wall,vertex)))
  let list=contacts.get(owner)
  if(!list){list=[];contacts.set(owner,list)}
  list.push({left:along(u),right:along(v),plane:wall.plane,dx:wall.dx,dz:wall.dz,side,d:d+Math.abs(slope)*(right-left)*.5,base:wall.base,top})
  return true
}

export function wallPoint(wall,p) {
  if(!wall?.recess)return p
  const delta=p[2]*wall.dx-p[0]*wall.dz-wall.plane
  return [p[0]+wall.dz*delta,p[1],p[2]-wall.dx*delta]
}

// Close only boundary edges. Closing every triangle independently would
// leave an opaque diagonal fin through the middle of the opening.
export function returns(batch,wall,tint,corners) {
  if(!wall.recess)return
  const point=p=>wallPoint(wall,p)
  const edge=(a,b)=>{
    if(Math.max(a[1],b[1])<=wall.base+.02)return
    batch.face(a,b,point(b),point(a),tint)
  }
  if(corners) {
    for(let i=0;i<corners.length;i++)edge(corners[i],corners[(i+1)%corners.length])
    return
  }
  const edges=new Map()
  for(const tri of wall.original.triangles)for(let i=0;i<3;i++){
    const a=tri[i],b=tri[(i+1)%3]
    const key=String(a)<String(b)?a+'|'+b:b+'|'+a
    if(edges.has(key))edges.delete(key)
    else edges.set(key,[a,b])
  }
  for(const [a,b] of edges.values())edge(a,b)
}

// Intersect the old solid contact with the measured recessed face and
// both returns. The cut is local to this solid; it must never erase the
// neighbour behind it. In particular a courtyard is not a street corridor.
export function recessedContact(owner,x,z,y,radius,height,hit) {
  const list=contacts.get(owner)
  if(!list)return hit
  for(const {left,right,plane,dx,dz,side,d,base,top} of list){
    if(y+height<=base-.42 || y>top-.04)continue
    const u=x*dx+z*dz, inset=(plane-z*dx+x*dz)*side
    if(u<left || u>right || inset< -d-radius-.23 || inset>radius+.23)continue
    const back=radius+inset
    const a=radius+left-u,b=radius+u-right
    const depth=Math.max(back,a,b)
    if(depth<=0)return null
    if(depth>=hit.depth)continue
    hit=depth===back ? {nx:-dz*side,nz:dx*side,depth}
      : {nx:dx*(a>b?1:-1),nz:dz*(a>b?1:-1),depth}
  }
  return hit
}
