import test from 'node:test'
import assert from 'node:assert/strict'
import { createCar, drive, step, clamp, vehicleScale } from '../src/physics.js'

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

const idle = { gas:0, steer:0, brake:0 }

function roadTick(car, profile, input=idle) {
  for (const w of car.wheels) w.groundY = profile(w)
  drive(car,input,aids)
  drive(car,input,aids)
}

test('Four contacts follow a banked grade at 120 Hz without alternating damper loads', () => {
  const car = createCar()
  car.y = 170
  for (let i=0; i<240; i++) {
    roadTick(car, w => 170 + i/120*1.5 + vehicleScale*(.12*(w.z-.26) + .035*w.x))
    if (i<180) continue
    assert.equal(car.grounded,4)
    assert.ok(Math.abs(car.vy-1.5)<.001)
    assert.ok(Math.abs(Math.tan(car.pitch)-.12)<.001)
    assert.ok(Math.abs(Math.tan(car.roll)-.035)<.001)
    for (const w of car.wheels) {
      assert.ok(Math.abs(w.load-w.preload)<1)
      assert.ok(Math.abs(w.verticalSpeed)<.001)
    }
  }
})

test('An isolated kerb compresses its own bump stop, unloads a tyre and tilts the body', () => {
  const car = createCar()
  roadTick(car,()=>170)
  const corner = car.wheels[3]
  const kerb = w => w===corner ? 170.14 : 170
  roadTick(car,kerb)
  assert.equal(corner.travel,.12)
  assert.ok(corner.load>30000 && corner.load<53000)
  assert.ok(car.rollRate>0 && car.pitchRate<0)
  for (let i=0;i<200;i++) roadTick(car,kerb)
  assert.equal(car.grounded,3)
  assert.equal(car.wheels[1].load,0)
  assert.ok(car.roll>.04 && car.pitch<-.02)
  assert.ok(Math.abs(car.contact-1)<.01)
})

test('Dropping four metres unloads all tyres, then the suspension absorbs the landing', () => {
  const car = createCar()
  car.y = 174
  let air = 0, bottom = Infinity
  for (let i=0;i<240;i++) {
    roadTick(car,()=>170)
    if (car.air) {
      air++
      assert.equal(car.contact,0)
      assert.ok(car.wheels.every(w=>w.load===0 && w.scrub===0 && w.travel===-.11))
    }
    bottom = Math.min(bottom,car.y)
  }
  assert.ok(air/120>.86 && air/120<.92)
  assert.ok(bottom>169.89 && bottom<169.96)
  assert.ok(Math.abs(car.y-170)<.001 && Math.abs(car.vy)<.001)
  assert.equal(car.grounded,4)
})

test('Probes hitting a higher street cannot lift a car through an underpass', () => {
  const car = createCar()
  roadTick(car,()=>170)
  for (let i=0; i<120; i++) roadTick(car,w=>w.x>0 ? 174 : 170)
  assert.equal(car.y,170)
  assert.equal(car.roll,0)
  assert.equal(car.grounded,4)
})

test('Different left and right tyre grip produces mirrored brake yaw and a nose dive', () => {
  function brakeOn(side) {
    const car = rolling(90)
    for (const w of car.wheels) w.soft = Math.sign(w.x)===side ? 1 : 0
    for (let i=0;i<30;i++) roadTick(car,()=>170,{ ...idle, brake:1 })
    assert.ok(car.pitch<-.01)
    return car
  }
  const left=brakeOn(-1), right=brakeOn(1), dry=brakeOn(0)
  assert.ok(left.yaw>.01 && Math.abs(left.yaw+right.yaw)<1e-8)
  assert.ok(Math.abs(dry.yaw)<1e-8 && dry.speed<left.speed)
})
