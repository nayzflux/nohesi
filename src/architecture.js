import { leCheval } from './enclosures.js'
import { ShapeUtils, Vector2 } from 'three'
import { registerFronts } from './storefronts.js'
import { buildings as cityModels } from './placement.js'
import monuments from './map/monuments.js'
import { unpack, tileId } from './lyon.js'
import { ground, landHeight, walkHeight } from './terrain.js'
import { reserve, roadCandidates, prism } from './clearance.js'
import { polygon } from './map-mesh.js'
import { wallLayout, clad, trim, probe, surveyable, footprintKey, ledger, dress, frontage, partyWall } from './facades.js'
import { surveyOf } from './survey.js'

const stone=[0xfff6e8,0xebb589,0xffddb4,0xecc697,0xf2c8a9,0xffe6c6,0xe6d7c3]
const tiles=[0xa9624d,0xc37851,0xa45640,0xb16c50,0x97594b]
const glass=[0x92adbb,0xb8cdda,0x98b1c2,0xd1d7da]
const hash=(x,z)=>Math.abs(Math.floor(x*43+z*79))
export const detailed=unpack(monuments).map(([id,p,idx])=>{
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

export function namedBuilding(x,z) {
  if(Math.hypot(x+1215,z-2798)<70) return 'museum'
  if(Math.hypot(x+863,z+499)<50) return 'basilica'
  if(Math.hypot(x-220,z+111)<65) return 'hotel'
  if(Math.hypot(x-228,z+1111)<23) return 'opera'
  if(Math.hypot(x-1564,z+362)<55) return 'pencil'
  if(Math.hypot(x-1350,z+615)<16) return 'incity'
  return ''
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

// The aligned M7, ramps and Galliéni tramway already build these decks.
// Clipping the older CityGML shells over the lanes left floating triangles.
// Match the actual survey anchors, never all bridges in a neighbourhood.
const replacedDecks=new Set([
  '-1996:-3436,1672,11838','-1996:-3155,1686,10579','-1996:-2843,1690,10666',
  '-996:-2593,1700,10067'
])

export function architecture(tile,batch,materials,far=false) {
  const {business,church,hall}=materials
  const raw=batch
  if (!far) {
    tile.fronts = []
    batch = reserve(batch,clearance)
  }
  const walls=far?batch:streetWalls(raw,batch)
  // Facades read from the survey of the real buildings, where there is one.
  const survey = far ? null : surveyOf(tile)
  const sheet = far ? null : ledger()
  for(const {id,key,coords,idx,tower} of detailed) {
    if(key!==tile.key||far&&!tower&&![16,27,45,311].includes(id))continue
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
    if(bridge && replacedDecks.has(tile.key+':'+xyz.slice(0,3).join(',')))continue
    let x=0,z=0,base=Infinity,top=-Infinity
    const points=[]
    for(let i=0;i<xyz.length;i+=3) {
      const p=[xyz[i]/10,xyz[i+1]/10,xyz[i+2]/10]
      points.push(p)
      x+=p[0];z+=p[2]
      base=Math.min(base,p[1]);top=Math.max(top,p[1])
    }
    x/=points.length;z/=points.length
    if(detailed.some(d=>Math.hypot(d.x-x,d.z-z)<(bridge?28:20)))continue
    const special=namedBuilding(x,z)
    if(special==='basilica'||special==='museum'||special==='hotel'||special==='opera')continue
    if(Math.hypot(x+879,z+678)<30 && top>360)continue
    if(far && !special && top-base<52) continue
    const modern=(!['basilica','hotel','pencil','opera'].includes(special) &&
      (top-base>40 || x>1320 && x<2250 && z>-740 && z<400 || z>1390 && x<-860))
    const seed=hash(x,z)
    const finish = finishFor(x, z, seed, modern, materials)
    const layout=far||bridge?null:wallLayout(points,indices)
    if (layout) probe.model?.(tile, id, layout, points, indices, special)
    let surveyed = null
    if (layout && !special) {
      const groups = [...layout.groups.values()]
      const measured = groups.filter(surveyable)
      surveyed = survey.model(id, measured.length)
      measured.forEach((wall, k) => {
        wall.record = surveyed?.wall(k)
        if (wall.record) {
          const mid = (wall.left + wall.right) / 2
          wall.street = Math.max(wall.base, ground(mid * wall.dx - wall.plane * wall.dz, mid * wall.dz + wall.plane * wall.dx))
        }
      })
      for (const wall of groups) {
        wall.party=surveyable(wall) && partyWall(wall,base)
        // A mansard can belong to a façade group for texturing without
        // providing a single vertical triangle for a physical cornice.
        if (!wall.triangles || wall.party) continue
        registerFronts(tile.fronts, wall)
        trim(batch, wall, seed, modern, finish.material, wall.record)
      }
    }
    const facade = finish.tint
    const roof=surveyed?.roof ?? (modern?0x8795a1:tiles[seed%tiles.length])
    // Keep repaired walls separate so they can be clad and clipped normally
    // without shifting any index in the original facade survey.
    const patches=bridge||special ? [] : missingFaces(points,indices,base)
    const extra=layout && patches.length ? wallLayout(patches,patches.map((_,i)=>i)) : null
    if(layout)walls.model(points,indices,base)
    for(let i=0;i<indices.length+patches.length;i+=3) {
      const k=i-indices.length
      const a=k<0?points[indices[i]]:patches[k]
      const b=k<0?points[indices[i+1]]:patches[k+1]
      const c=k<0?points[indices[i+2]]:patches[k+2]
      const abx=b[0]-a[0],aby=b[1]-a[1],abz=b[2]-a[2]
      const acx=c[0]-a[0],acy=c[1]-a[1],acz=c[2]-a[2]
      const nx=aby*acz-abz*acy,ny=abz*acx-abx*acz,nz=abx*acy-aby*acx
      const horizontal=Math.hypot(nx,nz)
      const wall=Math.abs(ny)<horizontal*.38
      // Some old city tiles combine towers with the shopping centre below.
      // Keep the shared podium, replacing only the tower by its dedicated mesh.
      if(top>220 && Math.max(a[1],b[1],c[1])>205 &&
         detailed.some(d=>d.tower && Math.hypot(d.x-a[0],d.z-a[2])<53))continue
      if (bridge) {
        batch.face(a,b,c,null,wall?0x8e8073:0xb8aa98)
      } else if(!wall || far) {
        let color=wall?facade:roof
        if(special==='pencil'&&a[1]>295) color=0x9ba6ac
        batch.face(a,b,c,null,color)
      } else {
        const group=k<0?layout.faces[i/3]:extra.faces[k/3]
        const tint=group.record?.tint ?? facade
        if(a[1]===base && b[1]===base)foundation(walls,a,b,tint)
        if(b[1]===base && c[1]===base)foundation(walls,b,c,tint)
        if(c[1]===base && a[1]===base)foundation(walls,c,a,tint)
        if(group.party || k>=0 && (!group.triangles || group.triangles.length<2 || partyWall(group,base))) {
          walls.face(a,b,c,null,tint)
          continue
        }
        if (group.record) {
          dress(walls, sheet, [a, b, c], group, group.record, group.street,
            group.record.ground >= 2 && frontage(group))
          continue
        }
        const glassWall=modern || special==='pencil'&&a[1]>210
        const color=special==='pencil'?0xc38261:facade
        clad(walls,a,b,c,group,color,glassWall && !modern ? business : finish.material,glassWall, seed, false)
      }
    }
  }

  if(!far)walls.model()
  for(const [height,style,pitched,rings,name,clearance=0,piers] of tile.buildings) {
    if(far && height<530)continue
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
    const top=datum+Math.max(h,clearance/10+.9)
    const eave=top-(pitched?Math.min(2,(top-base)*.2):0)
    const tint = finish.tint
    const edges=rings.reduce((sum,ring)=>sum+ring.length/2,0)
    const surveyed=far||name?null:survey.footprint(footprintKey(rings),edges)
    const roof=surveyed?.roof ?? (style?0x889299:tiles[seed%5])
    let edge=0
    // Preserve interior courtyards. On small gabled blocks, use a pitched cap.
    const cap=pitched && rings.length===1 && outline.length===8
    if (!far) probe.footprint?.(tile, rings, { base, eave, top, clearance, style, pitched, name })
    for(const ring of rings)for(let i=0;i<ring.length;i+=2){
      const j=(i+2)%ring.length
      const ax=ring[i]/10,az=ring[i+1]/10,bx=ring[j]/10,bz=ring[j+1]/10
      const len=Math.hypot(ax-bx,az-bz)
      const A=[ax,eave,az],B=[bx,eave,bz]
      const bottom=clearance?base:basement(ax,az,bx,bz,base)-.55
      const record=surveyed?.wall(edge++)
      const dx = (bx - ax) / (len || 1)
      const dz = (bz - az) / (len || 1)
      const left = ax * dx + az * dz
      const wall = { left, right: left + len, base, top: eave, dx, dz, plane: az * dx - ax * dz, record }
      const faceBatch=clearance?batch:walls
      if (record && len >= 2) {
        const street = clearance ? base : Math.max(base, ground((ax + bx) / 2, (az + bz) / 2))
        dress(faceBatch, sheet, [[ax,bottom,az],[bx,bottom,bz],B,A], wall, record, street,
          record.ground >= 2 && !clearance && frontage(wall))
      } else {
        const bays=Math.max(1,Math.round(len/(style?2.45:2.8+seed%5*.18)))
        const floors=Math.max(1,Math.round((eave-base)/(style?3.7:3.26)))
        const v=(bottom-base)/(eave-base)*floors/4
        faceBatch.face([ax,bottom,az],[bx,bottom,bz],B,A,tint,far || len < 1.22 ? undefined : finish.material,1,1,
          [0,v,bays/4,v,bays/4,floors/4,0,floors/4])
      }
      if (!far && len >= 2.35 && !clearance) {
        if (ring === outline) {
          registerFronts(tile.fronts, wall)
          trim(batch, wall, seed, style, finish.material, record)
        }
      }
      if(cap){
        batch.face(A,B,[(ring[0]+ring[4])/20,top,(ring[1]+ring[5])/20],null,roof)
      } else if(eave<top){
        batch.face(A,B,[bx,top,bz],[ax,top,az],roof)
      }
    }
    if(!cap)polygon(rings,(a,b,c)=>batch.face([a.x,top,a.y],[b.x,top,b.y],[c.x,top,c.y],null,roof))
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

export function landmarks({prop}) {
  // Gilded details on Fourvière and the metallic tower's antenna.
  for(const [x,z] of [[-898.6,-516.9],[-901.8,-490.4],[-841.4,-510.7],[-844.4,-484.1]]){
    for (const y of [309,321,329,334])prop(x,y,z,12.6,.7,12.6,0xe7d9bb,0,'drum')
    for(let i=0;i<12;i++){
      const a=i*Math.PI/6
      prop(x+5.85*Math.cos(a),326,z+5.85*Math.sin(a),.58,14,.58,0xfff0ce,a,'drum')
    }
  }
  // Open lattice above the belvedere, tapering to the antenna.
  const metal=0x5c5754
  for(let i=0;i<12;i++){
    const r=1.1+8*(1-i/12)**2,y=290+i*6
    for(let k=0;k<4;k++){
      const a=k*Math.PI/2, x=-879-r*Math.sin(a),z=-678+r*Math.cos(a)
      prop(x,y+3,z,2*r,.28,.28,metal,a)
      for(const s of [-1,1])prop(x,y+3,z,.29,Math.hypot(2*r,6),.29,metal,a,'box',0,s*Math.atan(r/3))
    }
  }
  prop(-879,309,-678,14,1.7,14,metal)
  prop(-879,360,-678,5,3,5,metal)
  prop(-879,369,-678,1,19,1,0x626678)
  prop(1350,351,-615,1,30,1,0xcfdbda)
  // Louis XIV and the stone plinth on Place Bellecour.
  const {x,z,yaw}=leCheval, y=walkHeight(x,z)
  const c=Math.cos(yaw),s=Math.sin(yaw)
  const bronze=0x354d46, patina=0x46635a, dark=0x273c38
  const piece=(u,v,w,a,b,d,tint,shape='box',roll=0)=>
    prop(x+c*u-s*w,y+v,z+s*u+c*w,a,b,d,tint,yaw,shape,0,roll)
  const oval=(u,v,w,a,b,d,tint=bronze,roll=0)=>piece(u,v,w,a,b,d,tint,'dome',roll)
  const limb=(u,v,U,V,w,r,tint=bronze)=>
    piece((u+U)/2,(v+V)/2,w,Math.hypot(U-u,V-v)+r*.45,r,r,tint,'box',Math.atan2(V-v,U-u))
  // Granite steps, a recessed die and a projecting cornice.
  piece(0,-.15,0,10,.88,7.16,0xbaaa9a)
  for(let i=0;i<4;i++)piece(0,.39+i*.2,0,9.5-i*.45,.2,6.65-i*.42,0xcbbbaf)
  piece(0,1.27,0,7.13,.36,4.52,0xa3917c)
  piece(0,1.53,0,6.9,.18,4.22,0xc3b3a1)
  piece(0,3.2,0,6.27,3.22,3.65,0x998473)
  piece(0,4.85,0,6.55,.18,3.85,0xc3b3a1)
  piece(0,5.04,0,6.86,.24,4.02,0xae9e8d)
  piece(0,5.24,0,7.1,.19,4.21,0xddcdb9)
  piece(0,5.41,0,6.54,.21,3.8,0xb7a692)
  piece(0,5.59,0,6,.18,3.24,dark)
  for(const side of [-1,1]){
    piece(0,3.85,side*1.846,2.38,.86,.075,0x867160)
    piece(0,3.85,side*1.893,2.17,.72,.03,0xac9580)
    // The reclining river allegories on either side of the pedestal.
    const u=side*1.16,w=side*2.08
    oval(-.4*u,1.6,w,2.85,.56,.64,dark)
    oval(u,1.95,w,1.95,.88,.84,bronze,side*.4)
    oval(u*1.62,2.5,w,.56,.71,.56,patina)
    limb(u,2.2,u*.28,1.83,w+side*.27,.2,patina)
  }
  // The horse stands on three hooves. The raised foreleg folds at the knee.
  oval(-.3,7.69,0,4.45,1.64,1.44)
  oval(-1.75,7.66,0,1.94,1.88,1.56)
  oval(1.14,7.82,0,1.52,1.91,1.35)
  for(const side of [-1,1]){
    const w=side*.45
    const ankle=side<0?-2.37:-1.39
    limb(-1.7,7.57,-1.98,6.66,w,.49)
    limb(-1.98,6.66,ankle,5.88,w,.24)
    oval(ankle+.05,5.79,w,.47,.3,.34,dark)
  }
  limb(1.18,7.7,.98,5.89,.44,.28)
  oval(1.09,5.79,.44,.47,.3,.34,dark)
  limb(1.2,7.56,2,6.93,-.43,.34)
  limb(2,6.93,1.52,6.36,-.43,.23)
  oval(1.56,6.27,-.43,.4,.32,.32,dark)
  oval(1.52,8.69,0,2.78,1.13,1.23,bronze,1.12)
  oval(1.51,9.12,0,2.04,.43,.84,dark,1.12)
  oval(2.42,9.45,0,1.64,.82,.86,patina,-.58)
  oval(2.96,9.08,0,.64,.59,.65,dark)
  for(const side of [-1,1]){
    piece(2.03,9.92,side*.24,.18,.53,.2,bronze,'spire',-.24)
    limb(.84,9.04,2.86,9.09,side*.42,.056,dark)
  }
  oval(-2.71,7.16,0,2.41,.56,.65,dark,1.18)
  oval(-2.93,6.45,0,1.42,.51,.5,bronze,1.33)
  // Draped coat, boots, curls and the extended arm.
  oval(-.25,8.59,0,2.1,1.06,1.68,dark)
  oval(-.24,9.29,0,1.24,1.83,1.14,patina,-.12)
  oval(-1.08,9.12,0,2.15,.63,1.3,bronze,.52)
  oval(-.26,10.36,0,.93,1.08,.94,dark)
  oval(.04,10.37,0,.72,.91,.77,patina)
  for(const side of [-1,1]){
    limb(-.22,8.83,.56,8.14,side*.75,.39,patina)
    limb(.56,8.14,.36,7.27,side*.84,.29)
    oval(.56,7.26,side*.84,.68,.27,.34,dark)
  }
  limb(.03,9.67,1.05,9,.51,.29)
  limb(.02,9.74,1.18,9.85,-.54,.33,patina)
  limb(1.18,9.85,2.02,10.08,-.54,.24)
  oval(2.1,10.1,-.54,.45,.25,.3,patina)
}
