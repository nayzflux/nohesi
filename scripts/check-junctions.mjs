import assert from 'node:assert/strict'
import RAPIER from '@dimforge/rapier3d-compat'
import { Euler, Quaternion, Vector3 } from 'three'
import { physicsReady, centreHeight, shellOffset } from '../src/chassis.js'
import { playerHalfWidth, playerHalfLength } from '../src/physics.js'
import { streetSurface } from '../src/pavement.js'
import { junctions, network, road, width, locate, wrap, nearbySegments } from '../src/road.js'

// Sweep simple, two-street turns at regular distances. Keep a reproducible
// list of coordinates for visual inspection when a tyre catches a barrier.
let turns = 0
let samples = 0
let worstStep = 0
let railsChecked = 0
const contacts = []
const jumps = []
await physicsReady
const car = {}
const shell = new RAPIER.Cuboid(playerHalfWidth, 0.25, playerHalfLength)

// Sweep the chassis along the prescribed curve against the same physical
// guardrails used in the city. Free driving and landings run in simulation.test.
function nearbyRails(x, z, reach) {
  const rails = []
  const batch = {
    physics: true,
    face() {},
    fixture(rail) {
      const rotation = new Quaternion().setFromEuler(new Euler(rail.pitch, -rail.yaw, 0, 'YXZ'))
      const position = new Vector3(0, rail.height / 2, 0).applyQuaternion(rotation).add(rail)
      const shape = new RAPIER.Cuboid(0.08, rail.height / 2, rail.length / 2)
      rails.push({ position, rotation, shape })
      return true
    }
  }
  for (const q of nearbySegments(x, z, reach + 16)) {
    if (q.fast || q.bridge) streetSurface(q, batch)
  }
  return rails
}

function touchesRail(rails) {
  if (!rails.length) return false
  const rotation = new Quaternion().setFromEuler(new Euler(0, -car.yaw, 0))
  const position = new Vector3(0, centreHeight, shellOffset).applyQuaternion(rotation).add(car)
  return rails.some(rail => shell.intersectsShape(position, rotation, rail.shape, rail.position, rail.rotation))
}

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
      const rails = nearbyRails(a.x, a.z, reach)
      railsChecked += rails.length
      car.y = start.y
      const count = Math.ceil(2 * reach / 0.3)
      for (let i = 0; i <= count; i++) {
        const t = i / count
        const u = 1 - t
        car.x = u * u * start.x + 2 * u * t * a.x + t * t * end.x
        car.z = u * u * start.z + 2 * u * t * a.z + t * t * end.z
        car.yaw = Math.atan2(u * (a.x - start.x) + t * (end.x - a.x),
          u * (start.z - a.z) + t * (a.z - end.z))
        s = locate(car, s).s
        const p = road(s)
        const step = Math.abs(p.y - previous.y)
        if (step > 0.1) jumps.push([...label, step])
        worstStep = Math.max(worstStep, step)
        car.y = p.y
        previous = p
        samples++
        if (touchesRail(rails)) {
          contacts.push([...label, i])
          break
        }
      }
    }
  }
}
console.log({ junctions: junctions.size, turns, samples, worstStep, railsChecked, contacts: contacts.length, jumps: jumps.length })
if (contacts.length) console.log('Contacts', contacts.slice(0, 5))
if (jumps.length) console.log('Height discontinuities', jumps.sort((a, b) => b[4] - a[4]).slice(0, 5))
assert.ok(turns > 16000)
assert.ok(railsChecked > 0)
assert.ok(worstStep < 0.1)
assert.equal(contacts.length, 0)
assert.equal(jumps.length, 0)
