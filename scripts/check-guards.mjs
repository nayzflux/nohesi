import assert from 'node:assert/strict'
import { roadTiles } from '../src/road.js'
import { prism } from '../src/clearance.js'
import { guardPanels } from '../src/guards.js'
import { streetNeighbours } from '../src/pavement.js'

// Check the complete collision surface, including sections above portals.
const ids = new Set()
let bridges=0, fast=0
for(const [key,list] of roadTiles)for(const q of list){
  const rails=guardPanels(q)
  if(!rails.length)continue
  const {others}=streetNeighbours(q)
  assert.ok(!q.tunnel)
  for(const panel of rails){
    const {id,p,r,len,walk}=panel
    assert.ok(!ids.has(id))
    ids.add(id)
    assert.equal(panel.key,key)
    assert.ok(len>0 && len<=4.501 && p.every(Number.isFinite) && r.every(Number.isFinite))
    if(q.bridge)bridges++
    if(q.fast)fast++
    const up=([x,y,z])=>[x,y+(q.fast?.89:walk?1.18:1.04),z]
    for(const j of others) {
      assert.ok(!prism([p,r,up(r),up(p)],j,-.15,.18,j.tunnel?6.05:4.15),
        'Guard '+id+' obstructs '+j.name+' ('+j.s+')')
    }
  }
}
assert.ok(fast>10000 && bridges>1000)
console.log({panels:ids.size,fast,bridges})
