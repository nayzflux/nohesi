import test from 'node:test'
import assert from 'node:assert/strict'
import { Scene } from 'three'
import { terrain } from '../src/terrain.js'
import { fixtures, seatYaw } from '../src/placement.js'
import { fixtureContact, hitFurniture } from '../src/impacts.js'
import { debris } from '../src/debris.js'
import { furniture } from '../src/furniture.js'
import { createGame, advance } from '../src/game.js'
import { flashback } from '../src/flashback.js'
import bearings from '../src/map/benches.js'

test('Bench bearings follow OSM, with a path-side fallback', () => {
  for (const [key,bearing] of Object.entries(bearings)) {
    const [x,z]=key.split(',').map(Number)
    const yaw=seatYaw({},x,z)
    const angle=bearing*Math.PI/180
    assert.ok(Math.abs(-Math.cos(yaw)-Math.sin(angle))<1e-6)
    assert.ok(Math.abs(-Math.sin(yaw)+Math.cos(angle))<1e-6)
  }
  const tile={paths:[['footway',20,0,[0,0,0,120]]]}
  assert.ok(Math.cos(seatYaw(tile,10,50))>.99)
  assert.ok(Math.cos(seatYaw(tile,-10,50))<-.99)
})

test('A bench has an oriented footprint and cannot hit the lower deck', () => {
  const car={x:1.36,y:170,z:0,yaw:0}
  const bench={kind:'bench',x:0,y:170,z:0,yaw:0}
  assert.equal(fixtureContact(car,bench),undefined)
  bench.yaw=Math.PI/2
  assert.ok(fixtureContact(car,bench).depth>.3)
  car.y-=5
  assert.equal(fixtureContact(car,bench),undefined)
  car.y+=10
  assert.equal(fixtureContact(car,bench),undefined)
})

test('A real street signal breaks once, loses its lights and returns on rewind', () => {
  const tile=terrain(-100,-150)
  const signal=fixtures(tile).find(item=>item.kind==='traffic_signals')
  assert.ok(signal)
  const {id,x,y,z}=signal
  const game=createGame(0,{density:0})
  Object.assign(game.car,{x,y,z:z+2,yaw:0,speed:14})
  const history=flashback()
  history.remember(game)
  advance(game,{gas:0,brake:0,steer:0},1/120)
  assert.ok(game.broken.has(id))
  assert.ok(game.car.speed<13.8)
  assert.ok(game.impact)
  const count=game.broken.size
  hitFurniture(game,0,-12,()=>{})
  assert.equal(game.broken.size,count)
  function signals(broken) {
    const batch={prop(){},face(){}}
    furniture(tile,batch,broken)
    return batch.signalKeys??[]
  }
  const key=signal.point.slice(1,3).join(',')
  assert.ok(!signals(game.broken).includes(key))
  const scene=new Scene(), render=debris(scene)
  render(game.broken,.4)
  const mesh=scene.children[0]
  assert.ok(mesh.visible && mesh.count>=3)
  assert.ok(mesh.instanceMatrix.array.every(Number.isFinite))
  render(game.broken,8)
  assert.equal(mesh.visible,false)
  const restored=history.rewind(game,.1)
  assert.equal(restored.broken.size,0)
  assert.ok(signals(restored.broken).includes(key))
  render(restored.broken,0)
  assert.equal(mesh.visible,false)
})

test('A slow bump pushes off a bench without breaking it', () => {
  const tile=terrain(-100,-150)
  const seat=fixtures(tile).find(item=>item.kind==='bench')
  const {id,x,y,z,yaw}=seat
  const car={x:x+2.7*Math.sin(yaw),y,z:z-2.7*Math.cos(yaw),yaw}
  const game={car,elapsed:0,broken:new Map()}
  let strikes=0
  hitFurniture(game,-Math.sin(yaw),Math.cos(yaw),()=>strikes++)
  assert.ok(strikes>0)
  assert.ok(!game.broken.has(id))
  Object.assign(car,{x:x+2.7*Math.sin(yaw),z:z-2.7*Math.cos(yaw)})
  hitFurniture(game,-12*Math.sin(yaw),12*Math.cos(yaw),()=>{})
  assert.ok(game.broken.has(id))
})

test('A direct strike fells a tree above its size-dependent threshold', () => {
  const tree=fixtures(terrain(-100,-150)).find(f=>f.kind==='tree')
  assert.ok(tree)
  const car={x:tree.x,y:tree.y,z:tree.z+1.94,yaw:0}
  const game={car,elapsed:0,broken:new Map()}
  const {limit}=fixtureContact(car,tree)
  assert.ok(limit>=12 && limit<=30)
  hitFurniture(game,30,-limit+.2,()=>{})
  assert.ok(!game.broken.has(tree.id),'lateral motion alone does not break the trunk')
  Object.assign(car,{x:tree.x,z:tree.z+1.94})
  hitFurniture(game,0,-limit-.2,()=>{})
  const fallen=game.broken.get(tree.id)
  assert.ok(fallen.tree.thick>0)
  const scene=new Scene(), draw=debris(scene)
  draw(game.broken,.4)
  const crowns=scene.children[2]
  assert.ok(crowns.visible && crowns.count>=3)
  const before=crowns.instanceMatrix.array[14]
  draw(game.broken,1.8)
  assert.ok(crowns.instanceMatrix.array[14]<before)
  draw(new Map(),0)
  assert.ok(scene.children.every(m=>!m.visible))
})
