import test from 'node:test'
import assert from 'node:assert/strict'
import { unpack } from '../src/lyon.js'
import { footprintKey,wallLayout,wallPlan } from '../src/facades.js'
import { capTopology } from '../src/building-topology.js'
import { stock } from '../src/municipal.js'
import { missingFaces,readRepair,repairShell } from '../src/shells.js'
import { buildingTile,preparePanels } from '../scripts/building-packs.mjs'
import { searchShops } from '../src/shop-search.js'
import labels from '../src/map/shop-search.js'
import renewals from '../src/map/renewals.js'
import { terrain } from '../src/terrain.js'
import { network } from '../src/road.js'

test('Baked panels retain mixed slopes, non-wall holes and group order without sharing mutable state',()=>{
  const points=[[0,0,0],[4,0,0],[0,6,0],[4,6,0],[2,5,1.3],[2,6,4],[2,0,3]]
  const ids=[0,1,2, 1,3,2, 0,1,4, 2,3,5, 0,0,0, 0,1,6]
  const encoded=wallPlan(points,ids)
  assert.deepEqual(encoded,[1,1,-1,0,0,0])
  const first=wallLayout(points,ids,encoded)
  const second=wallLayout(points,ids,encoded)
  assert.deepEqual(first,wallLayout(points,ids))
  assert.equal(first.faces[0],first.faces[1])
  first.faces[0].station=true
  assert.ok(!second.faces[0].station)
  assert.deepEqual(wallLayout(points,ids,encoded.slice(1)),second)
})

test('Sparse repairs reference only source vertices, even across T-junctions',()=>{
  const points=[[0,0,0],[6,0,0],[6,0,5],[0,0,5],[0,9,0],[6,9,0],[6,9,5],[0,9,5],[6,0,2.5],[0,0,2.5]]
  const ids=[0,1,2,2,3,0,4,5,6,6,7,4,2,3,7,7,6,2,1,8,6,8,2,6,6,5,1,3,9,4,9,0,4,4,7,3]
  const packed=preparePanels(points.flat().map(n=>n*10),ids)
  const rebuilt=readRepair(points,ids,packed[2])
  assert.deepEqual(rebuilt,repairShell(points,ids,0,missingFaces))
  assert.ok(rebuilt.patches.length && rebuilt.patches.every(p=>points.includes(p)))
})

test('Newer outlines survive packaging and a mismatched model cannot inherit another collision shell',()=>{
  for(const key of Object.keys(renewals).map(Number)){
    const i=Math.round(key/1000),j=key-1000*i
    assert.deepEqual(terrain(i*240,j*240).buildings,buildingTile(key).buildings)
  }
  const tile=buildingTile(0)
  const source=stock(tile)
  const id=source.models.findIndex(([bridge])=>!bridge)
  assert.ok(id>=0)
  const [,xyz,indices]=source.models[id]
  const plan=preparePanels(xyz,indices)
  const shape={schema:2,panels:source.models.map((_,i)=>i===id?plan:null),
    hulls:source.models.map(()=>[10,20,[0]]),
    caps:source.footprints.map(([,,,rings])=>[footprintKey(rings),capTopology(rings).faces])}
  const live=stock({...tile,block:{shape}})
  assert.equal(live.panels[id],plan)
  shape.panels[id]=[plan[0]^1,plan[1]]
  const stale=stock({...tile,block:{shape}})
  assert.equal(stale.panels[id],null)
  assert.equal(stale.hulls[id],null)
})

test('Street-facing shop labels stay offline, searchable by name and distinct from street names',()=>{
  const car={x:0,z:0}
  const [streets,rows]=unpack(labels)
  const reachable=new Set()
  for(const route of network)for(const q of route.segments){
    if(q.name&&!q.private&&!q.tunnel&&!q.bridge&&!q.fast)reachable.add(q.name)
  }
  assert.ok(streets.length>900 && rows.length>9000)
  assert.ok(streets.every(s=>reachable.has(s)))
  for(const [name,id,,x,z] of rows){
    assert.ok(name && streets[id] && Number.isInteger(x) && Number.isInteger(z))
  }
  for(const query of ['','du','  ','69002','!!!'])assert.deepEqual(searchShops(query,car),[])
  const cafe=searchShops('café NOUSCH',car)[0]
  assert.equal(cafe.label,'CAFE NOUSCH · 52 Rue Saint Georges')
  assert.equal(searchShops('court-circuit',car,1)[0].street,'Rue Jangot')
  const shops=searchShops('maison tedd',car)
  assert.ok(shops.length>=2)
  assert.equal(searchShops('maison tedd',shops.at(-1),1)[0].label,shops.at(-1).label)
})
