import test from 'node:test'
import assert from 'node:assert/strict'
import { createGame, moveTraffic, planTraffic, setTrafficDensity } from '../src/game.js'
import { axis, delta, laneOffset, trafficPose, road } from '../src/road.js'
import { ahead, cycle, scan, state } from '../src/signals.js'
import { terrain } from '../src/terrain.js'
import { crosswalks } from '../src/pavement.js'
import { trafficRow, receiveTraffic } from '../src/synced-traffic.js'

function soloDriver(s, lane, speed) {
  const game = createGame(0, {}, 300)
  const t = game.traffic[0]
  Object.assign(t, { s, lane, speed, offset: laneOffset(s, lane), wait: 50 })
  game.traffic = [t]
  return { game, t }
}

test('Maximum density fills all three lanes ahead on the M7 and can be changed in place', () => {
  const game = createGame(0, { density: 2 }, 500)
  const ahead = game.traffic.filter(t => {
    const gap = delta(t.s, game.location.s)
    return gap > 0 && gap < 350
  })
  assert.ok(ahead.length >= 16)
  for (const lane of [0, 1, 2]) {
    assert.ok(ahead.filter(t => t.lane === lane).length >= 4)
  }
  const maximum = game.traffic.length
  setTrafficDensity(game, 1)
  assert.ok(game.traffic.length < maximum / 2)
  setTrafficDensity(game, 0)
  assert.equal(game.traffic.length, 0)
  setTrafficDensity(game, 2)
  assert.ok(game.traffic.length >= 180)
})

test('Cruising speed varies gradually on the open M7', () => {
  const { game, t } = soloDriver(300, 1, 27)
  const speeds = []
  for (let i = 0; i < 130; i++) {
    game.elapsed = i / 10
    planTraffic(game, [], [])
    moveTraffic(game, 0.05)
    moveTraffic(game, 0.05)
    if (i > 20) {
      speeds.push(t.speed)
      assert.ok(Math.abs(t.accel) < 1)
    }
  }
  assert.ok(Math.max(...speeds) - Math.min(...speeds) > 1.5)
})

test('A lane change starts gently, stays within the lane centres and settles without weaving', () => {
  const { game, t } = soloDriver(300, 0, 25)
  t.wait = 0
  planTraffic(game, [], [])
  assert.equal(t.signal, 1)
  let peak = 0
  for (let i = 0; i < 120; i++) {
    const previous = t.sideSpeed
    moveTraffic(game, 0.05)
    assert.ok(Math.abs(t.sideSpeed - previous) <= 0.1)
    if (i < 25) assert.ok(Math.abs(t.sideSpeed) < 0.001)
    assert.ok(t.offset <= laneOffset(t.s, 1) + 0.03)
    peak = Math.max(peak, t.sideSpeed)
  }
  assert.ok(peak > 1 && peak < 1.7)
  assert.ok(Math.abs(t.sideSpeed) < 0.05)
  assert.equal(t.signal, 0)
})

// The exit of the hairpin is a controlled pedestrian crossing. Exercise
// both phases explicitly, independent of the order in which tiles load.
function leclercSignal(colour) {
  const approach = road(698101396)
  scan(approach.x, approach.z, 80)
  const { rule } = ahead(698101396, 1, 25)
  assert.equal(rule.kind, 'traffic_signals')
  assert.ok(rule.pedestrian)
  const tile = terrain(rule.x, rule.z)
  assert.ok(crosswalks(tile).some(mark => mark.s === rule.s))
  for (let time = 0; time < cycle; time += .25) {
    if (state(rule, time) === colour && state(rule, time - .25) !== colour) return { rule, time }
  }
  assert.fail('Missing Leclerc signal phase')
}

test('Leclerc hairpin uses the outside lane, slows at the apex and accelerates out', () => {
  const { game, t } = soloDriver(698101340, 0, 10)
  const { rule, time } = leclercSignal(0)
  let heading = trafficPose(t).yaw
  let corner = false
  for (let i = 0; i < 240; i++) {
    game.elapsed = time + i * 0.05
    assert.equal(state(rule, game.elapsed), 0)
    if (i % 2 === 0) planTraffic(game, [], [])
    moveTraffic(game, 0.05)
    const p = trafficPose(t)
    const change = p.yaw + t.angle - heading
    assert.ok(Math.abs(Math.atan2(Math.sin(change), Math.cos(change))) < 0.11)
    heading = p.yaw + t.angle
    if (Math.abs(t.s - 698101396) < 1) {
      assert.equal(t.lane, 1)
      assert.ok(t.speed < 4)
      corner = true
    }
  }
  assert.ok(corner && t.speed > 5)
})

test('Leclerc hairpin stops before the pedestrian crossing on red, then clears it on green', () => {
  const { game, t } = soloDriver(698101340, 0, 10)
  const { rule, time } = leclercSignal(2)
  const line = rule.s - rule.hold
  let stopped = 0
  for (let i = 0; i < 520; i++) {
    game.elapsed = time + i * 0.05
    if (i % 2 === 0) planTraffic(game, [], [])
    moveTraffic(game, 0.05)
    if (state(rule, game.elapsed) === 2) {
      assert.ok(t.s <= line)
      if (t.speed < .05 && t.s > line - 2.6) stopped++
    }
  }
  assert.ok(stopped >= 20, 'held at the red light for at least one second')
  assert.equal(state(rule, game.elapsed), 0)
  assert.ok(t.s > rule.s + 4 && t.speed > 5)
})

test('Rue Smith turn follows the same arc in the room, even when stopped mid-turn', () => {
  const { game, t } = soloDriver(705300742, 0, 4)
  const client = { traffic: [] }
  t.id = 1
  t.desired = 4
  t.next = { s: 1507500000, dir: 1, turn: 1.63 }
  let stopped = false
  for (let i = 0; i < 90; i++) {
    const before = trafficPose(t)
    moveTraffic(game, 0.05)
    const p = trafficPose(t)
    const distance = Math.hypot(p.x - before.x, p.z - before.z)
    assert.ok(distance > 0.15 && distance < 0.25)
    const row = trafficRow(t)
    assert.ok(row.every(Number.isFinite))
    receiveTraffic(client, [row])
    const remote = trafficPose(client.traffic[0])
    assert.ok(Math.hypot(p.x - remote.x, p.z - remote.z) < 0.03)
    client.traffic = []
    if (t.blend && !stopped) {
      t.speed = t.desired = 0
      for (let j = 0; j < 20; j++) moveTraffic(game, 0.05)
      assert.deepEqual(trafficPose(t), p)
      t.speed = t.desired = 4
      stopped = true
    }
  }
  assert.ok(stopped && !t.join)
  assert.equal(axis(t.s).id, 15075)
})
