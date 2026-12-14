// Compare the complete exterior edge set with the original CityGML shell.
// Geometry introduced at arch reveals and ledges is tested independently.
import assert from 'node:assert/strict'
import { inflateSync } from 'node:zlib'
import original from '../src/map/monuments.js'
import extraShells, { landmarkBlocks, replacedCity, replacedOSM, municipalFallback } from '../src/map/landmark-extra.js'
import cityModelData from '../src/map/models.js'
import cityTiles from '../src/map/tiles.js'
import municipal from '../src/map/municipal.js'
import modelsById, { locations } from '../src/map/landmark.js'
import { reserve } from '../src/clearance.js'
import { createHash } from 'node:crypto'
import { drawLandmark,drawFarLandmark } from '../src/landmark.js'

const unpack=s=>JSON.parse(inflateSync(Buffer.from(s,'base64')))
const records=[...unpack(original),...unpack(extraShells)]
assert.equal(records.length,new Set(records.map(([id])=>id)).size)
for(const [key,ids] of Object.entries(replacedCity)) {
  const rows=cityModelData[key]?unpack(cityModelData[key]):[]
  if(municipal[key]) {
    const [version,first,owners,extra]=unpack(municipal[key])
    assert.equal(version,1)
    assert.equal(first,rows.length)
    rows.push(...extra)
    for(const id of municipalFallback[key]??[])assert.ok(owners.some(([i])=>i===id))
  }
  for(const id of ids)assert.ok(rows[id] && !rows[id][0])
}
for(const [key,ids] of Object.entries(replacedOSM)) {
  const rows=unpack(cityTiles[key])[3]
  for(const id of ids)assert.ok(rows[id])
  if(municipal[key]){
    const owners=unpack(municipal[key])[2]
    for(const id of ids)assert.ok(!owners.some(([i])=>i===id))
  }
}
for(const blocks of Object.values(landmarkBlocks))for(const [rings,y,top] of blocks) {
  assert.ok(y<top)
  assert.ok(rings.length>0&&rings.every(r=>r.length>=6&&r.length%2===0))
}
const point=p=>p.map(v=>Math.round(v*1000)).join('/')
// A scan correction can move the *whole* edge of a formerly open or
// non-manifold CityGML component. Check its endpoints in corrected space.
// Duplicate source vertices at the same position must still coincide.
function reference(id,input) {
  const packet=inflateSync(Buffer.from(modelsById[id],'base64'))
  if(packet.readUInt16LE(0)<3)return input
  const out=input.slice(),seen=new Set(),moved=new Map()
  for(let i=0;i<packet.readUInt16LE(12);i++) {
    const p=14+8*i,j=packet.readUInt16LE(p)
    assert.ok(j>0&&j<input.length&&!seen.has(j))
    seen.add(j)
    out[j]=input[j].map((x,k)=>x+packet.readInt16LE(p+2+k*2)/100)
  }
  for(let i=0;i<input.length;i++) {
    const key=point(input[i]),value=point(out[i])
    if(moved.has(key))assert.equal(value,moved.get(key),'Split shared point in '+id)
    moved.set(key,value)
  }
  return out
}

// A fallback CityGML block can have a perfectly closed shell and still
// have lost its surveyed entrance, gallery or chapel during a re-bake.
// Identifiers are architectural profiles written by landmark_model.py.
const silhouettes={
  1008:[73],       // Mosaic on the rue de Créqui elevation
  1036:[17,39],    // Mairie du 7e, balconies above the rusticated base
  1041:[71,72],    // Manufacture industrial sashes and the glazed wing
  1047:[74],       // Charlemagne red metal fascia
  1088:[71],       // Glazed arena facets
  1278:[61],       // Coupled arches of the former seminary
  1401:[62,63,65,67,68], // Cross, pediment, oval and paired scrolls
  1402:[62,70],    // CPE pavilion and projecting porch
  1403:[43,75],    // Fourvière campus chapel and retaining walls
  1404:[17,63],    // Place Saint-Jean balcony and pediment
  1405:[13,48],    // Small chapel and courtyard portal
  1406:[51,64],    // Glazed gallery and school louvers
  1411:[62,65,81,83], // Saint-Irénée, elevated threshold and forecourt stairs
  1412:[79,48],    // Gadagne stone cross windows, timber entrances
  1413:[1,45,81],  // Montchat clock and portal
  1414:[27,65,81], // Angled entrance with figures on quai Saint-Vincent
  1415:[62,81],    // Bon-Pasteur high doors without stairs
  1416:[1,32,63],  // Saint-François de Sales, pediment above the door
  1417:[43,45,82], // Loge du Change, calendar on the left, clock on the right
  1418:[7,32,84],  // Saint-Pothin columns, recessed entrance and steps
  1419:[13,81],    // Rose and Romanesque archivolt
  1420:[48,46,63], // Grand Temple
  1421:[4,80],     // Saint-Augustin arch and patterned brick band
  1422:[77,78,79], // Maison des Avocats loggias
  1423:[79,48],    // Musée de l'Imprimerie
  1424:[34,45,63]  // Saint-Polycarpe crest, clock and pediment
}
for(const id of Object.keys(silhouettes))assert.ok(id in locations,'Missing landmark '+id)

// A sculpted tympanum or clock may start with a fan triangle. Read the
// actual shell boundary from the packet instead of looking for a quad.
const stairEnvelopes=new Map()
function stairEnvelope(id,packet,at,count) {
  // A verified exterior flight, unlike the usual shallow surface trim,
  // runs past the footprint of the CityGML wall. Only permit overflow
  // inside the surveyed stair's own oriented box, from sill to grade.
  for(let i=0;i<count;i++){
    const p=at+21*i
    if(packet[p+19]!==83)continue
    assert.equal(id,1411)
    const coords=records.find(r=>r[0]===id)[1]
    const vector=offset=>[0,2,4].map(j=>packet.readInt16LE(p+offset+j)/100)
    const origin=vector(0).map((v,j)=>v+coords[j]/10)
    const span=vector(6)
    const width=Math.hypot(...span),run=packet[p+18]*.03,height=vector(12)[1]
    assert.ok(width>7.5&&width<9.5&&run>7&&run<=7.6&&height>2.2&&height<2.6)
    const u=span[0]/width,v=span[2]/width
    return point=>{
      const x=point[0]-origin[0],z=point[2]-origin[2],y=point[1]-origin[1]
      const along=x*u+z*v,deep=x*v-z*u
      return along>=-.31&&along<=width+.31&&deep>=-.06&&deep<=run+.06&&y>=-.06&&y<=height+.41
    }
  }
  return ()=>false
}
function shellCount(id) {
  const data=inflateSync(Buffer.from(modelsById[id],'base64'))
  let at=data.readUInt16LE(0)===3?14+data.readUInt16LE(12)*8:12
  const count=data.readUInt16LE(2),shells=data.readUInt16LE(8)
  const shades=data.subarray(at,at+count)
  let n=count
  at+=count
  for(const s of shades) {
    if(s===254)at+=12
    if(s===255)n--
  }
  for(let i=0;i<shells;i++){
    const anchors=data.readUInt16LE(at),len=data.readUInt16LE(at+2),faces=data.readUInt16LE(at+4)
    n+=faces
    at+=6+2*anchors+(len-anchors)*6+len*4+faces*6
  }
  if(silhouettes[id]){
    const counts=new Map()
    for(let i=0;i<data.readUInt16LE(10);i++){
      const k=data[at+21*i+19]
      counts.set(k,(counts.get(k)??0)+1)
    }
    for(const kind of silhouettes[id])assert.ok(counts.has(kind),'Missing landmark profile '+id+'/'+kind)
    if(id===1415)assert.equal(counts.get(81),3)
    if(id===1418)assert.equal(counts.get(7),8)
    if(id===1422)assert.deepEqual([counts.get(77),counts.get(78)],[4,8])
    if(counts.has(83))stairEnvelopes.set(id,stairEnvelope(id,data,at,data.readUInt16LE(10)))
  }
  return n
}
function toggle(edges,tri) {
  const keys=tri.map(point)
  for(let i=0;i<3;i++) {
    const a=keys[i],b=keys[(i+1)%3]
    if(a===b)continue
    const k=a<b?a+':'+b:b+':'+a
    if(!edges.delete(k))edges.add(k)
  }
}
let models=0,surfaces=0,details=0,extra=0,streets=0,openings=0,skyline=0
for(const [id,p,idx] of records) {
  const coords=Array.from({length:p.length/3},(_,i)=>p.slice(3*i,3*i+3).map(t=>t/10))
  assert.equal(drawLandmark(id,null,true,coords,idx),false)
  if(!(id in locations)) {
    assert.equal(drawLandmark(id,null,false,coords,idx),false)
    continue
  }
  const tile=k=>Math.floor(coords.reduce((sum,c)=>sum+c[k],0)/coords.length/240)
  assert.equal(locations[id],tile(0)*1000+tile(2))
  const bounds=[0,1,2].map(axis=>{
    const values=coords.map(c=>c[axis])
    return [Math.min(...values)-4,Math.max(...values)+(axis===1?6.06:4)]
  })
  const edges=new Set(),ref=reference(id,coords)
  let face=0
  const skylineBatch={face(a,b,c,d,tint,material){
    const pts=d?[a,b,c,d]:[a,b,c]
    assert.ok(pts.every(p=>p.length===3&&p.every(Number.isFinite)))
    if(material)assert.ok(face>=idx.length&&material.userData.glazing&&material.vertexColors&&!material.map)
    assert.ok(Number.isInteger(tint))
    if(face<idx.length)for(const p of pts)assert.deepEqual(p,ref[idx[face++]])
    skyline+=d?2:1
  }}
  assert.ok(drawFarLandmark(id,skylineBatch,coords,idx))
  assert.equal(face,idx.length)
  for(let i=0;i<idx.length;i+=3)toggle(edges,[ref[idx[i]],ref[idx[i+1]],ref[idx[i+2]]])
  const shell=shellCount(id)
  let triangles=0,ornaments=0,painted=0
  const materials=new Set()
  const batch={face(a,b,c,d,tint,material,u,v,uv){
    const tri=d?[a,b,c,d]:[a,b,c]
    assert.ok(tri.every(p=>p.length===3&&p.every(Number.isFinite)))
    assert.ok(tri.every(p=>p.every((x,j)=>x>=bounds[j][0]&&x<=bounds[j][1])||stairEnvelopes.get(id)?.(p)), 'Out-of-bounds detail '+id)
    assert.ok(Number.isInteger(tint))
    if(triangles>=shell)ornaments+=d?2:1
    else {
      assert.ok(!d)
      toggle(edges,tri)
      triangles++
    }
    if(!material)return
    if(!material.map) {
      assert.ok(ornaments>0&&material.userData.glazing&&material.vertexColors)
      assert.ok(!material.userData.local&&!material.transparent)
      return
    }
    assert.ok(uv.length===6&&uv.every(x=>Number.isFinite(x)&&x>=0&&x<=1))
    materials.add(material)
    painted++
  }}
  const fronts=[]
  assert.equal(drawLandmark(id,batch,false,coords,idx,undefined,fronts),true)
  assert.deepEqual(coords.flat().map(n=>Math.round(n*10)),p,'Mutated source shell '+id)
  for(const front of fronts) {
    assert.ok(front.landmark && front.side===1 && front.end>front.start+2.35)
    streets++
    for(const light of front.openings??[]) {
      openings++
      assert.ok(light.u-light.w*.5>=front.start && light.u+light.w*.5<=front.end)
      assert.ok(light.w>0 && light.h>0)
    }
  }
  assert.equal(edges.size,0,'Open or mismatched shell seam in '+id)
  assert.equal(triangles,shell)
  assert.ok(painted>0)
  assert.equal(materials.size,1)
  for(const mat of materials) {
    assert.ok(mat.userData.local&&mat.userData.wall)
    assert.ok(mat.userData.glazing&&!mat.transparent&&!mat.alphaTest)
    const {width:w,height:h,data}=mat.map.image
    const atlas=inflateSync(Buffer.from(modelsById[id],'base64')).subarray(-w*h)
    for(let i=0;i<atlas.length;i++) {
      const sample=atlas[i]
      assert.ok((sample&63)<48)
      assert.equal(data[i*4+3],(sample>>6)*85)
      if(sample>=64)assert.ok([0,6,25,26,27,30].includes(sample&63))
    }
    mat.map.dispose()
    mat.dispose()
  }
  if(process.argv.includes('--roads')) {
    const capture=fast=>{
      const hash=createHash('sha256')
      const raw={face(a,b,c,d,tint,m,u,v,uv){
        hash.update(JSON.stringify([a,b,c,d,tint,uv]))
      }}
      const clipped=reserve(raw,{margin:.28,bottom:-.38,top:4.15,tunnelTop:6.05})
      drawLandmark(id,clipped,false,coords,idx,fast?raw:undefined,[])
      return hash.digest('hex')
    }
    assert.equal(capture(true),capture(false),'Unsafe road shortcut for '+id)
  }
  console.log(id,triangles-idx.length/3,'relief triangles,',ornaments,'detail triangles,',painted,'painted')
  surfaces+=painted
  details+=ornaments
  extra+=triangles-idx.length/3
  models++
}
assert.equal(models,Object.keys(locations).length)
assert.ok(models&&extra&&details&&surfaces)
console.log({models,surfaces,details,extra,streets,openings,skyline})
