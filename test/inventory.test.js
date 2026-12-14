import test from 'node:test'
import assert from 'node:assert/strict'
import { Scene } from 'three'
import entries from '../src/map/inventory.js'
import stations from '../src/map/inventory-velov.js'
import { drawVelov, stationPart, stationSlots } from '../src/inventory-velov.js'
import { kit } from '../src/fixtures.js'
import { inventoryPoints, inventoryProfile, inventoryShape, inventoryFits, inventoryYaw, drawInventory, inventoryVariant } from '../src/inventory.js'
import { debris } from '../src/debris.js'
import { terrain, streetBorders, walkHeight, inWater } from '../src/terrain.js'
import { fixtures, inBuilding } from '../src/placement.js'
import { stationTracks, crossesTrack } from '../src/stations.js'
import { blockedByFence } from '../src/enclosures.js'
import { fixtureContact } from '../src/impacts.js'
import { volume, obstructs } from '../src/clearance.js'
import { resolveDamage } from '../scripts/damage.mjs'

test('Inventory enriches an existing OSM seat without mutating its source or pole patches',()=>{
  const key=-1001
  const seat=inventoryPoints(key,[]).find(([kind])=>kind==='bench')
  const original=seat.slice(0,4)
  const pole=['street_lamp',5,4,'',null,null,[.4,.4,1]]
  const joined=inventoryPoints(key,[original,pole])
  const same=joined.filter(([kind,x,z])=>kind==='bench' && x===seat[1] && z===seat[2])
  assert.equal(same.length,1)
  assert.equal(original.length,4)
  assert.equal(joined[1],pole)
  assert.ok(inventoryProfile(same[0]))
  assert.equal(inventoryShape(pole),undefined)
})

test('Measured axes face the path, and rigid furniture cannot straddle a ledge or building',()=>{
  const item=['public_wc',5,4]
  item[7]={level:167,profile:[1.65,2.52,2.62],axis:.3}
  assert.equal(inventoryYaw(item,0,1),.3)
  assert.equal(inventoryYaw(item,0,-1),Math.PI+.3)
  const fits=(y,ground=()=>y,wall=()=>false)=>inventoryFits(item,.5,y,.4,0,ground,wall)
  assert.ok(fits(167))
  assert.ok(!fits(160))
  assert.ok(!fits(167,x=>x>.9?168:167))
  assert.ok(!fits(167,()=>167,(x,z)=>x<.3 && z>.5))
})

test('Every municipal variant fits its survey footprint, including twin bins and backless seats',()=>{
  const tested=new Set()
  let measured=0, angled=0
  for(const key of Object.keys(entries))for(const p of inventoryPoints(key,[])) {
    if(p[7].station)continue // independent Vélo'v row checks
    const [w,h,d]=inventoryProfile(p)
    if(inventoryProfile(p).length===5)measured++
    if(Number.isFinite(p[7].axis))angled++
    const {code}=p[7]
    tested.add(code)
    const [u,v,top,limit]=inventoryShape(p)
    assert.ok(u<=w*.5 && v<=d*.5 && top===h)
    assert.equal(Number.isFinite(limit),code<30)
    if(code===30)continue // already drawn by the Bayard drinking fountain model
    let parts=0
    assert.ok(drawInventory({add(x,y,z,a,b,c,_,shape,pitch,roll,turn){
      const box=volume(x,y,z,a,b,c,turn,pitch,roll)
      assert.ok(y+box.rise<=h+.001)
      for(const [a,,b] of box.corners)assert.ok(Math.abs(a)<=w*.5+.001 && Math.abs(b)<=d*.5+.001)
      parts++
    }},p))
    assert.ok(parts>=3)
    if(code>=11 && code<=15)assert.ok(top<.5)
  }
  assert.ok(measured>2000 && angled>1000)
  assert.ok(tested.has(12) && tested.has(23) && tested.has(31) && tested.has(35))
})

test('Real Lyon objects share the driving surface, damage rules and level of the rendered model',()=>{
  const tile=terrain(-100,-150)
  streetBorders(tile)
  const placed=fixtures(tile).filter(a=>inventoryProfile(a.point))
  assert.ok(placed.length>=5)
  for(const a of placed) {
    const {x,y,z,yaw,point}=a
    const [w,h,d]=inventoryProfile(point)
    assert.ok(!obstructs(volume(x,y+h/2,z,w,h,d,yaw),.15,-.31,4.19))
    assert.ok(fixtureContact({x,y,z,yaw},a))
    assert.equal(fixtureContact({x,y:y-5,z,yaw},a),undefined)
  }
  const fixed=placed.find(a=>!Number.isFinite(inventoryShape(a.point)[3]))
  assert.ok(fixed)
  assert.equal(resolveDamage(fixed.id,tile.key,fixed),undefined)
  const seat=placed.find(a=>a.kind==='bench')
  const event=resolveDamage(seat.id,tile.key,seat)
  assert.equal(inventoryVariant(event),seat.point[7].code)
})

test('In situ clearances across Fourvière, Perrache, Confluence and the left bank',()=>{
  const ids=new Set(), kinds=new Set()
  for(const [x,z] of [[-930,-510],[-635,1090],[-1000,2010],[700,1100]]) {
    const tile=terrain(x,z)
    streetBorders(tile)
    const tracks=stationTracks(tile)
    const items=fixtures(tile).filter(a=>inventoryProfile(a.point))
    assert.ok(items.length>3)
    for (const {point,id,x,y,z,yaw,kind} of items) {
      assert.ok(!ids.has(id))
      ids.add(id)
      kinds.add(kind)
      const [w,h,d]=inventoryProfile(point)
      const box=volume(x,y+h/2,z,w,h,d,yaw)
      assert.ok(!obstructs(box,.15,-.31,4.19))
      assert.ok(!crossesTrack(box,tracks))
      assert.ok(!blockedByFence(x,z,y,yaw,w,d,h))
      assert.ok(!inWater(x,z) && !inBuilding(x,z,y,w*.5,h))
      assert.ok(Math.abs(walkHeight(x,z,y)-y)<.2)
    }
  }
  for (const kind of ['bench','waste_basket','glass_bank','compost_bin','recycling_bank','drinking_water']) {
    assert.ok(kinds.has(kind),kind)
  }
})

test('Broken hydrants release a bounded pulse on the game clock and rewind cleanly',()=>{
  const scene=new Scene(), draw=debris(scene)
  const event={id:'fire_hydrant:0,0',kind:'fire_hydrant',key:0,x:0,y:166,z:0,yaw:0,vx:12,vz:-4,time:8}
  const broken=new Map([[event.id,event]])
  draw(broken,8.75)
  const [shards,water]=scene.children
  assert.equal(shards.count,4)
  assert.ok(water.count>0 && water.count<=24)
  const original=water.instanceMatrix.array.slice()
  assert.ok(original.every(Number.isFinite))
  draw(broken,16)
  assert.ok(!water.visible && !shards.visible)
  draw(broken,8.75)
  assert.deepEqual(water.instanceMatrix.array,original)
  draw(new Map(),7)
  assert.ok(!water.visible && !shards.visible)
})

test("Vélo'v rows retain reported capacity and stable non-overlapping dock IDs",()=>{
  const ids=new Set(), sources=new Set()
  for(const rows of Object.values(stations))for(const row of rows) {
    const [id,capacity,,,,source,docks,occupied]=row
    sources.add(source)
    assert.ok(!ids.has(id))
    ids.add(id)
    assert.ok(capacity>0 && (occupied&~docks)===0)
    const slots=stationSlots.filter((_,i)=>docks&(1<<i))
    assert.ok(slots.length<=capacity)
    const bodies=[stationPart(row)]
    for(let i=0;i<stationSlots.length;i++)if(docks&(1<<i)) {
      const point=stationPart(row,stationSlots[i],!!(occupied&(1<<i)))
      const [,,d,x,z]=inventoryProfile(point)
      for(const other of bodies) {
        const [,,length,u,v]=inventoryProfile(other)
        const yaw=point[7].axis
        const along=(x-u)*Math.sin(yaw)-(z-v)*Math.cos(yaw)
        assert.ok(Math.abs(along)>(length+d)*.5)
        assert.notEqual(point[1]+','+point[2],other[1]+','+other[2])
      }
      bodies.push(point)
    }
  }
  assert.ok(ids.size>400)
  assert.deepEqual(sources,new Set([0,1,2]))
})

test("Vélo'v bikes, terminal and bare docks fit their distinct collision envelopes",()=>{
  const row=Object.values(stations)[0][0]
  for(const point of [stationPart(row),stationPart(row,1),stationPart(row,1,true)]) {
    const [u,v,h,limit]=inventoryShape(point)
    assert.equal(limit,Infinity)
    const check=([x,y,z])=>assert.ok(Math.abs(x)<=u+.001 && y<=h+.001 && Math.abs(z)<=v+.001,
      'point '+[x,y,z]+' outside '+[u,h,v])
    let count=0
    drawVelov(kit({
      prop(x,y,z,a,b,c,_,turn,shape,pitch,roll){
        const box=volume(x,y,z,a,b,c,turn,pitch,roll)
        for(const [x,,z] of box.corners)check([x,y+box.rise,z])
        count++
      },
      board(text,style,x,y,z,yaw,w,height){check([x,y+height/2,z])},
      face(a,b,c,d){for(const p of [a,b,c,d])check(p)}
    },0,0,0,0),point[7])
    assert.ok(count>=5)
    const f={kind:'velov',x:0,y:168,z:0,yaw:0,point}
    assert.equal(!!fixtureContact({x:1.55,y:168,z:0,yaw:0},f),point[7].role===2)
    assert.equal(fixtureContact({x:0,y:162,z:0,yaw:0},f),undefined)
  }
})

test("Vélo'v kiosks and bicycles clear active lanes and existing bicycle racks in the game",()=>{
  for(const [x,z,id] of [[1543,78,3037],[3819,-196,10110],[-22,484,2012]]) {
    const tile=terrain(x,z)
    streetBorders(tile)
    const items=fixtures(tile)
    const row=items.filter(a=>a.point[7]?.station===id)
    const racks=items.filter(a=>a.kind==='bicycle_parking')
    assert.ok(row.some(a=>a.point[7].role===0))
    assert.ok(row.some(a=>a.point[7].role===2))
    for(const a of row) {
      const [w,h,d]=inventoryProfile(a.point)
      const box=volume(a.x,a.y+h/2,a.z,w,h,d,a.yaw)
      assert.ok(!obstructs(box,.15,-.31,4.19))
      assert.ok(!crossesTrack(box,stationTracks(tile)))
      assert.ok(!racks.some(b=>Math.hypot(a.x-b.x,a.z-b.z)<1.27+a.radius))
    }
  }
})
