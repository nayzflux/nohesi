import test from 'node:test'
import assert from 'node:assert/strict'
import { equipmentPoints, drawHydrant, drawCovers, hasGrates } from '../src/equipment.js'
import { terrain, streetBorders } from '../src/terrain.js'
import { fixtureContact, hitFurniture } from '../src/impacts.js'
import { fixtures, inBuilding } from '../src/placement.js'
import { obstructs, volume } from '../src/clearance.js'
import { crosswalks } from '../src/pavement.js'
import { road } from '../src/road.js'
import { roadAt, sample } from '../src/surface.js'
import equipment from '../src/map/equipment.js'
import { scan, heads, signalBroken, signalFor } from '../src/signals.js'
import { resolveDamage } from '../scripts/damage.mjs'
import { unpack } from '../src/lyon.js'
import tiles from '../src/map/tiles.js'

test('PCRS corrections keep unnamed OSM identities, including across tile edges',()=>{
  let lights=0,lamps=0,hydrants=0
  for(const key of [0,-1,-1000,-1001,2998,4997]) {
    const source=unpack(tiles[key])[5]
    const merged=equipmentPoints(key,source)
    const ids=new Set()
    for(const [i,p] of merged.entries()) {
      if(!['street_lamp','traffic_signals','fire_hydrant'].includes(p[0]) || !p[6])continue
      const [x,z]=p[6]
      assert.ok(Math.hypot(p[1]/10-x,p[2]/10-z)<=10.01)
      assert.ok(!ids.has(p[0]+':'+x+','+z))
      ids.add(p[0]+':'+x+','+z)
      if(i<source.length) {
        assert.deepEqual(p.slice(0,4),source[i])
        assert.equal(source[i][6],undefined)
      }
      if(p[0]==='traffic_signals') {
        assert.ok(i<source.length,'no fabricated traffic rule')
        if(!p[3])lights++
      } else if(p[0]==='fire_hydrant')hydrants++
      else lamps++
    }
  }
  assert.ok(lights>=10 && lamps>=50 && hydrants>=5)
})

test('Unlabelled PCRS poles and fire hydrants share the same pose for placement, contact and room damage',()=>{
  const tile=terrain(1,1)
  streetBorders(tile)
  scan(1,1)
  const list=fixtures(tile)
  for(const kind of ['traffic_signals','street_lamp','fire_hydrant']){
    const item=list.find(({kind:k,point,x,z})=>k===kind && !point[3] && point[6]?.[0]===x &&
      point[6]?.[1]===z && (k!=='traffic_signals'||heads.has(point[1]+','+point[2])))
    assert.ok(item,kind)
    const {id,key,x,y,z,yaw,point}=item
    const [w,h,d]=kind==='traffic_signals'?[.54,3.6,.64]:kind==='street_lamp'?[.36,6.8,.36]:[.48,.95,.48]
    assert.ok(!obstructs(volume(x,y+h/2,z,w,h,d,yaw),.16,-.32,4.2))
    assert.ok(!inBuilding(x,z,y,w*.51,h))
    const car={x,y,z:z+1.92,yaw:0}
    assert.ok(fixtureContact(car,item))
    assert.equal(fixtureContact({...car,y:y-5},item),undefined)
    const game={car,broken:new Map(),elapsed:3}
    hitFurniture(game,0,-24,()=>{})
    assert.ok(game.broken.has(id))
    const authoritative=resolveDamage(id,key,car)
    assert.equal(authoritative.x,x)
    assert.equal(authoritative.z,z)
    if(kind==='traffic_signals')assert.ok(signalBroken(game,heads.get(point[1]+','+point[2])))
  }
})

test('PCRS flush covers have an upward winding and the hydrant has finite instanced parts',()=>{
  const tile=terrain(1,1)
  assert.ok(hasGrates(tile.key))
  let faces=0,parts=0
  drawCovers(tile,{face(a,b,c,d){
    const ny=(b[2]-a[2])*(c[0]-a[0])-(b[0]-a[0])*(c[2]-a[2])
    assert.ok(ny>0)
    for(const p of [a,b,c,d])if(p)assert.ok(p.every(Number.isFinite))
    faces++
  }})
  drawHydrant({prop(x,y,z,w,h,d,color,yaw){
    assert.ok([x,y,z,w,h,d,color,yaw].every(Number.isFinite))
    assert.ok(w>0 && h>0 && d>0)
    parts++
  }},1,170,1,.6)
  assert.ok(parts>=10 && faces>=30)
})

test('An isolated pole is attached only at a painted pedestrian crossing on its own level',()=>{
  const tile=terrain(1,1)
  const rule=signalFor(2056,499)
  assert.ok(rule?.pedestrian)
  assert.ok(crosswalks(tile).some(mark=>mark.s===rule.s && Math.abs(mark.centre.y-rule.y)<1.4))
  assert.equal(signalFor(1,1),undefined)
})

test('All visible heads face their controlled direction, including poles beside a different street',()=>{
  let lights=0,reverse=0
  for(const [x,z] of [[1,1],[-100,-100],[800,-255],[1200,-555]]){
    const tile=terrain(x,z)
    for(const f of fixtures(tile)){
      if(f.kind!=='traffic_signals')continue
      const rule=signalFor(f.point[1],f.point[2])
      assert.ok(rule)
      const approach=road(rule.s)
      assert.ok(Math.cos(f.yaw-approach.yaw)*rule.dir>.9999)
      assert.ok(Math.abs(approach.y-f.y)<=1.65)
      lights++
      if(rule.dir<0)reverse++
    }
  }
  assert.ok(lights>15 && reverse>0)
})

test('Baked lids stay on one surface through all four corners, after regeneration of the road mesh',()=>{
  let checked=0
  for(const key of Object.keys(equipment).map(Number)) {
    if(!equipment[key][1] || (process.env.CHECK_ALL_EQUIPMENT!=='1' && key%17!==0))continue
    const tile={key}
    drawCovers(tile,{face(){}})
    for(const [,X,Z,Y,W,D,A,U,V] of tile.equipmentCovers){
      const x=X/100,z=Z/100,y=Y/1000,w=W/200,d=D/200
      const c=Math.cos(A/1000),s=Math.sin(A/1000)
      let walk
      for(const [u,v] of [[0,0],[-w,-d],[w,-d],[w,d],[-w,d]]){
        const px=x+c*u+s*v, pz=z+s*u-c*v
        const msg='PCRS cover '+key+' at '+x+', '+z+' — rerun node scripts/equipment.mjs --write'
        const hit=roadAt(px,pz,y,1.5,1.5)
        assert.ok(hit && !hit.q.tunnel,msg)
        walk??=hit.walk
        assert.equal(hit.walk,walk,msg)
        let level=hit.y
        if(walk){
          const p=sample(hit.q,px,pz)
          const widths=hit.q.frame.walk[p.c<0?0:1]
          const depth=Math.max(.2,widths[0]+(widths[1]-widths[0])*p.t)
          level-=.022*Math.min(1,Math.max(0,Math.abs(p.c)-p.half)/depth)
        }
        assert.ok(Math.abs((Y+U*u+V*v)/1000-level)<.009,msg)
      }
      checked++
    }
  }
  assert.ok(checked>500)
})
