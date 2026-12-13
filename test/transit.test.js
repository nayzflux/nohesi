import test from 'node:test'
import assert from 'node:assert/strict'
import { Group } from 'three'
import { collide } from '../src/collisions.js'
import { nearest, locate } from '../src/road.js'
import { playerHalfLength, playerHalfWidth } from '../src/physics.js'
import { transitNear, updateTransit } from '../src/transit.js'
import { stationTracks } from '../src/stations.js'
import { terrain } from '../src/terrain.js'
import { trams } from '../src/tram.js'

const point = { x: 850, z: -255 }
function driver(p, forward, right, speed) {
  const x = p.x + Math.sin(p.yaw) * forward + Math.cos(p.yaw) * right
  const z = p.z - Math.cos(p.yaw) * forward + Math.sin(p.yaw) * right
  const car = { x, z, y: p.y, yaw: p.yaw, speed, lateral: 0, yawRate: 0 }
  return { car, location: locate(car, nearest(x, z).s), elapsed: 0, traffic: [] }
}

test('Tram moves and rewinds with game time. Each drawing uses its collision pose', () => {
  const scene = new Group()
  const draw = trams(scene)
  for (const time of [0, .75, 0]) {
    const units = transitNear(point, time, 40)
    assert.deepEqual(units.map(p => p.kind), ['cab', 'middle', 'tail'])
    draw({ position: point }, time)
    for (const p of units) {
      const model = scene.children.find(obj => obj.visible && obj.position.x === p.x)
      assert.ok(model)
      assert.equal(model.position.y, p.y)
      assert.equal(model.position.z, p.z)
      assert.ok(Math.abs(Math.sin(model.rotation.y + p.yaw)) < 1e-8)
    }
  }
  assert.equal(scene.children.length, 3)
})

test('All three tram units repel the player, with clear space above, below and alongside', () => {
  const [head, middle, tail] = transitNear(point, 0, 40)
  const front = driver(head, head.halfLength + playerHalfLength - .12, 0, 0)
  assert.equal(collide(front).transit, 'cab')
  assert.ok(front.car.speed > 8)
  const rear = driver(tail, -tail.halfLength - playerHalfLength + .1, 0, 25)
  assert.equal(collide(rear).transit, 'tail')
  assert.ok(rear.car.speed < 8)
  const limit = middle.halfWidth + playerHalfWidth
  const side = driver(middle, 0, limit - .08, 0)
  side.car.lateral = -14
  assert.equal(collide(side).transit, 'middle')
  assert.ok(side.car.lateral > 0)
  assert.equal(collide(driver(middle, 0, limit + .02, 0)), null)
  for (const height of [-5, 5]) {
    const car = driver(middle, 0, 0, 10)
    car.car.y += height
    assert.equal(collide(car), null)
  }
})

test('TCL bus follows the feed and has a solid rear bumper beyond the ordinary car radius', () => {
  const bus = { ...point, id: '39', line: 'C3', bearing: 85, tram: false }
  try {
    updateTransit([bus], 0)
    updateTransit([{ ...bus, x: bus.x + 90 }], 16000)
    const [moving] = transitNear(point, 0, 120, 23500)
    assert.equal(moving.speed, 6)
    assert.ok(Math.abs(moving.x - point.x - 45) < 16)
    updateTransit([], 0)
    updateTransit([bus], 0)
    const [p] = transitNear(point, 0, 120)
    assert.equal(p.kind, 'bus')
    const game = driver(p, -p.halfLength - playerHalfLength + .15, 0, 24)
    assert.equal(collide(game).transit, 'bus')
    assert.ok(game.car.speed < 7)
  } finally {
    updateTransit([])
  }
})

test('A tram stays on the raised deck across the untagged bridge joint', () => {
  const position = { x: -214.5, z: 999.8, id: '17', line: 'T1', bearing: 294, tram: true }
  try {
    updateTransit([position])
    const units = transitNear(position, 0, 30)
    assert.equal(units.length, 3)
    for (const p of units) {
      // The corrected west approach climbs through 172 m. Measure each
      // articulated body against its own rail, allowing for the axle span.
      let gap = Infinity, railY
      for (const q of stationTracks(terrain(p.x, p.z))) {
        if (q.kind !== 'tram') continue
        const x = p.x - q.a.x, z = p.z - q.a.z
        const d = Math.min(q.len, Math.max(0, x*q.dx + z*q.dz))
        const dist = Math.hypot(x - d*q.dx, z - d*q.dz)
        if (dist >= gap) continue
        gap = dist
        railY = q.y + q.rise*d/q.len
      }
      assert.ok(gap < .1 && Math.abs(p.y - railY) < .16)
      assert.ok(p.y > 171 && Math.abs(p.pitch) < .1)
    }
  } finally {
    updateTransit([])
  }
})
