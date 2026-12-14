import { advanceTurn, predictTraffic, requestYield } from './synced-traffic.js'
import { collide, collideTransitFleet } from './collisions.js'
import { tripChassis } from './chassis.js'
import { hitWreckage, obstacleGap } from './wreckage.js'
import { hitFurniture } from './impacts.js'
import { hitRetaining } from './retaining.js'
import { hitEnclosures } from './enclosures.js'
import { createCar, drive, step, clamp, smooth, trafficHalfWidth, trafficHalfLength, playerHalfWidth } from './physics.js'
import { groundAt, blockAt } from './ground.js'
import { waterHeight, plunge, sink } from './splash.js'
import { road, laneCount, laneOffset, segmentAt, wrap, axis, chunks, delta, locate, nearest, highway, crossing, junctions, network, width, bounds, trafficPose, trafficTravel, junctionPath } from './road.js'
import { transitNear } from './transit.js'
import { scan, ahead, state, forbiddenEntry } from './signals.js'
import { patrol } from './police.js'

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
  // Use the fractional part so two cars of the same model drive differently.
  const pace = (randomValue * 8) % 1
  const t = {
    s, lane, direction,
    type: Math.floor(randomValue * 8),
    factor: 0.88 + 0.26 * pace,
    phase: randomValue * Math.PI * 2,
    headway: 1.55 - 0.45 * pace,
    angle: 0, spin: 0, sideSpeed: 0, stun: 0, signal: 0, signalTime: 0,
    wait: 4 + randomValue * 16, brake: false, lastGap: 0, cross: null,
    turn: 0, yield: 0, flash: 0, blend: 0, patience: 0
  }
  t.offset = place(t)
  t.speed = (highway(s) ? 24 : 10) * t.factor
  return t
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

// The continuous ring joins one-way motorway sections via short two-way
// connectors. Starting a reverse trip there would inevitably enter a
// one-way section backwards. Only the forward itinerary is continuous.
function legalDirection(s, direction) {
  return (direction > 0 || (!segmentAt(s).one && !axis(s).loop)) && !forbiddenEntry(s,direction)
}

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
      if (q.private || !legalDirection(q.s,dir) || other.size < 25) continue
      if (game.worksites?.closed(e.s,dir,55)) continue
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
  const p = trafficPose(t)
  game.honks = [...(game.honks || []).slice(-5), { time: game.elapsed, x: p.x, z: p.z, long, pitch: 0.88 + (t.type % 4) * 0.09 }]
}

function fleetLimit(density) {
  return Math.round(72 * density ** 1.65)
}

// Never introduce a fast car just behind a queue, or a stationary car
// immediately in front of someone approaching at motorway speed.
function fitInLane(traffic, t, spacing) {
  let minimumSpeedSquared = 0
  for (const other of traffic) {
    if (other.direction !== t.direction || other.lane !== t.lane) continue
    const gap = delta(other.s, t.s) * t.direction
    if (!Number.isFinite(gap)) continue
    if (Math.abs(gap) < spacing * 0.75) return false
    if (gap > 0) {
      const limit = Math.sqrt(other.speed ** 2 + 5 * Math.max(0, gap - 7))
      t.speed = Math.min(t.speed, limit)
    } else {
      minimumSpeedSquared = Math.max(minimumSpeedSquared, other.speed ** 2 - 5 * Math.max(0, -gap - 7))
    }
  }
  return t.speed ** 2 >= minimumSpeedSquared
}

function* spawnPoints(game, chunk, spacing) {
  const middle = (chunk.start + chunk.end) / 2
  for (const direction of [-1, 1]) {
    if (!legalDirection(middle, direction)) continue
    for (let lane = 0; lane < laneCount(middle); lane++) {
      let s = chunk.start + random(game) * spacing
      while (s < chunk.end) {
        if (lane < laneCount(s) && !segmentAt(s).private && legalDirection(s, direction)) {
          yield vehicle(s, lane, direction, random(game))
        }
        s += spacing * (0.85 + random(game) * 0.3)
      }
    }
  }
}

// Initial traffic is seeded before the local feed arrives. Clear only
// parked-in-time spawn positions. Once a driver is moving, let it leave
// the zone at the reduced speed instead of popping it out of existence.
export function setWorksites(game,sites) {
  game.worksites=sites
  if(game.sharedTraffic||game.elapsed!==0||!sites?.closures)return false
  const clear=game.traffic.filter(t=>!sites.closed(t.s,t.direction,25))
  if(clear.length===game.traffic.length)return false
  game.traffic=clear
  populate(game,true)
  game.planning=0
  return true
}

// Apply a menu change even when the player hasn't moved far enough to
// stream in new streets. Keep the nearest cars and their current manoeuvres.
export function setTrafficDensity(game, density) {
  if (game.sharedTraffic || density === game.density) return
  const decreasing = density < game.density
  game.density = density
  if (decreasing) {
    const distance = t => {
      const p = trafficPose(t)
      return Math.hypot(p.x - game.car.x, p.z - game.car.z)
    }
    const closest = [...game.traffic].sort((a, b) => distance(a) - distance(b))
    const keep = new Set(closest.slice(0, fleetLimit(density)))
    game.traffic = game.traffic.filter(t => keep.has(t))
  } else {
    populate(game, true)
  }
  game.planning = 0
}

// Fill each lane independently. Give the player's road first pick, then
// distribute the remaining cars across the surrounding neighbourhood.
export function populate(game, initial, drivers) {
  const { car, traffic } = game
  const density = game.density ?? 1
  if (!density) return
  scan(car.x, car.z, 650)
  const limit = fleetLimit(density)
  const occupied = traffic.map(trafficPose)
  let local = occupied.filter(p => Math.hypot(p.x - car.x, p.z - car.z) < 585).length
  if (local >= limit) return

  const location = game.location ?? nearest(car.x, car.z, -1, 22, -1, car.y)
  const current = location && axis(location.s)
  const candidates = []
  for (const chunk of chunks) {
    const distance = Math.hypot(chunk.x - car.x, chunk.z - car.z)
    if (distance > 570 || (!initial && distance < 310)) continue
    const priority = axis(chunk.start) === current ? -1 : distance * (0.3 + random(game))
    candidates.push({ chunk, priority })
  }
  candidates.sort((a, b) => a.priority - b.priority)
  for (const { chunk } of candidates) {
    const q = segmentAt((chunk.start + chunk.end) / 2)
    const spacing = (q.fast ? 112 : q.major ? 86 : 175) / density ** 1.75
    for (const t of spawnPoints(game, chunk, spacing)) {
      if (local >= limit) return
      const p = trafficPose(t)
      const distance = Math.hypot(p.x - car.x, p.z - car.z)
      if (distance > 545 || distance < (initial ? 42 : 375)) continue
      if (drivers?.some(d => Math.hypot(p.x - d.car.x, p.z - d.car.z) < (d.initial ? 42 : 375))) continue
      if (game.worksites?.closed(t.s,t.direction,25)) continue
      if (!fitInLane(traffic, t, spacing) || crossing(p.x, p.z, t.s, 1)) continue
      if (occupied.some(o => Math.abs(o.y - p.y) < 2.5 && Math.hypot(o.x - p.x, o.z - p.z) < 6)) continue
      traffic.push(t)
      occupied.push(p)
      local++
    }
  }
}

export function createGame(record, aids, start = 0, reverse = false) {
  const heading = reverse && !segmentAt(start).one ? -1 : 1
  const pose = road(start, laneOffset(start, 1, heading))
  if (heading < 0) pose.yaw += Math.PI
  const game = {
    car: Object.assign(createCar(), pose),
    location: locate(pose, start),
    score: newScore(record),
    traffic: [], broken: new Map(), splash: null,
    cooldown: 0, impact: null, seed: 78213, planning: 0, elapsed: 0, distance: 0, aids,
    lastPass: null, streaming: false, refresh: 0, density: aids.density ?? 1, honks: [], flashTime: -9
  }
  scan(pose.x,pose.z,100)
  for (const [gap, lane, direction, paint] of heading < 0 || game.density < 0.2 ? [] : [[24, 0, 1, 0.16], [68, 1, 1, 0.08], [39, 0, -1, 0.78]]) {
    const s = wrap(start + gap)
    if (!legalDirection(s,direction) || lane >= laneCount(s) || delta(s, start) < gap - 1) continue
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
  const available = Array.from({ length: laneCount(s) }, (_, i) => laneOffset(s,i,direction))
  const lane = available.find(x => game.traffic.every(t => {
    return Math.abs(delta(t.s, s)) > 12 || Math.abs(t.offset - x) > 2
  }))
  game.car = Object.assign(createCar(), road(s, lane ?? 0))
  if (direction < 0) game.car.yaw += Math.PI
  game.location = locate(game.car, s)
  game.splash = null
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

// Small, uncorrelated changes in throttle over several seconds. The phase
// belongs to the driver, so rewinding or changing frame rate keeps the pace.
function cruiseSpeed(t, q, time) {
  const limit = q.fast ? 28 : q.major ? 13.5 : 10.5
  const slow = Math.sin(time * (0.23 + 0.1 * t.factor) + t.phase)
  const quick = Math.sin(time * 0.67 + 3 * t.phase)
  const laneBias = q.fast ? 0.06 * (laneCount(t.s) - 1 - 2 * t.lane) : 0
  return limit * (t.factor + laneBias + 0.05 * slow + 0.018 * quick)
}

// Leave space for a comfortable stop even when closing on a distant queue.
// Near the leader, match its speed and gently recover the preferred headway.
function followingSpeed(t, gap, leader) {
  const room = gap - 2 * trafficHalfLength - 2.4
  const error = room - t.headway * t.speed
  const braking = Math.sqrt(leader ** 2 + 5.2 * Math.max(0, room - 0.55 * t.speed))
  const matching = leader + error * 0.35
  return Math.max(0, Math.min(braking, matching))
}

// On some one-way hairpins the inside lane doubles back within a car
// length. Form one queue on the wider outside line until the apex is clear.
function hairpin(t, q, count) {
  if (!q.one || q.fast || count < 2) return
  const approach = segmentAt(t.s - 9).yaw
  const exit = segmentAt(t.s + 48).yaw
  if (Math.cos(exit - approach) > -0.5) return
  // Use the local bend to disambiguate turns of nearly 180 degrees.
  let heading = approach
  for (let d = 0; d <= 48; d += 8) {
    const section = segmentAt(t.s + d)
    const bend = turnOf(section.yaw, heading)
    if (Math.abs(bend) > 1.65) {
      return { lane: bend < 0 ? count - 1 : 0, distance: delta(section.s, t.s) }
    }
    heading = section.yaw
  }
}

// Sample the road ahead in metres, not in segment counts (survey points
// can be centimetres or tens of metres apart). A short chord filters noisy
// headings. v² = a*r limits cornering force; v² + 2*a*d starts braking
// before the bend, including on the approach to a motorway slip road.
function bendSpeed(t, q, desired) {
  const speed = Math.max(0, t.speed)
  const stride = q.fast ? 11 : 6
  const reach = Math.min(195, 16 + speed * .55 + speed * speed / 5.2)
  let a = road(t.s), heading = q.yaw
  for (let d=0; d<reach; d+=stride) {
    const b = road(t.s + (d + stride) * t.direction)
    const dx = (b.x-a.x) * t.direction, dz = (b.z-a.z) * t.direction
    const length = Math.hypot(dx,dz)
    if (length < .5) break
    const yaw = Math.atan2(dx,-dz)
    const turn = Math.abs(turnOf(yaw,heading))
    if (turn > .02) {
      const curve = Math.max(3.6 ** 2, 2.6 * length / turn)
      desired = Math.min(desired, Math.sqrt(curve + 5.2 * Math.max(0,d-speed*.55)))
    }
    if (length < stride*.65) break
    heading = yaw
    a = b
  }
  return desired
}

// Sample at planning cadence, once for each active neighbourhood. The
// solver reuses these exact bodies between ticks, including tram gangways.
function nearbyTransit(drivers, elapsed) {
  const bodies = [], seen = new Set(), centres = []
  const now = performance.now()
  for (const {car} of drivers) {
    if (centres.some(p => Math.hypot(car.x-p.x,car.z-p.z)<100)) continue
    centres.push(car)
    for (const p of transitNear(car, elapsed, 920, now, false)) {
      if (p.kind === 'boat') continue
      const key = p.kind + '/' + p.x + '/' + p.y + '/' + p.z
      if (seen.has(key)) continue
      seen.add(key)
      bodies.push(p)
    }
  }
  return bodies
}

// Compare arrival windows at the intersection of two oriented paths. A
// tram has priority until its tail clears the lane. A bus in our lane is
// a moving leader with its full length, including when stopped at a stop.
function yieldToTransit(t, self, bodies, desired, laneShift) {
  let clear = true
  const speed = Math.max(0,t.speed)
  const reach = Math.min(205, 24 + speed * 1.4 + speed ** 2 / 4.8)
  for (const p of bodies) {
    const dx = p.x-self.x, dz = p.z-self.z
    if (Math.abs(dx)>reach+100 || Math.abs(dz)>reach+100) continue
    const along = dx*self.hx + dz*self.hz
    const side = dz*self.hx - dx*self.hz
    const sin = Math.sin(p.yaw), cos = Math.cos(p.yaw)
    const forward = sin*self.hx - cos*self.hz
    const cross = -cos*self.hx - sin*self.hz
    const width = p.halfWidth, length = p.halfLength * Math.cos(p.pitch)
    let room, lead = 0
    if (Math.abs(cross) < .24) {
      const span = trafficHalfWidth + width + Math.abs(cross)*length + .18
      const surface = road(t.s + along*t.direction).y
      if (Math.abs(surface-p.y)>2.1) continue
      if (Math.abs(side-laneShift)<span && along > -length-10-Math.max(0,p.speed-speed)*2 &&
          along < length+12+Math.max(0,speed-p.speed)*2) clear = false
      if (along <= 0 || along>reach || Math.abs(side)>span) continue
      lead = Math.max(0,p.speed*forward)
      room = along - trafficHalfLength - length
    } else {
      const theirs = -side/cross, ours = along + theirs*forward
      if (ours<0 || ours>reach) continue
      // Extend each vehicle's occupied interval by the other's projected
      // width. At an oblique crossing the conflict zone is longer.
      const theirSpan = length + (trafficHalfWidth+width*Math.abs(forward)+.25)/Math.abs(cross)
      const ourSpan = trafficHalfLength + (width+trafficHalfWidth*Math.abs(forward)+.25)/Math.abs(cross)
      if (theirs < -theirSpan || theirs > theirSpan+p.speed*6) continue
      const surface = road(t.s + ours*t.direction).y
      if (Math.abs(surface-(p.y+theirs*Math.tan(p.pitch)))>2.1) continue
      room = ours - ourSpan
      const arriving = (theirs-theirSpan)/Math.max(p.speed,.01)
      const leaving = (theirs+theirSpan)/Math.max(p.speed,.01)
      const margin = p.kind==='bus' ? .75 : 1.25
      if (arriving > (ours+ourSpan)/Math.max(speed,2.5)+margin ||
          leaving+margin < room/Math.max(speed,4)) continue
      // Once committed, clear the tracks instead of stopping on them.
      if (room<-.2 && speed>1 && arriving>0) continue
      clear = false
    }
    const limit = Math.sqrt(lead ** 2 + 5 * Math.max(0,room-2.2-.55*speed))
    desired = Math.min(desired,limit)
    if (room < 1.1 + (speed ** 2-lead ** 2)/9) t.emergency = true
  }
  return { desired, clear }
}

export function planTraffic(game, drivers = [game], transit = nearbyTransit(drivers,game.elapsed)) {
  const { traffic } = game
  game.transitTraffic = transit
  game.transitAt = game.elapsed
  // Every vehicle looks at what is really in front of its bonnet, whatever
  // street the other one follows: this is what keeps junctions and merges clean.
  const poses = traffic.map(t => {
    const p = trafficPose(t)
    const yaw = p.yaw + (t.direction < 0 ? Math.PI : 0)
    return { x: p.x, z: p.z, y: p.y, hx: Math.sin(yaw), hz: -Math.cos(yaw), speed: t.speed }
  })
  for (const { car, location } of drivers) {
    scan(car.x, car.z)
    const moving = Math.hypot(car.speed, car.lateral ?? 0)
    const course = car.yaw + (car.speed < 0 ? Math.PI : 0) + Math.atan2(car.lateral ?? 0, Math.abs(car.speed) + 0.5)
    poses.push({ x: car.x, z: car.z, y: car.y ?? road(location.s).y, hx: Math.sin(course), hz: -Math.cos(course), speed: moving })
  }
  // Large fleets span multiple districts. All following, merge and
  // junction checks look less than 160 m ahead, even after an impact.
  const cells = new Map()
  const key = p => Math.floor(p.x / 160) * 10000 + Math.floor(p.z / 160)
  const all = poses.map((_,i) => i)
  if (traffic.length > 80) {
    for (const i of all) {
      const centre = key(poses[i])
      for (let dx=-1; dx<=1; dx++) for (let dz=-1; dz<=1; dz++) {
        const cell = centre + dx * 10000 + dz
        if (!cells.has(cell)) cells.set(cell, [])
        cells.get(cell).push(i)
      }
    }
  }
  for (let index = 0; index < traffic.length; index++) {
    const nearby = cells.size ? cells.get(key(poses[index])) : all
    const t = traffic[index]
    const q = segmentAt(t.s)
    let desired = bendSpeed(t, q, cruiseSpeed(t, q, game.elapsed))
    if (game.worksites) desired=game.worksites.speed(t.s,t.direction,desired)
    t.emergency = false
    let clear = t.wait <= 0 && !t.signal && !t.stun
    const count = Math.min(laneCount(t.s), laneCount(t.s + t.direction * 55))
    const tight = hairpin(t, q, count)
    if (tight && tight.distance > -3) {
      const braking = Math.max(0, tight.distance - 6 - t.speed * 0.6)
      desired = Math.min(desired, Math.sqrt(2.8 ** 2 + 5 * braking))
      if (!t.join && !t.stun && tight.distance > 3 && tight.distance <= 6) {
        const s = t.s + 2 * tight.distance
        beginCurve(t, s, t.direction, tight.lane, tight.distance)
      }
    }
    if (tight || t.lane >= count) {
      const target = tight?.lane ?? count - 1
      if (target !== t.lane) {
        t.signal = Math.sign(target - t.lane)
        t.lane = target
        t.signalTime = 0
      }
      clear = false
    }
    if (count < 2) clear = false
    // Flashed from behind: move over to the right when there is a lane, else hug the kerb.
    const giving = t.yield > 0 && count > 1 && !t.signal && !t.stun && !tight
    // Keep right unless catching a slower car. Don't weave between lanes
    // just because the previous manoeuvre's cooldown has elapsed.
    let nextLane = t.lane + 1
    if (clear && t.lane > 0) {
      for (const j of nearby) {
        if (j >= traffic.length) break
        const other = traffic[j]
        if (other === t || other.direction !== t.direction || other.lane !== t.lane || other.speed + 2 >= desired) continue
        const d = delta(other.s,t.s) * t.direction
        if (d > 0 && d < 14 + 2.3 * t.speed) {
          nextLane = t.lane - 1
          break
        }
      }
    }
    if (nextLane >= count) clear = false
    if (giving) {
      nextLane = t.lane + 1 < count ? t.lane + 1 : t.lane - 1
      clear = true
    }
    // Fallen trees and rails are shared with collision and rendering.
    // Brake first, then consider a free adjacent lane through the same
    // blind-spot checks as an overtake (including the human drivers).
    let debris = Infinity
    if (game.broken?.size) {
      const range = 12 + t.speed * 1.5 + t.speed ** 2 / 6
      debris = obstacleGap(game, trafficPose(t), t.direction, range)
      if (debris < Infinity) {
        desired = Math.min(desired, Math.sqrt(5 * Math.max(0, debris-2.5)))
        if (debris < 2 + t.speed ** 2 / 9) t.emergency = true
        clear = false
        if (!t.signal && !t.stun && count > 1) {
          for (const lane of [t.lane+1,t.lane-1]) {
            if (lane < 0 || lane >= count) continue
            const alternative = road(t.s, laneOffset(t.s,lane,t.direction))
            if (obstacleGap(game,alternative,t.direction,range) !== Infinity) continue
            nextLane = lane
            clear = true
            break
          }
        }
      }
      if (clear && debris === Infinity) {
        const alternative = road(t.s, laneOffset(t.s,nextLane,t.direction))
        if (obstacleGap(game,alternative,t.direction,range) !== Infinity) clear = false
      }
    }
    let gap = Infinity
    let leader = 0
    for (const j of nearby) {
      if (j >= traffic.length) break
      const other = traffic[j]
      if (other === t) continue
      if (t.direction !== other.direction) continue
      const d = delta(other.s, t.s) * t.direction
      if (clear && (other.lane === nextLane || Math.abs(other.offset - laneOffset(t.s,nextLane,t.direction)) < 2)) {
        const closing = d > 0 ? t.speed-other.speed : other.speed-t.speed
        if (Math.abs(d) < (giving ? 13 : 24) + 2.4 * Math.max(0,closing)) clear = false
      }
      if (d > 0 && d < gap && (tight || other.lane === t.lane || Math.abs(other.offset - t.offset) < 2)) {
        gap = d
        leader = other.speed
      }
    }
    for (const { car, location } of drivers) {
      if (!location) continue
      const playerGap = delta(location.s, t.s) * t.direction
      const speed = car.speed * t.direction * Math.cos(car.yaw - location.yaw)
      if (!giving && Math.abs(playerGap) <= 27) clear = false
      if (clear && Math.abs(location.offset-laneOffset(t.s,nextLane,t.direction)) < 2.1 &&
          Math.abs(playerGap) < 14 + 2.4 * Math.max(0,(t.speed-speed)*Math.sign(playerGap))) clear = false
      if (playerGap > 0 && playerGap < gap && Math.abs(location.offset - t.offset) < 2.1) {
        gap = playerGap
        leader = Math.max(0,speed)
      }
    }
    if (transit.length) {
      const shift = clear ? (laneOffset(t.s,nextLane,t.direction)-t.offset)*t.direction : 0
      const priority = yieldToTransit(t, poses[index], transit, desired, shift)
      desired = priority.desired
      if (!priority.clear) clear = false
    }
    if (clear && !t.join) {
      t.signal = nextLane - t.lane
      t.signalTime = debris < Infinity ? .7 : 0
      t.lane = nextLane
      if (giving) t.yield = 0
    }
    if (t.yield > 0 && count < 2) desired *= 0.72
    if (t.wait <= 0) t.wait = 7 + random(game) * 13
    if (gap < 6 + Math.max(0, t.speed ** 2 - leader ** 2) / 9) t.emergency = true
    if (gap < Infinity) desired = Math.min(desired, followingSpeed(t, gap, leader))

    const self = poses[index]
    const reach = 9 + t.speed * 2
    let blocked = false
    for (const j of nearby) {
      if (j === index) continue
      const other = poses[j]
      const dx = other.x - self.x, dz = other.z - self.z
      if (Math.abs(dx) > 62 || Math.abs(dz) > 62 || Math.abs(other.y - self.y) > 2.4) continue
      const along = dx * self.hx + dz * self.hz
      if (along < 1.2 || along > reach) continue
      const side = Math.abs(dz * self.hx - dx * self.hz)
      const facing = other.hx * self.hx + other.hz * self.hz
      const player = j >= traffic.length
      // A car crossing the path is as wide as it is long; oncoming cars in their own lane are not in the way.
      if (side > 1.2 + (1 - Math.abs(facing)) * 1.7 || (facing < -0.6 && side > 0.85)) continue
      const room = along - 4.9
      const lead = Math.max(0, other.speed * facing)
      const allowed = Math.max(0, lead + (room - 2.2 - t.speed * 0.55) * 0.85)
      if (allowed < desired) {
        // Two cars waiting on each other: the older one in the list goes first.
        if (!player && t.patience > 2.5 && index < j) continue
        if (room < 1 + Math.max(0,t.speed ** 2 - lead ** 2) / 9) t.emergency = true
        desired = allowed
        blocked = allowed < 0.6
      }
      if (player && !t.stun) {
        const wrongWay = facing < -0.6 && other.speed > 5 && along < 45
        if (wrongWay) t.flash = 0.7
        if (wrongWay || (room < 5.5 && t.speed - lead > 3.5) || (t.patience > 3.2 && other.speed < 1)) honk(game, t, true)
      }
    }
    const waited = t.patience
    t.patience = blocked && t.speed < 0.4 ? t.patience + 0.1 : 0

    // Lights, stop and give-way signs on the way.
    const rule = ahead(t.s, t.direction, Math.max(16 + t.speed * 3.2, 12 + t.speed * t.speed / 4.8), game.broken)
    if (rule?.rule.name !== t.approach) {
      t.approach = rule?.rule.name
      t.halt = 0
      t.served = undefined
    }
    t.stopLine = undefined
    if (rule) {
      const { kind, name } = rule.rule
      const distance = rule.gap
      let stop = false
      if (kind === 'traffic_signals') {
        const colour = state(rule.rule, game.elapsed)
        // Commit to clearing the crossing when the light turns amber
        // inside our braking distance. Never stop beyond the line.
        const canStop = distance > .35*t.speed + t.speed**2/9
        stop = distance >= 0 && (colour === 2 || (colour === 1 && canStop))
      } else if (kind === 'stop') {
        stop = t.served !== name
        // Count only consecutive stationary ticks at this particular sign.
        if (stop && distance < 2.6 && Math.abs(t.speed) < .05) {
          t.halt = (t.halt ?? 0) + 1
          if (t.halt >= 10) t.served = name
        } else t.halt = 0
      } else desired = Math.min(desired, 4.5 + Math.max(0, distance) * 0.45)
      if (stop) {
        if (distance >= 0) t.stopLine = wrap(rule.rule.s - t.direction * rule.rule.hold)
        if (distance < 1 + t.speed ** 2 / 10) t.emergency = true
        desired = Math.min(desired, Math.sqrt(4.8 * Math.max(0,distance-1.6)))
      }
    }

    // Choose the next street before the end of this one, indicate and slow for the turn.
    const route = axis(t.s)
    if (!route.loop) {
      const left = t.direction > 0 ? route.end - t.s : t.s - route.start
      if (left < Math.max(60, 16 + t.speed ** 2 / 5) && t.next === undefined) {
        t.next = exits(game, t)
      }
      if (t.next && Math.abs(t.next.turn) > .45) {
        if (left < Math.max(14, t.speed*3)) t.turn = Math.sign(t.next.turn)
        const corner = clamp(6.5 / Math.abs(t.next.turn), 4, 10)
        desired = Math.min(desired, Math.sqrt(corner ** 2 + 5 * Math.max(0,left-t.speed*.55-8)))
      }
      if (t.next === null && left < 26) desired = Math.min(desired, 3 + left * 0.3)
      // Merging: measure along the street about to be joined, and fall in behind
      // whoever is already there or will reach the entry first.
      if (t.next && left < 45) {
        const into = axis(t.next.s).id
        for (const j of nearby) {
          if (j >= traffic.length) break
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
          desired = Math.min(desired, followingSpeed(t, d, other.speed))
        }
      }
    }

    // Junction without lights: give way to the main road, else to the right.
    let node = null
    for (const n of route.nodes) {
      const d = (n.s - t.s) * t.direction
      if (d > 4 && d < 36 && (!node || d < node.d)) node = { d, at: junctions.get(n.key)[0] }
    }
    // A control on the far side of the next junction must not cancel
    // priority here. A STOP also implies yielding after the full stop.
    const control = node && rule && rule.gap <= node.d + 1 && node.d - rule.gap < 26 ? rule : null
    if (node && control?.rule.kind !== 'traffic_signals') {
      const eta = node.d / Math.max(t.speed, 4)
      for (const j of nearby) {
        if (j === index) continue
        const other = poses[j]
        const ox = node.at.x - other.x, oz = node.at.z - other.z
        const reach = Math.hypot(ox, oz)
        if (reach > Math.max(32,other.speed*3.4) || reach < 0.5 || Math.abs(other.y - node.at.y) > 2.5) continue
        if ((ox * other.hx + oz * other.hz) / reach < 0.55) continue
        if (Math.abs(other.hx * self.hx + other.hz * self.hz) > 0.8) continue
        const arrival = reach / Math.max(other.speed, 2.5)
        if (Math.abs(arrival - eta) > 2.7 && !(control && arrival < 3.2)) continue
        const otherStreet = traffic[j] ?? drivers[j - traffic.length].location
        if (!otherStreet) continue
        const theirs = segmentAt(otherStreet.s).major
        const right = (other.x - self.x) * -self.hz + (other.z - self.z) * self.hx > 0
        const giveWay = control || (theirs !== q.major ? theirs : right)
        if (!giveWay || (t.patience > 2.5 && index < j && other.speed < .6)) continue
        const room = control ? Math.min(node.d - 6,control.gap - 1.6) : node.d - 8
        if (room < t.speed**2/9) t.emergency = true
        desired = Math.min(desired, Math.sqrt(5 * Math.max(0, room)))
        if (t.speed < 0.4) blocked = true
      }
      if (blocked && t.speed < 0.4 && !t.patience) t.patience = waited + 0.1
    }
    t.desired = desired
  }
}

function beginTurn(t) {
  const route = axis(t.s)
  const left = t.direction > 0 ? route.end - t.s : t.s - route.start
  const span = 6 + Math.max(Math.abs(t.offset), Math.abs(laneOffset(t.next.s, t.lane, t.next.dir)))
  if (left > span || left < 0.1) return
  const s = wrap(t.next.s + left * t.next.dir)
  if (Math.abs(delta(s, t.next.s)) < left - 0.01) return
  beginCurve(t, s, t.next.dir, t.lane, left)
}

function beginCurve(t, s, direction, lane, span) {
  const offset = place({ s, lane, direction })
  const entry = { s: t.s, offset: t.offset, dir: t.direction }
  const exit = { s, offset, dir: direction }
  t.join = junctionPath(entry, exit, span)
  t.signal = 0
  t.sideSpeed = 0
}

function steerInLane(t, dt) {
  if (t.signal) t.signalTime += dt
  const waiting = t.signal && t.signalTime < 1.25
  const remaining = place(t) - t.offset
  if (!waiting && Math.abs(remaining) < 0.06 && Math.abs(t.sideSpeed) < 0.13) t.signal = 0

  // Ease in after signalling, then reduce steering before reaching the
  // lane centre. Limit lateral acceleration as well as lateral speed.
  const progress = t.signal ? clamp((t.signalTime - 1.25) / 0.85, 0, 1) : 1
  const ease = progress ** 2 * (3 - 2 * progress)
  const limit = Math.min(1.65, Math.abs(t.speed) * 0.25)
  let target = 0
  if (!t.stun && limit > 0) {
    target = ease * limit * Math.tanh(1.9 * remaining / limit)
  }
  const correction = (target - t.sideSpeed) * (t.stun ? 1.7 : 6)
  const acceleration = t.stun ? 7 : 1.95
  t.sideSpeed += clamp(correction, -acceleration, acceleration) * dt
  t.offset += t.sideSpeed * dt
}

export function moveTraffic(game, dt) {
  for (const t of game.traffic) {
    t.wait -= dt
    t.stun = Math.max(0, t.stun - dt)
    t.yield = Math.max(0, t.yield - dt)
    t.flash = Math.max(0, t.flash - dt)
    if (t.next && !t.join && !t.stun) beginTurn(t)
    if (!t.join) steerInLane(t, dt)
    t.spin *= Math.exp(-1.9 * dt)
    const yaw = Math.atan2(t.sideSpeed * t.direction, Math.max(t.speed, 4))
    const turn = turnOf(yaw,t.angle)
    t.angle += (t.spin + clamp(turn * (t.stun ? .35 : 7), -1.7, 1.7)) * dt
    // Limit jerk during normal driving. Emergency braking and direct
    // impulses must remain immediate, even between planning ticks.
    const desired = t.stun ? 0 : t.desired
    const demand = clamp((desired - t.speed) * 2.4, -5, 2.5)
    const accel = t.accel ?? 0
    t.accel = t.stun || t.emergency && desired < t.speed ?
      clamp((desired - t.speed) * 4, -9, 2.6) :
      accel + clamp(demand - accel, -6 * dt, 5 * dt)
    t.brake = t.accel < -.55 || (desired < .1 && t.speed < .4)
    t.speed += t.accel * dt
    if ((!t.stun && t.speed < 0) || (desired < .05 && Math.abs(t.speed) < .035)) {
      t.speed = 0
      t.accel = 0
    }
    const travel = trafficTravel(t, dt)
    let next = t.s + t.direction * travel
    // Final guard for a newly spawned vehicle too near a red light or
    // STOP to brake in time. A crash can still push it across the line.
    if (!t.stun && t.stopLine !== undefined) {
      const remaining = delta(t.stopLine,t.s) * t.direction
      if (remaining >= -1e-6 && remaining < travel) {
        next = t.stopLine
        t.speed = t.accel = 0
        t.brake = true
      }
    }
    t.s = wrap(next)
    advanceTurn(t, dt)
    t.offset = bounds(t.s, t.offset, trafficHalfWidth + 0.1)
    if (!axis(t.s).loop && Math.abs(next - t.s) > 0.001) {
      if (!t.next) {
        t.leaving = true
        continue
      }
      // Preserve the fraction of this step already on the outgoing street.
      const over = Math.abs(next - t.s)
      if (!t.join) {
        const from = trafficPose(t)
        t.bx = from.x
        t.bz = from.z
        t.by = from.y
        t.bgrade = from.grade * t.direction
        t.byaw = from.yaw + (t.direction < 0 ? Math.PI : 0) + t.angle
      }
      t.blend = 1
      t.direction = t.next.dir
      t.s = wrap(t.next.s + t.next.dir * over)
      t.lane = Math.min(t.lane, laneCount(t.s) - 1)
      t.offset = t.join?.exit.offset ?? place(t)
      t.sideSpeed = 0
      t.angle = 0
      t.next = undefined
      if (!t.join) t.turn = 0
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
    t.lastGap = gap
    if (direction !== t.direction || Math.abs(gap) > 12 || game.cooldown > 0 || t.stun) {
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

// Ground under the four wheels: the height the body rides at, the slope
// along the car, the bank across it, and how much of it is kerb or earth.
const reach = 1.03, half = 0.69
function underWheels(car) {
  const sin = Math.sin(car.yaw), cos = Math.cos(car.yaw)
  let front = 0, rear = 0, left = 0, right = 0, paved = 0, soft = 0
  let lowTyre = Infinity
  for (let i = 0; i < 4; i++) {
    const u = i < 2 ? reach : -reach, v = i % 2 ? half : -half
    const x=car.x + sin * u + cos * v, z=car.z - cos * u + sin * v
    const g = groundAt(x, z, car.y)
    // At a quay the terrain mesh ends at the surveyed shoreline. The
    // interpolated ground under the river must not support airborne tyres.
    const water=g.land ? waterHeight(x,z) : undefined
    const y=water===undefined ? g.y : water-.45
    // At an oblique drop the low wheel can touch the river well before
    // the centre of the body. Project only wheels over the water, using
    // the same pitch, roll and droop as the rendered suspension.
    if (water!==undefined) {
      const pitch = car.pitch ?? 0, roll = car.roll ?? 0
      const height = car.y + u*Math.sin(pitch) +
        Math.cos(pitch)*(v*Math.sin(roll) + car.wheels[i].travel*Math.cos(roll))
      lowTyre = Math.min(lowTyre, height)
    }
    car.wheels[i].groundY = y
    car.wheels[i].soft = g.land ? 1 : 0
    if (i < 2) front += y / 2
    else rear += y / 2
    if (i % 2) right += y / 2
    else left += y / 2
    if (g.walk) paved += 0.25
    if (g.land) soft += 0.25
  }
  if(soft===1){
    const level=waterHeight(car.x,car.z)
    if(level!==undefined && groundAt(car.x,car.z,car.y).land)
      return {y:level-.45,slope:0,bank:0,paved,soft,level,lowTyre}
  }
  return { y: (front + rear) / 2, slope: (front - rear) / (2 * reach), bank: (right - left) / (2 * half), paved, soft }
}

// During a rollover the contacting roof or wing can be well outside the
// wheel probes. Resolve it against the same street level as the driver.
function hullGround(x,z,level) {
  const g=groundAt(x,z,level)
  if (g.land) {
    const water=waterHeight(x,z)
    if (water!==undefined) return water-.45
  }
  return g.y
}

const limits = [-5750, 7190, -5750, 7670]

// Whatever really stops a car: walls, a bank too high to climb, the edge of
// the map. Kerbs and pavements are driven over, not hit.
function obstacles(game, px, pz) {
  const { car } = game
  const sin = Math.sin(car.yaw), cos = Math.cos(car.yaw)
  let vx = sin * car.speed + cos * car.lateral, vz = -cos * car.speed + sin * car.lateral
  let worst = 0, side = 1
  function strike(nx, nz, arm, bounce, fraction = 1) {
    const closing = -(vx * nx + vz * nz) * fraction
    if (closing <= 0) return
    vx += nx * closing * (1 + bounce)
    vz += nz * closing * (1 + bounce)
    const slide = vz * nx - vx * nz
    vx += nz * slide * 0.1 * fraction
    vz -= nx * slide * 0.1 * fraction
    const across = nx * cos + nz * sin
    car.yawRate = clamp(car.yawRate - arm * across * closing * 0.13, -5, 5)
    if (closing > worst) {
      worst = closing
      side = across < 0 ? 1 : -1
    }
  }
  // No wall stands on a carriageway: there the body only meets what is
  // right at the kerb, and nothing at all between rails or in a tunnel.
  const here = groundAt(car.x, car.z, car.y)
  const lane = here.q && !here.walk ? here.q : null
  hitWreckage(game, vx, vz, strike)
  if (!lane?.tunnel) {
    const hit = hitFurniture(game, vx, vz, strike)
    if (hit.worst > worst) {
      worst = hit.worst
      side = hit.side
    }
    hitEnclosures(car, strike)
    hitRetaining(car, strike)
  }
  const girth = lane ? 0.5 : playerHalfWidth * 0.94
  if (!(lane && (lane.tunnel || lane.bridge || lane.fast))) for (const arm of [1.12, 0, -1.12]) {
    const wall = blockAt(car.x + sin * arm, car.z - cos * arm, car.y, girth)
    if (!wall) continue
    car.x += wall.nx * wall.depth
    car.z += wall.nz * wall.depth
    strike(wall.nx, wall.nz, arm, 0.12)
  }
  let bx = 0, bz = 0
  if (Math.abs(car.speed) + Math.abs(car.lateral) > 0.05) for (let i = 0; i < 4; i++) {
    const u = i < 2 ? 1.5 : -1.5, v = i % 2 ? 0.75 : -0.75
    const ox = sin * u + cos * v, oz = -cos * u + sin * v
    const x = car.x + ox, z = car.z + oz
    const outside = x < limits[0] || x > limits[1] || z < limits[2] || z > limits[3]
    // Open ground that stands too high to climb; a street never is.
    const ahead = !outside && groundAt(x, z, car.y)
    if (outside || (ahead.land && ahead.y > car.y + 0.48 && waterHeight(x,z)===undefined)) {
      bx += ox
      bz += oz
    }
  }
  if (bx || bz) {
    // Give back only the part of the move that went into the bank, so the
    // car slides along it instead of sticking.
    const n = Math.hypot(bx, bz)
    const into = Math.max(0, ((car.x - px) * bx + (car.z - pz) * bz) / n) + 0.004
    car.x -= bx / n * into
    car.z -= bz / n * into
    strike(-bx / n, -bz / n, (bx * sin - bz * cos) / n, 0.08)
  }
  car.speed = vx * sin - vz * cos
  car.lateral = vx * cos + vz * sin
  if (worst < 0.6) return null
  return { x: car.x, y: car.y, z: car.z, yaw: car.yaw, grade: 0, side, forward: car.speed, wall: true, severity: worst * 1.1, time: game.elapsed }
}

export function askToPass(traffic, car, level = car.y) {
  let best = 85
  let chosen = null
  for (const t of traffic) {
    const p = trafficPose(t)
    const dx = p.x - car.x, dz = p.z - car.z
    const along = dx * Math.sin(car.yaw) - dz * Math.cos(car.yaw)
    const side = Math.abs(dx * Math.cos(car.yaw) + dz * Math.sin(car.yaw))
    const same = Math.cos(p.yaw + (t.direction < 0 ? Math.PI : 0) - car.yaw) > 0.6
    if (same && along > 3 && along < best && side < 2.6 + along * 0.03 && Math.abs(p.y - level) < 3) {
      best = along
      chosen = t
    }
  }
  if (chosen) chosen.yield = 7
}

function simulate(game, input, dt) {
  game.elapsed += dt
  if (game.sharedTraffic) {
    predictTraffic(game, dt)
  } else {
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
    collideTransitFleet(game)
  }
  if(game.splash){
    if(sink(game,dt))recover(game)
    return
  }
  const { car } = game
  // Flashing the headlights or sounding the horn asks the car ahead to move over.
  const asking = input.flash || input.horn
  if (asking && !game.asking) {
    if (input.flash) game.flashTime = game.elapsed
    if (game.sharedTraffic) requestYield(game)
    else askToPass(game.traffic, car, road(game.location.s).y)
  }
  game.asking = Boolean(asking)
  game.horn = Boolean(input.horn)
  // Slope under the car, eased over the joints of the profile; its change is
  // the vertical acceleration felt by the suspension over crests and dips.
  const under = underWheels(car)
  const slope = clamp(under.slope, -0.5, 0.5)
  const eased = slope + ((car.grade ?? slope) - slope) * Math.exp(-dt * 7)
  car.heave = clamp((eased - (car.grade ?? eased)) / dt * car.speed, -8, 11)
  car.grade = eased
  car.bank = smooth(car.bank ?? under.bank, clamp(under.bank, -0.5, 0.5), 12, dt)
  // Straddling a kerb shakes the car; paving and earth less so.
  const uneven = under.soft ? 0.75 : under.paved === 1 ? 0.25 : under.paved ? 1 : 0
  car.rumble = clamp(car.rumble ?? 0, 0, 1) * Math.exp(-dt * 9) + (Math.abs(car.speed) > 3 ? uneven * (1 - Math.exp(-dt * 9)) : 0)
  car.soft = under.soft
  const px = car.x, pz = car.z, py = car.y
  car.hullImpact=0
  drive(car, input, game.aids, step, 1, hullGround)
  drive(car, input, game.aids, step, 1, hullGround)
  // Detect the first wet corner in this tick, before the next land probe.
  if(under.level!==undefined && Math.min(car.y,under.lowTyre+car.y-py,car.hullLow)<=under.level+.07) {
    if(game.score.pending)endCombo(game.score,true)
    plunge(game,under.level)
    return
  }
  game.distance += Math.abs(game.car.speed) * dt
  // Keep the launch street for recovery. A neighbouring motorway in the
  // opposite direction can be closer in height halfway down a quay.
  if(under.level===undefined)game.location = locate(game.car, game.location.s)
  game.cooldown -= dt
  const before=car.speed, across=car.lateral
  let impact = collide(game)
  const hit = obstacles(game, px, pz)
  if (hit && (!impact || hit.severity > impact.severity)) impact = hit
  tripChassis(car,before,across,impact)
  if (car.hullImpact>2 && (!impact || impact.severity<car.hullImpact)) {
    impact={x:car.x,y:car.groundY,z:car.z,yaw:car.yaw,grade:car.grade,side:Math.sign(car.roll),
      forward:car.speed,wall:true,severity:car.hullImpact,time:game.elapsed}
  }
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
    const blow = patrol(game, tick)
    if (blow) {
      if (game.score.pending) endCombo(game.score, true)
      if (!game.impact || game.elapsed - game.impact.time > 0.16 || blow.severity > game.impact.severity + 1) game.impact = blow
      game.cooldown = 0.8
    }
    game.remainder -= tick
  }
}
