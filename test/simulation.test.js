import test from 'node:test'
import assert from 'node:assert/strict'
import { drive, step, createCar, clamp } from '../src/physics.js'
import { createGame, advance, award, endCombo, recover } from '../src/game.js'
import { length, road, axis, delta, locate, nearest, network, destinations, totalLength, zone, crossing, width, laneOffset, segmentAt } from '../src/road.js'
import { positions } from '../scripts/tcl.mjs'
import { collide } from '../src/collisions.js'
import { flashback, duration } from '../src/flashback.js'

const aids = { abs: true, tc: true }
const fullThrottle = { gas: 1, brake: 0, steer: 0 }
const braking = { gas: 0, brake: 1, steer: 0 }

function run(car, seconds, controls, assists = aids, grip = 1) {
  for (let i = 0; i < Math.round(seconds / step); i++) {
    drive(car, controls, assists, step, grip)
  }
}

test('Acceleration, upshift and rear load transfer', () => {
  const car = createCar()
  run(car, 3.4, fullThrottle)
  assert.ok(car.speed * 3.6 > 98 && car.speed * 3.6 < 110)
  assert.equal(car.gear, 2)
  assert.ok(car.wheels[2].travel > car.wheels[0].travel)
})

test('ABS limits lockup without relying on traction control', () => {
  for (const abs of [true, false]) {
    const car = createCar()
    run(car, 3, fullThrottle)
    run(car, 0.55, braking, { tc: false, abs }, 0.55)
    assert.equal(car.wheels[0].omega > 15, abs)
    assert.ok(car.wheels[0].travel > car.wheels[2].travel)
  }
})

test('Traction control limits wheelspin on a slippery surface', () => {
  for (const tc of [true, false]) {
    const car = createCar()
    run(car, 1, fullThrottle, { abs: false, tc }, 0.5)
    assert.equal(car.wheels[3].omega * 0.34 < car.speed + 3, tc)
  }
})

test('Steering builds side force and transfers load to the outside', () => {
  const car = createCar()
  run(car, 2.5, fullThrottle)
  run(car, 0.45, { gas: 0, brake: 0, steer: 1 })
  assert.ok(car.yaw > 0 && car.x > 0)
  assert.ok(car.wheels[0].load > car.wheels[1].load)
})

test('Drive the M7 and through Fourvière with no wall contact', () => {
  const game = createGame(0, aids)
  game.traffic = []
  Object.assign(game.car, road(0))
  game.location = locate(game.car, 0)
  for (let i = 0; i < 60 * 370; i++) {
    const car = game.car
    const target = road(game.location.s + 13)
    const diff = Math.atan2(target.x - car.x, car.z - target.z) - car.yaw
    const steer = clamp(Math.sin(diff) * 5, -1, 1)
    const gas = clamp((17 - car.speed) * 0.23, 0, 1)
    advance(game, { gas, steer, analog: true, brake: 0 }, 1 / 60)
    assert.equal(game.impact, null, 'Collision at ' + game.location.s)
    assert.equal(axis(game.location.s).id, 0, 'Left ring at ' + game.location.s)
    if (game.location.s > 5500) break
  }
  assert.ok(game.distance >= 5480)
})

test('Sweep the full lap and the seam at road level, including stacked ramps', () => {
  const game = createGame(0, aids)
  game.traffic = []
  for (const q of network[0].segments) {
    const s = q.s + q.len/2
    Object.assign(game.car, road(s))
    game.location = locate(game.car, s)
    assert.ok(Math.abs(delta(game.location.s,s))<.01, `Wrong deck at ${s}`)
    assert.equal(collide(game), null)
  }
  assert.ok(Math.abs(road(length-.01).y-road(0).y)<.01)
  assert.ok(Math.abs(delta(2, length - 2) - 4) < 0.01)
})

test('All departure points and major streets are connected to the ring', () => {
  assert.ok(totalLength > 2800000 && length > 30000)
  const nodes = new Map()
  for (const route of network) for (const p of route.samples) {
    const key=p.x+','+p.z
    if (!nodes.has(key)) nodes.set(key,[])
    nodes.get(key).push(route.id)
  }
  const connected=new Set([0])
  for(const id of connected) for(const p of network[id].samples) {
    for(const j of nodes.get(p.x+','+p.z)) connected.add(j)
  }
  assert.ok(connected.size>network.length*.98)
  for (const dest of destinations) {
    assert.ok(connected.has(axis(dest.s).id),dest.label)
    const game = createGame(0, aids, dest.s)
    assert.equal(zone(game.location.s), zone(dest.s))
    assert.equal(collide(game), null)
  }
})

test('A turn from Gambetta onto Garibaldi clears both kerbs', () => {
  const centre = nearest(1558.6,689.4,-1,25,-1,undefined,q=>q.name==='Cours Gambetta')
  const next = nearest(1558.6,689.4,-1,25,-1,undefined,q=>q.name==='Rue Garibaldi')
  const game = createGame(0, aids, centre.s - 27)
  game.traffic = []
  const start = road(centre.s - 13, 0)
  const end = road(next.s + 13, 0)
  for (let i = 0; i <= 50; i++) {
    const t = i / 50
    // Turn along a curve tangent to the real centre lines.
    game.car.x = (1 - t) ** 2 * start.x + 2 * (1 - t) * t * 1558.6 + t ** 2 * end.x
    game.car.z = (1 - t) ** 2 * start.z + 2 * (1 - t) * t * 689.4 + t ** 2 * end.z
    game.car.yaw = start.yaw + (end.yaw - start.yaw - 2*Math.PI) * t
    game.location = locate(game.car, game.location.s)
    assert.equal(collide(game), null)
  }
  assert.equal(zone(game.location.s), 'Rue Garibaldi')
})

test('Side impacts involve traffic from the intersecting road', () => {
  const centre = nearest(1558.6,689.4,-1,25,-1,undefined,q=>q.name==='Cours Gambetta')
  const next = nearest(1558.6,689.4,-1,25,-1,undefined,q=>q.name==='Rue Garibaldi')
  const game = createGame(0, aids)
  Object.assign(game.car, road(centre.s - 2), { speed: 21 })
  game.location = locate(game.car, centre.s)
  const other = game.traffic[0]
  Object.assign(other, { s: next.s, offset: 0, speed: 0 })
  game.traffic = [other]
  const impact = collide(game)
  assert.ok(impact && impact.severity > 1)
  assert.ok(Math.abs(other.sideSpeed) > 1)
  assert.equal(axis(other.s).id, next.segment.id)
})

test('At the outer end of A42 recovery faces back towards Lyon', () => {
  const route = network.find(r=>r.size>2000 && r.samples.at(-1).x>7000 && zone(r.start)==='A42')
  const game = createGame(0, aids, route.end - 1)
  game.traffic = []
  const p = road(route.end)
  Object.assign(game.car, p, { speed: 24 })
  game.car.x += Math.sin(p.yaw)
  game.car.z -= Math.cos(p.yaw)
  game.location = locate(game.car, route.end)
  assert.ok(collide(game).wall)
  recover(game)
  assert.ok(game.location.s < route.end - 10)
  assert.ok(Math.cos(game.car.yaw - game.location.yaw) < 0)
})

test('An actual pass scores only once, then banks after four seconds', () => {
  const game = createGame(0, aids)
  const other = game.traffic[0]
  other.s = 6
  other.speed = 8
  other.factor = 0.4
  other.wait = 20
  game.traffic = [other]
  for (let i = 0; i < 60 * 8; i++) {
    const gas = i < 200 ? 1 : 0
    const target = road(game.location.s + 21, laneOffset(game.location.s,1))
    const diff = Math.atan2(target.x - game.car.x, game.car.z - target.z) - game.car.yaw
    advance(game, { gas, steer: clamp(Math.sin(diff) * 5, -1, 1), brake: 0 }, 1 / 60)
  }
  assert.equal(game.score.total, 100)
  assert.equal(game.score.pending, 0)
})

test('Collision only cancels the current combo and preserves the best score', () => {
  const game = createGame(1200, aids)
  award(game.score, 100)
  award(game.score, 250)
  endCombo(game.score, false)
  assert.equal(game.score.total, 600)
  award(game.score, 500)
  const civilian = game.traffic.find(t => t.lane === 1)
  civilian.s = 4
  advance(game, fullThrottle, 1 / 60)
  assert.equal(game.score.pending, 0)
  assert.equal(game.score.multiplier, 1)
  assert.equal(game.score.record, 1200)
  assert.equal(game.score.total, 600)
})

function rearImpact(offset, speed = 40) {
  const game = createGame(0, aids)
  const other = game.traffic[0]
  Object.assign(other, { s: 4.4, speed: 14, offset: laneOffset(0,1) + offset, type: 1 })
  game.traffic = [other]
  game.car.speed = speed
  const impact = collide(game)
  return { car: game.car, other, impact }
}

test('A centred impact transfers momentum without adding energy or rotation', () => {
  const { car, other, impact } = rearImpact(0)
  const before = 1450 * 40 + 1820 * 14
  const after = 1450 * car.speed + 1820 * other.speed
  assert.ok(Math.abs(before - after) < 0.001)
  assert.ok(car.speed < other.speed && other.speed < 40)
  assert.ok(Math.abs(car.yawRate) < 1e-8)
  assert.ok(Math.abs(other.spin) < 1e-8)
  assert.ok(impact.severity > rearImpact(0, 25).impact.severity)
  assert.equal(rearImpact(0, 14).impact.severity, 0)
})

test('Offset impacts spin the car in opposite directions and displace traffic', () => {
  const right = rearImpact(1.2)
  const left = rearImpact(-1.2)
  assert.ok(right.car.yawRate > 0.5)
  assert.ok(Math.abs(right.car.yawRate + left.car.yawRate) < 0.001)
  assert.ok(right.other.stun > 0 && right.other.spin > 0)
  assert.equal(rearImpact(2.4).impact, null)
})

test('A glancing impact with a barrier retains forward inertia', () => {
  const game = createGame(0, aids)
  game.traffic = []
  game.location.s = 500
  game.location.yaw = road(500).yaw
  game.location.offset = width(500) - 0.8
  Object.assign(game.car, road(500, game.location.offset), { speed: 32, lateral: 5 })
  const impact = collide(game)
  assert.ok(impact.wall && impact.side === 1)
  assert.ok(game.car.lateral < 0 && game.car.speed > 26)
  assert.ok(game.location.offset < width(500) - 0.9)
})

test('The indicator starts before lateral movement and goes off after merging', () => {
  const game = createGame(0, aids)
  const t = game.traffic[0]
  game.traffic = [t]
  t.s = 60
  t.wait = 0
  advance(game, braking, 0.65)
  assert.equal(t.signal, 1)
  assert.equal(t.offset, laneOffset(t.s,0))
  advance(game, braking, 1)
  assert.ok(t.offset > laneOffset(t.s,0) && t.signal === 1)
  advance(game, braking, 4)
  assert.ok(Math.abs(t.offset - laneOffset(t.s,1)) < 0.08 && t.signal === 0)
})

test('Flashback restores the car, traffic and combo while preserving the record', () => {
  let game = createGame(0, aids)
  const timeline = flashback()
  award(game.score, 250)
  timeline.reset(game)
  const before = structuredClone(game)
  for (let i = 0; i < 290; i++) {
    advance(game, fullThrottle, 1 / 60)
    timeline.remember(game)
  }
  const record = game.score.record
  assert.ok(record >= 250)
  game = timeline.rewind(game, 4)
  assert.deepEqual(game.car, before.car)
  assert.deepEqual(game.traffic, before.traffic)
  assert.equal(game.score.pending, 250)
  assert.equal(game.score.total, 0)
  assert.equal(game.score.record, record)
  assert.equal(timeline.available(), 0)
  for (let i = 0; i < 330; i++) {
    advance(game, braking, 1 / 30)
    timeline.remember(game)
  }
  assert.ok(timeline.available() <= duration && timeline.available() > duration - 0.1)
  const elapsed = game.elapsed
  game = timeline.rewind(game, 1)
  assert.ok(Math.abs(elapsed - game.elapsed - 2) < 0.04)
})

test('Inertial steering carries momentum and settles at centre on all controls', () => {
  for (const device of [{}, { analog: true }, { wheel: true, analog: true }]) {
    const input = { gas: 0, brake: 0, steer: 1, ...device }
    const car = createCar()
    const direct = createCar()
    drive(car, input, { ...aids, steeringInertia: true })
    drive(direct, input, { ...aids, steeringInertia: false })
    assert.ok(car.steer > 0 && car.steer < direct.steer)
    assert.ok(car.steerVelocity > 0)
    const previous = car.steer
    input.steer = 0
    drive(car, input, aids)
    assert.ok(car.steer > previous)
    run(car, 1, input)
    assert.ok(Math.abs(car.steer) < 0.00001)
  }
})

test('Switching inertia off cancels angular velocity and tracks the wheel immediately', () => {
  const car = createCar()
  const input = { ...fullThrottle, gas: 0, steer: 1, wheel: true, analog: true }
  run(car, 0.04, input)
  assert.ok(car.steerVelocity > 0)
  const direct = { ...aids, steeringInertia: false }
  drive(car, { ...input, steer: -0.5 }, direct)
  assert.equal(car.steer, -0.265)
  assert.equal(car.steerVelocity, 0)
  drive(car, { ...input, steer: 0 }, direct)
  assert.equal(car.steer, 0)
})

test('Valvert keeps vehicles on separate decks directly above each other', () => {
  const upper=5770, lower=5986
  const p=road(upper), q=road(lower)
  assert.ok(Math.hypot(p.x-q.x,p.z-q.z)<.3 && p.y-q.y>9)
  const game=createGame(0,aids,upper)
  Object.assign(game.car,p,{speed:22})
  game.location=locate(game.car,upper)
  assert.ok(Math.abs(game.location.s-upper)<.1)
  assert.ok(Math.abs(locate(q,lower).s-lower)<.1)
  game.traffic=[{...game.traffic[0],s:lower,offset:0,speed:14}]
  assert.equal(collide(game),null)
  game.traffic[0].s=upper+3
  assert.ok(collide(game))
})

test('SIRI rejects stale and out-of-map positions and omits metro trains', () => {
  function sample(line,age=0,lon=4.83365){
    return {RecordedAtTime:new Date(Date.now()-age).toISOString(),
      MonitoredVehicleJourney:{VehicleRef:'17',LineRef:'TCL:'+line+':LOC',
        VehicleLocation:{Latitude:45.7578,Longitude:lon}}}
  }
  const VehicleActivity=[sample('T1'),sample('B'),sample('T3',190000),sample('C3',0,4.42)]
  const {vehicles}=positions({Siri:{ServiceDelivery:{VehicleMonitoringDelivery:{VehicleActivity}}}})
  assert.deepEqual(vehicles,[{id:'17',line:'T1',x:0,z:0,bearing:0,tram:true}])
})
