import test from 'node:test'
import assert from 'node:assert/strict'
import { createGame, planTraffic, moveTraffic } from '../src/game.js'
import { road, laneOffset, trafficPose } from '../src/road.js'
import { trafficHalfLength } from '../src/physics.js'
import { updateTransit, tramLength, busLength } from '../src/transit.js'

function setup() {
  const game=createGame(0,{},300)
  const t={...game.traffic[0], s:300, offset:laneOffset(300,1), lane:1, direction:1,
    speed:14, wait:90, factor:1}
  game.traffic=[t]
  const origin=road(t.s,t.offset)
  const pose=(along,side,kind='bus')=>({
    x:origin.x+Math.sin(origin.yaw)*along+Math.cos(origin.yaw)*side,
    z:origin.z-Math.cos(origin.yaw)*along+Math.sin(origin.yaw)*side,
    y:origin.y,yaw:origin.yaw+(kind==='bus'?0:Math.PI/2),pitch:0,
    speed:kind==='bus'?0:8,kind,halfLength:(kind==='bus'?busLength:tramLength)/2,halfWidth:1.24
  })
  return {game,t,pose}
}

test('Civilian stops behind a bus, ignores parallel and elevated vehicles, and checks the next lane',()=>{
  const {game,t,pose}=setup()
  planTraffic(game,[],[])
  const free=t.desired
  planTraffic(game,[],[pose(24,0)])
  assert.ok(t.desired<t.speed)
  planTraffic(game,[],[{...pose(24,0),y:pose(24,0).y+5},pose(15,3.55)])
  assert.equal(t.desired,free)
  t.wait=0
  planTraffic(game,[],[pose(1,3.55)])
  assert.equal(t.lane,1)
  t.wait=0
  planTraffic(game,[],[])
  assert.equal(t.lane,2)
})

test('From motorway speed, a civilian decelerates to a standstill with a bumper gap',()=>{
  const {game,t,pose}=setup()
  const bus=pose(100,0)
  t.speed=28
  for(let i=0;i<130;i++){
    game.elapsed=i*.1
    planTraffic(game,[],[bus])
    moveTraffic(game,.05)
    moveTraffic(game,.05)
    const p=trafficPose(t)
    const gap=Math.hypot(p.x-bus.x,p.z-bus.z)-bus.halfLength-trafficHalfLength
    assert.ok(gap>1.5)
  }
  assert.ok(t.speed<.1 && t.s>388)
})

test('A tram approaching from the left has priority until its last section has cleared',()=>{
  const {game,t,pose}=setup()
  const at=time=>['cab','middle','tail'].map((kind,i)=>pose(30,-23+8*time-i*tramLength,kind))
  planTraffic(game,[],at(0))
  assert.ok(t.desired<t.speed)
  const ceiling=t.s+30-3
  for(let i=0;i<75;i++){
    game.elapsed=i*.1
    planTraffic(game,[],at(game.elapsed))
    moveTraffic(game,.05)
    moveTraffic(game,.05)
    if(i<58) assert.ok(t.s<ceiling,'kept the tracks clear at '+game.elapsed)
  }
  assert.ok(t.speed>1,'restarted when the tail cleared')
})

test('No phantom stop after a crossing, on another deck, or if the tram arrives well after us',()=>{
  const {game,t,pose}=setup()
  planTraffic(game,[],[])
  const free=t.desired
  const p=pose(15,-9,'middle')
  for(const tram of [{...p,y:p.y+6},pose(15,15,'tail'),pose(15,-70,'cab')]){
    planTraffic(game,[],[tram])
    assert.equal(t.desired,free)
  }
})

test('The planner shares unmodified live and offline transit bodies with the contact solver',()=>{
  const {game}=setup()
  const car={x:850,z:-255,y:170,speed:0,yaw:0}
  const drivers=[{car},{car:{...car,x:855}}]
  try{
    updateTransit([{...car, id:'39',line:'C3',bearing:85,tram:false}])
    planTraffic(game,drivers)
    assert.equal(game.transitTraffic.length,1)
    assert.equal(game.transitTraffic[0].kind,'bus')
    assert.equal(game.transitTraffic[0].halfLength,busLength/2)
  }finally{ updateTransit([]) }
  game.elapsed=0
  planTraffic(game,drivers)
  const units=game.transitTraffic.filter(p=>Math.hypot(p.x-car.x,p.z-car.z)<60)
  assert.deepEqual(units.map(p=>p.kind),['cab','middle','tail'])
  assert.equal(game.transitAt,game.elapsed)
})
