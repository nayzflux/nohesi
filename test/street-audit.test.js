import test from 'node:test'
import assert from 'node:assert/strict'
import { road, segmentAt } from '../src/road.js'
import { deflateSync } from 'node:zlib'
import { recordStreets } from '../src/street-pack.js'
import { roadIndex, auditTile, assertClear } from '../scripts/street-audit.mjs'

test('street audit detects a wall from another tile crossing a sloped roadway',()=>{
  const q=segmentAt(622300041), index=roadIndex([[q]])
  const p=road(q.s+q.len/2)
  const point=(d,h)=>[p.x-q.dz*d,p.y+h,p.z+q.dx*d]
  const tile={key:-12345,borders:new Map(),tin:{stride:2,h:new Float32Array(121*121)}}
  const probe=draw=>{
    const bytes=recordStreets(tile,(_,batch)=>draw(batch))
    return auditTile(tile.key,deflateSync(bytes),index).hits
  }
  // All four vertices are outside the lane, but the wall spans it.
  const wall=bottom=>probe(batch=>batch.face(point(-20,bottom),point(20,bottom),
    point(20,bottom+3),point(-20,bottom+3),0xbbbbbb))
  assert.doesNotThrow(()=>assertClear(wall(5)))
  const blocked=wall(-.2)
  assert.equal(blocked[0].s,q.s)
  assert.throws(()=>assertClear(blocked),/Street clearance failed/)
  const post=probe(batch=>batch.prop(p.x,p.y+1,p.z,.5,2,.5,0xfefefe,0,'box',.1,.05))
  assert.throws(()=>assertClear(post),/Street clearance failed/)
})

test('a surface deck too low across a tunnel also fails the build',()=>{
  const q=segmentAt(490300325),index=roadIndex([[q]])
  const tile={key:-12345,borders:new Map(),tin:{stride:2,h:new Float32Array(121*121)}}
  const scan=h=>{
    const bytes=recordStreets(tile,(_,batch,asphalt)=>{
      const point=(d,u)=>{
        const p=road(q.s+q.len/2+d)
        return [p.x-q.dz*u,p.y+h,p.z+q.dx*u]
      }
      batch.face(point(-2,-.7),point(-2,.7),point(2,.7),point(2,-.7),0xffffff,asphalt)
    })
    return assertClear(auditTile(tile.key,deflateSync(bytes),index).hits)
  }
  assert.throws(()=>scan(1.9),/Street clearance failed/)
  assert.doesNotThrow(()=>scan(4))
})
