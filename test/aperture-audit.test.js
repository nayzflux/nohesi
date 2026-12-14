import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { legacy, measured, photoFrame, project } from '../scripts/check-apertures.mjs'

const wall = {left:1000, right:1012, plane:200, dx:1, dz:0, base:160, top:172, street:160}

test('validation walls are unique across years and no training tile enters the audits', () => {
  const rows = path => JSON.parse(readFileSync(new URL(path+'.json',import.meta.url),'utf8').replace(/^\uFEFF/,''))
  const train = new Set(['lyon','lyon-2023','entrances-2018','entrances-2023'].flatMap(name=>rows('../scripts/geo/labels/'+name).map(r=>r.tile)))
  const seen = new Set()
  for (const name of ['validation','validation-2023','ground-2018','ground-2023','holdout-2018','holdout-2023']) {
    for (const {tile,group,id,slot,roi,boxes} of rows('./fixtures/facade-'+name)) {
      // The final sample pairs some identical walls across both years.
      const key = [tile,group,id,slot,name.startsWith('holdout')?name:'dev'].join('/')
      assert.ok(!train.has(tile), 'Training tile '+tile)
      assert.ok(!seen.has(key), 'Repeated wall '+key)
      seen.add(key)
      const [l,t,r,b] = roi
      assert.ok(l>=0 && t>=0 && r>l && b>t,key)
      for (const [x,y,u,v,kind] of boxes) {
        assert.ok(l<=x && x<u && u<=r && t<=y && y<v && v<=b, key)
        assert.ok(['window','door','shop'].includes(kind),key)
      }
    }
  }
})

test('validation uses the archived direction even when rounding displaced a distant wall', () => {
  const tile = {models:[{id:7,walls:[[.999,0,200,1000,1012,160,172]]}]}
  const frame = photoFrame(tile,[0,'models',7,0])
  // X=1001..1003, original rounded origin X=999. Y=161..164.
  const [box] = project(frame,wall,wall,[[2,1,2,3,1]])
  assert.ok(Math.abs(box[0]-2*.999*12)<1e-8)
  assert.ok(Math.abs(box[2]-4*.999*12)<1e-8)
  assert.deepEqual([box[1],box[3],box[4]],[96,132,1])
})

test('shared surfaces are rebased, reversed and clipped to the selected wall and its fitted roof', () => {
  const tile = {footprints:[{key:7,eave:173,walls:[[0,1000,200,1012,200]]}]}
  const frame = photoFrame(tile,[0,'footprints',7,0])
  const shared = {...wall, dx:-1, plane:-200, left:-1015, right:-998, base:159}
  const boxes = [[1,1,1,2,0],[4,12,4,3,0],[10,1,2,3,2]]
  assert.deepEqual(project(frame,wall,shared,boxes),[[108,12,144,24,0],[48,120,72,156,2]])
})

test('legacy grid respects per-axis offsets and both unsupported opening masks', () => {
  const record = {n:26, m:1, pitch:2, first:1, sill:1, storey:3, ww:1, wh:2, profile:[254,18]}
  const points = [[1000,160,200],[1050,160,200],[1050,172,200],[1000,172,200]]
  const surface = {...wall,right:1052,triangles:[[points[0],points[1],points[2]],[points[0],points[2],points[3]]]}
  const boxes = legacy(surface,record,false)
  assert.equal(boxes.length,25)
  assert.deepEqual(boxes[0],[.9,1,.9,2,0])
  assert.equal(boxes.at(-1)[0],49)
  assert.deepEqual(legacy({...surface,top:163},record,false),[])
})

test('adjacent rows preserve full heights where openings are staggered horizontally', () => {
  const bands = [
    [{x:2,y:0,w:1,h:3,code:1},{x:7,y:0,w:4,h:3,code:34}],
    [{x:4,y:2.875,w:1,h:2,code:128}]
  ]
  const boxes = measured({...wall,bands})
  assert.deepEqual(boxes.map(box=>box[4]),[1,2,0])
  assert.deepEqual(boxes[0],[2,0,1,3,1])
  assert.deepEqual(boxes[1],[7,0,4,3,2])
  assert.deepEqual(boxes[2],[4,2.875,1,2,0])
})
