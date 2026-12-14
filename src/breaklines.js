import { unzlibSync } from 'fflate'
import records from './map/breaklines.js'

// In a served build the accepted edge vertices live in the 240 m street
// packs. The development and offline builds include the original targets.
const survey = typeof __STREET_VERSION__==='undefined'||!__STREET_VERSION__ ? records : null
const step=2, count=120, n=count+1
const mm=x=>Math.round(x*1000)/1000

// Corners are wound upwards. Splitting both incident triangles at exactly
// the same XYZ is essential. Two cuts on a triangle form a constrained
// segment, three make an inner triangle. No fan over a concave road cut.
export function refineTriangle(out,a,b,c,ab,bc,ca) {
  if(ab&&bc&&ca){
    out.push(a,ab,ca, ab,b,bc, ca,bc,c, ab,bc,ca)
  } else if(!ab&&!bc&&!ca){
    out.push(a,b,c)
  } else if(!ab || (ca&&!bc)){
    refineTriangle(out,b,c,a,bc,ca,ab)
  } else if(!bc){
    out.push(a,ab,c, ab,b,c)
  } else {
    out.push(ab,b,bc)
    // Keep the remaining diagonal short on a skewed turn.
    const d=(p,q)=>(p[0]-q[0])**2+(p[1]-q[1])**2+(p[2]-q[2])**2
    if(d(a,bc)<d(ab,c))out.push(a,ab,bc, a,bc,c)
    else out.push(a,ab,c, ab,bc,c)
  }
}

function edgeCells(k,axis) {
  return axis===0?[k,k-1]:axis===1?[k,k-n]:[k]
}

// Separate from the normal street cuts so that a pack only needs two
// integers per new vertex instead of a copy of every resulting triangle.
export function stitch(key,h,cuts,edges) {
  if(!edges.length)return
  const i=Math.round(key/1000), x0=i*240,z0=(key-i*1000)*240
  const points=new Map(),cells=new Set()
  const at=(k,y=h[k],dx=0,dz=0)=>[x0+(k%n)*step+dx,y,z0+Math.floor(k/n)*step+dz]
  for(let j=0;j<edges.length;j+=2){
    const edge=edges[j], word=edges[j+1]
    const axis=edge%3,k=Math.floor(edge/3)
    const f=mm((word&255)*step/255)
    if(k<0||k%n>=count||k>=n*count||!f||f===step||word<=0||
      (axis===0&&k%n===0)||(axis===1&&k<n))throw Error('Invalid terrain edge')
    points.set(edge, at(k,(word>>>8)/1000,axis===0?0:f,axis===1?0:f))
    for(const c of edgeCells(k,axis))cells.add(c)
  }
  for(const k of cells){
    if(cuts.has(k))throw Error('Terrain edge crosses a reserved cell')
    const a=at(k),b=at(k+1),c=at(k+n+1),d=at(k+n)
    const diagonal=points.get(k*3+2),out=[]
    refineTriangle(out,a,d,c,points.get(k*3),points.get((k+n)*3+1),diagonal)
    refineTriangle(out,a,c,b,diagonal,points.get((k+1)*3),points.get(k*3+1))
    cuts.set(k,out)
  }
  // Internal metadata, never serialized as additional dense geometry.
  cuts.creases={edges,cells}
}

export function addBreaklines(tile,h,cuts,openings,roads,structures) {
  const block=survey?.[tile.key]
  if(!block)return
  const bytes=unzlibSync(Uint8Array.from(atob(block),c=>c.charCodeAt(0)))
  if(bytes.length%5)throw Error('Invalid breakline observations')
  const banks=new Set()
  for(const [id] of tile.shore??[]){
    const k=(id%60)*2+Math.floor(id/60)*n*2
    for(const cell of [k,k+1,k+n,k+n+1])banks.add(cell)
  }
  // Preserve the kerb, road prism, water boundary and portal including
  // their untouched half-cells. No hanging vertex at the end of a cut.
  const protectedCell=k=>roads.has(k)||structures.has(k)||openings?.has(k)||banks.has(k)||cuts.has(k)
  const edges=[]
  let edge=0
  for(let j=0;j<bytes.length;j+=5){
    edge+=bytes[j]+(bytes[j+1]<<8)
    const k=Math.floor(edge/3),axis=edge%3
    if(edgeCells(k,axis).some(protectedCell))continue
    const f=bytes[j+2]/255,target=(bytes[j+3]+(bytes[j+4]<<8))*.05-.025
    const a=h[k], b=h[k+(axis===0?n:axis===1?1:n+1)]
    const base=a+(b-a)*f, delta=target-base
    // A very different cut level signals another surface. Taper at corners
    // and reject stale measurements rather than make a needle or a step.
    if(Math.abs(delta)<.082||Math.abs(delta)>2.94)continue
    const weight=Math.min(1,Math.min(f,1-f)*4)
    const limit=.32+Math.abs(a-b)*.69
    const y=base+Math.max(-limit,Math.min(limit,delta))*weight
    if(Math.abs(y-base)<.06)continue
    edges.push(edge,Math.round(y*1000)*256+bytes[j+2])
  }
  stitch(tile.key,h,cuts,edges)
}
