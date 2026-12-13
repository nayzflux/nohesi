import { avoidDebris, prepareTraffic, transferImpulses, obstruction } from './traffic-obstacles.js'
import { syncObjects, breakMounts, recordDebris, chassisImpact } from './destruction.js'
import { createScene, sceneFor, releaseScene } from './chassis.js'
import { streamCity } from './city-physics.js'
import { collide } from './collisions.js'
import { createCar, drive, step, clamp, trafficHalfWidth } from './physics.js'
import { road, laneCount, laneOffset, segmentAt, wrap, axis, chunks, delta, locate, highway, crossing, junctions, network, width, bounds, trafficPose } from './road.js'
import { scan, ahead, state } from './signals.js'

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

function vehicle(s, lane, direction, randomValue) {
  return {
    s, lane, direction, offset: laneOffset(s,lane,direction), speed: highway(s) ? 24 : 11,
    type: Math.floor(randomValue * 8), factor: 1.12 - 0.12 * lane + randomValue * 0.16,
    angle: 0, spin: 0, sideSpeed: 0, stun: 0, signal: 0, signalTime: 0,
    wait: 4 + randomValue * 16, brake: false, lastGap: 0, cross: null,
    turn: 0, yield: 0, flash: 0, blend: 0, patience: 0
  }
}

// Where a civilian keeps its wheels: its lane, the right-hand side of a narrow
// two-way street, or the kerb while it lets a faster car through.
function place(t) {
  const q = segmentAt(t.s)
  if (t.yield > 0 && laneCount(t.s) < 2) return (q.one ? 1 : t.direction) * Math.max(0, width(t.s) - trafficHalfWidth - 0.22)
  if (!q.one && q.lanes === 1) return t.direction * Math.max(0, width(t.s) - trafficHalfWidth - 0.15)
  return laneOffset(t.s, t.lane, t.direction)
}

const turnOf = (to, from) => Math.atan2(Math.sin(to - from), Math.cos(to - from))

// At the end of its route a civilian continues on a street that leaves the
// junction, preferring to go straight on and to stay on main roads.
function exits(game, t) {
  const route = axis(t.s)
  if (route.loop) return null
  const end = t.direction > 0 ? route.end : route.start
  const node = route.nodes.find(n => Math.abs(n.s - end) < 0.01)
  if (!node) return null
  const here = segmentAt(end - t.direction * 0.5)
  const heading = here.yaw + (t.direction < 0 ? Math.PI : 0)
  const level = road(end).y
  const options = []
  let sum = 0
  for (const e of junctions.get(node.key)) {
    if (Math.abs(e.y - level) > 2.5) continue
    const other = network[e.id]
    for (const dir of e.end < 0 ? [1] : e.end > 0 ? [-1] : [1, -1]) {
      if (e.id === route.id && Math.abs(e.s - end) < 0.01) continue
      const q = segmentAt(wrap(e.s + dir * 0.6))
      if (q.private || (dir < 0 && q.one) || other.size < 25) continue
      const turn = turnOf(q.yaw + (dir < 0 ? Math.PI : 0), heading)
      if (Math.abs(turn) > 2) continue
      const weight = (Math.cos(turn) + 1.08) ** 2 * (q.major ? 1.7 : 1)
      options.push({ s: e.s, dir, turn, weight })
      sum += weight
    }
  }
  let pick = random(game) * sum
  for (const option of options) {
    pick -= option.weight
    if (pick <= 0) return option
  }
  return null
}

function honk(game, t, long) {
  if (game.elapsed - (t.honked ?? -9) < 3.2) return
  t.honked = game.elapsed
  const p = road(t.s, t.offset)
  game.honks = [...(game.honks || []).slice(-5), { time: game.elapsed, x: p.x, z: p.z, long, pitch: 0.88 + (t.type % 4) * 0.09 }]
}

// Keep the full city's traffic cost independent of the number of streets.
function populate(game, initial) {
  const { car, traffic } = game
  const density = game.density ?? 1
  const spacing = 87 / Math.max(0.5, density)
  for (const chunk of chunks) {
    if (traffic.length >= Math.round(64 * density)) break
    const distance = Math.hypot(chunk.x - car.x, chunk.z - car.z)
    if (distance > 525 || (!initial && distance < 360)) continue
    for (const direction of [-1, 1]) {
      const s = chunk.start + (chunk.end - chunk.start) * (0.25 + 0.5 * random(game))
      if (traffic.some(t => t.direction === direction && Math.abs(delta(t.s, s)) < spacing)) continue
      if (direction < 0 && segmentAt(s).one) continue
      if (random(game) > (segmentAt(s).major ? density : 0.34 * density)) continue
      const lane = Math.floor(random(game) * laneCount(s))
      const p = road(s, laneOffset(s,lane,direction))
      if (Math.hypot(p.x - car.x, p.z - car.z) < 70 || crossing(p.x, p.z, s, 1)) continue
      if (obstruction(game.debris, p, direction, 8) !== Infinity) continue
      // Short streets meet everywhere: never drop a car onto one that is already there.
      if (traffic.some(o => {
        const at = road(o.s, o.offset)
        return Math.abs(at.x - p.x) < 15 && Math.abs(at.z - p.z) < 15 && Math.abs(at.y - p.y) < 3
      })) continue
      traffic.push(vehicle(s, lane, direction, random(game)))
    }
  }
}

export function createGame(record, aids, start = 0, reverse = false) {
  const heading = reverse && !segmentAt(start).one ? -1 : 1
  const pose = road(start, laneOffset(start, 1, heading))
  if (heading < 0) {
    pose.yaw += Math.PI
    pose.grade *= -1
  }
  const game = {
    car: Object.assign(createCar(), pose),
    location: locate(pose, start),
    score: newScore(record),
    traffic: [], broken: {}, debris: [],
    cooldown: 0, impact: null, seed: 78213, planning: 0, elapsed: 0, distance: 0, aids,
    lastPass: null, streaming: false, refresh: 0, density: aids.density ?? 1, honks: [], flashTime: -9
  }
  for (const [gap, lane, direction, paint] of heading < 0 || game.density < 0.2 ? [] : [[24, 0, 1, 0.16], [68, 1, 1, 0.08], [39, 0, -1, 0.78]]) {
    const s = wrap(start + gap)
    if ((direction < 0 && segmentAt(s).one) || lane >= laneCount(s) || delta(s, start) < gap - 1) continue
    const t = vehicle(s, lane, direction, paint)
    if (gap === 68) t.wait = 1.8
    game.traffic.push(t)
  }
  if (heading > 0 && game.density >= 0.2 && highway(start) && laneCount(start) >= 3 && delta(wrap(start + 39), start) >= 38) game.traffic.push(vehicle(wrap(start + 39), 2, 1, 0.85))
  populate(game, true)
  return game
}

export function recover(game) {
  const route = axis(game.location.s)
  let s = game.location.s
  let direction = Math.cos(game.car.yaw - game.location.yaw) < 0 ? -1 : 1
  if (!route.loop && (s < route.start + 10 || s > route.end - 10)) {
    direction = s < route.start + 10 ? 1 : -1
    s = wrap(s + direction * Math.min(13, route.size / 2))
  }
  const start = s
  let lane
  for (const distance of [0, -8, 8, -16, 16, -24, 24]) {
    const candidate = wrap(start + distance * direction)
    const available = Array.from({ length: laneCount(candidate) }, (_, i) => laneOffset(candidate, i, direction))
    lane = available.find(offset => {
      const pose = road(candidate, offset)
      if (obstruction(game.debris, pose, direction, 5) !== Infinity) return false
      return game.traffic.every(t => {
        const other = trafficPose(t)
        return Math.abs(other.y - pose.y) > 2 || Math.hypot(other.x - pose.x, other.z - pose.z) > 6
      })
    })
    if (lane !== undefined) {
      s = candidate
      break
    }
  }
  releaseScene(game.car)
  game.car = Object.assign(createCar(), road(s, lane ?? 0))
  if (direction < 0) {
    game.car.yaw += Math.PI
    game.car.grade *= -1
  }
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
  const { traffic, car } = game
  scan(car.x, car.z)
  // Every vehicle looks at what is really in front of its bonnet, whatever
  // street the other one follows: this is what keeps junctions and merges clean.
  const poses = traffic.map(t => {
    const p = trafficPose(t)
    const yaw = p.yaw + (t.direction < 0 ? Math.PI : 0)
    return { x: p.x, z: p.z, y: p.y, hx: Math.sin(yaw), hz: -Math.cos(yaw), speed: t.speed }
  })
  const moving = Math.hypot(car.speed, car.lateral)
  const course = car.yaw + (car.speed < 0 ? Math.PI : 0) + Math.atan2(car.lateral, Math.abs(car.speed) + 0.5)
  poses.push({ x: car.x, z: car.z, y: car.y, hx: Math.sin(course), hz: -Math.cos(course), speed: moving })
  for (let index = 0; index < traffic.length; index++) {
    const t = traffic[index]
    const q = segmentAt(t.s)
    let desired = (q.fast ? 28 : q.major ? 13.5 : 10.5) * t.factor
    const playerGap = game.location.offRoad ? Infinity : delta(game.location.s, t.s) * t.direction
    let clear = t.wait <= 0 && !t.signal && !t.stun && Math.abs(playerGap) > 27
    const count = Math.min(laneCount(t.s), laneCount(t.s+t.direction*55))
    if (t.lane >= count) {
      t.lane = count - 1
      t.signal = -1
      t.signalTime = 0
      clear = false
    }
    if (count < 2) clear = false
    // Flashed from behind: move over to the right when there is a lane, else hug the kerb.
    const giving = t.yield > 0 && count > 1 && !t.signal && !t.stun
    let nextLane = t.lane === 0 ? Math.min(1,count-1) :
      t.lane+1 < count && random(game)<0.5 ? t.lane+1 : t.lane-1
    if (giving) {
      nextLane = t.lane + 1 < count ? t.lane + 1 : t.lane - 1
      clear = true
    }
    let gap = Infinity
    let leader = 0
    for (const other of traffic) {
      if (other === t) continue
      if (t.direction !== other.direction) continue
      const d = delta(other.s, t.s) * t.direction
      if (Math.abs(d) < (giving ? 13 : 32) && (other.lane === nextLane || Math.abs(other.offset - laneOffset(t.s,nextLane,t.direction)) < 3)) {
        clear = false
      }
      if (d > 0 && d < gap && (other.lane === t.lane || Math.abs(other.offset - t.offset) < 2)) {
        gap = d
        leader = other.speed
      }
    }
    if (Math.abs(car.y - poses[index].y) < 1.65 && playerGap > 0 && playerGap < gap && Math.abs(game.location.offset - t.offset) < 2.1) {
      gap = playerGap
      leader = Math.max(0, game.car.speed * t.direction * Math.cos(game.car.yaw - game.location.yaw))
    }
    if (clear && game.debris.length) {
      const lane = road(t.s, laneOffset(t.s, nextLane, t.direction))
      clear = obstruction(game.debris, lane, t.direction, 60) === Infinity
    }
    if (clear) {
      t.signal = nextLane - t.lane
      t.signalTime = 0
      t.lane = nextLane
      if (giving) t.yield = 0
    }
    if (t.yield > 0 && count < 2) desired *= 0.72
    if (t.wait <= 0) t.wait = 7 + random(game) * 13
    if (gap < 7 + t.speed * 1.7) {
      desired = Math.min(desired, Math.max(0, leader + (gap - 7 - t.speed) * 0.72))
    }

    const self = poses[index]
    const reach = 9 + t.speed * 2
    let blocked = false
    for (let j = 0; j < poses.length; j++) {
      if (j === index) continue
      const other = poses[j]
      const dx = other.x - self.x, dz = other.z - self.z
      if (Math.abs(dx) > 62 || Math.abs(dz) > 62 || Math.abs(other.y - self.y) > 2.4) continue
      const along = dx * self.hx + dz * self.hz
      if (along < 1.2 || along > reach) continue
      const side = Math.abs(dz * self.hx - dx * self.hz)
      const facing = other.hx * self.hx + other.hz * self.hz
      const player = j === traffic.length
      // A car crossing the path is as wide as it is long; oncoming cars in their own lane are not in the way.
      if (side > 1.2 + (1 - Math.abs(facing)) * 1.7 || (facing < -0.6 && side > 0.85)) continue
      const room = along - 4.9
      const lead = Math.max(0, other.speed * facing)
      const allowed = Math.max(0, lead + (room - 2.2 - t.speed * 0.55) * 0.85)
      if (allowed < desired) {
        // Two cars waiting on each other: the older one in the list goes first.
        if (!player && t.patience > 2.5 && index < j) continue
        desired = allowed
        blocked = allowed < 0.6
      }
      if (player && !t.stun) {
        const wrongWay = facing < -0.6 && moving > 5 && along < 45
        if (wrongWay) t.flash = 0.7
        if (wrongWay || (room < 5.5 && t.speed - lead > 3.5) || (t.patience > 3.2 && moving < 1)) honk(game, t, true)
      }
    }
    const waited = t.patience
    t.patience = blocked && t.speed < 0.4 ? t.patience + 0.1 : 0

    // Lights, stop and give-way signs on the way.
    const rule = ahead(t.s, t.direction, 16 + t.speed * 3.2, game.broken)
    if (rule) {
      const { kind, name } = rule.rule
      const distance = rule.gap
      let stop = false
      if (kind === 'traffic_signals') {
        const colour = state(rule.rule, game.elapsed)
        stop = colour === 2 || (colour === 1 && distance > t.speed * 0.8)
      } else if (kind === 'stop') {
        stop = t.served !== name
        if (stop && distance < 2.6 && t.speed < 0.5) {
          t.halt = (t.halt || 0) + 0.1
          if (t.halt > 0.9) {
            t.served = name
            t.halt = 0
          }
        }
      } else desired = Math.min(desired, 4.5 + Math.max(0, distance) * 0.45)
      if (stop) desired = Math.min(desired, distance < 0.7 ? 0 : Math.sqrt(6.4 * (distance - 0.5)))
    }

    // Choose the next street before the end of this one, indicate and slow for the turn.
    const route = axis(t.s)
    if (!route.loop) {
      const left = t.direction > 0 ? route.end - t.s : t.s - route.start
      if (left < 60 && t.next === undefined) {
        t.next = exits(game, t)
        t.turn = t.next && Math.abs(t.next.turn) > 0.45 ? Math.sign(t.next.turn) : 0
      }
      if (t.next && Math.abs(t.next.turn) > 0.5 && left < 32) desired = Math.min(desired, 5 + left * 0.22)
      if (t.next === null && left < 26) desired = Math.min(desired, 3 + left * 0.3)
      // Merging: measure along the street about to be joined, and fall in behind
      // whoever is already there or will reach the entry first.
      if (t.next && left < 45) {
        const into = axis(t.next.s).id
        for (let j = 0; j < traffic.length; j++) {
          const other = traffic[j]
          if (other === t) continue
          let theirs
          if (axis(other.s).id === into && other.direction === t.next.dir) theirs = (other.s - t.next.s) * t.next.dir
          else if (other.next && other.next.s === t.next.s && other.next.dir === t.next.dir) {
            const from = axis(other.s)
            theirs = -(other.direction > 0 ? from.end - other.s : other.s - from.start)
          } else continue
          const d = theirs + left
          if (d < 0 || (d === 0 && j > index) || d > 8 + t.speed * 1.8) continue
          if (laneCount(t.next.s) > 1 && Math.min(other.lane, laneCount(t.next.s) - 1) !== Math.min(t.lane, laneCount(t.next.s) - 1)) continue
          desired = Math.min(desired, Math.max(0, other.speed + (d - 7.5 - t.speed) * 0.72))
        }
      }
    }

    // Junction without lights: give way to the main road, else to the right.
    let node = null
    for (const n of route.nodes) {
      const d = (n.s - t.s) * t.direction
      if (d > 4 && d < 36 && (!node || d < node.d)) node = { d, at: junctions.get(n.key)[0] }
    }
    if (node && !(rule && rule.rule.kind === 'traffic_signals')) {
      const eta = node.d / Math.max(t.speed, 2.5)
      for (let j = 0; j < traffic.length; j++) {
        if (j === index) continue
        const other = poses[j]
        const ox = node.at.x - other.x, oz = node.at.z - other.z
        const reach = Math.hypot(ox, oz)
        if (reach > 32 || reach < 0.5 || Math.abs(other.y - node.at.y) > 2.5) continue
        if ((ox * other.hx + oz * other.hz) / reach < 0.55) continue
        if (Math.abs(other.hx * self.hx + other.hz * self.hz) > 0.8) continue
        if (Math.abs(reach / Math.max(other.speed, 2.5) - eta) > 2.7) continue
        const theirs = segmentAt(traffic[j].s).major
        const right = (other.x - self.x) * -self.hz + (other.z - self.z) * self.hx > 0
        const giveWay = theirs !== q.major ? theirs : right
        if (!giveWay || (t.patience > 2.5 && index < j)) continue
        desired = Math.min(desired, Math.sqrt(7 * Math.max(0, node.d - 8)))
        if (t.speed < 0.4) blocked = true
      }
      if (blocked && t.speed < 0.4 && !t.patience) t.patience = waited + 0.1
    }
    t.desired = desired
    avoidDebris(game, t, count, poses)
  }
}

function moveTraffic(game, dt) {
  for (const t of game.traffic) {
    t.wait -= dt
    t.stun = Math.max(0, t.stun - dt)
    if (t.signal) t.signalTime += dt
    const waiting = t.signal && t.signalTime < 1.25
    t.yield = Math.max(0, t.yield - dt)
    t.flash = Math.max(0, t.flash - dt)
    t.blend = Math.max(0, t.blend - dt / 0.75)
    const remaining = place(t) - t.offset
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
    t.offset = bounds(t.s, t.offset, trafficHalfWidth + 0.1)
    if (!axis(t.s).loop && Math.abs(next - t.s) > 0.001) {
      if (!t.next) {
        t.leaving = true
        continue
      }
      // Carry on along the chosen street; ease the car through the corner.
      const from = trafficPose(t)
      t.bx = from.x
      t.bz = from.z
      t.by = from.y
      t.bgrade = from.grade * t.direction
      t.byaw = from.yaw + (t.direction < 0 ? Math.PI : 0) + t.angle
      t.blend = 1
      t.direction = t.next.dir
      t.s = wrap(t.next.s + t.next.dir * 0.4)
      t.lane = Math.min(t.lane, laneCount(t.s) - 1)
      t.offset = place(t)
      t.sideSpeed = 0
      t.angle = 0
      t.next = undefined
      t.turn = 0
      t.signal = 0
      t.lastGap = 0
      t.cross = null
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
    const onRoad = !pos.offRoad && game.car.grounded && Math.abs(trafficPose(t).y - game.car.y) < 1.65
    t.lastGap = onRoad ? gap : 0
    if (!onRoad || direction !== t.direction || Math.abs(gap) > 12 || game.cooldown > 0 || t.stun) {
      t.cross = null
      continue
    }
    if (old > 0 && old < 12 && gap <= 0 && game.car.speed > t.speed + 1) t.cross = side
    if (gap < -4.5 && t.cross !== null) {
      const pair = game.lastPass
      const between = pair && game.elapsed - pair.time < 0.55 && pair.side * t.cross < 0
      const points = between ? 500 : Math.abs(t.cross) < 2.85 ? 250 : 100
      award(game.score, points)
      // A pass at arm's length, or at twice their speed, earns the horn.
      if (points > 100 || game.car.speed - t.speed > 24) honk(game, t, points === 500)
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
  const { car } = game
  // Flashing the headlights or sounding the horn asks the car ahead to move over.
  const asking = input.flash || input.horn
  if (asking && !game.asking) {
    if (input.flash) game.flashTime = game.elapsed
    let best = 85
    let chosen = null
    for (const t of game.traffic) {
      const p = road(t.s, t.offset)
      const dx = p.x - car.x, dz = p.z - car.z
      const along = dx * Math.sin(car.yaw) - dz * Math.cos(car.yaw)
      const side = Math.abs(dx * Math.cos(car.yaw) + dz * Math.sin(car.yaw))
      const same = Math.cos(p.yaw + (t.direction < 0 ? Math.PI : 0) - car.yaw) > 0.6
      if (same && along > 3 && along < best && side < 2.6 + along * 0.03 && Math.abs(p.y - car.y) < 3) {
        best = along
        chosen = t
      }
    }
    if (chosen) chosen.yield = 7
  }
  game.asking = Boolean(asking)
  game.horn = Boolean(input.horn)
  let scene = sceneFor(car)
  if (scene && Math.hypot(car.x - scene.origin.x, car.z - scene.origin.z) > 450) {
    releaseScene(car)
    scene = null
  }
  if (!scene) scene = createScene(car)
  streamCity(scene, game)
  syncObjects(scene, game)
  prepareTraffic(scene, game)
  let impact = null
  for (let i = 0; i < 2; i++) {
    const broken = breakMounts(scene, game, step)
    drive(car, input, game.aids)
    const collision = chassisImpact(scene, game)
    for (const hit of [broken, collision]) {
      if (hit && (!impact || hit.severity > impact.severity)) impact = hit
    }
  }
  transferImpulses(scene)
  recordDebris(scene, game)
  car.grade = Math.sin(car.pitch)
  game.distance += Math.abs(game.car.speed) * dt
  game.location = locate(game.car, game.location.s)
  game.cooldown -= dt
  const trafficHit = collide(game, scene.proxies)
  if (trafficHit && (!impact || trafficHit.severity > impact.severity)) impact = trafficHit
  for (const t of game.traffic) {
    if (t.stun > 0 && !t.struck) honk(game, t, true)
    t.struck = t.stun > 0
  }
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
