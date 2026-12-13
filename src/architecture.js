import { ShapeUtils, Vector2 } from 'three'
import { registerFronts } from './storefronts.js'
import { buildings as cityModels } from './placement.js'
import monuments from './map/monuments.js'
import { unpack, tileId } from './lyon.js'
import { ground, landHeight, walkHeight } from './terrain.js'
import { reserve } from './clearance.js'
import { polygon } from './map-mesh.js'
import { wallLayout, clad, trim, probe, surveyable, footprintKey, ledger, dress, frontage, partyWall } from './facades.js'
import { surveyOf } from './survey.js'

const stone=[0xfff6e8,0xebb589,0xffddb4,0xecc697,0xf2c8a9,0xffe6c6,0xe6d7c3]
const tiles=[0xa9624d,0xc37851,0xa45640,0xb16c50,0x97594b]
const glass=[0x92adbb,0xb8cdda,0x98b1c2,0xd1d7da]
const hash=(x,z)=>Math.abs(Math.floor(x*43+z*79))
const detailed=unpack(monuments).map(([id,p,idx])=>{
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

function namedBuilding(x,z) {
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
  for(const start of boundary.keys()) {
    const ring=[]
    let prev=-1, at=start
    do {
      const neighbours=boundary.get(at)
      if(neighbours?.length!==2)break
      boundary.delete(at)
      ring.push(points[at])
      const next=neighbours[0]===prev ? neighbours[1] : neighbours[0]
      prev=at
      at=next
    } while(at!==start)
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
function foundation(batch,a,b,tint) {
  const steps=Math.ceil(Math.hypot(b[0]-a[0],b[2]-a[2])/2)
  let low=a[1]
  for(let i=0;i<=steps;i++) {
    const t=i/steps
    const y=landHeight(a[0]+(b[0]-a[0])*t,a[2]+(b[2]-a[2])*t)
    if(y<low)low=y
  }
  if(low<a[1])batch.face(a,b,[b[0],low-.35,b[2]],[a[0],low-.35,a[2]],tint)
}

export function architecture(tile,batch,materials,far=false) {
  const {business,church,hall}=materials
  if (!far) {
    tile.fronts = []
    batch = reserve(batch,{margin:.28,bottom:-.38,top:4.15,tunnelTop:6.05})
  }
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
        if(a[1]===base && b[1]===base)foundation(batch,a,b,tint)
        if(b[1]===base && c[1]===base)foundation(batch,b,c,tint)
        if(c[1]===base && a[1]===base)foundation(batch,c,a,tint)
        if(group.party || k>=0 && (!group.triangles || group.triangles.length<2 || partyWall(group,base))) {
          batch.face(a,b,c,null,tint)
          continue
        }
        if (group.record) {
          dress(batch, sheet, [a, b, c], group, group.record, group.street,
            group.record.ground >= 2 && frontage(group))
          continue
        }
        const glassWall=modern || special==='pencil'&&a[1]>210
        const color=special==='pencil'?0xc38261:facade
        clad(batch,a,b,c,group,color,glassWall && !modern ? business : finish.material,glassWall, seed, false)
      }
    }
  }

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
      const bottom=clearance?base:Math.min(base,landHeight(ax,az),landHeight(bx,bz))-.55
      const record=surveyed?.wall(edge++)
      const dx = (bx - ax) / (len || 1)
      const dz = (bz - az) / (len || 1)
      const left = ax * dx + az * dz
      const wall = { left, right: left + len, base, top: eave, dx, dz, plane: az * dx - ax * dz }
      if (record && len >= 2) {
        const street = clearance ? base : Math.max(base, ground((ax + bx) / 2, (az + bz) / 2))
        dress(batch, sheet, [[ax,bottom,az],[bx,bottom,bz],B,A], wall, record, street,
          record.ground >= 2 && !clearance && frontage(wall))
      } else {
        const bays=Math.max(1,Math.round(len/(style?2.45:2.8+seed%5*.18)))
        const floors=Math.max(1,Math.round((eave-base)/(style?3.7:3.26)))
        const v=(bottom-base)/(eave-base)*floors/4
        batch.face([ax,bottom,az],[bx,bottom,bz],B,A,tint,far || len < 1.22 ? undefined : finish.material,1,1,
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
  const x=-126,z=15,y=walkHeight(x,z)
  const bronze=0x38504a
  for(let i=0;i<3;i++)prop(x,y+.22+i*.4,z,10-i,.48,6-i,0xc6b09b,.37)
  prop(x,y+3.1,z,6,4,3.8,0x96826c,.37)
  prop(x,y+5.25,z,6.6,.4,4.2,0xdcc6ac,.37)
  prop(x,y+7.5,z,4.6,1.9,1.45,bronze,.37,'dome')
  for(const side of [-1,1]) for(const end of [-1,1])prop(x+end*1.35,y+6.6,z+side*.4+end*.47,.35,2.4,.34,bronze,.37,'box',0,end*.13)
  prop(x+1.7,y+8.65,z+.6,.86,2.4,.9,bronze,.37,'drum',0,-.35)
  prop(x+2.35,y+9.54,z+.85,1.6,.8,.82,bronze,.37,'dome')
  prop(x,y+9.2,z,1.1,2.5,1.2,bronze,0,'drum')
  prop(x,y+10.75,z,.9,1,.86,bronze,0,'crown')
  prop(x+.85,y+9.8,z+.3,1.8,.34,.33,bronze,.37)
}
