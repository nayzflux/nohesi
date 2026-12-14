import assert from 'node:assert/strict'
import test from 'node:test'
import survey from '../src/map/signposts.js'
import { signpostPoints } from '../src/signposts.js'
import { signage } from '../src/signs.js'

test('Directional overlays preserve original controls, surveyed pole, ID and input immutability',()=>{
  const pole=[1.11,4.52,1]
  const original=[['traffic_signals',24,56,'',null,null,pole],['stop',98,32,'Station']]
  const data={12:[['traffic_signals',24,56,'',-781,-1],['stop',98,32,'',343,1],
    ['stop',45,99,'',280,1],['add',24,56,'B1',0,0]]}
  const result=signpostPoints(12,original,data)
  assert.equal(result.length,2)
  assert.deepEqual(result[0].slice(0,7),original[0])
  assert.equal(result[0][6],pole)
  assert.deepEqual(result[0][8],{heading:-.781,dir:-1})
  assert.equal(result[1],original[1])
  assert.equal(original[0].length,7)
  assert.equal(signpostPoints(13,original,data),original)
})

test('Photographic sightings cannot become traffic rules or duplicate on a second load',()=>{
  const data={7:[['add',123,456,'B1,M9v2',0,0]]}
  const points=signpostPoints(7,[],data)
  assert.equal(points.length,1)
  assert.equal(points[0][8].visual,true)
  assert.deepEqual(signpostPoints(7,points,data),points)
})

test('Reconstructed supports have a drawable face, no duplicated identity and no nearby repeat',()=>{
  const seen=new Set(),posts=[]
  for(const rows of Object.values(survey))for(const [kind,x,z,extra,yaw,dir] of rows){
    const id=kind+','+x+','+z
    assert.ok(!seen.has(id))
    seen.add(id)
    assert.ok(Number.isInteger(yaw)&&Math.abs(yaw)<=3142)
    assert.ok([-1,0,1].includes(dir))
    if(kind!=='add')continue
    assert.equal(dir,0)
    const name=signage(extra)[0]?.face
    assert.ok(name)
    for(const [a,b,n] of posts)
      assert.ok(Math.hypot(x-a,z-b)>(name===n?120:45))
    posts.push([x,z,name])
  }
  assert.ok(posts.length>50)
  assert.ok(seen.size>3000)
})
