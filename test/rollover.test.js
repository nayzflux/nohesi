import test from 'node:test'
import assert from 'node:assert/strict'
import { createCar, drive, step, vehicleScale } from '../src/physics.js'
import { tripChassis } from '../src/chassis.js'
import { createGame, advance, recover } from '../src/game.js'
import { locate, road, width } from '../src/road.js'

const aids = {abs:true, tc:true, density:0}
const neutral = {gas:0, steer:0, brake:0}
function carOnPlane(pose) {
  const car=Object.assign(createCar(),{pitch:0,roll:0,y:0},pose)
  for (const w of car.wheels) w.groundY=0
  return car
}

test('Airborne mass centre follows gravity and yaw changes heading without steering the trajectory', () => {
  const car=carOnPlane({y:12,speed:30,vy:1,yawRate:2,pitchRate:2.4,rollRate:5})
  const centre=()=>car.y+vehicleScale*(.43*Math.cos(car.pitch)*Math.cos(car.roll)-.26*Math.sin(car.pitch))
  const y=centre()
  for (let i=0;i<240;i++) {
    drive(car,{gas:1,brake:1,steer:1},aids)
    assert.ok(car.air && !car.grounded)
    assert.ok(car.wheels.every(w=>!w.load && !w.scrub))
  }
  assert.ok(Math.abs(centre()-(y+1-9.81*(1+step)/2))<1e-8)
  assert.ok(Math.abs(car.x)<.001 && car.z<-29)
  assert.ok(Math.abs(car.roll-5)<1e-8 && Math.abs(car.pitch-2.4)<1e-8)
})

test('A complete roll clears the ground and lands on four working tyres', () => {
  const car=carOnPlane({vy:5,rollRate:7})
  let peak=0
  for (let i=0;i<960;i++) {
    drive(car,neutral,aids)
    peak=Math.max(peak,car.roll)
    // Independent world-space checks against the roof, wing and splitter.
    for (const [x,y,z] of [[.62,1.31,.21],[1.03,1.53,-2.23],[1,.08,2.1]]) {
      const cp=Math.cos(car.pitch)
      const low=car.y+vehicleScale*(z*Math.sin(car.pitch)+y*cp*Math.cos(car.roll)-Math.abs(x*cp*Math.sin(car.roll)))
      assert.ok(low>-.002,'Ground penetration '+low)
    }
  }
  assert.ok(peak>Math.PI*2)
  assert.equal(car.tumbled,false)
  assert.equal(car.grounded,4)
  assert.ok(Math.abs(car.y)<.005)
  for (let i=0;i<240;i++) drive(car,{...neutral,gas:1},aids)
  assert.ok(car.speed>4)
})

test('A side or roof landing settles without steering or driving on the roof', () => {
  for (const roll of [Math.PI/2,Math.PI]) {
    const car=carOnPlane({roll,y:1.55})
    for (let i=0;i<1440;i++) drive(car,neutral,aids)
    assert.ok(car.tumbled && car.roof && !car.air && !car.grounded)
    assert.ok(car.y>.78 && car.y<1.3)
    const x=car.x,z=car.z
    for (let i=0;i<480;i++) drive(car,{gas:1,steer:1,brake:0},aids)
    assert.ok(Math.hypot(car.x-x,car.z-z)<.002)
    assert.ok(car.tumbled && car.roof)
  }
})

test('A blocked lateral slide against the M7 guardrail trips the car and manual recovery resets it', () => {
  const game=createGame(0,aids,500)
  game.traffic=[]
  const car=game.car
  Object.assign(car,road(500,width(500)-1),{lateral:21})
  game.location=locate(car,500)
  let peak=0,flight=0
  for (let i=0;i<720;i++) {
    advance(game,neutral,1/120)
    peak=Math.max(peak,Math.abs(car.roll))
    if (car.air) flight++
  }
  assert.ok(flight>30 && peak>Math.PI)
  assert.ok(car.roof && car.tumbled && Math.cos(car.roll)<-.9)
  assert.ok(Math.abs(car.vy)<.05)
  recover(game)
  advance(game,neutral,1/120)
  assert.ok(!game.car.tumbled && !game.car.roof && game.car.grounded===4)
})

test('A scrape cannot launch the car, a hard nose impact produces pitch momentum within the lost energy', () => {
  const car=carOnPlane({})
  tripChassis(car,35,3,{wall:true,severity:3})
  assert.equal(car.vy,0)
  assert.equal(car.rollRate,0)
  tripChassis(car,45,0,{wall:true,severity:45,x:0,z:-2})
  assert.ok(car.pitchRate < -3 && car.vy>0)
  assert.ok(1900*car.pitchRate**2 + 1450*car.vy**2 < 1450*45**2)
})
