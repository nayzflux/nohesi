import test from 'node:test'
import assert from 'node:assert/strict'
import { fixtures } from '../src/placement.js'
import { terrain, walkHeight } from '../src/terrain.js'
import { obstructs, volume } from '../src/clearance.js'
import { stationTracks, crossesTrack, onPlatform } from '../src/stations.js'
import { fixtureContact, hitFurniture } from '../src/impacts.js'
import { kit, tramStation } from '../src/fixtures.js'

function local(a, u, w, height = -.34) {
  const c = Math.cos(a.yaw), s = Math.sin(a.yaw)
  return { x: a.x + c * u + s * w, y: a.y + height, z: a.z + s * u - c * w, yaw: a.yaw }
}

test('Both platforms face the tracks and keep the road, rails and ramps clear', () => {
  const tile = terrain(129.7, 902.8)
  const anchors = fixtures(tile)
  const pair = anchors.filter(a => a.kind === 'tram_stop')
  assert.equal(pair.length, 2)
  assert.ok(Math.cos(pair[0].yaw - pair[1].yaw) < -.99)
  for (const a of pair) {
    const { width, length, tips } = a.platform
    const box = volume(a.x, a.y + 1.25, a.z, width, 4, length, a.yaw)
    assert.equal(obstructs(box, .16, -.32, 4.2), false)
    assert.equal(crossesTrack(box, stationTracks(tile)), false)
    assert.ok(anchors.filter(b => b !== a).every(b => !onPlatform(a, b.x, b.z, 0)))
    for (const [i, dir] of [-1, 1].entries()) {
      const { x, z } = local(a, 0, dir * length / 2)
      assert.ok(Math.abs(walkHeight(x, z) - a.y - tips[i]) < 1e-6)
      assert.ok(-tips[i] <= a.platform.ramp * .08 + 1e-6)
    }
    // Narrow and full-width variants both fit inside the reserved strip.
    const check = ([x, y, z]) => {
      assert.ok(Number.isFinite(y))
      assert.ok(Math.abs(x) <= width / 2 + 1e-6)
      assert.ok(Math.abs(z) <= length / 2 + 1e-6)
    }
    const out = {
      prop(x, y, z, w, h, d, tint, yaw, shape, pitch, roll) {
        volume(x, y, z, w, h, d, yaw, pitch, roll).corners.forEach(check)
      },
      face(...v) { v.slice(0, 4).forEach(check) },
      board(text, style, x, y, z) { check([x, y, z]) }
    }
    tramStation(kit(out, 0, 0, 0, 0), a.point[3], a.platform)
  }
})

test('Compact tram totems have a wider collision case than a bus pole', () => {
  const pole = { compact: true, x: 0, y: 170, z: 0, yaw: Math.PI / 2 }
  const car = local(pole, 0, 2.2, 0)
  assert.equal(fixtureContact(car, { ...pole, kind: 'bus_stop' }), undefined)
  assert.ok(fixtureContact(car, { ...pole, kind: 'tram_stop' }).depth > 0)
})

test('A neighbouring tile leaves room for the end of the La Doua platform', () => {
  const neighbors = fixtures(terrain(2982.6, -2645.2))
  const station = fixtures(terrain(2995.1, -2633.2)).filter(a => a.platform)
  assert.ok(station.length)
  for (const a of station) {
    assert.ok(neighbors.every(b => !onPlatform(a, b.x, b.z, 0)))
  }
})

test('Platform contact follows the two ramp slopes at bumper height', () => {
  const a = { kind: 'tram_stop', x: 5, y: 170, z: 12, yaw: .65,
    platform: { width: 2.7, length: 38, ramp: 5.5, tips: [-.5, -.25] } }
  assert.equal(fixtureContact(local(a, -2.85, 0), a), undefined)
  assert.equal(fixtureContact(local(a, 0, 0, -6), a), undefined)
  assert.equal(fixtureContact(local(a, 0, 0, 5), a), undefined)
  assert.equal(fixtureContact(local(a, 0, -19), a), undefined)
  const hit = fixtureContact(local(a, 0, 19), a)
  assert.equal(hit.limit, Infinity)
  assert.ok(hit.depth > 0 && hit.depth < 2)
  assert.equal(fixtureContact(local(a, 0, 21), a), undefined)
})

test('A strike far from the platform centre pushes the car back without destroying the station', () => {
  const a = fixtures(terrain(209, 1197)).find(a => a.platform?.length === 38)
  const car = local(a, -a.platform.width / 2 - .7, 10)
  const game = { car, broken: new Map(), elapsed: 0 }
  assert.ok(fixtureContact(car, a))
  let strikes = 0
  hitFurniture(game, 19 * Math.cos(a.yaw), 19 * Math.sin(a.yaw), () => strikes++)
  assert.ok(strikes > 0 && !game.broken.has(a.id))
  assert.ok((fixtureContact(car, a)?.depth ?? 0) < 1e-6)
})
