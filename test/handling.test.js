import test from 'node:test'
import assert from 'node:assert/strict'
import { createCar, drive, step, clamp } from '../src/physics.js'

const aids = { abs: true, tc: true }

function rolling(kmh) {
  const car = createCar()
  car.speed = kmh / 3.6
  for (const w of car.wheels) w.omega = car.speed / .34
  return car
}

// Flat, straight run with the throttle fully open just before the stop.
function stop(kmh, gas = 0, grip = 1, abs = true) {
  const car = rolling(kmh)
  car.throttle = 1
  for (let i=0; i*step<8 && car.speed>.1; i++) {
    drive(car, { gas, brake:1, steer:0 }, { ...aids, abs }, step, grip)
  }
  assert.ok(Math.abs(car.speed)<.11)
  assert.ok(Math.abs(car.x)<.55, 'Straight braking drift ' + car.x)
  return -car.z
}

test('A firm brake overrides held gas without defeating the grip limit or ABS', () => {
  const metres = stop(100)
  assert.ok(metres>22 && metres<27)
  assert.ok(Math.abs(stop(100,1)-metres)<.5)
  const wet = stop(100,0,.55)
  assert.ok(wet>metres*1.5 && wet<stop(100,0,.55,false))
  assert.ok(stop(250)<145)
})

// Divide travelled arc by change in yaw after the turn has settled.
function circle(kmh, steer, wheel=false) {
  const car = rolling(kmh)
  let heading, distance = 0
  for (let i=0; i*step<4; i++) {
    if (i===240) heading=car.yaw
    const gas = clamp((kmh/3.6-car.speed)*.8,0,1)
    drive(car,{gas,steer,wheel,brake:0},aids)
    if (i>=240) distance += Math.hypot(car.speed, car.lateral)*step
  }
  assert.ok(Math.abs(distance*1.2-kmh)<2.1, 'Speed changed excessively')
  const [left,right]=car.wheels
  assert.ok(right.steer>left.steer)
  return distance/Math.abs(car.yaw-heading)
}

test('Tight city turns work both ways, while motorway steering stays gradual', () => {
  const right = circle(20,1), left = circle(20,-1)
  assert.ok(right<4.7 && Math.abs(left-right)<.1)
  assert.ok(circle(10,1,true)<3.5)
  assert.ok(circle(30,1)<7.2)
  assert.ok(circle(120,1)>105)
  assert.ok(circle(200,1)>280)
})

test('Brakes cannot generate tyre force during a jump', () => {
  const brake = rolling(80), coast = rolling(80)
  brake.contact = coast.contact = 0
  for (let i=0; i<120; i++) {
    drive(brake,{gas:0,brake:1,steer:1},aids)
    drive(coast,{gas:0,brake:0,steer:0},aids)
  }
  assert.ok(Number.isFinite(brake.speed) && brake.speed===coast.speed)
  assert.equal(brake.yaw,0)
})
