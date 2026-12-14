import models from './map/models.js'
import archive from './map/shells.js'
import {unpack} from './lyon.js'

// CityGML solids are quantised in decimetres and have 16-bit vertex IDs.
// The facade survey refers to the original triangle order. Work on a copy
// for topology and skip redundant triangles only when emitting geometry.
const edge = (a,b) => Math.min(a,b)*65536+Math.max(a,b)

function normal(a,b,c) {
  const x=b[0]-a[0], y=b[1]-a[1], z=b[2]-a[2]
  const X=c[0]-a[0], Y=c[1]-a[1], Z=c[2]-a[2]
  return [y*Z-z*Y,z*X-x*Z,x*Y-y*X]
}

function distinct(points,indices) {
  const vertices=new Map(), seen=new Set(), faces=[]
  const id=points.map((p,i)=>{
    const key=p.join(',')
    if(!vertices.has(key))vertices.set(key,i)
    return vertices.get(key)
  })
  let skip
  for(let i=0;i<indices.length;i+=3) {
    const a=id[indices[i]],b=id[indices[i+1]],c=id[indices[i+2]]
    const lo=Math.min(a,b,c), hi=Math.max(a,b,c)
    const key=(lo*65536+a+b+c-lo-hi)*65536+hi
    const [x,y,z]=normal(points[a],points[b],points[c])
    // Both solid and facade materials are double-sided. Only collapse
    // identical triples within one solid, never across adjacent properties.
    if(seen.has(key)||x*x+y*y+z*z<1e-14) {
      skip??=new Uint8Array(indices.length/3)
      skip[i/3]=1
      continue
    }
    seen.add(key)
    faces.push(a,b,c)
  }
  return {faces,skip,id}
}

// Where one wall uses A--B and its neighbour uses A--M--B the unpaired
// edges can hide an actual opening in the same boundary. Split only if M
// is already linked to an endpoint and falls on the long edge to within
// the rounding uncertainty. Never move a vertex or alter the drawn faces.
function splitSeams(points,faces) {
  const counts=new Map(), links=new Map()
  function count(a,b) {
    const k=edge(a,b)
    counts.set(k,(counts.get(k)??0)+1)
  }
  function link(a,b) {
    if(!links.has(a))links.set(a,[])
    links.get(a).push(b)
  }
  for(let i=0;i<faces.length;i+=3) {
    const a=faces[i], b=faces[i+1], c=faces[i+2]
    count(a,b);count(b,c);count(c,a)
  }
  for(const [key,n] of counts)if(n===1) {
    const a=Math.floor(key/65536), b=key%65536
    link(a,b);link(b,a)
  }
  if(links.size<3)return false
  const size=faces.length
  for(let i=0;i<size;i+=3) {
    for(let j=0;j<3;j++) {
      const a=faces[i+j], b=faces[i+(j+1)%3], c=faces[i+(j+2)%3]
      if(counts.get(edge(a,b))!==1)continue
      const A=points[a], B=points[b]
      const x=B[0]-A[0], y=B[1]-A[1], z=B[2]-A[2], d=x*x+y*y+z*z
      if(d<.16)continue
      let split
      for(const m of [...links.get(a),...links.get(b)]) {
        if(m===a||m===b||m===c)continue
        const M=points[m], X=M[0]-A[0],Y=M[1]-A[1],Z=M[2]-A[2]
        const t=(x*X+y*Y+z*Z)/d
        if(t<=0||t>=1||(X-t*x)**2+(Y-t*y)**2+(Z-t*z)**2>.12**2)continue
        if(split!==undefined&&split!==m){ split=undefined; break }
        split=m
      }
      if(split===undefined)continue
      faces[i]=a;faces[i+1]=split;faces[i+2]=c
      faces.push(split,b,c)
      break
    }
  }
  return faces.length!==size
}

// A patch needs a clear strip across its full width with another wall
// behind it. Reject thin fins, through passages and nearly coplanar faces
// that would overlap or flicker when seen obliquely.
const probes=[[1/3,1/3],[.2,.2],[.6,.2],[.2,.6],[.1,.45],[.45,.1],[.45,.45]]
function openWall(points,faces,a,b,c) {
  const [nx,ny,nz]=normal(a,b,c)
  const span=Math.hypot(nx,nz)
  if(span<.06||Math.abs(ny)>=span*.38)return false
  const dx=nz/span,dz=-nx/span
  let side=0
  for(const [u,v] of probes) {
    const w=1-u-v
    const x=u*a[0]+v*b[0]+w*c[0], y=u*a[1]+v*b[1]+w*c[1], z=u*a[2]+v*b[2]+w*c[2]
    let nearest=Infinity
    for(let k=0;k<faces.length;k+=3) {
      const A=points[faces[k]], B=points[faces[k+1]], C=points[faces[k+2]]
      const ax=(x-A[0])*dx+(z-A[2])*dz, ay=y-A[1]
      const bx=(B[0]-A[0])*dx+(B[2]-A[2])*dz, by=B[1]-A[1]
      const cx=(C[0]-A[0])*dx+(C[2]-A[2])*dz, cy=C[1]-A[1]
      const det=bx*cy-cx*by
      if(Math.abs(det)<1e-8)continue
      const p=(ax*cy-cx*ay)/det, q=(bx*ay-by*ax)/det
      if(p<0||q<0||p+q>1)continue
      const X=A[0]*(1-p-q)+B[0]*p+C[0]*q-x
      const Z=A[2]*(1-p-q)+B[2]*p+C[2]*q-z
      const depth=Z*dx-X*dz
      if(Math.abs(depth)<Math.abs(nearest))nearest=depth
    }
    if(!Number.isFinite(nearest)||Math.abs(nearest)<.25||nearest*side<0)return false
    side=Math.sign(nearest)
  }
  return true
}

// The final eight base64 characters include the Adler-32 of the entire
// uncompressed source tile. A changed survey invalidates all its indices.
export function shellStamp(source) {
  return source.length+source.slice(-8)
}

const cache=new Map()
function baked(tile) {
  if(!cache.has(tile)) {
    const [stamp,data]=unpack(archive[tile])
    cache.set(tile,stamp===shellStamp(models[tile])?data:null)
  }
  return cache.get(tile)
}

// Omit tile and model in the offline compiler to force geometric analysis.
export function repairShell(points,indices,base,missingFaces,tile,model) {
  if(model!==undefined&&archive[tile]&&models[tile]) {
    const data=baked(tile)
    if(data) {
      const record=data[model]
      if(!record)return {patches:[],original:0}
      const [remove,patch,original]=record
      const skip=remove.length?new Uint8Array(indices.length/3):undefined
      for(const i of remove)skip[i]=1
      return {patches:patch.map(i=>points[i]),skip,original}
    }
  }
  const patches=missingFaces(points,indices,base)
  const {faces,skip,id}=distinct(points,indices)
  for(const p of patches)faces.push(id[points.indexOf(p)])
  const original=patches.length
  if(splitSeams(points,faces)) {
    const extra=missingFaces(points,faces,base)
    // Accept a complete opening as a unit. One unsupported triangle is
    // enough to leave the existing model untouched.
    for(let i=0;i<extra.length;i+=3) {
      if(!openWall(points,faces,extra[i],extra[i+1],extra[i+2]))return {patches,skip,original}
    }
    patches.push(...extra)
  }
  return {patches,skip,original}
}
