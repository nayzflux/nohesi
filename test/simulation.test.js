import { Quaternion, Vector3 } from 'three'
import { physicsReady, releaseScene, sceneFor } from '../src/chassis.js'
import test from 'node:test'
import assert from 'node:assert/strict'
import { drive, step, createCar, clamp, playerHalfWidth, playerHalfLength, trafficHalfLength } from '../src/physics.js'
import { createGame, advance, award, endCombo, recover } from '../src/game.js'
import { length, road, axis, delta, locate, nearest, network, destinations, totalLength, zone, crossing, width, laneOffset, laneCount, wrap, segmentAt, trafficPose } from '../src/road.js'
import { guide, follow } from '../src/gps.js'
import { scan, controls, state, cycle, heads, ahead } from '../src/signals.js'
import { positions } from '../scripts/tcl.mjs'
import { collide } from '../src/collisions.js'
import { clearIntervals } from '../src/pavement.js'
import { section } from '../src/storefronts.js'
import { flashback, duration } from '../src/flashback.js'

await physicsReady

const aids = { abs: true, tc: true }
const fullThrottle = { gas: 1, brake: 0, steer: 0 }
const coast = { gas: 0, brake: 0, steer: 0 }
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

test('A drop beneath the Valvert viaduct lands on the lower road', () => {
  const lower = 5986
  const upper = 5770
  const game = createGame(0, { ...aids, density: 0 }, upper)
  const { car } = game
  Object.assign(car, road(lower))
  car.y += 3
  advance(game, coast, 0.4)
  assert.equal(car.grounded, 0)
  assert.ok(car.y < road(lower).y + 2.4)
  advance(game, coast, 1.6)
  assert.equal(car.grounded, 4)
  assert.ok(Math.abs(game.location.s - lower) < 1)
  assert.ok(Math.abs(car.y - road(game.location.s).y) < 0.08)
  assert.equal(game.impact, null)
  releaseScene(car)
})

test('A rollover can leave the car resting on its roof until manual recovery', () => {
  const game = createGame(0, { ...aids, density: 0 }, 500)
  Object.assign(game.car, road(500), { rollRate: 3.5 })
  game.car.y += 4
  advance(game, coast, 3)
  assert.ok(Math.abs(game.car.roll) > 3)
  assert.equal(game.car.grounded, 0)
  assert.ok(game.impact?.wall)
  recover(game)
  advance(game, coast, 0.5)
  assert.equal(game.car.grounded, 4)
  assert.ok(Math.abs(game.car.roll) < 0.05)
  releaseScene(game.car)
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
  assert.equal(collide(game), null, "The end of the road has no invisible wall")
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
  civilian.s = playerHalfLength + trafficHalfLength - 0.45
  advance(game, fullThrottle, 1 / 60)
  assert.equal(game.score.pending, 0)
  assert.equal(game.score.multiplier, 1)
  assert.equal(game.score.record, 1200)
  assert.equal(game.score.total, 600)
})

function rearImpact(offset, speed = 40) {
  const game = createGame(0, aids)
  const other = game.traffic[0]
  const gap = playerHalfLength + trafficHalfLength - 0.05
  Object.assign(other, { s: gap, speed: 14, offset: laneOffset(0,1) + offset, type: 1 })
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

function approachGuardrail(speed, lateral) {
  const game = createGame(0, { ...aids, density: 0 }, 500)
  Object.assign(game.car, road(500, width(500) - 1.4), { speed, lateral })
  for (const wheel of game.car.wheels) wheel.omega = speed / 0.34
  game.location = locate(game.car, 500)
  return game
}

test('Glancing impact bends a rail without losing forward momentum', () => {
  const game = approachGuardrail(32, 5)
  advance(game, coast, 0.21)
  assert.ok(game.impact.wall && game.impact.side === 1)
  assert.ok(game.car.lateral < 0 && game.car.speed > 26)
  assert.ok(game.debris.some(piece => piece.kind === 'rail' && piece.fixed && piece.bent))
  releaseScene(game.car)
})

test('A direct hit opens the guardrail and the car travels beyond the road', () => {
  const game = approachGuardrail(0, 34)
  advance(game, coast, 0.3)
  assert.ok(game.debris.some(piece => piece.kind === 'rail' && !piece.fixed))
  assert.ok(game.location.offset > width(500) + 2)
  assert.ok(game.car.lateral < 34)
  releaseScene(game.car)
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

test('A slide is caught with the driving aids and spins without any help', () => {
  const slide = assists => {
    const car = createCar()
    run(car, 4, fullThrottle)
    Object.assign(car, { yawRate: 1.5, lateral: -7 })
    const heading = car.yaw
    run(car, 4, { gas: 0, brake: 0, steer: 0 }, assists)
    return { turned: Math.abs(car.yaw - heading), drift: Math.abs(Math.atan2(car.lateral, car.speed)), speed: car.speed }
  }
  for (const assists of [aids, { abs: true, tc: false }]) {
    const caught = slide(assists)
    assert.ok(caught.turned < 0.5 && caught.drift < 0.03 && caught.speed > 20)
  }
  assert.ok(slide({ abs: true, tc: false, catch: false }).turned > 2)
})

test('Right wheels climb the actual Bellecour pavement one at a time', () => {
  const { s } = destinations.find(d => d.label === 'Place Bellecour')
  const game = createGame(0, { ...aids, density: 0 }, s)
  const { car } = game
  Object.assign(car, road(s, width(s) - 1.6), { speed: 9 })
  car.yaw += 0.34
  for (const wheel of car.wheels) wheel.omega = 9 / 0.34
  game.location = locate(car, s)
  advance(game, coast, 0.1)
  assert.ok(car.wheels[1].travel > car.wheels[3].travel + 0.04)
  advance(game, coast, 0.28)
  assert.ok(car.wheels[3].travel > 0.02)
  advance(game, coast, 0.32)
  assert.ok(game.location.offset > width(s))
  assert.ok(car.y > road(game.location.s).y + 0.04)
  assert.ok(car.roll > 0.03)
  assert.equal(game.impact, null)
  releaseScene(car)
})

test('The four springs support the weight and the car flies ballistically with no tyre forces', () => {
  const car = createCar()
  run(car, 0.5, coast)
  const [front, , rear] = car.wheels
  assert.ok(Math.abs(front.load - 2805) < 15)
  assert.ok(Math.abs(rear.load - 4307) < 15)
  car.lift = 5
  car.y += 1
  run(car, 0.5, { ...fullThrottle, steer: 1 })
  assert.equal(car.grounded, 0)
  assert.ok(car.wheels.every(wheel => wheel.load === 0))
  assert.ok(car.wheels[2].omega > 0)
  assert.ok(Math.abs(car.y - (1 + 5 * 0.5 - 9.81 * 0.5 ** 2 / 2)) < 0.025)
  assert.ok(Math.abs(car.x) < 0.001 && Math.abs(car.speed) < 0.001)
  run(car, 2, coast)
  assert.equal(car.grounded, 4)
  assert.ok(Math.abs(car.y) < 0.01)
  releaseScene(car)
})

test('High speed lane changes stay close to the original keyboard and analogue runs', () => {
  for (const analog of [false, true]) {
    const car = createCar()
    run(car, 8.4, fullThrottle)
    assert.ok(Math.abs(car.speed * 3.6 - 179.45) < 2)
    run(car, 0.55, { ...coast, analog, steer: 1 })
    run(car, 0.55, { ...coast, analog, steer: -1 })
    run(car, 1, { ...coast, analog })
    assert.ok(Math.abs(car.x - (analog ? 9.53 : 9.07)) < 0.5)
    assert.ok(Math.abs(car.speed * 3.6 - 167.5) < 2)
    run(car, 3, braking)
    assert.ok(Math.abs(car.speed * 3.6 - 26.1) < 4)
    releaseScene(car)
  }
})

test('The GPS finds a continuous route and announces its turns', () => {
  const from = destinations.find(d => d.label === 'Place Bellecour').s
  const to = destinations.find(d => d.label === 'Part-Dieu').s
  const route = guide(from, 1, to, 'Part-Dieu')
  const start = road(from), end = road(to)
  const straight = Math.hypot(end.x - start.x, end.z - start.z)
  assert.ok(route.total > straight && route.total < straight * 3)
  for (let i = 1; i < route.points.length; i++) {
    assert.ok(Math.hypot(route.points[i].x - route.points[i - 1].x, route.points[i].z - route.points[i - 1].z) < 12)
  }
  assert.ok(route.turns.length > 1 && route.turns.every(t => t.name))
  const nav = follow(route, start.x, start.z)
  assert.ok(Math.abs(nav.remaining - route.total) < 20 && !nav.lost && !nav.arrived)
  const last = route.points.at(-1)
  route.index = route.points.length - 3
  assert.ok(follow(route, last.x, last.z).arrived)
  assert.ok(follow(route, last.x + 400, last.z).lost)
})

test('Traffic lights alternate, and a civilian waits at red then leaves on green', () => {
  const spot = road(destinations.find(d => d.label === 'Cours Gambetta').s)
  scan(spot.x, spot.z)
  let found
  for (const [id, rules] of controls) {
    const rule = rules.find(r => r.kind === 'traffic_signals' && r.dir > 0 && r.s - network[id].start > 70)
    if (rule) found = rule
  }
  assert.ok(found)
  const colours = new Set()
  for (let t = 0; t < cycle; t += 0.5) colours.add(state(found, t))
  assert.deepEqual([...colours].sort(), [0, 1, 2])
  const opposite = { ...found, group: 1 - found.group }
  for (let t = 0; t < cycle; t += 0.5) assert.ok(state(found, t) === 2 || state(opposite, t) === 2)
  // Start the clock at the beginning of red for this approach.
  let red = 0
  while (!(state(found, red) === 2 && state(found, red - 0.5) !== 2)) red += 0.5
  const game = createGame(0, { ...aids, density: 0 }, destinations.find(d => d.label === 'Périphérique Est').s)
  game.elapsed = red
  const t = { ...createGame(0, aids).traffic[0], s: found.s - 45, lane: 0, direction: 1, speed: 11, wait: 99 }
  t.offset = laneOffset(t.s, 0, 1)
  game.traffic = [t]
  for (let i = 0; i < 60 * 9; i++) advance(game, { gas: 0, brake: 0, steer: 0 }, 1 / 60)
  assert.ok(t.speed < 0.3 && t.s < found.s - found.hold + 1.5 && t.s > found.s - found.hold - 12)
  for (let i = 0; i < 60 * 22; i++) advance(game, { gas: 0, brake: 0, steer: 0 }, 1 / 60)
  assert.ok(t.speed > 3 || t.leaving || axis(t.s).id !== axis(found.s).id)
})

test('A flash of the headlights makes the car ahead move over', () => {
  const start = destinations.find(d => d.label === 'Périphérique Est').s
  const game = createGame(0, { ...aids, density: 0 }, start)
  assert.ok(laneCount(start) > 1)
  const t = { ...createGame(0, aids).traffic[0], s: wrap(start + 30), lane: 1, direction: 1, speed: 20, wait: 99 }
  t.offset = laneOffset(t.s, 1, 1)
  game.traffic = [t]
  Object.assign(game.car, road(start, laneOffset(start, 1, 1)), { speed: 22 })
  game.location = locate(game.car, start)
  const before = t.offset
  advance(game, { gas: 0.3, brake: 0, steer: 0, flash: true }, 1 / 60)
  assert.ok(t.yield > 0, 'the car ahead was asked to move over')
  assert.ok(game.elapsed - game.flashTime < 0.02)
  for (let i = 0; i < 60 * 4; i++) advance(game, { gas: 0.3, brake: 0, steer: 0 }, 1 / 60)
  assert.notEqual(t.lane, 1)
  assert.ok(Math.abs(t.offset - before) > 1.5)
})

test('Dangerous driving is answered with the horn, once at a time', () => {
  const game = createGame(0, { ...aids, density: 0 })
  const t = { ...createGame(0, aids).traffic[0], s: wrap(game.location.s + 9), lane: 1, speed: 16, wait: 99 }
  t.offset = game.location.offset
  game.traffic = [t]
  game.car.speed = 4
  // The player sits a few metres in front of a faster civilian: it brakes and honks.
  t.s = wrap(game.location.s - 9)
  advance(game, { gas: 0, brake: 0, steer: 0 }, 0.2)
  assert.equal(game.honks.length, 1)
  assert.ok(game.honks[0].long && t.speed < 16)
  advance(game, { gas: 0, brake: 0, steer: 0 }, 1)
  assert.equal(game.honks.length, 1)
})

test('Traffic density follows the setting and civilians keep clear of each other', () => {
  const start = destinations.find(d => d.label === 'Cours Gambetta').s
  const count = density => createGame(0, { ...aids, density }, start).traffic.length
  assert.equal(count(0), 0)
  assert.ok(count(0.5) < count(1) && count(1) < count(2))
  const game = createGame(0, aids, start)
  game.streaming = true
  let close = 0, samples = 0, turns = 0
  for (let i = 0; i < 60 * 60; i++) {
    advance(game, { gas: 0, brake: 0, steer: 0 }, 1 / 60)
    for (const t of game.traffic) if (t.blend > 0.99) turns++
    if (i % 10) continue
    const poses = game.traffic.map(trafficPose)
    for (let a = 0; a < poses.length; a++) {
      for (let b = a + 1; b < poses.length; b++) {
        samples++
        if (Math.abs(poses[a].y - poses[b].y) < 2 && Math.hypot(poses[a].x - poses[b].x, poses[a].z - poses[b].z) < 1.6) close++
      }
    }
  }
  assert.ok(turns > 10, 'civilians continue through junctions')
  assert.ok(close / samples < 2e-5, close + ' overlaps in ' + samples + ' pairs')
})

test('The default departure is the car park of the Jardin des Curiosités, facing the city', () => {
  const spot = destinations[0]
  assert.equal(spot.label, 'Jardin des Curiosités')
  assert.equal(zone(spot.s), 'Place Abbé Larue')
  const game = createGame(0, aids, spot.s, spot.reverse)
  assert.ok(Math.cos(game.car.yaw - road(spot.s).yaw) < 0)
  assert.equal(collide(game), null)
})

test('Pavement is clipped at both sides of the junction, only on the same deck', () => {
  const branch = {
    a: { x: 0, z: -6, y: 170 },
    b: { x: 0, z: 6, y: 170 },
    dx: 0, dz: 1, grade: 0, width: 3, len: 12
  }
  const spans = y => clearIntervals([-10, y, 0], [10, y, 0], [branch], 1)
  assert.deepEqual(spans(170), [[0, 0.3], [0.7, 1]])
  assert.deepEqual(spans(175), [[0, 1]])
  assert.deepEqual(spans(165), [[0, 1]])
})

test('A sign cannot span two walls separated by an open passage', () => {
  function panel(left, right) {
    const a = [left, 0, 0]
    const b = [right, 0, 0]
    const c = [right, 4, 0]
    const d = [left, 4, 0]
    return [[a, b, c], [a, c, d]]
  }
  const wall = { dx: 1, dz: 0, triangles: [...panel(0, 3), ...panel(5, 9)] }
  assert.deepEqual(section(wall, 2.7), [[0, 3], [5, 9]])
  assert.deepEqual(section(wall, 5), [])
})

test('Traffic enters a new street without changing position on the first frame', () => {
  const vehicle = {
    s: destinations[2].s, offset: 0, direction: -1, angle: 0.1,
    bx: -160, by: 167, bz: -95, byaw: 1.2, bgrade: 0.03, blend: 1
  }
  const pose = trafficPose(vehicle)
  assert.equal(pose.x, vehicle.bx)
  assert.equal(pose.y, vehicle.by)
  assert.equal(pose.z, vehicle.bz)
  assert.ok(Math.abs(Math.sin(pose.yaw + Math.PI + vehicle.angle - vehicle.byaw)) < 1e-8)
  assert.ok(Math.abs(pose.grade + vehicle.bgrade) < 1e-8)
  vehicle.blend = 0
  assert.deepEqual(trafficPose(vehicle), road(vehicle.s))
})

function aimAtFixture(label, kind) {
  const { s } = destinations.find(d => d.label === label)
  const game = createGame(0, { ...aids, density: 0 }, s)
  advance(game, coast, 0.02)
  const post = sceneFor(game.car).fixtures.find(object => object.kind === kind)
  assert.ok(post)
  releaseScene(game.car)
  const car = createCar()
  car.x = post.x - 5 * Math.sin(post.yaw)
  car.z = post.z + 5 * Math.cos(post.yaw)
  car.y = post.y
  car.yaw = post.yaw
  car.speed = 30
  for (const wheel of car.wheels) wheel.omega = 30 / 0.34
  game.car = car
  game.location = locate(car, s)
  return { game, post }
}

for (const [label, kind] of [
  ['Place Bellecour', 'bench'],
  ['Place Bellecour', 'waste_basket'],
  ['Quai du Rhône', 'bus_stop']
]) {
  test(`Impact dislodges the ${kind} at ${label} and rewind restores it`, () => {
    const { game, post } = aimAtFixture(label, kind)
    const history = flashback()
    history.reset(game)
    advance(game, coast, 0.2)
    const piece = game.debris.find(item => item.id === post.id)
    assert.ok(game.impact?.wall)
    assert.ok(piece && !piece.fixed)
    assert.ok(piece.velocity.length() > 1)
    assert.ok(game.car.speed < 30)
    assert.equal(game.broken[post.id], post.tile)
    history.remember(game)
    const restored = history.rewind(game, 1)
    advance(restored, coast, 0.02)
    assert.equal(restored.broken[post.id], undefined)
    assert.ok(sceneFor(restored.car).objects.get(post.id).piece.fixed)
    releaseScene(restored.car)
  })
}

test('A destroyed traffic signal stops controlling its approach until rewind', () => {
  const { game, post } = aimAtFixture('Quai du Rhône', 'traffic_signals')
  const history = flashback()
  history.reset(game)
  const rule = heads.get(post.id.split(':')[1])
  const approach = rule.s - (rule.hold + 2) * rule.dir
  const next = current => ahead(approach, rule.dir, 5, current.broken)?.rule
  assert.equal(next(game), rule)
  advance(game, coast, 0.2)
  assert.ok(game.debris.some(piece => piece.id === post.id && !piece.fixed))
  assert.notEqual(next(game), rule)
  history.remember(game)
  const restored = history.rewind(game, 1)
  assert.equal(next(restored), rule)
  releaseScene(restored.car)
})

test('Rewind restores a falling lamp, then restores its mount before impact', () => {
  const { game, post } = aimAtFixture('Place Bellecour', 'lamp')
  const history = flashback()
  history.reset(game)
  advance(game, coast, 0.2)
  history.remember(game)
  const lamp = game.debris.find(piece => piece.id === post.id)
  assert.ok(lamp && !lamp.fixed && lamp.spin.length() > 0)
  assert.equal(game.broken[post.id], post.tile)
  const height = lamp.position.y
  advance(game, coast, 0.6)
  history.remember(game)
  assert.notEqual(lamp.position.y, height)
  const during = history.rewind(game, 0.3)
  assert.equal(during.debris[0].position.y, height)
  advance(during, coast, 0.05)
  assert.notEqual(during.debris[0].position.y, height)
  const before = history.rewind(during, 1)
  assert.deepEqual(before.debris, [])
  assert.deepEqual(before.broken, {})
  advance(before, coast, 0.02)
  assert.ok(sceneFor(before.car).objects.get(post.id).piece.fixed)
  releaseScene(before.car)
})

test('A sign remains displaced after its chips expire and its tile reloads', () => {
  const { game, post } = aimAtFixture('Cours Gambetta', 'sign')
  advance(game, coast, 0.2)
  assert.ok(game.debris.some(piece => piece.expires))
  advance(game, coast, 4)
  assert.ok(game.debris.every(piece => !piece.expires))
  const sign = game.debris.find(piece => piece.id === post.id)
  assert.ok(sign && !sign.fixed)
  const original = game.car
  releaseScene(original)
  game.car = Object.assign(createCar(), road(0))
  advance(game, coast, 0.05)
  releaseScene(game.car)
  game.car = original
  advance(game, coast, 0.05)
  assert.equal(sceneFor(original).objects.get(post.id).piece.fixed, false)
  releaseScene(original)
})

function laneObstacle(gap) {
  const game = createGame(0, aids)
  const t = game.traffic[0]
  Object.assign(t, { s: 4, wait: 50, speed: 25 })
  game.traffic = [t]
  const p = road(t.s + gap, t.offset)
  const piece = {
    id: 'fallen', kind: 'sign', mass: 45,
    position: new Vector3(p.x, p.y + 0.13, p.z),
    rotation: new Quaternion().setFromAxisAngle(new Vector3(0, 1, 0), -p.yaw),
    velocity: new Vector3(), spin: new Vector3(),
    parts: [{ width: 2.4, height: 0.25, depth: 0.3, x: 0, y: 0, z: 0, angle: 0 }]
  }
  game.debris = [piece]
  return { game, t, piece }
}

test('Traffic brakes and signals to avoid debris when there is time', () => {
  const { game, t, piece } = laneObstacle(48)
  advance(game, coast, 0.75)
  assert.ok(t.brake && t.speed < 22 && t.signal === 1)
  advance(game, coast, 4.75)
  assert.equal(t.lane, 1)
  assert.ok(t.s > 52)
  assert.ok(piece.velocity.length() < 0.1)
  releaseScene(game.car)
})

test('An unavoidable collision moves the debris and stuns the driver', () => {
  const { game, t, piece } = laneObstacle(6)
  advance(game, coast, 0.25)
  assert.ok(t.stun > 0)
  assert.ok(piece.velocity.length() > 5)
  releaseScene(game.car)
})
