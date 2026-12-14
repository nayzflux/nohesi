import test from 'node:test'
import assert from 'node:assert/strict'
import { buildings, footprints } from '../src/placement.js'
import { terrain } from '../src/terrain.js'
import { footprintKey } from '../src/facades.js'
import packed from '../src/map/roof.js'
import { shell, wings } from '../src/roof-shapes.js'
import { sectioned } from '../src/roof-sections.js'
import { adorn } from '../src/roof-detail.js'
import { distantRoof, roofModel, roofFootprint, flatRoof } from '../src/roof.js'
import { roofTop } from '../src/roof-level.js'
import peaks from '../src/map/roof-level.js'
import { unpack } from '../src/lyon.js'
import tiles from '../src/map/tiles.js'
import campus from '../src/map/campus-owners.js'
import campusExtra from '../src/map/campus-extra.js'

const capture=()=> {
  const covers=[], details=[]
  return {
    covers,details,
    face(a,b,c,d,colour,material,u,v,uv,attrs) {
      const points=d?[a,b,c,d]:[a,b,c]
      for (const p of points) assert.ok(p.length===3 && p.every(Number.isFinite))
      if (material && attrs[0]>=0) {
        assert.equal(d,null)
        assert.ok((b[0]-a[0])*(c[2]-a[2])<=(b[2]-a[2])*(c[0]-a[0]))
        assert.equal(uv.length,6)
        assert.equal(attrs.length,6)
        assert.ok([...uv,...attrs].every(Number.isFinite))
        covers.push({points,colour,material,uv,attrs})
      } else details.push({points,colour})
    }
  }
}

function area([a,b,c]) {
  return Math.abs((b[0]-a[0])*(c[2]-a[2])-(b[2]-a[2])*(c[0]-a[0]))*.5
}
const envelope=(rings,base=284)=>({rings,original:298,top:300,base,tint:0xe5ccab})
const sample={colour:0xb27654,style:9,angle:0}

test('all fitted roofs preserve an L-shaped block with an interior well',()=>{
  const rings=[[0,0,180,0,180,100,100,100,100,180,0,180],[30,30,30,70,70,70,70,30]]
  for (const angle of [0,.163,1.35]) for (let kind=0;kind<=11;kind++) {
    const cap=shell(envelope(rings),{...sample,angle,kind,rise:kind?2:0})
    const batch=capture()
    cap.draw(batch)
    let total=0
    for (const {points} of batch.covers) {
      total+=area(points)
      for (const [x,y,z] of points) {
        assert.ok(y>=cap.eave-1e-6 && y<=300+1e-6)
        assert.ok(x<10.00001 || z<10.00001)
        assert.ok(x<3.00001 || z<3.00001 || x>6.99999 || z>6.99999)
      }
    }
    assert.ok(Math.abs(total-244)<1e-6,String(kind)+' area '+total)
  }
})

test('the asymmetric ridge and its infilled gable meet at the surveyed offset',()=>{
  const rings=[[0,0,160,0,160,100,0,100]]
  const cap=shell(envelope(rings),{...sample,kind:9,rise:3})
  const batch=capture()
  cap.draw(batch)
  assert.equal(cap.eave,297)
  for (const x of [0,16]) {
    const ridge=p=>Math.abs(p[0]-x)<1e-6 && Math.abs(p[1]-300)<1e-6 && Math.abs(p[2]-3.8)<1e-6
    assert.ok(batch.covers.some(({points})=>points.some(ridge)))
    assert.ok(batch.details.some(({points,colour})=>colour===0xe5ccab && points.some(ridge)))
  }
  const carport=shell(envelope(rings,299),{...sample,kind:9,rise:3})
  assert.equal(carport.eave,300)
})

test('independent falls from the same ridge preserve both eaves and gable colours',()=>{
  const rings=[[0,0,160,0,160,100,0,100]]
  const profile={fraction:.35,left:2,right:3}
  const cap=shell({...envelope(rings),edgeColour:i=>0xcc8860+i},{...sample,kind:253,rise:3,profile})
  const batch=capture()
  cap.draw(batch)
  for (const [z,y] of [[0,298],[3.5,300],[10,297]]) {
    const point=p=>Math.abs(p[2]-z)<1e-6 && Math.abs(p[1]-y)<1e-6
    assert.ok(batch.covers.some(f=>f.points.some(point)))
  }
  assert.ok(batch.details.some(f=>f.colour===0xcc8860))
  assert.ok(batch.details.some(f=>f.colour===0xcc8861))
  assert.ok(batch.details.some(f=>f.colour===0xcc8863))
})

test('a stack requires full support and its foot follows the supporting slope',()=>{
  const batch=capture(), site={x:0,z:0,w:1,d:1,h:1,angle:0,kind:0}
  const ground=(x,z)=>300+z*.5
  adorn(batch,site,(x,z)=>x<.4 ? ground(x,z) : undefined,0xb9885d)
  assert.equal(batch.details.length,0)
  adorn(batch,site,ground,0xb9885d)
  assert.ok(batch.details.length>8)
  for (const {points} of batch.details.slice(0,4))
    for (const [x,y,z] of points.slice(0,2)) assert.ok(Math.abs(y-ground(x,z)+.065)<1e-6)
})

test('joined wings close both height steps around a notch without walling across its opening',()=>{
  const rings=[[0,0,180,0,180,180,0,180,0,120,100,120,100,60,0,60]]
  const wingsData=[
    {angle:0,kind:0,offset:0,rise:0,style:0,colour:0xb6b8bf},
    {angle:0,kind:1,offset:2,rise:2,style:9,colour:0xc57961}
  ]
  for (const distance of [6,10]) {
    const cover=wings(envelope(rings),0,distance,wingsData)
    const batch=capture()
    cover.draw(batch)
    assert.equal(cover.eave,296)
    assert.ok(Math.abs(batch.covers.reduce((s,f)=>s+area(f.points),0)-264)<1e-6)
    const steps=batch.details.filter(f=>f.colour===0xe5ccab && f.points.every(p=>p[0]===distance))
    const length=steps.reduce((s,f)=>s+Math.abs(f.points[0][2]-f.points[1][2]),0)
    // At x=10 the outer face follows the notch itself, between the joins.
    assert.equal(length,distance===6?12:18)
    if (distance===6) for (const f of steps)
      assert.ok(f.points.every(p=>p[2]<=6) || f.points.every(p=>p[2]>=12))
  }
  assert.equal(wings(envelope(rings,295),0,10,wingsData),null)
})

test('Rue de Savoie roof survey binds only to the actual packed mesh',()=>{
  const tile={key:-1002}, id=15
  const [,xyz,indices]=buildings(tile)[id]
  const points=[]
  for (let i=0;i<xyz.length;i+=3) points.push(xyz.slice(i,i+3).map(n=>n/10))
  const original=JSON.stringify(points)
  const cover=roofModel(tile,id,points,indices)
  assert.ok(cover)
  assert.ok(distantRoof(tile,id)>0)
  const batch=capture()
  cover.finish(batch)
  assert.equal(batch.details.length,0)
  for (let i=0;i<indices.length;i+=3) {
    const a=points[indices[i]], b=points[indices[i+1]], c=points[indices[i+2]]
    if (cover.face(batch,i,a,b,c)) assert.deepEqual(new Set(batch.covers.at(-1).points),new Set([a,b,c]))
  }
  cover.finish(batch)
  assert.ok(batch.covers.length>3)
  assert.equal(new Set(batch.covers.map(c=>c.material)).size,1)
  assert.equal(original,JSON.stringify(points))
  assert.equal(roofModel(tile,id,points,indices.slice().reverse()),null)
  assert.equal(roofModel(tile,id,points,indices.slice(3)),null)
})

test('tiles absent from the stream use the original building renderer',()=>{
  const tile={key:999999}
  assert.equal(distantRoof(tile,0),undefined)
  assert.equal(roofModel(tile,0,[],[]),null)
  assert.equal(roofFootprint(tile,[[]]),null)
  assert.equal(flatRoof(tile,[[]]),null)
})

test('absolute NGF peaks work without a streamed tile and reject stale courtyard geometry',()=>{
  assert.equal(roofTop({key:999999},[[]],187.32),187.32)
  let exercised=false
  for (const [n,[k,payload]] of Object.entries(peaks).entries()) {
    if (n%89!==0 && !campus[k] && !campusExtra[k]) continue
    const tile={key:Number(k)}, rows=unpack(tiles[k])[3]
    let found=0
    for (const [,,,rings,name,clearance] of rows) {
      const top=roofTop(tile,rings,null)
      if (top==null) continue
      assert.ok(!name&&!clearance)
      assert.ok(top>150&&top<600)
      const handle=footprintKey(rings)
      assert.ok(!campus[k]?.includes(handle) && !campusExtra[k]?.includes(handle))
      found++
      if (!exercised) {
        assert.equal(roofTop(tile,rings,197.123),top)
        const stale=[...rings,[0,0,10,0,10,12,0,12]]
        assert.equal(roofTop(tile,stale,197.123),197.123)
        exercised=true
      }
    }
    assert.equal(found,payload.length/8)
  }
  assert.ok(exercised)
})

test('a municipal gable and its OSM fallback keep separate surveys on a mixed tile',()=>{
  const tile=terrain(120,-2760)
  assert.equal(tile.key,-12)
  const mesh=buildings(tile), id=13
  const [,xyz,indices]=mesh[id], points=[]
  for (let i=0;i<xyz.length;i+=3) points.push(xyz.slice(i,i+3).map(n=>n/10))
  const cover=roofModel(tile,id,points,indices)
  assert.ok(cover)
  assert.equal(roofModel(tile,0,points,indices),null)
  assert.ok(distantRoof(tile,0)>0 && distantRoof(tile,id)>0)
  const batch=capture()
  for (let i=0;i<indices.length;i+=3)
    cover.face(batch,i,points[indices[i]],points[indices[i+1]],points[indices[i+2]])
  cover.finish(batch)
  assert.ok(batch.covers.length>=18 && batch.details.length>0)
  assert.ok(new Set(batch.covers.map(c=>c.colour)).size>1)
  for (const handle of [3696418,3276014]) {
    const row=tile.buildings.find(b=>footprintKey(b[3])===handle)
    assert.ok(row && !footprints(tile).includes(row))
    assert.ok(distantRoof(tile,'f'+handle)>0)
    assert.ok(flatRoof(tile,row[3]))
  }
})

test('a late survey can arrive on the same tile and also serve a flat volume LOD',()=>{
  const tile={key:-10000}
  const encoded=packed[tile.key]
  assert.ok(encoded)
  const [, , , rings]=terrain(-2266,195).buildings.find(b=>footprintKey(b[3])===6144908)
  const id='f'+footprintKey(rings)
  try {
    packed[tile.key]=undefined
    assert.equal(distantRoof(tile,id),undefined)
    assert.equal(flatRoof(tile,rings),null)
  } finally {
    packed[tile.key]=encoded
  }
  const colour=distantRoof(tile,id)
  assert.ok(colour>0)
  const batch=capture()
  flatRoof(tile,rings)(batch,[0,285,0],[1,285,0],[0,285,1])
  assert.equal(batch.covers[0].colour,colour)
  const cap=roofFootprint(tile,rings,286,288,0xbc7054,278,0xeaab73)
  assert.ok(cap && cap.eave>278 && cap.eave<=288)
  cap.draw(batch)
  assert.ok(batch.covers.length>=3)
})

test('two measured gables share a closed step interrupted by the light well',()=>{
  const rings=[[0,0,180,0,180,160,0,160],[50,60,50,100,90,100,90,60]]
  const bytes=[]
  const word=n=>bytes.push(n&255,n>>8&255)
  let stamp=2166136261
  for (const ring of rings) for (const n of [ring.length,...ring])
    stamp=Math.imul(stamp^(n&65535),16777619)
  word(160)
  word(2960)
  word(stamp)
  word(stamp>>16)
  bytes.push(0)
  word(16384)
  word(800)
  for (const [a,b] of [[296,300],[294,306]]) {
    bytes.push(2)
    for (const [s,h] of [[512,a],[-512,b]]) {
      word(0)
      word(s)
      word(h*50)
      word(22)
      bytes.push(1)
    }
  }
  const data={bytes,u16:i=>bytes[i]|bytes[i+1]<<8}
  const cap=sectioned(envelope(rings),data,0,0,()=>0xa84b33)
  const batch=capture()
  cap.draw(batch)
  assert.equal(cap.eave,296)
  assert.ok(Math.abs(batch.covers.reduce((s,f)=>s+area(f.points),0)-272)<1e-6)
  for (const [z,y] of [[4,298],[12,300]])
    assert.ok(batch.covers.some(f=>f.points.some(p=>Math.abs(p[2]-z)<1e-6 && Math.abs(p[1]-y)<1e-6)))
  const steps=batch.details.filter(f=>f.colour===0xe5ccab && f.points.every(p=>Math.abs(p[2]-8)<1e-6))
  assert.equal(steps.length,2)
  for (const {points} of steps) {
    assert.ok(points.every(p=>p[0]<=5) || points.every(p=>p[0]>=9))
    assert.ok(Math.abs(Math.max(...points.map(p=>p[1]))-Math.min(...points.map(p=>p[1]))-2)<1e-6)
  }
  assert.equal(sectioned(envelope(rings,280),data,0,0,()=>0),null)
  assert.equal(sectioned(envelope([rings[0]]),data,0,0,()=>0),null)
})
