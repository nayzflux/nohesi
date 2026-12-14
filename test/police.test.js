import assert from 'node:assert/strict'
import test from 'node:test'
import { radars, trap, tolerated, radarAhead } from '../src/radars.js'
import { patrol, copyPatrol } from '../src/police.js'
import { newScore } from '../src/game.js'
import { groundAt } from '../src/ground.js'

// A car driven by hand along the road of a camera, from `back` metres before its line.
function approach(radar, back, speed) {
  return {
    car: {
      x: radar.rx - radar.tx * back, z: radar.rz - radar.tz * back, y: radar.ry,
      yaw: Math.atan2(radar.tx, -radar.tz), speed, lateral: 0
    },
    score: newScore(), traffic: [], elapsed: 0, patrols: true
  }
}

function run(game, seconds, speed = game.car.speed) {
  const dt = 1 / 120
  let worst = 0
  for (let t = 0; t < seconds; t += dt) {
    game.car.speed = speed
    game.car.x += Math.sin(game.car.yaw) * speed * dt
    game.car.z -= Math.cos(game.car.yaw) * speed * dt
    game.elapsed += dt
    const blow = patrol(game, dt)
    if (blow) worst = Math.max(worst, blow.severity)
  }
  return worst
}

test('speed cameras stand beside the main roads, clear of the carriageway', () => {
  const list = radars()
  assert.ok(list.length >= 25 && list.length <= 80, 'cameras: ' + list.length)
  for (const name of ['M6', 'M7', 'A42']) assert.ok(list.some(r => r.name === name), name)
  for (const r of list) {
    assert.ok(r.limit >= 50)
    const ground = groundAt(r.x, r.z, r.ry)
    assert.ok(!ground.q || ground.walk, 'on a lane: ' + r.name)
    assert.ok(Math.hypot(r.x - r.rx, r.z - r.rz) > r.half + 1, 'too close to the traffic: ' + r.name)
  }
  for (let i = 0; i < list.length; i++) {
    for (let j = 0; j < i; j++) assert.ok(Math.hypot(list[i].x - list[j].x, list[i].z - list[j].z) > 600)
  }
})

test('a camera only flashes a car over the limit on its own carriageway', () => {
  const radar = radars().find(r => r.fast)
  const cross = (speed, aside = 0) => {
    const memory = {}
    const { car } = approach(radar, 3, speed / 3.6)
    car.x -= radar.tz * aside
    car.z += radar.tx * aside
    let seen = null
    for (let i = 0; i < 60; i++) {
      car.x += radar.tx * 0.1
      car.z += radar.tz * 0.1
      seen = trap(memory, car) || seen
    }
    return seen
  }
  assert.equal(cross(radar.limit), null)
  assert.equal(cross(tolerated(radar.limit) - 1), null)
  const caught = cross(radar.limit + 40)
  assert.equal(caught.radar, radar)
  assert.equal(Math.round(caught.speed), radar.limit + 40)
  assert.equal(cross(radar.limit + 40, radar.half + 6), null)
  const warning = radarAhead(approach(radar, 200, 30).car)
  assert.equal(warning.radar, radar)
  assert.ok(Math.abs(warning.distance - 200) < 1)
  // Coming the other way on the carriageway across the reserve, it is not announced.
  const facing = approach(radar, -200, 30).car
  facing.yaw += Math.PI
  facing.x -= radar.tz * 16
  facing.z += radar.tx * 16
  assert.equal(radarAhead(facing), null)
})

test('a flash sends a patrol car that catches a driver who stops', () => {
  const radar = radars().find(r => r.fast)
  const game = approach(radar, 400, 50)
  game.score.total = 5000
  game.score.pending = 300
  run(game, 7.9)
  assert.equal(game.police.chase, false)
  run(game, 0.3)
  assert.equal(game.police.flash.radar, radar)
  assert.equal(game.police.chase, true)
  assert.match(game.score.message, /Flashé/)
  // The patrol joins from behind and settles on the driver's tail without ramming.
  const blow = run(game, 25)
  assert.equal(game.police.cars.length, 1)
  assert.ok(game.police.near > 12 && game.police.near < 30, 'gap ' + game.police.near)
  assert.equal(blow, 0)
  const unit = game.police.cars[0]
  assert.ok(Math.abs(unit.speed - 50) < 2)
  // Backup arrives when the chase lasts.
  run(game, 12)
  assert.equal(game.police.cars.length, 2)
  run(game, 8, 0)
  assert.equal(game.police.chase, false)
  assert.equal(game.police.outcome.type, 'busted')
  assert.equal(game.score.total, 3000)
  assert.equal(game.score.pending, 0)
  assert.ok(game.police.cars.every(car => car.parked && car.speed < 0.5))
  // The patrol leaves once the driver has gone.
  run(game, 6, 40)
  assert.equal(game.police.cars.length, 0)
})

test('the patrol arrives fast, then a faster car loses it', () => {
  const radar = radars().find(r => r.fast)
  // 300 km/h: quicker than a patrol car once it has caught up.
  const game = approach(radar, 400, 84)
  run(game, 4.8)
  let closest = Infinity
  for (let t = 0; t < 12; t += 0.25) {
    run(game, 0.25)
    closest = Math.min(closest, game.police.near)
  }
  assert.equal(game.police.chase, true)
  assert.ok(closest < 32, 'never on the tail in 12 s: ' + closest)
  run(game, 90)
  assert.equal(game.police.outcome.type, 'escaped')
  assert.equal(game.police.chase, false)
  assert.equal(game.police.cars.length, 0)
  assert.equal(game.score.total, 1500)
})

test('a patrol car swings round traffic on its line', () => {
  const radar = radars().find(r => r.fast)
  const game = approach(radar, 400, 50)
  run(game, 12)
  const unit = game.police.cars[0]
  // A slow car straight ahead of the patrol, on the line the driver took.
  const ahead = 30
  const blocker = { s: 0, lane: 0, direction: 1, offset: 0, speed: 10, angle: 0, blend: 1, bx: unit.x + Math.sin(unit.yaw) * ahead, bz: unit.z - Math.cos(unit.yaw) * ahead, by: unit.y, byaw: unit.yaw, bgrade: 0 }
  game.traffic = [blocker]
  let aside = 0
  for (let t = 0; t < 1.2; t += 1 / 120) {
    // Kept 20 m ahead on the driver's line, whatever the patrol does sideways.
    const lineX = unit.x - Math.cos(unit.yaw) * unit.shift, lineZ = unit.z - Math.sin(unit.yaw) * unit.shift
    blocker.bx = lineX + Math.sin(unit.yaw) * 20
    blocker.bz = lineZ - Math.cos(unit.yaw) * 20
    run(game, 1 / 120)
    aside = Math.max(aside, Math.abs(unit.shift))
  }
  assert.ok(aside > 2.2, 'shift ' + aside)
  assert.ok(unit.speed > 40, 'held up at ' + unit.speed)
})

test('the patrol does not drive through traffic: it waits behind a wall of cars, and a blow knocks a car aside', () => {
  const radar = radars().find(r => r.fast)
  const game = approach(radar, 400, 50)
  run(game, 12)
  const unit = game.police.cars[0]
  const car = () => ({ s: 0, lane: 0, direction: 1, offset: 0, speed: 10, angle: 0, spin: 0, sideSpeed: 0, stun: 0, yield: 0, blend: 1, by: unit.y, byaw: unit.yaw, bgrade: 0 })
  // Three slow cars abreast, 20 m ahead, leave no line open.
  const row = [-3.3, 0, 3.3].map(side => Object.assign(car(), { side }))
  game.traffic = row
  const place = ahead => {
    const lineX = unit.x - Math.cos(unit.yaw) * unit.shift, lineZ = unit.z - Math.sin(unit.yaw) * unit.shift
    for (const t of row) {
      t.bx = lineX + Math.sin(unit.yaw) * ahead + Math.cos(unit.yaw) * t.side
      t.bz = lineZ - Math.cos(unit.yaw) * ahead + Math.sin(unit.yaw) * t.side
    }
  }
  for (let t = 0; t < 4; t += 1 / 120) {
    place(20)
    run(game, 1 / 120)
  }
  assert.ok(unit.speed < 30, 'still at ' + unit.speed)
  assert.ok(row.every(t => t.yield > 0), 'not asked to pull over')
  assert.ok(row.every(t => t.stun === 0), 'hit a car it could have waited behind')
  // Now one of them stops dead right in front.
  row[1].speed = 0
  for (let t = 0; t < 1.5 && !row[1].stun; t += 1 / 120) {
    place(3.4)
    run(game, 1 / 120)
  }
  assert.ok(row[1].stun > 0.4, 'no blow')
  assert.ok(row[1].speed > 0, 'not pushed forward')
})

test('patrols stay out of races, and a rewind keeps its own copy of the chase', () => {
  const radar = radars().find(r => r.fast)
  const quiet = approach(radar, 400, 60)
  quiet.patrols = false
  run(quiet, 12)
  assert.equal(quiet.police.chase, false)
  assert.equal(quiet.police.flash, null)

  const game = approach(radar, 400, 50)
  run(game, 14)
  const saved = copyPatrol(game.police)
  const { d } = saved.cars[0], length = saved.trail.length
  run(game, 3)
  assert.equal(saved.cars[0].d, d)
  assert.equal(saved.trail.length, length)
  assert.notEqual(game.police.cars[0].d, d)
})
