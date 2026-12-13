import test from 'node:test'
import assert from 'node:assert/strict'
import { Scene } from 'three'
import { debris } from '../src/debris.js'
import { hitWreckage, obstacleGap, wreckage, wreckageLimit } from '../src/wreckage.js'
import { ahead, heads, scan, signalBroken } from '../src/signals.js'
import { trafficHalfLength } from '../src/physics.js'

// Synthetic second deck, separate from the real terrain below it.
const driver={x:0,y:300,z:0,yaw:0}
const lamp={id:'lamp',kind:'street_lamp',x:-3,y:300,z:-14,yaw:0,vx:19,vz:0,time:2}
function session(...events) {
  return {elapsed:30,broken:new Map(events.map(e=>[e.id,e])),car:{...driver}}
}

test('A fallen lamp spans lanes and remains after its shards, on its own level only',()=>{
  const game=session(lamp)
  const scene=new Scene(), draw=debris(scene)
  game.elapsed=2.2
  draw(game.broken,game.elapsed)
  assert.equal(obstacleGap(game,driver,1,25),Infinity)
  assert.ok(scene.children[0].visible)
  game.elapsed=30
  draw(game.broken,game.elapsed)
  assert.ok(!scene.children[0].visible)
  const shaft=scene.children[1]
  assert.ok(shaft.visible)
  const matrix=shaft.instanceMatrix.array
  assert.ok(Math.abs(matrix[14]-lamp.z)<.001)
  assert.ok(Math.abs(matrix[4]-6.4)<.001)
  const near=14-.1-trafficHalfLength
  assert.ok(Math.abs(obstacleGap(game,driver,1,25)-near)<.001)
  assert.ok(Math.abs(obstacleGap(game,{...driver,x:3},1,25)-near)<.001)
  for(const [x,y] of [[5,300],[0,295],[0,305]]) {
    assert.equal(obstacleGap(game,{...driver,x,y},1,25),Infinity)
  }
  assert.equal(obstacleGap(game,driver,1,12),Infinity)
  assert.equal(obstacleGap(game,driver,-1,25),Infinity)
  assert.ok(Math.abs(obstacleGap(game,{...driver,z:-28},-1,25)-near)<.001)
  draw(game.broken,2.2)
  assert.ok(scene.children[0].visible)
  draw(new Map(),0)
  assert.ok(scene.children.every(m=>!m.visible))
})

test('Diagonal poles clip the actual lane and respect grade in both directions',()=>{
  const game=session({...lamp,vz:-19})
  const near=obstacleGap(game,{...driver,x:-3},1,25)
  const far=obstacleGap(game,{...driver,x:1},1,25)
  assert.ok(far-near>2 && far-near<4)
  assert.equal(obstacleGap(game,{...driver,y:298},1,25),Infinity)
  assert.ok(Number.isFinite(obstacleGap(game,{...driver,y:298,grade:.12},1,25)))
  assert.ok(Number.isFinite(obstacleGap(game,{...driver,y:298,z:-34,grade:-.12},-1,25)))
})

test('A loose guard panel jolts the player once per crossing, including oblique hits',()=>{
  const guard={...lamp,kind:'guard',id:'guard',len:2.37,yaw:Math.PI/2,vx:27,vz:-16}
  const game=session(guard)
  const [pose]=wreckage(game.broken)
  assert.equal(pose.length,guard.len)
  game.car.x=pose.ax+pose.dx*pose.span/2
  game.car.z=pose.az+pose.dz*pose.span/2
  const hits=[]
  const run=()=>hitWreckage(game,9,-12,(...args)=>hits.push(args))
  game.elapsed=guard.time+.1
  run()
  assert.equal(hits.length,0)
  game.elapsed=20
  run()
  const previous=game.onWreckage
  run()
  assert.equal(hits.length,1)
  const [nx,nz,,bounce,fraction]=hits[0]
  assert.equal(nx,-.6)
  assert.equal(nz,.8)
  assert.equal(bounce,0)
  assert.ok(fraction>0 && fraction<.25)
  game.car.y-=5
  run()
  assert.equal(hits.length,1)
  assert.deepEqual(previous,[guard.id])
  game.car.y+=5
  run()
  assert.equal(hits.length,2)
})

test('Persistent pieces are bounded and selected by event time across clients',()=>{
  const events=Array.from({length:100},(_,i)=>({...lamp,id:'lamp'+i,time:i}))
  events.push({...lamp,id:'bench',kind:'bench',time:200})
  const game=session(...events)
  const list=wreckage(game.broken)
  assert.equal(list.length,wreckageLimit)
  assert.equal(list[0].hit.time,99)
  assert.equal(list.at(-1).hit.time,100-wreckageLimit)
  assert.equal(list,wreckage(game.broken))
  assert.deepEqual(list,wreckage(session(...events.reverse()).broken))
  const scene=new Scene()
  debris(scene)(game.broken,500)
  assert.equal(scene.children[1].count,5*wreckageLimit)
  assert.equal(game.broken.size,101)
})

test('The destroyed Bellecour signal loses priority only in the damaged snapshot',()=>{
  scan(-100,-150)
  const rule=heads.get('-793,-618')
  assert.equal(rule.kind,'traffic_signals')
  const s=rule.s-rule.dir*(rule.hold+2)
  const game=session({...lamp,id:'traffic_signals:-793,-618',kind:'traffic_signals'})
  assert.equal(ahead(s,rule.dir,10)?.rule,rule)
  assert.equal(signalBroken(game,rule),true)
  assert.notEqual(ahead(s,rule.dir,10,game.broken)?.rule,rule)
  assert.equal(ahead(s,rule.dir,10,new Map())?.rule,rule)
})
