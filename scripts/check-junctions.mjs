import assert from 'node:assert/strict'
import { collide } from '../src/collisions.js'
import { junctions, network, road, width, locate, wrap, followSurface } from '../src/road.js'

// Sweep simple, two-street turns at regular distances. Keep a reproducible
// list of coordinates for visual inspection when a tyre catches a barrier.
let turns = 0
let samples = 0
let worstStep = 0
let chassisStep = 0
let maxGap = 0
const contacts = []
const jumps = []
const game = { traffic: [], car: { speed: 10, yawRate: 0, lateral: 0 } }

for (const route of network) {
  for (const q of route.segments) {
    assert.ok(Math.abs(q.grade) <= (q.fast ? 0.08 : 0.17) + 1e-6, q.name)
  }
}

for (const entries of junctions.values()) {
  for (const a of entries) {
    for (const b of entries) {
      if (a.id === b.id || Math.abs(a.y - b.y) >= 1.65) continue
      const label = [a.x, a.z, a.id, b.id]
      assert.ok(Math.abs(road(a.s).y - road(b.s).y) < 0.001, String(label))
      const reach = 2 * Math.min(width(a.s), width(b.s))
      const from = wrap(a.s - reach)
      const to = wrap(b.s + reach)
      if (Math.abs(from - a.s + reach) > 0.01 || Math.abs(to - b.s - reach) > 0.01) continue
      const start = road(from)
      const end = road(to)
      if (Math.abs(Math.cos(end.yaw - start.yaw)) > 0.55) continue
      if (Math.hypot(start.x - a.x, start.z - a.z) < reach * 0.99) continue
      if (Math.hypot(end.x - a.x, end.z - a.z) < reach * 0.99) continue
      turns++
      let s = from
      let previous = start
      game.car.y = start.y
      const count = Math.ceil(2 * reach / 0.3)
      for (let i = 0; i <= count; i++) {
        const t = i / count
        const u = 1 - t
        const car = game.car
        car.x = u * u * start.x + 2 * u * t * a.x + t * t * end.x
        car.z = u * u * start.z + 2 * u * t * a.z + t * t * end.z
        car.yaw = Math.atan2(u * (a.x - start.x) + t * (end.x - a.x),
          u * (start.z - a.z) + t * (a.z - end.z))
        game.location = locate(car, s)
        s = game.location.s
        const p = road(s)
        const step = Math.abs(p.y - previous.y)
        if (step > 0.1) jumps.push([...label, step])
        worstStep = Math.max(worstStep, step)
        const prevY = car.y
        followSurface(car, s, 2 * reach / count / car.speed)
        chassisStep = Math.max(chassisStep, Math.abs(car.y - prevY))
        maxGap = Math.max(maxGap, Math.abs(car.y - p.y))
        previous = p
        samples++
        const impact = collide(game)
        if (impact) {
          contacts.push([...label, i])
          Object.assign(car, { speed: 10, yawRate: 0, lateral: 0 })
          break
        }
      }
    }
  }
}
console.log({ junctions: junctions.size, turns, samples, worstStep, chassisStep, maxGap, contacts: contacts.length, jumps: jumps.length })
if (contacts.length) console.log('Contacts', contacts.slice(0, 5))
if (jumps.length) console.log('Height discontinuities', jumps.sort((a, b) => b[4] - a[4]).slice(0, 5))
assert.ok(turns > 16000)
assert.ok(maxGap < 0.001)
assert.ok(chassisStep < 0.1)
assert.equal(contacts.length, 0)
assert.equal(jumps.length, 0)
