import assert from 'node:assert/strict'
import test from 'node:test'
import * as T from 'three'
import { createGame, advance, recover } from '../src/game.js'
import { road, width, locate } from '../src/road.js'
import { waterHeight, immersionTime, spray } from '../src/splash.js'
import { flashback } from '../src/flashback.js'

const aids={abs:true,tc:true,density:0}
const neutral={gas:0,brake:0,steer:0,analog:true}
function launch() {
  const game=createGame(0,aids,500)
  Object.assign(game.car,road(500,width(500)-2),{speed:32})
  game.car.yaw+=Math.PI/8
  game.location=locate(game.car,500)
  return game
}

test('Leaving the M7 for the Rhône has a free fall, water contact and delayed return to the same carriageway',()=>{
  const game=launch()
  advance(game,neutral,.65)
  const car=game.car
  const level=waterHeight(car.x,car.z)
  assert.equal(level,162.3)
  assert.ok(car.air && car.y>level+2)
  assert.equal(game.splash,null)
  // The new shoreline changes the instant the first tyre strikes. The
  // chassis still has vertical momentum at that point. Test the complete
  // transition independently of the exact frame that touches the water.
  while(!game.splash && game.elapsed<1.32)advance(game,neutral,1/120)
  const entry=game.splash
  assert.ok(entry && entry.time>1 && entry.time<1.32 && entry.y===level)
  advance(game,neutral,.1)
  assert.ok(car.y<level && car.speed>0)
  advance(game,{...neutral,gas:1},immersionTime-.25)
  assert.equal(game.splash,entry)
  assert.ok(car.y<level-1.6 && car.speed<.1)
  advance(game,neutral,.3)
  assert.equal(game.splash,null)
  assert.ok(game.location.s>500 && game.location.s<525)
  assert.ok(game.car.y>level+3)
  assert.equal(waterHeight(game.car.x,game.car.z),undefined)
})

test('A mapped water polygon beneath a bridge does not trigger a splash',()=>{
  for(const s of [2325,14809,32358.844]){
    const game=createGame(0,aids,s)
    const p=road(s)
    const level=waterHeight(p.x,p.z)
    assert.ok(level<p.y-3)
    advance(game,neutral,.35)
    assert.equal(game.splash,null)
    assert.ok(game.car.y>level+3)
  }
})

test('Spray and drift rewind to the same pose, manual recovery clears both immediately',()=>{
  const game=launch(), history=flashback()
  history.reset(game)
  const scene=new T.Scene(), animate=spray(scene)
  const draw=state=>animate(state,{day:1})
  const [group]=scene.children
  advance(game,neutral,.7)
  history.remember(game)
  advance(game,neutral,.78)
  history.remember(game)
  draw(game)
  const drops=group.children[0]
  assert.ok(group.visible && drops.count>50)
  const frame=drops.instanceMatrix.array.slice(0,drops.count*16)
  const y=game.car.y
  advance(game,neutral,1)
  history.remember(game)
  draw(game)
  assert.ok(game.car.y<y)
  const restored=history.rewind(game,.51)
  draw(restored)
  assert.equal(restored.car.y,y)
  assert.deepEqual(drops.instanceMatrix.array.slice(0,drops.count*16),frame)
  recover(restored)
  draw(restored)
  assert.equal(group.visible,false)
  assert.equal(restored.splash,null)
  const earlier=history.rewind(game,.5)
  assert.equal(earlier.splash,null)
  assert.ok(earlier.car.air)
})
