import test from 'node:test'
import assert from 'node:assert/strict'
import { network, road, segmentAt, walkWidth } from '../src/road.js'
import kerbs from '../src/map/kerbs.js'
import margins from '../src/map/margins.js'
import { unpack } from '../src/lyon.js'
import { deflateSync } from 'node:zlib'
import { recordStreets } from '../src/street-pack.js'
import { roadIndex, auditTile, assertClear } from '../scripts/street-audit.mjs'

test('PCRS profiles are shared by adjoining road sections and preserve usable walk widths',()=>{
  let vertices=0
  for(const [id,profile] of Object.entries(unpack(kerbs.data))){
    const {samples,segments}=network[id]
    assert.equal(profile[0],samples.length)
    for(let k=1;k<profile.length;k+=4){
      const i=profile[k],a=segments[i-1],b=segments[i]
      assert.equal(a.b,b.a)
      assert.ok(a.b.half>0 && profile[k+1]<=0)
      for(const q of [a,b])assert.ok(!q.order&&!q.private&&!q.fast&&!q.bridge&&!q.tunnel)
      for(const side of [-1,1]){
        const left=walkWidth(a,side,1),right=walkWidth(b,side,0)
        if(profile[k+(side<0?2:3)]){
          assert.ok(Math.abs(left-right)<1e-6 && left>=.445 && left<=6.405)
        }
      }
      vertices++
    }
  }
  assert.ok(vertices>0)
})

test('Street margins apply to the same section count and keep loop endpoints coincident',()=>{
  for(const [id,profile] of Object.entries(unpack(margins.data))){
    const {samples,loop}=network[id]
    assert.equal(profile[0],samples.length)
    for(let k=1;k<profile.length;k+=2){
      assert.ok(samples[profile[k]].half>0)
      assert.ok(samples[profile[k]].half<=profile[k+1]/100)
    }
    if(loop)assert.equal(samples[0].half,samples.at(-1).half)
  }
})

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

test('a low deck fails even above a surface lane outside tunnel checks',()=>{
  const q=segmentAt(622300041),index=roadIndex([[q]])
  const tile={key:-12345,borders:new Map(),tin:{stride:2,h:new Float32Array(121*121)}}
  const scan=h=>{
    const bytes=recordStreets(tile,(_,batch,asphalt)=>{
      const point=(t,u)=>{
        const p=road(q.s+q.len*t)
        return [p.x-q.dz*u,p.y+h,p.z+q.dx*u]
      }
      batch.face(point(.2,.3),point(.2,1.3),point(.8,1.3),point(.8,.3),0xffffff,asphalt)
    })
    return auditTile(tile.key,deflateSync(bytes),index).hits
  }
  const overlap=scan(3)
  assert.ok(overlap.length && overlap.every(h=>h.kind==='surface' && !h.blocking))
  assert.throws(()=>assertClear(overlap),/Street clearance failed/)
  assert.doesNotThrow(()=>assertClear(scan(4.5)))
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
