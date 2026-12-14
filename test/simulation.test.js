// Street furniture and sign models have their own file; run them with the same command.
import './furniture.test.js'
import './flip.test.js'
import './police.test.js'
import './local-server.test.js'
import './streetview.test.js'
import './campus-volumes.test.js'
import './canopy.test.js'
import './commerce-addresses.test.js'
import './commerce.test.js'
import './city-packs.test.js'
import './cycle.test.js'
import './fittings.test.js'
import './live.test.js'
import './overhang.test.js'
import './roadpaint.test.js'
import './signposts.test.js'
import './timetable.test.js'
import './worksites.test.js'
import './breaklines.test.js'
import './excavation.test.js'
import './equipment.test.js'
import './inventory.test.js'
import './quays.test.js'
import './tree-survey.test.js'
import './tree-clearance.test.js'
import './survey-walls.test.js'
import './surface.test.js'
import './night-survey.test.js'
import './path-survey.test.js'
import './walk-survey.test.js'
import './tunnel-geometry.test.js'
import './ortho.test.js'
import './streets.test.js'
import './impacts.test.js'
import './enclosures.test.js'
import './splash.test.js'
import './gps.test.js'
import './handling.test.js'
import './urban.test.js'
import './street-audit.test.js'
import './tracks.test.js'
import './race.test.js'
import './rooms.test.js'
import './duel.test.js'
import './synced-traffic.test.js'
import './cockpit.test.js'
import './speed-camera.test.js'
import './online.test.js'
import './guide-path.test.js'
import './wreckage.test.js'
import './storefronts.test.js'
import { drawGuards, guardPanels } from '../src/guards.js'
import './transit.test.js'
import './traffic-transit.test.js'
import './traffic-rules.test.js'
import './traffic-motion.test.js'
import './tunnel-contact.test.js'
import './path-decks.test.js'
import './rollover.test.js'
import './navigation-water.test.js'
import './transit-path.test.js'
import './stations.test.js'
import './architecture.test.js'
import './rhone-pool.test.js'
import './campus.test.js'
import './campus-grounds.test.js'
import './hillside-walls.test.js'
import './squares.test.js'
import './squares-garden.test.js'
import './campus-links.test.js'
import './sports.test.js'
import './lugdunum.test.js'
import './gardens.test.js'
import './parilly.test.js'
import './landmark-cuts.test.js'
import './fourviere.test.js'
import './elevations.test.js'
import './railway-stations.test.js'
import './railway-stations-light.test.js'
import './multilevel.test.js'
import './roof.test.js'
import './shells.test.js'
import './volumes.test.js'
import './aperture-audit.test.js'
import './facade-balconies.test.js'
import './opening-relief.test.js'
import './panorama.test.js'
import test from 'node:test'
import assert from 'node:assert/strict'
import { drive, step, createCar, clamp, playerHalfWidth, playerHalfLength, trafficHalfLength } from '../src/physics.js'
import { createGame, advance, award, endCombo, recover } from '../src/game.js'
import { departureFrom, length, road, axis, delta, locate, nearest, network, destinations, totalLength, zone, crossing, width, laneOffset, laneCount, wrap, segmentAt, trafficPose } from '../src/road.js'
import { guide, follow } from '../src/gps.js'
import { scan, controls, state, cycle } from '../src/signals.js'
import { positions } from '../scripts/tcl.mjs'
import { collide } from '../src/collisions.js'
import { clearIntervals, lanes, pavements, shapes } from '../src/pavement.js'
import { surfaceY, sample, partners } from '../src/surface.js'
import { covered, contains } from '../src/polygons.js'
import { groundAt } from '../src/ground.js'
import { nearbySegments } from '../src/road.js'
import { section } from '../src/storefronts.js'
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
  assert.ok(Math.abs(game.location.offset + playerHalfWidth - width(500)) < 0.001)
})

function driveAtRail(offset, angle, speed, lateral=0) {
  const game=createGame(0,aids)
  game.traffic=[]
  Object.assign(game.car,road(500,width(500)+offset),{speed,lateral})
  game.car.yaw+=angle
  game.location=locate(game.car,500)
  return game
}

test('A highway rail holds from either side, also at a deep nose contact',()=>{
  const front=driveAtRail(-.37,Math.PI/2,18)
  assert.ok(collide(front)?.wall)
  assert.equal(front.broken.size,0)
  assert.ok(front.location.offset<=width(500)-playerHalfLength+.01)
  const back=driveAtRail(.6,0,20,-7)
  assert.ok(collide(back)?.wall)
  assert.ok(back.location.offset>=width(500)+playerHalfWidth-.01)
  const graze=driveAtRail(-.75,0,78,6)
  assert.ok(collide(graze)?.wall)
  assert.equal(graze.broken.size,0)
  assert.ok(graze.car.speed>70)
})

test('A violent normal impact opens a visible gap at a panel joint, rewind closes it',()=>{
  const game=driveAtRail(-1.6,Math.PI/2,36)
  const history=flashback()
  history.reset(game)
  const rail=guardPanels(segmentAt(500)).find(p=>p.side>0)
  function count(broken){
    let n=0
    drawGuards(rail.key,{prop(){},face(){n++}},broken)
    return n
  }
  const whole=count(game.broken)
  game.elapsed=.2
  assert.ok(collide(game)?.wall)
  assert.ok(game.broken.has(rail.id))
  assert.ok(game.car.speed>0 && game.car.speed<30)
  assert.ok(count(game.broken)<whole)
  for(let d=-1.6;d<2;d+=.15){
    const p=road(500,width(500)+d)
    Object.assign(game.car,{x:p.x,z:p.z})
    game.location=locate(game.car,500)
    assert.equal(collide(game),null)
  }
  const restored=history.rewind(game,.15)
  assert.equal(count(restored.broken),whole)
  assert.ok(collide(restored)?.wall)
})

test('An oblique hit at highway speed tears a rail even with a modest lateral component',()=>{
  const game=driveAtRail(-1.22,Math.PI/8,32)
  assert.ok(collide(game)?.wall)
  assert.ok(game.broken.size>0)
  assert.ok(game.car.speed>20 && game.car.speed<32)
  const slow=driveAtRail(-1.22,Math.PI/8,24)
  assert.ok(collide(slow)?.wall)
  assert.equal(slow.broken.size,0)
})

test('The rear axle clears the broken panels in a sustained diagonal collision',()=>{
  const game=driveAtRail(-2,Math.PI/8,32)
  game.streaming=false
  for(let i=0;i<29;i++)advance(game,{gas:0,steer:0,brake:0,analog:true},1/60)
  assert.ok(game.broken.size>0)
  assert.ok(game.location.offset>width(game.location.s)+1.5)
  assert.ok(game.car.speed>18)
})

test('A rail cannot block a different level',()=>{
  const high=driveAtRail(-1.55,Math.PI/2,38)
  high.car.y+=6
  assert.equal(collide(high),null)
  assert.equal(high.broken.size,0)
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
  // Use the physical crossing. Smoothing a bend several kilometres earlier
  // changes both arc lengths even though the overpass has not moved.
  const upper=nearest(-3479.2,-1588.7,-1,2,0,205).s
  const lower=nearest(-3479.2,-1588.7,-1,2,0,195).s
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
  assert.deepEqual(vehicles,[{id:'17',line:'T1',x:0,z:0,bearing:0,tram:true,recorded:Date.parse(VehicleActivity[0].RecordedAtTime)}])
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

test('Road input reaches the suspension: crests unload it, kerbs shake it', () => {
  const flat = createCar(), crest = createCar(), kerb = createCar()
  for (const car of [flat, crest, kerb]) run(car, 2, fullThrottle)
  crest.heave = -6
  kerb.rumble = 1
  for (const car of [flat, crest, kerb]) run(car, 0.25, fullThrottle)
  assert.ok(crest.wheels[0].load < flat.wheels[0].load * 0.8)
  const spread = car => Math.abs(car.wheels[0].travel - car.wheels[1].travel)
  let rough = 0, smooth = 0
  for (let i = 0; i < 120; i++) {
    drive(kerb, fullThrottle, aids)
    drive(flat, fullThrottle, aids)
    rough = Math.max(rough, spread(kerb))
    smooth = Math.max(smooth, spread(flat))
  }
  assert.ok(rough > smooth * 2)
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

test('Free drive starts on the Rhône as before, while named and numbered departures still work', () => {
  for(const query of ['', '?tcl=1', '?depart=invalid']){
    const {s,reverse}=departureFrom(query)
    assert.equal(s,500)
    assert.equal(zone(s),'M7')
    assert.equal(reverse,false)
    const game=createGame(0,aids,s,reverse)
    assert.equal(collide(game),null)
    assert.ok(Math.cos(game.car.yaw-road(s).yaw)>.99)
  }
  assert.equal(departureFrom('?s=115').s,115)
  assert.equal(departureFrom('?depart=farges').label,'Rue des Farges · épingle')
})

test('The Jardin des Curiosités pin still faces the city', () => {
  const spot = departureFrom('?depart=1')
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

// Sections of road around a point, for the checks of the common surface.
const around = (x, z, radius) => nearbySegments(x, z, radius)

test('Streets that meet lie on one surface: no step along any seam', () => {
  // Gambetta × Garibaldi, a slip road at Croix-Rousse, the Part-Dieu forks.
  for (const [x, z] of [[1558.6, 689.4], [-331, -2753], [1875, -378], [-1950, -445]]) {
    let seams = 0
    for (const q of around(x, z, 90)) {
      for (const { p } of lanes(q)) for (let i = 0; i < p.length; i++) {
        const u = p[i], v = p[(i + 1) % p.length], label = u[2]
        if (label.k !== 'cut') continue
        const span = covered(u, v, label.p)
        if (!span) continue
        for (const t of [span[0] + (span[1] - span[0]) * 0.02, span[1] - (span[1] - span[0]) * 0.02]) {
          const px = u[0] + (v[0] - u[0]) * t, pz = u[1] + (v[1] - u[1]) * t
          const step = Math.abs(surfaceY(q, px, pz) - surfaceY(label.q, px, pz))
          assert.ok(step < 0.03, 'Step of ' + step.toFixed(3) + ' m at ' + px.toFixed(1) + ', ' + pz.toFixed(1))
          seams++
        }
      }
    }
    assert.ok(seams > 20)
  }
})

test('Every square metre of a junction belongs to exactly one carriageway', () => {
  const crossing = around(1558.6, 689.4, 45)
  const pieces = around(1558.6, 689.4, 80).flatMap(q => lanes(q).map(piece => ({ ...piece, q })))
  let points = 0
  for (const q of crossing) for (const shape of shapes(q).lane) {
    const n = shape.p.length
    const cx = shape.p.reduce((s, v) => s + v[0] / n, 0), cz = shape.p.reduce((s, v) => s + v[1] / n, 0)
    for (let i = 0; i < n; i++) {
      // Off the lines the outlines are cut along, so a point is never on an edge.
      const v = shape.p[i], w = shape.p[(i + 1) % n]
      const x = cx + (v[0] * 0.613 + w[0] * 0.387 - cx) * 0.917, z = cz + (v[1] * 0.613 + w[1] * 0.387 - cz) * 0.917
      const level = sample(q, x, z).y
      const owners = pieces.filter(piece => contains(piece.p, x, z, -1e-4) && Math.abs(sample(piece.q, x, z).y - level) < 1)
      assert.equal(owners.length, 1, 'Owners at ' + x.toFixed(2) + ', ' + z.toFixed(2))
      points++
    }
  }
  assert.ok(points > 60)
})

test('No pavement lies across a carriageway of its own level', () => {
  for (const q of around(1558.6, 689.4, 60)) {
    for (const { p } of pavements(q)) {
      const x = p.reduce((s, v) => s + v[0] / p.length, 0), z = p.reduce((s, v) => s + v[1] / p.length, 0)
      const top = sample(q, x, z).y
      for (const other of partners(q)) {
        for (const shape of shapes(other).lane) {
          if (!contains(shape.p, x, z, -0.02)) continue
          assert.ok(Math.abs(sample(other, x, z).y - top) >= 1, 'Pavement of ' + q.name + ' on ' + other.name)
        }
      }
    }
  }
})

test('The car mounts a kerb and drives along the pavement', () => {
  const start = destinations.find(d => d.label === 'Cours Gambetta').s
  const game = createGame(0, { ...aids, density: 0 }, start)
  game.traffic = []
  // Half a metre from the kerb, pointing a little towards it.
  const side = road(start, width(start) - playerHalfWidth - 0.5)
  Object.assign(game.car, side, { yaw: side.yaw + 0.2, speed: 8 })
  game.location = locate(game.car, start)
  let onPavement = 0, highest = -Infinity
  for (let i = 0; i < 60 * 2; i++) {
    advance(game, { gas: 0.3, steer: i > 30 ? -0.25 : 0, analog: true, brake: 0 }, 1 / 60)
    const under = groundAt(game.car.x, game.car.z, game.car.y)
    if (under.walk) {
      onPavement++
      highest = Math.max(highest, game.car.y - surfaceY(under.q, game.car.x, game.car.z))
    }
    assert.ok(!game.impact || game.impact.severity < 3, 'Hit something at ' + (i / 60).toFixed(2) + ' s')
  }
  assert.ok(onPavement > 20, 'Never reached the pavement')
  assert.ok(highest > 0.08 && highest < 0.3, 'Height on the pavement ' + highest)
  assert.ok(game.car.speed > 5)
})

test('Past the edge of a drop the car leaves the ground, then lands and drives on', () => {
  const car = createCar()
  const game = createGame(0, aids, destinations[0].s)
  game.traffic = []
  Object.assign(game.car, { speed: 20 })
  // Lift the car as if it had just run off a wall four metres high.
  game.car.y += 4
  game.car.vy = 0
  let air = 0, landed = false
  for (let i = 0; i < 240 && !landed; i++) {
    advance(game, { gas: 0, steer: 0, brake: 0 }, 1 / 120)
    if (game.car.air) air++
    else if (air) landed = true
  }
  assert.ok(air > 60, 'Fell for ' + air + ' steps')
  assert.ok(landed)
  // The right tyres meet the kerb before the middle of the car reaches
  // the carriageway. Check the first contacts against their own surface,
  // then the centre height as soon as the suspension arrests the fall.
  const touching = game.car.wheels.filter(w => w.load > 0)
  assert.ok(touching.length > 0)
  for (const w of touching) {
    const u = w.front ? 1.03 : -1.03, v = Math.sign(w.x)*.69
    const mount = game.car.y + u*Math.tan(game.car.pitch) + v*Math.tan(game.car.roll)
    assert.ok(Math.abs(mount - w.groundY) < .12)
  }
  for (let i=0; i<12 && game.car.vy < -1; i++) {
    advance(game, { gas: 0, steer: 0, brake: 0 }, 1 / 120)
  }
  assert.ok(Math.abs(game.car.vy) < 1)
  assert.ok(Math.abs(game.car.y - groundAt(game.car.x, game.car.z, game.car.y).y) < 0.12)
  assert.ok(car.wheels.length === 4)
})
