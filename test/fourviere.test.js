import test from 'node:test'
import assert from 'node:assert/strict'
import { fourviereTower, fourviereWalk, towerTile, walkTile, quatreVentsSurface,
  quatreVentsPath, quatreVentsRails } from '../src/fourviere.js'
import { terrain } from '../src/terrain.js'
import { visibleShell, buildings, blockAt } from '../src/placement.js'

function dimensions(draw,key,far) {
  let low=Infinity,high=-Infinity,faces=0
  draw({key},{face(a,b,c,d){
    faces+=d?2:1
    for(const p of d?[a,b,c,d]:[a,b,c]){
      assert.ok(p.every(Number.isFinite))
      low=Math.min(low,p[1])
      high=Math.max(high,p[1])
    }
  }},far)
  return {low,high,faces}
}

test('Fourvière keeps the measured antenna tip in both silhouettes',()=>{
  const near=dimensions(fourviereTower,towerTile,false)
  const far=dimensions(fourviereTower,towerTile,true)
  assert.ok(Math.abs(near.high-377.38)<.06)
  assert.ok(Math.abs(near.high-far.high)<.05)
  assert.ok(near.faces<8000 && far.faces>100 && far.faces<near.faces/4)
  assert.equal(dimensions(fourviereTower,walkTile,false).faces,0)
  assert.ok(blockAt(-879.3,-678.4,289))
  const t=terrain(-879.3,-678.4)
  const [,p,idx]=buildings(t)[5]
  const kept=visibleShell(t,5,p,idx)
  assert.ok(kept.length && kept.length<idx.length)
  assert.ok(Math.max(...kept.map(i=>p[i*3+1]/10))<290,'neighbouring roofs remain below the antenna')
})

test('Quatre-Vents replaces both old strips and follows the laser deck over a separate lower path',()=>{
  const t=terrain(-1117,-595)
  assert.equal(t.paths.filter(([k,w,b,p])=>quatreVentsPath(b,k,p)).length,2)
  for(const id of [1,2]){
    const [,p,idx]=buildings(t)[id]
    assert.equal(visibleShell(t,id,p,idx).length,0)
  }
  let prev
  for(let u=-33;u<36;u+=.25) {
    const x=-1117.77+.9324086*u,z=-595.409+.3614059*u
    const top=quatreVentsSurface(x,z,262,280)
    assert.ok(top>=279.3 && top<=280.1)
    if(prev)assert.ok(Math.abs(top-prev)<.04)
    assert.equal(quatreVentsSurface(x,z,262,263),262)
    prev=top
  }
  assert.ok(!blockAt(-1116,-594,279.9))
  assert.ok(quatreVentsRails(t).length>20)
  assert.equal(quatreVentsRails({key:towerTile}).length,0)
  const near=dimensions(fourviereWalk,walkTile,false)
  const far=dimensions(fourviereWalk,walkTile,true)
  assert.ok(near.faces<15000 && far.faces>100 && far.faces<near.faces/4)
})
