import test from 'node:test'
import assert from 'node:assert/strict'
import { createCar } from '../src/physics.js'
import { contacts, applyContact } from '../src/duel.js'

function setup(...poses) {
  const drivers = poses.map((pose,id) => ({
    id, pose:{ x:0, y:170, z:0, yaw:0, speed:0, lateral:0, ...pose }, impacts:[], last:0
  }))
  const room = { players:new Map(drivers.map(p => ['token'+p.id,p])) }
  function tick(now, ...updates) {
    drivers.forEach((p,i) => {
      if (updates[i] === null) return
      Object.assign(p.pose, updates[i])
      p.last = now
    })
    contacts(room, now)
  }
  tick(0)
  return { tick, drivers }
}

test('Multiplayer collision requires a clear separation after spawn, then fires once per contact', () => {
  const { tick, drivers:[a,b] } = setup({}, {})
  tick(100,{ z:1, speed:10 })
  tick(200,{ z:0 })
  assert.equal(a.impacts.length, 0)
  tick(300,{ z:5 })
  tick(400,{ z:4 })
  tick(500,{ z:3 })
  tick(501,{ z:3.01 })
  tick(700,{ z:2 })
  tick(1000,{ z:1 })
  assert.equal(a.impacts.length, 1)
  assert.equal(b.impacts.length, 1)
  assert.equal(a.impacts[0].dvz, -b.impacts[0].dvz)
  assert.ok(a.impacts[0].dvz > 5)
  assert.ok(a.impacts[0].dz > 0 && a.impacts[0].dz < 0.07)
  assert.equal(Math.abs(a.impacts[0].spin), 0)
})

test('Swept high-speed head-on contact is caught even with no overlapping sample', () => {
  const { tick, drivers:[a,b] } = setup({ z:3, speed:60 }, { z:-3, yaw:Math.PI, speed:60 })
  tick(100,{ z:-3 },{ z:3 })
  assert.ok(a.impacts[0].dvz > 60)
  assert.equal(a.impacts[0].dvz, -b.impacts[0].dvz)
  assert.equal(Math.abs(a.impacts[0].dz), 0)
})

test('No ghost hits from stacked streets, withdrawn updates, respawns or a parallel near miss', () => {
  for (const [other,time,z] of [[{ y:175 },100,5],[{},600,5],[{},100,50],[{ x:1.9 },100,5]]) {
    const { tick, drivers:[a,b] } = setup({ z, speed:20 }, other)
    tick(time,{ z:3 },null)
    tick(time+100,{ z:2 })
    assert.equal(a.impacts.length + b.impacts.length, 0)
  }
})

test('Offset side swipe transfers lateral velocity and adds bounded angular impulse', () => {
  const { tick, drivers:[a,b] } = setup({ x:-2.3, z:1.7, lateral:8, speed:10 },{ speed:10 })
  tick(100,{ x:-1.5, z:0.7 }, { z:-1 })
  const impact = a.impacts[0]
  assert.ok(impact.dvx < 0)
  assert.equal(impact.dvx, -b.impacts[0].dvx)
  assert.ok(Math.abs(impact.spin) > 0 && Math.abs(impact.spin) <= 1.8)
  assert.equal(Math.abs(impact.dvz), 0)
})

test('A turning corner catches the adjacent car even when centre displacement is small', () => {
  const { tick, drivers:[a,b] } = setup({ x:-2.3, speed:2 }, {})
  tick(100,{ x:-2.2, z:-0.15, yaw:0.65 })
  assert.ok(a.impacts[0].dvx < 0)
  assert.equal(a.impacts[0].dvx, -b.impacts[0].dvx)
})

test('Independent simultaneous pairs retain monotone impact IDs and only the eight most recent', () => {
  const { tick, drivers:[a,b,c] } = setup({ z:5, speed:15 }, {}, { z:-5, speed:-15 })
  for (let i=0; i<6; i++) {
    tick(i*600 + 100, { z:3.5 }, {}, { z:-3.5 })
    tick(i*600 + 600, { z:5 }, {}, { z:-5 })
  }
  assert.equal(a.impacts.length, 6)
  assert.equal(c.impacts.length, 6)
  assert.equal(b.impactSeq, 12)
  assert.deepEqual(b.impacts.map(q => q.seq),[5,6,7,8,9,10,11,12])
  assert.equal(b.impacts[0].dvz + b.impacts[1].dvz, 0)
})

test('Client applies the world impulse to current axes, preserves altitude and clears pending combo', () => {
  const car = { ...createCar(), y:170, yaw:Math.PI/2, speed:25, yawRate:4 }
  const game = { car, elapsed:7, score:{ pending:123, multiplier:3, total:111 } }
  applyContact(game,{ seq:1, dx:-0.05, dz:0, dvx:-10, dvz:2, spin:1.5, severity:10 })
  assert.equal(car.speed, 15)
  assert.ok(Math.abs(car.lateral-2) < 1e-8)
  assert.equal(car.yawRate, 5)
  assert.equal(car.x,-0.05)
  assert.equal(car.y,170)
  assert.equal(game.score.total,111)
  assert.equal(game.score.pending,0)
  assert.equal(game.impact.time,game.elapsed)
  assert.equal(game.impact.forward,25)
  assert.equal(game.impact.wall,false)
  assert.equal(game.cooldown,0.8)
})
