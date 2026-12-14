import assert from 'node:assert/strict'
import test from 'node:test'
import { createGame, advance } from '../src/game.js'

test('a car that lands on its wheels after a flip and half a roll is driven the way it faces', () => {
  const game = createGame(0, { abs: true, tc: true, density: 0 }, 500)
  game.traffic = []
  const { car } = game
  const yaw = car.yaw
  // End over end, then half a roll: on its wheels again, nose where the tail was.
  Object.assign(car, { pitch: Math.PI + 0.04, roll: Math.PI - 0.03, pitchRate: 0, rollRate: 0, speed: 12, lateral: 1 })
  const heading = [Math.sin(yaw), -Math.cos(yaw)]
  advance(game, { gas: 0, steer: 0, brake: 0 }, 1 / 60)
  assert.ok(Math.abs(car.pitch) < 0.2 && Math.abs(car.roll) < 0.2, 'still described as upside down twice')
  assert.ok(Math.cos(car.yaw - yaw) < -0.99, 'heading not turned round')
  // It keeps moving the same way over the ground: backwards, for the car.
  assert.ok(car.speed < -8)
  const after = [Math.sin(car.yaw) * car.speed, -Math.cos(car.yaw) * car.speed]
  assert.ok(after[0] * heading[0] + after[1] * heading[1] > 8)
})
