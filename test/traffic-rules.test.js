import test from 'node:test'
import assert from 'node:assert/strict'
import { createGame, moveTraffic, planTraffic } from '../src/game.js'
import { controls, scan, state } from '../src/signals.js'
import { axis, road, laneOffset, segmentAt } from '../src/road.js'

function approach(id,name){
  const game=createGame(0,{},300)
  const p=road(id*100000)
  scan(p.x,p.z,800)
  const rule=controls.get(id).find(q=>q.name===name && q.dir===1)
  const line=rule.s-rule.hold,s=line-30
  const t={...game.traffic[0],s,offset:laneOffset(s,0),lane:0,speed:10,wait:60,direction:1}
  game.traffic=[t]
  function tick(){
    planTraffic(game,[],[])
    moveTraffic(game,.05)
    moveTraffic(game,.05)
    game.elapsed+=.1
  }
  return {game,t,line,rule,tick}
}

test('Rue Seguin — STOP requires a continuous full stop and is served again on the next visit',()=>{
  const {t,line,tick,rule}=approach(7061,'-8461,13149')
  assert.equal(rule.kind,'stop')
  let stationary=0
  for(let i=0;i<80;i++){
    tick()
    if(t.speed<.05 && line-t.s<2.6)stationary++
    if(stationary<10)assert.ok(t.s<=line)
  }
  assert.ok(stationary>=10 && t.s>line+3)
  t.s=line-8
  t.speed=7
  tick()
  assert.equal(t.stopLine,line)
})

test('Rue Smith — a give-way sign yields to traffic from the left until the conflict clears',()=>{
  const {game,t,line,rule}=approach(7053,'-9130,17373')
  assert.equal(rule.kind,'give_way')
  t.s=line-1.6
  t.speed=0
  const s=791100046.4011368-18 // Rue Casimir Périer
  const car={...road(s),speed:10,lateral:0}
  const driver={car,location:{s,offset:0,yaw:car.yaw}}
  planTraffic(game,[driver],[])
  assert.ok(t.desired<.05)
  car.y+=6
  planTraffic(game,[driver],[])
  assert.ok(t.desired>4)
  car.y-=6
  game.broken.set('give_way:'+rule.name,{id:'give_way:'+rule.name})
  planTraffic(game,[driver],[])
  assert.ok(t.desired>4)
})

test('Rue Vaubecour — a civilian stops on red and resumes when the signal turns green',()=>{
  const {game,t,line,rule,tick}=approach(6183,'-6638,5952')
  assert.equal(rule.kind,'traffic_signals')
  for(let i=0;i<80;i++) {
    game.elapsed=i*.5
    if(state(rule,game.elapsed)===2 && state(rule,game.elapsed-.5)!==2)break
  }
  for(let i=0;i<100;i++){
    tick()
    assert.ok(t.s<=line)
  }
  assert.ok(t.speed===0 && t.s>line-2.6)
  for(let i=0;i<170;i++)tick()
  assert.ok(t.s>line+4)
})

test('Ring traffic cannot enter one-way motorway sections in reverse via a short two-way link',()=>{
  const s=28400
  assert.ok(axis(s).loop && !segmentAt(s).one)
  const game=createGame(0,{density:1.5},s)
  assert.ok(game.traffic.some(t=>axis(t.s).loop))
  for(let i=0;i<120;i++){
    planTraffic(game,[],[])
    moveTraffic(game,.05)
    moveTraffic(game,.05)
    game.traffic=game.traffic.filter(t=>!t.leaving)
    for(const t of game.traffic){
      if(segmentAt(t.s).one || axis(t.s).loop)assert.equal(t.direction,1)
    }
    game.elapsed+=.1
  }
})

test('Signal phases are independent of tile loading order',async()=>{
  const a=await import('../src/signals.js?order=forward')
  const b=await import('../src/signals.js?order=reverse')
  const spots=[[0,0],[0,690],[570,300],[-400,100]]
  for(const [x,z] of spots)a.scan(x,z)
  for(const [x,z] of spots.reverse())b.scan(x,z)
  let count=0
  for(const [id,rule] of a.heads)if(rule.unit){
    const other=b.heads.get(id)
    assert.equal(other.unit.heading,rule.unit.heading)
    assert.equal(other.group,rule.group)
    count++
  }
  assert.ok(count>50)
})
