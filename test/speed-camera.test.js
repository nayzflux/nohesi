import test from 'node:test'
import assert from 'node:assert/strict'
import { createSpeedCamera } from '../src/speed-camera.js'

const landscape = 16 / 9

test('Speed widens the lens progressively and keeps a more restrained cockpit', () => {
  for (const mode of [0, 1, 2, 3]) {
    const views = [0, 60, 120, 200, 300].map(kmh => {
      const camera = createSpeedCamera()
      return camera({ speed: kmh / 3.6, ax: 0 }, mode, landscape, 0, true)
    })
    for (let i = 1; i < views.length; i++) {
      assert.ok(views[i].fov > views[i - 1].fov)
    }
    const gain = views.at(-1).fov - views[0].fov
    if (mode === 3) assert.ok(gain > 15 && gain < 20)
    else assert.ok(gain > 30)
    assert.equal(views[0].rush, 0)
    assert.ok(views.at(-1).rush > 0.95)
  }
})

test('The camera moves back under power and dives smoothly under braking at any frame rate', () => {
  function run(fps) {
    const camera = createSpeedCamera()
    const dt = 1 / fps
    const neutral = camera({ speed: 35, ax: 0 }, 0, landscape, dt, true)
    let power
    for (let i = 0; i < fps; i++) {
      power = camera({ speed: 35, ax: 8 }, 0, landscape, dt, true)
    }
    assert.ok(power.back > neutral.back + 0.8)
    assert.ok(power.fov > neutral.fov + 5)
    let previous = power
    const samples = []
    for (let i = 1; i <= fps; i++) {
      const brake = camera({ speed: 35, ax: -15 }, 0, landscape, dt, true)
      assert.ok(brake.fov < previous.fov)
      assert.ok(previous.fov - brake.fov < 50 * dt)
      assert.ok(brake.back < previous.back)
      if (i % (fps / 10) === 0) samples.push(brake)
      previous = brake
    }
    assert.ok(previous.tilt < neutral.tilt - 0.04)
    assert.ok(previous.back < neutral.back - 0.6)
    return samples
  }

  const reference = run(60)
  for (const fps of [30, 120]) {
    const samples = run(fps)
    for (let i = 0; i < samples.length; i++) {
      assert.ok(Math.abs(samples[i].fov - reference[i].fov) < 1e-8)
      assert.ok(Math.abs(samples[i].back - reference[i].back) < 1e-8)
    }
  }
})

test('Holding the brakes at rest lets the camera settle, and reduced effects keep a fixed lens', () => {
  const camera = createSpeedCamera()
  camera({ speed: 18, ax: -12 }, 0, landscape, 0, true)
  let stopped
  for (let i = 0; i < 120; i++) {
    stopped = camera({ speed: 0, ax: -12 }, 0, landscape, 1 / 60, true)
  }
  assert.ok(Math.abs(stopped.fov - 51) < 0.001)
  assert.ok(Math.abs(stopped.back - 7) < 0.001)
  for (const mode of [0, 1, 2, 3]) {
    const portrait = createSpeedCamera()
    const still = portrait({ speed: 0, ax: 0 }, mode, 0.5, 1, false)
    const full = portrait({ speed: 85, ax: 9 }, mode, 0.5, 1, false)
    assert.deepEqual(full, still)
    assert.equal(full.rush, 0)
    assert.ok(portrait({ speed: 85, ax: 9 }, mode, 0.5, 1, true, true).fov <= 96)
  }
})
