import test from 'node:test'
import assert from 'node:assert/strict'
import { updateTransit, transitNear, busLength, tramLength } from '../src/transit.js'
import { waterHeight } from '../src/splash.js'
import { trafficHalfLength } from '../src/physics.js'
import { createGame } from '../src/game.js'
import { trafficPose, network } from '../src/road.js'
import { collideTransitFleet } from '../src/collisions.js'
import { scan, heads, signalBroken, forbiddenEntry, lampIndex } from '../src/signals.js'

test('Green is at the bottom of the model, red at the top',()=>{
  const rule={unit:{offset:0},group:0}
  assert.equal(lampIndex(rule,0),2)
  assert.equal(lampIndex(rule,16),1)
  assert.equal(lampIndex(rule,19),0)
})

test('Explicit street signs cover missing direction and yield attributes',()=>{
  scan(0,-500)
  const tupin=network[5132].start
  assert.ok(forbiddenEntry(tupin,-1))
  assert.ok(!forbiddenEntry(tupin,1))
  scan(137,16)
  const rule=heads.get('1367,158')
  assert.equal(rule.kind,'give_way')
  assert.ok(signalBroken({broken:new Map([['sign:1367,158',true]])},rule))
})

test('Navigône runs beneath the bridge, follows the Saône and never enters the road solver',()=>{
  const p={id:'Bus:113',line:'7601',x:-1858,z:-1884,dir:1,tram:false}
  try {
    updateTransit([p],0)
    updateTransit([{...p,x:-1881,z:-1983}],16000)
    for(let i=0;i<=15;i++){
      const now=16000+1000*i
      const [boat]=transitNear(p,0,180,now)
      assert.equal(boat.kind,'boat')
      assert.equal(boat.y,waterHeight(boat.x,boat.z))
      assert.ok(Math.cos(boat.yaw)>.9)
      assert.deepEqual(transitNear(p,0,180,now,false),[])
    }
    const river={...p,x:-975,z:819,line:'C3'}
    const bridge={...p,id:'bus2',x:497,z:-638,line:'C23',bearing:85}
    updateTransit([river,bridge],32000)
    assert.deepEqual(transitNear(river,0,60,32000),[])
    const [bus]=transitNear(bridge,0,60,32000)
    assert.equal(bus.kind,'bus')
    assert.ok(bus.y>waterHeight(bus.x,bus.z)+4)
  } finally {updateTransit([])}
})

test('Late transit contact pushes a bot clear of a bus or crossing tram on its deck only',()=>{
  const game=createGame(0,{},300)
  for(const bus of [true,false]){
    const t={...game.traffic[0],s:300,offset:0,direction:1,speed:14,angle:0,spin:0,blend:0}
    game.traffic=[t]
    const p=trafficPose(t)
    const gap=trafficHalfLength+(bus?busLength/2:1.21)-.4
    const unit={x:p.x+gap*Math.sin(p.yaw),z:p.z-gap*Math.cos(p.yaw),y:p.y+5,
      yaw:p.yaw+(bus?0:Math.PI/2),pitch:0,speed:0,halfLength:(bus?busLength:tramLength)/2,halfWidth:1.21}
    game.transitTraffic=[unit]
    game.transitAt=game.elapsed
    collideTransitFleet(game)
    assert.equal(t.speed,14)
    unit.y=p.y
    collideTransitFleet(game)
    assert.ok(t.s<=299.61 && t.speed<1)
  }
})
