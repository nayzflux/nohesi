import { collide } from './collisions.js'
import { createCar, drive, step, clamp } from './physics.js'
import { road, lanes, laneOffset, wrap, axis, chunksNear, delta, locate, limit, kind, crossing } from './road.js'

export function newScore(record = 0) {
  return { total: 0, record, pending: 0, multiplier: 1, time: 0, message: '', flash: 0 }
}

export function award(score, points) {
  const bonus = points * score.multiplier
  score.pending += bonus
  score.time = 4
  score.flash = 1.25
  const label = points === 500 ? 'Entre deux' : points === 250 ? 'Au ras' : 'Dépassement'
  score.message = label + '  +' + bonus
  score.multiplier = Math.min(10, score.multiplier + 1)
}

export function endCombo(score, hit) {
  if (!hit) {
    score.total += score.pending
    score.record = Math.max(score.record, score.total)
  }
  score.message = hit ? 'Collision' : '+' + score.pending + '  validés'
  score.flash = 1.5
  score.pending = 0
  score.time = 0
  score.multiplier = 1
}

// Share of road pieces that receive a vehicle, by class of street: busy
// boulevards and motorways, quiet residential lanes.
const density = [1, 1, 0.95, 0.8, 0.6, 0.26, 0.15]
const capacity = 72

function vehicle(s, lane, direction, randomValue) {
  return {
    s, lane, direction, offset: laneOffset(s, lane, direction), speed: limit(s) * 0.82,
    type: Math.floor(randomValue * 8), factor: 1.12 - 0.12 * lane + randomValue * 0.16,
    angle: 0, spin: 0, sideSpeed: 0, stun: 0, signal: 0, signalTime: 0,
    wait: 4 + randomValue * 16, brake: false, lastGap: 0, cross: null
  }
}

// Keep the full city's traffic cost independent of the number of streets.
function populate(game, initial) {
  const { car, traffic } = game
  for (const chunk of chunksNear(car.x, car.z, 525)) {
    const distance = Math.hypot(chunk.x - car.x, chunk.z - car.z)
    if (distance > 525 || (!initial && distance < 330) || Math.abs(chunk.y - car.y) > 45) continue
    if (traffic.length >= capacity) break
    for (const direction of [-1, 1]) {
      const s = chunk.start + (chunk.end - chunk.start) * (0.25 + 0.5 * random(game))
      const open = lanes(s, direction)
      if (!open || random(game) > density[kind(s)]) continue
      if (traffic.some(t => t.direction === direction && Math.abs(delta(t.s, s)) < 70)) continue
      const lane = Math.floor(random(game) * open)
      const p = road(s, laneOffset(s, lane, direction))
      if (Math.hypot(p.x - car.x, p.z - car.z) < 70 || crossing(p.x, p.z, s, 9)) continue
      traffic.push(vehicle(s, lane, direction, random(game)))
    }
  }
}

export function createGame(record, aids, start = 0) {
  // Face the legal direction of a one-way street, in its right-hand lane when there is one.
  const heading = lanes(start, 1) ? 1 : -1
  const open = Math.max(1, lanes(start, heading))
  const pose = road(start, laneOffset(start, Math.min(1, open - 1), heading))
  if (heading < 0) pose.yaw += Math.PI
  pose.grade *= heading
  const game = {
    car: Object.assign(createCar(), pose),
    location: locate(pose, start),
    score: newScore(record),
    traffic: [],
    cooldown: 0, impact: null, seed: 78213, planning: 0, elapsed: 0, distance: 0, aids,
    lastPass: null, streaming: false, refresh: 0
  }
  for (const [gap, lane, way, paint] of [[24, 0, 1, 0.16], [68, 1, 1, 0.08], [39, 0, -1, 0.78], [39, 2, 1, 0.85]]) {
    const direction = way * heading
    const s = wrap(start + gap * heading)
    if (Math.abs(delta(s, start)) < gap - 1 || lanes(s, direction) <= lane) continue
    const t = vehicle(s, lane, direction, paint)
    if (gap === 68) t.wait = 1.8
    game.traffic.push(t)
  }
  populate(game, true)
  return game
}

export function recover(game) {
  const route = axis(game.location.s)
  let s = game.location.s
  let direction = Math.cos(game.car.yaw - game.location.yaw) < 0 ? -1 : 1
  if (!route.loop && (s < route.start + 10 || s > route.end - 10)) {
    direction = s < route.start + 10 ? 1 : -1
    s += direction * 13
  }
  if (!lanes(s, direction)) direction = -direction
  const available = Array.from({ length: Math.max(1, lanes(s, direction)) }, (_, i) => laneOffset(s, i, direction))
  const lane = available.find(x => game.traffic.every(t => {
    return Math.abs(delta(t.s, s)) > 12 || Math.abs(t.offset - x) > 2
  }))
  game.car = Object.assign(createCar(), road(s, lane ?? available[0]))
  if (direction < 0) game.car.yaw += Math.PI
  game.car.grade *= direction
  game.location = locate(game.car, s)
  game.impact = null
  game.lastPass = null
  game.cooldown = 1.5
  if (game.score.pending) endCombo(game.score, true)
}

// Keep future traffic decisions reproducible when resuming from a flashback.
function random(game) {
  game.seed = game.seed * 16807 % 2147483647
  return game.seed / 2147483647
}

function planTraffic(game) {
  for (const t of game.traffic) {
    let desired = limit(t.s) * (0.86 + (t.factor - 1) * 0.6)
    const playerGap = delta(game.location.s, t.s) * t.direction
    let clear = t.wait <= 0 && !t.signal && !t.stun && Math.abs(playerGap) > 27
    // Lanes can end ahead: merge towards the centre in time, or leave where the street closes.
    const here = lanes(t.s, t.direction)
    const ahead = Math.min(here, lanes(wrap(t.s + t.direction * 70), t.direction))
    if (!ahead) t.leaving = true
    if (ahead && t.lane > ahead - 1) {
      t.lane = ahead - 1
      t.signal = -1
      t.signalTime = 0
      clear = false
    }
    const choices = [t.lane - 1, t.lane + 1].filter(lane => lane >= 0 && lane < ahead)
    const nextLane = choices.length ? choices[Math.floor(random(game) * choices.length)] : t.lane
    if (nextLane === t.lane) clear = false
    let gap = Infinity
    let leader = 0
    for (const other of game.traffic) {
      if (other === t) continue
      if (t.direction !== other.direction) continue
      const d = delta(other.s, t.s) * t.direction
      if (Math.abs(d) < 32 && (other.lane === nextLane || Math.abs(other.offset - laneOffset(t.s, nextLane, t.direction)) < 3)) {
        clear = false
      }
      if (d > 0 && d < gap && (other.lane === t.lane || Math.abs(other.offset - t.offset) < 2)) {
        gap = d
        leader = other.speed
      }
    }
    if (playerGap > 0 && playerGap < gap && Math.abs(game.location.offset - t.offset) < 2.1) {
      gap = playerGap
      leader = Math.max(0, game.car.speed * t.direction * Math.cos(game.car.yaw - game.location.yaw))
    }
    if (clear) {
      t.signal = nextLane - t.lane
      t.signalTime = 0
      t.lane = nextLane
    }
    if (t.wait <= 0) t.wait = 7 + random(game) * 13
    if (gap < 7 + t.speed * 1.7) {
      desired = Math.min(desired, Math.max(0, leader + (gap - 7 - t.speed) * 0.72))
    }
    // Yield to vehicles already committed to a crossing.
    const look = wrap(t.s + t.direction * Math.max(12, t.speed * 1.3))
    const spot = road(look, t.offset)
    const cross = crossing(spot.x, spot.z, look, 10)
    if (cross && axis(cross.s).id < axis(t.s).id) {
      if (game.traffic.some(other => Math.abs(delta(other.s, cross.s)) < 24)) desired = 0
    }
    t.desired = desired
  }
}

function moveTraffic(game, dt) {
  for (const t of game.traffic) {
    t.wait -= dt
    t.stun = Math.max(0, t.stun - dt)
    if (t.signal) t.signalTime += dt
    const waiting = t.signal && t.signalTime < 1.25
    const remaining = laneOffset(t.s, t.lane, t.direction) - t.offset
    if (!waiting && Math.abs(remaining) < 0.08) t.signal = 0
    const target = waiting || t.stun ? 0 : clamp(remaining * 2.1, -1.72, 1.72)
    const correction = (target - t.sideSpeed) * (t.stun ? 1.7 : 5)
    t.sideSpeed += clamp(correction, -7, 7) * dt
    t.spin *= Math.exp(-1.9 * dt)
    const yaw = Math.atan2(t.sideSpeed * t.direction, Math.max(t.speed, 9))
    const error = yaw - t.angle
    const turn = Math.atan2(Math.sin(error), Math.cos(error))
    t.angle += (t.spin + turn * (t.stun ? 0.35 : 3.2)) * dt
    const desired = t.stun ? 0 : t.desired
    t.brake = desired < t.speed - 1
    t.speed += clamp(desired - t.speed, -9 * dt, 2.6 * dt)
    t.offset += t.sideSpeed * dt
    const next = t.s + t.direction * t.speed * dt
    t.s = wrap(next)
    if (!axis(t.s).loop && Math.abs(next - t.s) > 0.001) {
      t.leaving = true
    }
  }
}

function countPasses(game) {
  const pos = game.location
  for (const t of game.traffic) {
    const direction = Math.cos(game.car.yaw - pos.yaw) < 0 ? -1 : 1
    const gap = delta(t.s, pos.s) * direction
    const side = t.offset - pos.offset
    const old = t.lastGap
    t.lastGap = gap
    if (direction !== t.direction || Math.abs(gap) > 12 || game.cooldown > 0 || t.stun) {
      t.cross = null
      continue
    }
    if (old > 0 && old < 12 && gap <= 0 && game.car.speed > t.speed + 1) t.cross = side
    if (gap < -4.5 && t.cross !== null) {
      const pair = game.lastPass
      const between = pair && game.elapsed - pair.time < 0.55 && pair.side * t.cross < 0
      award(game.score, between ? 500 : Math.abs(t.cross) < 2.85 ? 250 : 100)
      game.lastPass = { time: game.elapsed, side: t.cross }
      t.cross = null
    }
  }
}

function simulate(game, input, dt) {
  game.elapsed += dt
  game.refresh -= dt
  if (game.streaming && game.refresh <= 0) {
    game.traffic = game.traffic.filter(t => {
      const p = road(t.s)
      return !t.leaving && Math.hypot(p.x - game.car.x, p.z - game.car.z) < 650
    })
    populate(game, false)
    game.refresh = 0.4
    game.planning = 0
  }
  game.planning -= dt
  if (game.planning <= 0) {
    planTraffic(game)
    game.planning += 0.1
  }
  moveTraffic(game, dt)
  drive(game.car, input, game.aids)
  drive(game.car, input, game.aids)
  game.distance += Math.abs(game.car.speed) * dt
  game.location = locate(game.car, game.location.s)
  // The body follows the road: height from the profile, slope along the heading.
  game.car.y = game.location.y
  game.car.grade = game.location.grade * Math.cos(game.car.yaw - game.location.yaw)
  game.cooldown -= dt
  const impact = collide(game)
  if (impact) {
    if (game.cooldown <= 0 || game.score.pending) {
      endCombo(game.score, true)
      game.lastPass = null
    }
    if (!game.impact || game.elapsed - game.impact.time > 0.16 || impact.severity > game.impact.severity + 1) {
      game.impact = impact
    }
    game.cooldown = 0.8
  }
  countPasses(game)
  game.score.flash -= dt
  game.score.time -= dt
  if (game.score.pending && game.score.time <= 0) endCombo(game.score, false)
}

export function advance(game, input, dt) {
  const tick = step * 2
  game.remainder = (game.remainder || 0) + dt
  while (game.remainder >= tick) {
    simulate(game, input, tick)
    game.remainder -= tick
  }
}
