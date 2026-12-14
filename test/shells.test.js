import test from 'node:test'
import assert from 'node:assert/strict'
import {missingFaces} from '../src/architecture.js'
import {repairShell} from '../src/shells.js'
import {unpack} from '../src/lyon.js'
import models from '../src/map/models.js'
import archive from '../src/map/shells.js'

// Two side walls end at extra vertices on the long edges of a floor slab.
const box=[[0,0,0],[6,0,0],[6,0,5],[0,0,5],[0,9,0],[6,9,0],[6,9,5],[0,9,5],
  [6,0,2.5],[0,0,2.5]]
const ends=[1,8,6,8,2,6,6,5,1,3,9,4,9,0,4,4,7,3]
const roof=[4,5,6,6,7,4], floor=[0,1,2,2,3,0], back=[2,3,7,7,6,2]
const open=[...floor,...roof,...back,...ends]
const front=[0,1,5,5,4,0]

test('repair the wall between two mismatched slab joints, preserving the survey',()=>{
  const points=box.map(p=>[...p]), indices=[...open]
  assert.equal(missingFaces(points,indices,0).length,0)
  const {patches,skip}=repairShell(points,indices,0,missingFaces)
  assert.equal(skip,undefined)
  assert.equal(patches.length,6)
  assert.deepEqual(new Set(patches),new Set(front.map(i=>points[i])))
  assert.deepEqual(points,box)
  assert.deepEqual(indices,open)
})

test('do not seal a through passage, a closed facade or a shallow recess',()=>{
  for(const faces of [[...floor,...roof,...ends],[...open,...front]]) {
    assert.deepEqual(repairShell(box,faces,0,missingFaces).patches,[])
  }
  const recess=[...box,[0,0,.2],[6,0,.2],[6,9,.2],[0,9,.2]]
  const inset=[10,11,12,12,13,10]
  assert.deepEqual(repairShell(recess,[...open,...inset],0,missingFaces).patches,[])
})

test('only skip zero-area or exactly repeated triangles of the same model',()=>{
  const points=[...box,[...box[0]],[0,0,.1]]
  const faces=[0,1,5, 5,1,10, 0,4,10, 0,9,3, 11,1,5]
  const {skip}=repairShell(points,faces,0,missingFaces)
  assert.deepEqual(Array.from(skip),[0,1,1,1,0])
})

test('the compiled cache replays the original vertices and skip masks without retessellating',()=>{
  let repaired=false, skipped=false
  for(const [tile,data] of Object.entries(archive)) {
    const records=unpack(data)[1]
    const source=unpack(models[tile])
    for(const [id,[remove,patch,original]] of Object.entries(records)) {
      if((!remove.length||skipped)&&(patch.length===original||repaired))continue
      const [,xyz,indices]=source[id], points=[]
      let base=Infinity
      for(let j=0;j<xyz.length;j+=3) {
        points.push([xyz[j]/10,xyz[j+1]/10,xyz[j+2]/10])
        base=Math.min(base,xyz[j+1]/10)
      }
      const slow=repairShell(points,indices,base,missingFaces)
      const fast=repairShell(points,indices,base,()=>assert.fail('stale cache'),tile,id)
      assert.deepEqual(fast,slow)
      for(const p of fast.patches)assert.ok(points.includes(p))
      repaired||=patch.length>original
      skipped||=remove.length>0
      if(repaired&&skipped)return
    }
  }
  assert.fail('Expected both topology repairs and duplicate masks in city archive')
})
