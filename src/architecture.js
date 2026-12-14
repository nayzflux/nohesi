import { sports, sportsFootprint } from './sports.js'
import { drawLugdunum, isLugdunumFootprint } from './lugdunum.js'
import { railwayStations, stationFootprint } from './railway-stations.js'
import { drawParilly, isParillyFootprint } from './parilly.js'
import { fourviereTower, fourviereWalk, towerTile } from './fourviere.js'
import { drawGardens } from './gardens.js'
import { drawSquares } from './squares.js'
import { ShapeUtils, Vector2 } from 'three'
import { registerFronts } from './storefronts.js'
import { buildings as cityModels, footprints, shellMask } from './placement.js'
import { duplicateDeck, matchDeck } from './deck-match.js'
import monuments from './map/monuments.js'
import extra from './map/landmark-extra.js'
import { unpack, tileId } from './lyon.js'
import { drawRhonePool, rhonePoolKey } from './rhone-pool.js'
import { ground, landHeight, water } from './terrain.js'
import { reserve, roadCandidates, prism } from './clearance.js'
import { polygon } from './map-mesh.js'
import { wallLayout, clad, trim, probe, surveyable, footprintKey, ledger, dress, frontage, partyWall } from './facades.js'
import { surveyOf } from './survey.js'
import { applyRecess, resetRecesses, returns, setback, wallPoint } from './recess.js'
import { attachOverhangs, drawRim } from './overhangs.js'
import { stitchWalls, stitchTextureFrames } from './elevations.js'
import { mount, observedBuilding } from './apertures.js'
import { repairShell } from './shells.js'
import { roofModel, roofFootprint } from './roof.js'
import { roofTop } from './roof-level.js'
import { campusLinks } from './campus-links.js'
import { campusCladding, campusStyle } from './campus-paint.js'
import { campus, isCampusModel } from './campus.js'
import { volumeProfile, drawVolumes, skylineFootprint } from './volumes.js'
import { drawFarLandmark, drawLandmark } from './landmark.js'
import tall from './map/tall.js'
import silhouettes from './map/landmark-far.js'

const stone=[0xfff6e8,0xebb589,0xffddb4,0xecc697,0xf2c8a9,0xffe6c6,0xe6d7c3]
const tiles=[0xa9624d,0xc37851,0xa45640,0xb16c50,0x97594b]
const glass=[0x92adbb,0xb8cdda,0x98b1c2,0xd1d7da]
const hash=(x,z)=>Math.abs(Math.floor(x*43+z*79))
export const detailed=[...unpack(monuments),...unpack(extra)].map(([id,p,idx])=>{
  const coords=[]
  let x=0,z=0
  for(let i=0;i<p.length;i+=3) {
    x+=p[i]/10
    z+=p[i+2]/10
    coords.push([p[i]/10,p[i+1]/10,p[i+2]/10])
  }
  x/=coords.length
  z/=coords.length
  const tower=[62,64,66,123].includes(id)
  return {id,coords,idx,x,z,key:tileId(x,z),tower}
})
// One tile owns both representations. Swapping them by the centroid key
// also works for a long nave or block whose ends span other tiles.
export const skylineTiles = new Set([towerTile,rhonePoolKey,...tall,...detailed.filter(m=>silhouettes[m.id]).map(m=>m.key)])
// The survey supplies the distant wall. Closer up, use a small vocabulary
// of district-specific details, including on blocks missing from CityGML.
function finishFor(x, z, seed, modern, materials) {
  if (modern) {
    const quays = x < -860 && z > 1550
    return {
      material: quays ? materials.quays : materials.business,
      tint: quays ? [0xf8f2e7, 0xb1c4cb, 0xb9c2c4, 0xd5c0ac][seed % 4] : glass[seed % 4]
    }
  }
  if (x > -890 && x < -395 && z > -1050 && z < 465) {
    const ochres = [0xf6c482, 0xeb9c72, 0xf6d8af, 0xe7ae86, 0xf0c196]
    return { material: materials.renaissance, tint: ochres[seed % ochres.length] }
  }
  if (x > -1050 && x < 440 && z > -2750 && z < -1390) {
    return { material: materials.canut, tint: [0xffe6bc, 0xe4c6a9, 0xf2bc89, 0xf5daba][seed % 4] }
  }
  const peninsula = x > -395 && x < 285 && z >= -1390 && z < 710
  const limestone = [0xfff3dd, 0xf2d6ad, 0xf8e8d0, 0xe6c6a2]
  return {
    material: materials.stone[peninsula ? seed % 2 + 1 : seed % 4],
    tint: peninsula ? limestone[seed % 4] : stone[seed % stone.length]
  }
}

// Project a candidate seam onto a horizontal or vertical plane. At a missing face a ray
// through its centre meets the opposite skin of the building. A courtyard
// has no floor underneath and a through-opening has no opposing wall.
function oppositeSkin(points, indices, tri, axis) {
  const u=(axis+1)%3, v=(axis+2)%3
  const centre=k=>(tri[0][k]+tri[1][k]+tri[2][k])/3
  const x=centre(u), y=centre(v), depth=centre(axis)
  const hits=[]
  let front=false, back=false
  for(let i=0;i<indices.length;i+=3) {
    const a=points[indices[i]],b=points[indices[i+1]],c=points[indices[i+2]]
    const bx=b[u]-a[u], by=b[v]-a[v], cx=c[u]-a[u], cy=c[v]-a[v]
    const det=bx*cy-by*cx
    if(Math.abs(det)<1e-8)continue
    const s=((x-a[u])*cy-(y-a[v])*cx)/det
    const t=((y-a[v])*bx-(x-a[u])*by)/det
    if(s< -1e-8||t< -1e-8||s+t>1+1e-8)continue
    const delta=a[axis]+s*(b[axis]-a[axis])+t*(c[axis]-a[axis])-depth
    if(Math.abs(delta)<.01)return false // already covered by a coplanar face
    // At a shared diagonal the ray hits both triangles of the same surface.
    if(hits.some(d=>Math.abs(delta-d)<1e-6))continue
    hits.push(delta)
    if(delta>0)front=!front
    else back=!back
  }
  return axis===1 ? back && !front : back!==front
}

// Imported CityGML solids sometimes omit triangles along roof ridges or
// gables. Only stitch simple, locally planar boundary loops of this solid.
// Never touch the survey's vertex order, wall IDs or the road cuts made later.
export function missingFaces(points,indices,base) {
  const vertices=new Map(), edges=new Map()
  const ids=points.map(([x,y,z],i)=>{
    // The source is quantised to decimetres and may repeat the same vertex.
    const key=(Math.round(x*10)*131072+Math.round(z*10))*8192+Math.round(y*10)
    if(!vertices.has(key))vertices.set(key,i)
    return vertices.get(key)
  })
  for(let i=0;i<indices.length;i+=3) {
    const a=ids[indices[i]],b=ids[indices[i+1]],c=ids[indices[i+2]]
    if(a===b||b===c||a===c)continue
    count(a,b);count(b,c);count(c,a)
  }
  function count(a,b) {
    const key=Math.min(a,b)*65536+Math.max(a,b)
    edges.set(key,(edges.get(key)??0)+1)
  }
  const boundary=new Map(), patches=[]
  function link(a,b) {
    if(!boundary.has(a))boundary.set(a,[])
    boundary.get(a).push(b)
  }
  for(const [key,n] of edges)if(n===1) {
    const a=Math.floor(key/65536), b=key%65536
    link(a,b);link(b,a)
  }
  // Two missing triangles can meet at a single corner. Start there and
  // follow each unambiguous chain separately. Never guess which turn to
  // take if the chain reaches another branch.
  const starts=[...boundary.keys()].sort((a,b)=>boundary.get(b).length-boundary.get(a).length)
  for(const start of starts)for(const first of boundary.get(start)??[]) {
    const ring=[points[start]]
    let prev=start,at=first
    while(at!==start) {
      const neighbours=boundary.get(at)
      if(neighbours?.length!==2)break
      boundary.delete(at)
      ring.push(points[at])
      const next=neighbours[0]===prev ? neighbours[1] : neighbours[0]
      prev=at
      at=next
    }
    if(at!==start||ring.length<3||ring.length>12||ring.every(p=>p[1]===base))continue
    const normal=[0,0,0]
    for(let i=0;i<ring.length;i++) {
      const a=ring[i], b=ring[(i+1)%ring.length]
      for(let j=0;j<3;j++) {
        const u=(j+1)%3,v=(j+2)%3
        normal[j]+=(a[u]-b[u])*(a[v]+b[v])
      }
    }
    const area2=Math.hypot(...normal)
    if(area2<.001||ring.some(p=>Math.abs(normal.reduce((s,n,j)=>s+n*(p[j]-ring[0][j]),0))>.12*area2))continue
    const mag=normal.map(Math.abs)
    const wall=mag[1]<Math.hypot(mag[0],mag[2])*.38
    const axis=wall ? (mag[0]>mag[2]?0:2) : 1
    const contour=ring.map(p=>new Vector2(p[(axis+1)%3],p[(axis+2)%3]))
    const triangles=ShapeUtils.triangulateShape(contour,[]).map(t=>t.map(i=>ring[i]))
    if(triangles.length!==ring.length-2||!triangles.every(tri=>oppositeSkin(points,indices,tri,axis)))continue
    for(const triangle of triangles)patches.push(...triangle)
  }
  return patches
}

// Surveyed floor slabs are level, the rendered pavement can slope or have
// been cut down. Extend only the wall's actual lower edges into the terrain.
function basement(ax,az,bx,bz,base) {
  const steps=Math.max(1,Math.ceil(Math.hypot(bx-ax,bz-az)/2))
  let low=base
  for(let i=0;i<=steps;i++) {
    const t=i/steps
    const y=landHeight(ax+(bx-ax)*t,az+(bz-az)*t)
    if(y<low)low=y
  }
  return low
}

function foundation(batch,a,b,tint) {
  const low=basement(a[0],a[2],b[0],b[2],a[1])
  if(low<a[1])batch.face(a,b,[b[0],low-.35,b[2]],[a[0],low-.35,a[2]],tint)
}

const clearance={margin:.28,bottom:-.38,top:4.15,tunnelTop:6.05}

// On some streets the survey has the centreline running along the wall or
// even just inside it. Only recess into this building's own footprint, never
// into a different house on the opposite side. Include interior rings.
function floorAt(x,z,points,indices,base) {
  for(let i=0;i<indices.length;i+=3) {
    const a=points[indices[i]],b=points[indices[i+1]],c=points[indices[i+2]]
    if(a[1]!==base||b[1]!==base||c[1]!==base)continue
    const bx=b[0]-a[0],bz=b[2]-a[2],cx=c[0]-a[0],cz=c[2]-a[2]
    const det=bx*cz-bz*cx
    if(Math.abs(det)<.001)continue
    const u=((x-a[0])*cz-(z-a[2])*cx)/det
    const v=((z-a[2])*bx-(x-a[0])*bz)/det
    if(u>=0&&v>=0&&u+v<=1)return true
  }
  return false
}

// On the inside of a bend the kerb of the next segment can cut back through
// the recessed wall. Extend the return to the outer envelope of the two
// adjoining tapers. Short links can lead straight into the next inside
// corner, so trace the normal as far as the exit of the connected prisms.
function joinKerb(p,q,side,neighbours,pad,inside) {
  for(let i=0;i<neighbours.length;i++) {
    let shift=0
    for(const other of neighbours) {
      const {a,b,dx,dz,len}=other
      const x=p[0]-a.x,z=p[2]-a.z
      const t=x*dx+z*dz
      if(t< -pad||t>len+pad)continue
      const width=a.half??other.width
      const taper=((b.half??other.width)-width)/len
      const lateral=side*(z*dx-x*dz)
      const gap=width+taper*t+pad-lateral
      if(gap<1e-6||lateral<=0)continue
      // Moving out along q's normal also changes the position along 'other'.
      const along=side*(q.dx*dz-q.dz*dx)
      const gain=q.dx*dx+q.dz*dz-taper*along
      if(gain<=0)continue
      const end=along>0?(len+pad-t)/along:along<0?(-pad-t)/along:Infinity
      shift=Math.max(shift,Math.min(gap/gain,end+.001))
    }
    if(!shift)break
    const x=p[0]-side*q.dz*shift,z=p[2]+side*q.dx*shift
    if(shift>.35 && !inside?.(x,z))break
    p[0]=x
    p[2]=z
  }
  return p
}

// At an oblique entrance, recessing individual wall triangles can expose the
// hollow shell between them. Intersect the kerb line with the actual slabs.
// Only back the gaps where *both* a floor and a roof exist, keeping courtyards
// and openings clear. The measured façade sits 4 cm in front of this lining.
function backing(batch,q,points,indices,base,colour) {
  const {a,b,len,dx,dz,grade}=q
  const pad=clearance.margin+.05, height=clearance.top+.01
  if(base>Math.min(a.y,b.y)+.4)return
  for(const side of [-1,1]) {
    const w=a.half??q.width
    const taper=((b.half??q.width)-w)/len
    const point=(t,h)=>{
      const d=side*(w+pad+taper*t)
      return [a.x+t*dx-d*dz,a.y+t*grade+h,a.z+t*dz+d*dx]
    }
    const signed=p=>{
      const x=p[0]-a.x,z=p[2]-a.z
      return z*dx-x*dz-side*(w+pad+taper*(x*dx+z*dz))
    }
    const along=p=>(p[0]-a.x)*dx+(p[2]-a.z)*dz
    const cut=(v,u,x,y)=>along(v)+(along(u)-along(v))*x/(x-y)
    const floors=[],roofs=[]
    const ceiling=Math.max(a.y,b.y)+height
    for(let i=0;i<indices.length;i+=3) {
      const p=points[indices[i]],r=points[indices[i+1]],s=points[indices[i+2]]
      const floor=p[1]===base&&r[1]===base&&s[1]===base
      if(!floor&&Math.min(p[1],r[1],s[1])<ceiling)continue
      const pa=signed(p),ra=signed(r),sa=signed(s)
      if((pa<0)===(ra<0)&&(ra<0)===(sa<0))continue
      const start=(pa<0)!==(ra<0)?cut(p,r,pa,ra):cut(s,p,sa,pa)
      const end=(ra<0)!==(sa<0)?cut(r,s,ra,sa):cut(s,p,sa,pa)
      const lo=Math.max(-pad,Math.min(start,end)),hi=Math.min(len+pad,Math.max(start,end))
      if(hi>lo)(floor?floors:roofs).push([lo,hi])
    }
    // Merge the intervals made by adjacent triangles before emitting quads.
    const spans=pieces=>{
      const merged=[]
      for(const span of pieces.sort((a,b)=>a[0]-b[0])) {
        const last=merged.at(-1)
        if(last&&span[0]<=last[1]+1e-6)last[1]=Math.max(last[1],span[1])
        else merged.push(span)
      }
      return merged
    }
    const cover=spans(roofs)
    for(const [x,y] of spans(floors))for(const [u,v] of cover) {
      const l=Math.max(x,u),r=Math.min(y,v)
      if(r-l<.001)continue
      batch.face(point(l,clearance.bottom),point(r,clearance.bottom),point(r,height),point(l,height),colour)
    }
  }
}

// CityGML and the road survey disagree by a few decimetres in many narrow
// streets. Keep the driveable volume empty, but return the part cut out of
// the wall to the kerb, including the underside of the overhanging storey.
// Only recess a wall on one side of the street. A crossing through a block
// must remain open and a bridge or a tunnel has its own lining.
export function streetWalls(raw, reserved, roads) {
  const {margin,bottom,top}=clearance
  let lining
  const walls={...reserved,face,model(points,indices,base) {
    walls.inside=points?(x,z)=>floorAt(x,z,points,indices,base):null
    let done
    lining=points?(q,colour)=>{
      done??=new Set()
      if(done.has(q))return
      done.add(q)
      backing(reserved,q,points,indices,base,colour)
    }:null
  }}
  function face(a,b,c,d,colour,material,u=1,v=1,uv,photoUV) {
    const points=d?[a,b,c,d]:[a,b,c]
    const candidates=roads ?? roadCandidates(points,margin,bottom,clearance.tunnelTop)
    if(!candidates.length) {
      raw.face(a,b,c,d,colour,material,u,v,uv,photoUV)
      return
    }
    if(!candidates.some(q=>prism(points,q,margin,bottom,q.tunnel?clearance.tunnelTop:top))) {
      raw.face(a,b,c,d,colour,material,u,v,uv,photoUV)
      return
    }
    reserve(raw,{...clearance,roads:candidates}).face(a,b,c,d,colour,material,u,v,uv,photoUV)
    const abx=b[0]-a[0], aby=b[1]-a[1], abz=b[2]-a[2]
    const acx=c[0]-a[0], acy=c[1]-a[1], acz=c[2]-a[2]
    const nx=aby*acz-abz*acy, nz=abx*acy-aby*acx
    const length=Math.hypot(nx,nz)
    if(Math.abs(abz*acx-abx*acz)>=length*.38)return
    let vertices
    for(const q of candidates) {
      if(q.bridge||q.tunnel||Math.abs(nx*q.dz-nz*q.dx)<.7*length)continue
      if(!prism(points,q,margin,bottom,top))continue
      const {dx,dz,grade,len}=q
      const along=p=>(p[0]-q.a.x)*dx+(p[2]-q.a.z)*dz
      const offset=p=>(p[2]-q.a.z)*dx-(p[0]-q.a.x)*dz
      const width=q.a.half??q.width
      const taper=((q.b.half??q.width)-width)/len
      const tex=uv??[0,0,u,0,u,v,0,v]
      vertices??=points.map((p,i)=>[...p,tex[2*i],tex[2*i+1],photoUV?.[2*i]??0,photoUV?.[2*i+1]??0])
      // Extend the returns by 1 cm into the existing walls so the regular
      // road clipping pass can trim them against adjacent streets as well.
      const pad=margin+.01
      const cut=prism(vertices,q,pad,bottom-.01,top+.01)
      if(!cut)continue
      let side=Math.sign(offset(cut[0]))
      const crosses=cut.some(p=>side*offset(p)<.2)
      if(walls.inside && cut.some(p=>side*offset(p)<.7)) {
        lining(q,colour)
        const t=cut.reduce((sum,p)=>sum+along(p),0)/cut.length
        const inWall=sign=>{
          const d=sign*(width+pad+taper*t+.05)
          return walls.inside(q.a.x+t*dx-d*dz,q.a.z+t*dz+d*dx)
        }
        const left=inWall(-1),right=inWall(1)
        if(left!==right)side=left?-1:1
        else if(crosses)continue
      } else if(crosses)continue
      const neighbours=candidates.filter(r=>r!==q && r.id===q.id && !r.tunnel && !r.bridge &&
        r.s-q.s<len+width && q.s-r.s<r.len+width && r.dx*dx+r.dz*dz>.5)
      const inset=cut.map(p=>{
        const depth=side*(width+pad+taper*along(p))-offset(p)
        return joinKerb([p[0]-dz*depth,p[1],p[2]+dx*depth],q,side,neighbours,pad,walls.inside)
      })
      for(let i=1;i+1<cut.length;i++) {
        const p=cut[0],r=cut[i],s=cut[i+1]
        reserved.face(inset[0],inset[i],inset[i+1],null,colour,material,1,1,
          [p[3],p[4],r[3],r[4],s[3],s[4]],photoUV && [p[5],p[6],r[5],r[6],s[5],s[6]])
      }
      const onEdge=p=>{
        const t=along(p), rise=p[1]-q.a.y-grade*t
        return (rise>top+.009?1:0)|(rise<bottom-.009?2:0)|(t< -pad+.001?4:0)|(t>len+pad-.001?8:0)
      }
      for(let i=0,j=cut.length-1;i<cut.length;j=i++) {
        if(onEdge(cut[i])&onEdge(cut[j])) {
          reserved.face(cut[j].slice(0,3),cut[i].slice(0,3),inset[i],inset[j],colour)
        }
      }
    }
  }
  return walls
}

// Cached only while the tile is resident. A reimport can reorder every
// vertex and bridge record without changing the classification.
const deckMatches=new WeakMap()

// In small steps, a building at a time, so a tile can be built over several frames.
export function* architectureSteps(tile,batch,materials,far=false) {
  const {business,church,hall}=materials
  const raw=batch
  drawRhonePool(tile,batch,far,water.uniforms)
  fourviereTower(tile,batch,far)
  if(!far){
    fourviereWalk(tile,batch,false)
    drawParilly(tile,batch,false)
  }
  if(!far) {
    campus(tile,batch,false)
    sports(tile,batch,false)
    campusLinks(tile,batch,false)
  }
  if (!far) {
    tile.fronts = []
    batch = reserve(batch,clearance)
    drawSquares(tile,batch)
    drawGardens(tile,batch)
    railwayStations(tile,batch,false)
    drawLugdunum(tile,batch,false)
  }
  const walls=far?batch:streetWalls(raw,batch)
  // Facades read from the survey of the real buildings, where there is one.
  const survey = far ? null : surveyOf(tile)
  const sheet = far ? null : ledger()
  for(const {id,key,coords,idx,tower} of detailed) {
    if(key!==tile.key || id===3)continue
    if(far) {
      drawFarLandmark(id,batch,coords,idx)
      continue
    }
    if(drawLandmark(id,batch,far,coords,idx,raw,tile.fronts))continue
    const sacred=[6,13,16,55,56,57,58,297].includes(id)
    const eave=({16:334,297:263,56:200,27:192,25:196,46:186,6:196})[id]??190
    const layout=![3,60,61,68].includes(id)?wallLayout(coords,idx):null
    for(let i=0;i<idx.length;i+=3) {
      const a=coords[idx[i]],b=coords[idx[i+1]],c=coords[idx[i+2]]
      const y=(a[1]+b[1]+c[1])/3
      const roof=y>eave
      const color=id===16?(y>348?0xf9c761:roof?0x507578:0xfff1d3):
        id===3?(y<170.5?0x969088:0x49695d):
        id===60?0x9c4635:id===61||id===68?0xa29785:roof?(id===45?0x425669:0x607a7d):0xe6ca9d
      const wall=layout?.faces[i/3]
      if(id===311){
        // The crystal faces the forecourt. The folded metal cloud extends south.
        const crystal=(a[2]+b[2]+c[2])/3<2764
        const tint=crystal?0x86bdd1:y<175?0x697e89:wall?0x96a8b7:0xd1dadd
        if(crystal&&wall)clad(batch,a,b,c,wall,tint,business,true,id)
        else batch.face(a,b,c,null,tint)
      } else if(tower||[5,7,87,69,299,300,309].includes(id)) {
        const tint=id===300?0xabca42:id===69?0x95afb2:id===62?0xc27d5c:id===123?0xa9d1da:id===64?0x95c1d2:0xbcc4cc
        if(wall && !(id===62&&y>306))clad(batch,a,b,c,wall,tint,business,true,id)
        else batch.face(a,b,c,null,id===62&&y>306?0x90999e:tint)
      }
      else if(wall&&!roof)clad(batch,a,b,c,wall,color,sacred?church:hall,false,id,sacred)
      else batch.face(a,b,c,null,color)
    }
  }
  // CityGML triangles: project the facade texture in metres along each wall.
  // All triangles in a plane share the same UV origin, including cut-out walls.
  const buildings = cityModels(tile)
  for (const [id, [bridge, xyz, indices]] of buildings.entries()) {
    yield
    const excluded=shellMask(tile,id,xyz,indices)
    if(excluded===true)continue
    let x=0,z=0,base=Infinity,top=-Infinity
    const points=[]
    for(let i=0;i<xyz.length;i+=3) {
      const p=[xyz[i]/10,xyz[i+1]/10,xyz[i+2]/10]
      points.push(p)
      x+=p[0];z+=p[2]
      base=Math.min(base,p[1]);top=Math.max(top,p[1])
    }
    x/=points.length;z/=points.length
    if(excluded){
      base=Infinity;top=-Infinity
      for(let j=0;j<indices.length;j++)if(!excluded[Math.floor(j/3)]){
        const y=points[indices[j]][1]
        base=Math.min(base,y);top=Math.max(top,y)
      }
    }
    if(far && top-base<52)continue
    if(bridge) {
      if(!deckMatches.has(xyz))deckMatches.set(xyz,duplicateDeck(matchDeck(points,indices,clearance.top)))
      if(deckMatches.get(xyz))continue
    }
    const modern=top-base>40 || x>1320 && x<2250 && z>-740 && z<400 || z>1390 && x<-860
    const seed=hash(x,z)
    const finish = finishFor(x, z, seed, modern, materials)
    const layout=far||bridge?null:wallLayout(points,indices)
    // Keep the original survey slots on buildings sharing a source mesh
    // with the station, but don't leave its old cornices floating mid-air.
    if(layout && excluded)for(let k=0;k<excluded.length;k++)
      if(excluded[k] && layout.faces[k])layout.faces[k].station=true
    if (layout) probe.model?.(tile, id, layout, points, indices, false)
    let surveyed = null
    if (layout) {
      resetRecesses(xyz)
      const groups = [...layout.groups.values()]
      const measured = groups.filter(surveyable)
      const original=survey.model(id,measured.length)
      surveyed = observedBuilding(tile,id,measured.length,original)
      measured.forEach((wall, k) => {
        wall.reading = setback(tile,id,measured.length,k,wall)
        wall.record = surveyed?.wall(k)
        if(!excluded)attachOverhangs(tile,id,measured.length,k,wall)
        if (wall.record) {
          const mid = (wall.left + wall.right) / 2
          wall.street = Math.max(wall.base, ground(mid * wall.dx - wall.plane * wall.dz, mid * wall.dz + wall.plane * wall.dx))
        }
      })
      stitchWalls(layout,points,indices)
      const surfaces=new Set(groups.map(g=>g.surface??g))
      for(const wall of surfaces)if(wall.record)wall.record=mount(wall,wall.record)
      if (probe.wall) measured.forEach((wall,k) => probe.wall(tile,'models',id,k,wall,original?.wall(k)))
      for (const wall of surfaces) {
        if(wall.station)continue
        wall.party=!wall.bands && surveyable(wall) && partyWall(wall,base)
        // A mansard can belong to a façade group for texturing without
        // providing a single vertical triangle for a physical cornice.
        if (!wall.triangles || wall.party) continue
        if(applyRecess(wall,wall.reading,xyz,base)){
          returns(batch,wall,wall.record?.scan?.trim??finish.tint)
          if(wall.rim)drawRim(batch,wall)
        }
        registerFronts(tile.fronts, wall)
        trim(batch, wall, seed, modern, finish.material, wall.record)
      }
      stitchTextureFrames(layout,points,indices)
    }
    const facade = finish.tint
    const roof=surveyed?.roof ?? (modern?0x8795a1:tiles[seed%tiles.length])
    // Keep repaired walls separate so they can be clad and clipped normally
    // without shifting any index in the original facade survey.
    const {patches,skip}=bridge||excluded ? {patches:[]} : repairShell(points,indices,base,missingFaces,tile.key,id)
    const cover=far||bridge||excluded ? null : roofModel(tile,id,points,indices)
    const extra=layout && patches.length ? wallLayout(patches,patches.map((_,i)=>i)) : null
    if(layout)walls.model(points,indices,base)
    for(let i=0;i<indices.length+patches.length;i+=3) {
      const k=i-indices.length
      if(k<0 && (skip?.[i/3]||excluded?.[i/3]))continue
      const a=k<0?points[indices[i]]:patches[k]
      const b=k<0?points[indices[i+1]]:patches[k+1]
      const c=k<0?points[indices[i+2]]:patches[k+2]
      const abx=b[0]-a[0],aby=b[1]-a[1],abz=b[2]-a[2]
      const acx=c[0]-a[0],acy=c[1]-a[1],acz=c[2]-a[2]
      const nx=aby*acz-abz*acy,ny=abz*acx-abx*acz,nz=abx*acy-aby*acx
      const horizontal=Math.hypot(nx,nz)
      const wall=Math.abs(ny)<horizontal*.38
      if (bridge) {
        batch.face(a,b,c,null,wall?0x8e8073:0xb8aa98)
      } else if(!wall || far) {
        if(cover?.face(batch,i,a,b,c))continue
        batch.face(a,b,c,null,wall?facade:roof)
      } else {
        const raw=k<0?layout.faces[i/3]:extra.faces[k/3]
        const group=raw.surface??raw
        const tint=group.record?.tint ?? facade
        const A=wallPoint(group,a),B=wallPoint(group,b),C=wallPoint(group,c)
        if(a[1]===base && b[1]===base)foundation(walls,A,B,tint)
        if(b[1]===base && c[1]===base)foundation(walls,B,C,tint)
        if(c[1]===base && a[1]===base)foundation(walls,C,A,tint)
        if(group.party || k>=0 && (!group.triangles || group.triangles.length<2 || partyWall(group,base))) {
          walls.face(a,b,c,null,tint)
          continue
        }
        if (group.record) {
          dress(walls, sheet, [A, B, C], group, group.record, group.street,
            group.record.ground >= 2 && frontage(group))
          continue
        }
        const glassWall=modern
        const color=facade
        clad(walls,A,B,C,group.textureFrame??group,color,glassWall && !modern ? business : finish.material,glassWall, seed, false)
      }
    }
    cover?.finish(batch)
  }

  if(!far)walls.model()
  let outlines=0
  for(const [height,style,pitched,rings,name,clearance=0,piers] of footprints(tile)) {
    if(++outlines%3===0)yield
    if(isCampusModel(tile,rings)||isParillyFootprint(tile,rings)||sportsFootprint(tile,rings)||stationFootprint(tile,rings)||isLugdunumFootprint(tile,rings)||far && !skylineFootprint(tile,height,rings,clearance))continue
    const outline=rings[0]
    const x=outline[0]/10,z=outline[1]/10
    const seed=hash(x,z),h=height/10
    const finish = finishFor(x, z, seed, style, materials)
    const levels=[]
    for (let i=0;i<outline.length;i+=Math.max(1,Math.floor(outline.length/16))*2) {
      levels.push(ground(outline[i]/10,outline[i+1]/10))
    }
    levels.sort((a,b)=>a-b)
    const datum=levels[levels.length>>1]
    const base=datum+clearance/10
    const upper=datum+Math.max(h,clearance/10+.9)
    const top=clearance || name ? upper : Math.max(base+.9,roofTop(tile,rings,upper))
    let eave=top-(pitched?Math.min(2,(top-base)*.2):0)
    const tint = finish.tint
    const edges=rings.reduce((sum,ring)=>sum+ring.length/2,0)
    const key=footprintKey(rings)
    if(!far)resetRecesses(rings)
    const original=far||name?null:survey.footprint(key,edges)
    const surveyed=far||name?null:observedBuilding(tile,0x1000000+key,edges,original)
    const roof=surveyed?.roof ?? (style?0x889299:tiles[seed%5])
    let edge=0
    // Preserve interior courtyards. On small gabled blocks, use a pitched cap.
    const cap=pitched && rings.length===1 && outline.length===8
    if (!far) probe.footprint?.(tile, rings, { base, eave, top, clearance, style, pitched, name })
    // The survey frame stays tied to the original footprint (before the
    // roof survey shortens the upper wall or resolves a real ridge).
    const volume=!clearance&&volumeProfile(tile,rings,datum,h)
    const paint=!far&&volume&&campusStyle(tile,rings)
    const faceBatch=paint?campusCladding(walls,paint):clearance?batch:walls
    const cover=far||name||volume ? null : roofFootprint(tile,rings,eave,top,roof,base,tint,surveyed)
    if(volume)eave=volume.top
    else if(cover)eave=cover.eave
    for(const ring of rings)for(let i=0;i<ring.length;i+=2){
      const j=(i+2)%ring.length
      const ax=ring[i]/10,az=ring[i+1]/10,bx=ring[j]/10,bz=ring[j+1]/10
      const len=Math.hypot(ax-bx,az-bz)
      const A=[ax,eave,az],B=[bx,eave,bz]
      const bottom=clearance?base:basement(ax,az,bx,bz,base)-.55
      let record=paint?null:surveyed?.wall(edge)
      const slot=edge++
      const dx = (bx - ax) / (len || 1)
      const dz = (bz - az) / (len || 1)
      const left = ax * dx + az * dz
      const wall = { left, right: left + len, base, top: eave, dx, dz, plane: az * dx - ax * dz, record }
      if (record && len >= 2) {
        wall.street = clearance ? base : Math.max(base, ground((ax + bx) / 2, (az + bz) / 2))
        wall.record = record = mount(wall, record)
      }
      let corners=[[ax,bottom,az],[bx,bottom,bz],B,A]
      if(!far&&!name&&!clearance&&ring===outline && !volume &&
         applyRecess(wall,setback(tile,0x1000000+key,edges,slot,wall),rings,base)) {
        returns(batch,wall,record?.scan?.trim??tint,corners)
        corners=corners.map(p=>wallPoint(wall,p))
      }
      if(!far) probe.wall?.(tile,'footprints',key,slot,wall,original?.wall(slot))
      if(record && len >= 2) {
        const street = wall.street
        dress(faceBatch, sheet, corners, wall, record, street,
          record.ground >= 2 && !clearance && frontage(wall))
      } else {
        const bays=Math.max(1,Math.round(len/(style?2.45:2.8+seed%5*.18)))
        const floors=Math.max(1,Math.round((eave-base)/(style?3.7:3.26)))
        const v=(bottom-base)/(eave-base)*floors/4
        faceBatch.face(...corners,tint,far || len < 1.22 ? undefined : finish.material,1,1,
          [0,v,bays/4,v,bays/4,floors/4,0,floors/4])
      }
      if (!far && len >= 2.35 && !clearance) {
        if (ring === outline) {
          registerFronts(tile.fronts, wall)
          if(!paint)trim(batch, wall, seed, style, finish.material, record)
        }
      }
      if(!volume&&!cover&&cap){
        batch.face(A,B,[(ring[0]+ring[4])/20,top,(ring[1]+ring[5])/20],null,roof)
      } else if(!volume&&!cover&&eave<top){
        batch.face(A,B,[bx,top,bz],[ax,top,az],roof)
      }
    }
    if(volume)drawVolumes(paint?campusCladding(batch,paint):batch,volume,rings,tint,roof,volume.peak-volume.base>=35?business:finish.material,far)
    else if(cover)cover.draw(batch)
    else if(!cap)polygon(rings,(a,b,c)=>batch.face([a.x,top,a.y],[b.x,top,b.y],[c.x,top,c.y],null,roof))
    if(clearance && !far) {
      polygon(rings,(a,b,c)=>batch.face([a.x,base,a.y],[b.x,base,b.y],[c.x,base,c.y],null,0x897c70))
      for (const part of piers??[]) for(const ring of part)for(let i=0;i<ring.length;i+=2){
        const j=(i+2)%ring.length
        const ax=ring[i]/10,az=ring[i+1]/10,bx=ring[j]/10,bz=ring[j+1]/10
        const low=Math.min(datum,landHeight(ax,az),landHeight(bx,bz))-.65
        batch.face([ax,low,az],[bx,low,bz],[bx,base,bz],[ax,base,az],0xbcad96)
      }
    }
  }
  sheet?.finish()
}

export function architecture(tile,batch,materials,far=false) {
  for(const step of architectureSteps(tile,batch,materials,far));
}

export function landmarks({prop}) {
  prop(1350,351,-615,1,30,1,0xcfdbda)
}
