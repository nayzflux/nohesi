import { unzlibSync } from 'fflate'
import { polygon } from './map-mesh.js'
import { split, clip, area } from './polygons.js'
import { reserve } from './clearance.js'
import tiles from './map/quays.js'

// A global vertex belongs to the southeast tile even when its other three
// neighbours read it first. No dependencies on streaming order or road state.
const blocks=new Map()
export const bankHeight=reading=>140+(reading&8191)/40
export function bankSample(x,z) {
  const i=Math.floor(x/240),j=Math.floor(z/240),key=1000*i+j
  if(!tiles[key])return 0
  let block=blocks.get(key)
  if(!block){
    const raw=unzlibSync(Uint8Array.from(atob(tiles[key]),c=>c.charCodeAt(0)))
    const view=new DataView(raw.buffer,raw.byteOffset,raw.byteLength)
    block=new Uint16Array(120*120)
    for(let n=0,id=0;n<raw.length;n+=4){
      id+=view.getUint16(n,true)
      block[id]=view.getUint16(n+2,true)
    }
    if(blocks.size>=24)blocks.delete(blocks.keys().next().value)
    blocks.set(key,block)
  }
  return block[(z-j*240)*60+(x-i*240)/2]
}

// A 4 m shoreline square frequently contains one or two entirely dry 2 m
// subcells. Leave only the actual bank and water protected. A full subcell
// uses the same ground as the path cut, including after loading a pack.
const coastline=new WeakMap()
export function coastCells(tile) {
  if(coastline.has(tile))return coastline.get(tile)
  const wet=new Set()
  for(const [id,pieces] of tile.shore??[]){
    const u=id%60*2,v=Math.floor(id/60)*2
    const rings=[]
    for(const piece of pieces)for(const [i,ring] of piece.entries()){
      const points=[]
      for(let k=0;k<ring.length;k+=2)points.push([ring[k]/10,ring[k+1]/10])
      rings.push([i===0?1:-1,points])
    }
    for(let i=u;i<=u+1;i++)for(let j=v;j<=v+1;j++){
      const x=tile.x0+i*2,z=tile.z0+j*2
      const rect=[[x,z],[x+2,z],[x+2,z+2],[x,z+2]]
      let land=0
      for(const [sign,ring] of rings){
        const part=clip(ring,rect)
        if(part)land+=sign*Math.abs(area(part))
      }
      if(Math.abs(4-land)>.00001)wet.add(j*121+i)
    }
  }
  coastline.set(tile,wet)
  return wet
}

// The terrain batch welds these triangles to the adjacent land and computes
// their normals together. Keep the streamed/collidable road cuts immutable.
export function bankMesh(tile, hidden, cuts, clearance) {
  const {stride}=tile.tin
  const n=240/stride
  const wet=coastCells(tile)
  const patches=new Map()
  const top=reserve({face(a,b,c){
    const area=(b[0]-a[0])*(c[2]-a[2])-(c[0]-a[0])*(b[2]-a[2])
    if(Math.abs(area)<1e-8)return
    // bankPatch splits every cell and diagonal before the street clip.
    // Its centroid therefore belongs to exactly one hidden terrain cell.
    const i=Math.floor(((a[0]+b[0]+c[0])/3-tile.x0)/stride)
    const j=Math.floor(((a[2]+b[2]+c[2])/3-tile.z0)/stride)
    const k=j*(n+1)+i
    if(!patches.has(k))patches.set(k,[])
    if(area>0)patches.get(k).push(a,c,b)
    else patches.get(k).push(a,b,c)
  }},clearance)
  return {top, finish(){
    if(!patches.size)return cuts
    const merged=new Map(cuts)
    for(const [k,tris] of patches){
      hidden.delete(k)
      if(!cuts.has(k)||wet.has(k))merged.set(k,tris)
    }
    return merged
  }}
}

// Split the land and its exposed face at exactly the same TIN edges.
// The shoreline comes in 4 m cells, terrain triangles are only 2 m wide.
// All three line families x, z, x-z must agree, including at a tile seam.
export function bankPatch(rings, u, v, height, level, batch, tint, top=batch) {
  const planes=[[u+2,v,1,0],[u,v+2,0,1],[u,v,1,-1],[u-2,v,1,-1],[u+2,v,1,-1]]
  const point=([x,z])=>[x,height(x,z),z]
  const kind=(x,z)=>bankSample(Math.round(x/2)*2,Math.round(z/2)*2)>>>14
  polygon(rings,(a,b,c)=>{
    let parts=[[[a.x,a.y],[b.x,b.y],[c.x,c.y]]]
    for(const plane of planes){
      const next=[]
      for(const p of parts){
        const [left,right]=split(p,...plane)
        if(left)next.push(left)
        if(right)next.push(right)
      }
      parts=next
    }
    for(const part of parts){
      const pts=part.map(point)
      const middle=part.reduce(([x,z],p)=>[x+p[0],z+p[1]],[0,0])
      const type=kind(middle[0]/part.length,middle[1]/part.length)
      const color=type>=2?0xb7ac96:tint
      for(let i=2;i<pts.length;i++)top.face(pts[0],pts[i-1],pts[i],null,color)
    }
  })
  for(const ring of rings)for(let k=0;k<ring.length;k+=2){
    const l=(k+2)%ring.length,x=ring[k]/10,z=ring[k+1]/10,X=ring[l]/10,Z=ring[l+1]/10
    if((x===X&&x%4===0)||(z===Z&&z%4===0))continue
    const dx=X-x,dz=Z-z,len=Math.hypot(dx,dz)
    if(len<.001)continue
    const intervals=[0,1]
    for(const [ox,oz,nx,nz] of planes){
      const t=((ox-x)*nx+(oz-z)*nz)/(dx*nx+dz*nz)
      if(t>0 && t<1)intervals.push(t)
    }
    intervals.sort((a,b)=>a-b)
    const at=t=>point([x+t*dx,z+t*dz])
    let a=at(0)
    for(let i=1;i<intervals.length;i++){
      if(intervals[i]-intervals[i-1]<1e-6)continue
      const b=at(intervals[i]),wetA=level(a[2]),wetB=level(b[2])
      const material=kind((a[0]+b[0])/2,(a[2]+b[2])/2)
      const down=(p,y)=>[p[0],y,p[2]]
      const toeA=down(a,wetA-.45),toeB=down(b,wetB-.45)
      if(material>=2 && Math.min(a[1]-wetA,b[1]-wetB)>.22){
        // Blond stone coping, masonry and a darker flood mark.
        const capA=down(a,a[1]-.12),capB=down(b,b[1]-.12)
        const baseA=down(a,Math.min(wetA+.31,capA[1]-.04))
        const baseB=down(b,Math.min(wetB+.31,capB[1]-.04))
        batch.face(a,b,capB,capA,0xd2c3a9)
        batch.face(capA,capB,baseB,baseA,material===3?0xa2937d:0x9c8d78)
        batch.face(baseA,baseB,toeB,toeA,0x6e6a58)
      }else if(Math.max(a[1]-wetA,b[1]-wetB)>-.45){
        batch.face(a,b,toeB,toeA,material?0x857f66:0x8e8070)
      }
      // The mixed cell was snapped to decimetres independently of the
      // water polygon. An immersed toe seals that rounding gap.
      const foot=(p,y,s)=>[p[0]-s*dz/len,y-.065,p[2]+s*dx/len]
      batch.face(foot(a,wetA,-.11),foot(b,wetB,-.11),foot(b,wetB,.11),foot(a,wetA,.11),0x6e6a58)
      a=b
    }
  }
}
