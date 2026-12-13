import { clamp, trafficHalfWidth } from './physics.js'
import { axis, bounds, delta, wrap, road, junctionPath, trafficTravel } from './road.js'

const cm = value => Math.round(value * 100)
const milli = value => Math.round(value * 1000)

// Keep the road coordinate (which also identifies a deck) rather than
// broadcasting a world transform. Only a turning vehicle needs the two
// lane endpoints so clients can reconstruct the same curve.
export function trafficRow(t, age = 0) {
  // A poll can fall between simulation ticks. Project a copy to the
  // response timestamp, without advancing the authoritative room twice.
  if (age > 0) {
    t = {...t, ds:0, dx:0, da:0}
    extrapolate(t, age)
  }
  const row = [t.id, cm(t.s), cm(t.offset), t.type, t.direction, cm(t.speed),
    cm(t.sideSpeed), milli(t.angle), cm(t.spin), cm(t.stun), t.signal,
    t.turn, +t.brake, cm(t.flash), t.signal ? cm(t.signalTime) : 0]
  if (t.join) {
    const { entry, exit, span } = t.join
    row.push(t.blend > 0 ? 1000 : 0, cm(entry.s), cm(entry.offset), entry.dir,
      cm(exit.s), cm(exit.offset), exit.dir, cm(span))
  } else if (t.blend > 0) {
    row.push(milli(t.blend),cm(t.bx),cm(t.by),cm(t.bz),milli(t.byaw),milli(t.bgrade))
  }
  return row
}

function decode(row) {
  const [id,s,offset,type,direction,speed,sideSpeed,angle,spin,stun,signal,turn,brake,flash,time,blend] = row
  const t = { id, s:wrap(s/100), offset:offset/100, type, direction, speed:speed/100,
    sideSpeed:sideSpeed/100, angle:angle/1000, spin:spin/100, stun:stun/100, signal,
    turn, brake:!!brake, flash:flash/100, signalTime:time/100, blend:(blend || 0)/1000,
    lastGap:0, cross:null, ds:0, dx:0, da:0 }
  if (row.length === 23) {
    const entry = { s: row[16] / 100, offset: row[17] / 100, dir: row[18] }
    const exit = { s: row[19] / 100, offset: row[20] / 100, dir: row[21] }
    t.join = junctionPath(entry, exit, row[22] / 100)
  } else if (blend) {
    t.bx=row[16]/100
    t.by=row[17]/100
    t.bz=row[18]/100
    t.byaw=row[19]/1000
    t.bgrade=row[20]/1000
  }
  return t
}

export function advanceTurn(t, dt) {
  if (t.join) {
    const { entry, exit } = t.join
    const sameStreet = axis(entry.s) === axis(exit.s)
    if ((t.blend || sameStreet) && delta(t.s, exit.s) * exit.dir >= 0) {
      t.offset = exit.offset
      t.join = undefined
      t.blend = 0
      t.turn = 0
    }
    return
  }
  if (!(t.blend > 0)) return
  // Very short links may end before a full curve can be fitted.
  const travel = t.speed * dt
  const aim = road(t.s).yaw + (t.direction < 0 ? Math.PI : 0) - t.byaw
  t.byaw += clamp(Math.atan2(Math.sin(aim),Math.cos(aim)) * 2.8, -1.6, 1.6) * dt
  t.bx += travel * Math.sin(t.byaw)
  t.bz -= travel * Math.cos(t.byaw)
  t.by += travel * t.bgrade
  t.blend = Math.max(0, t.blend - dt / 0.75)
}

function extrapolate(t, dt) {
  const weight = 1 - Math.exp(-18 * dt)
  const next = t.s + trafficTravel(t, dt) * t.direction + t.ds * weight
  t.s = wrap(next)
  if (t.join && !t.blend && Math.abs(next - t.s) > 0.001) {
    const { exit, span } = t.join
    t.direction = exit.dir
    t.offset = exit.offset
    t.s = wrap(exit.s + exit.dir * (Math.abs(next - t.s) - span))
    t.blend = 1
  }
  t.offset = bounds(t.s, t.offset + t.sideSpeed * dt + t.dx * weight, trafficHalfWidth + 0.05)
  t.angle += t.spin * dt + t.da * weight
  t.ds *= 1 - weight
  t.dx *= 1 - weight
  t.da *= 1 - weight
  advanceTurn(t, dt)
  t.stun = Math.max(0, t.stun - dt)
  t.flash = Math.max(0, t.flash - dt)
  if (t.signal) t.signalTime += dt
}

// No client-side navigation or random decisions. Decay the error from the
// last rendered pose instead of jumping to each arriving server sample.
export function receiveTraffic(game, frame, latencyMs = 0) {
  const previous = new Map(game.traffic.map(t => [t.id,t]))
  const next = new Map()
  const latency = clamp(latencyMs / 1000, 0, 0.2)
  for (const row of frame) {
    const t = decode(row)
    extrapolate(t, latency)
    const old = previous.get(t.id)
    if (old && t.direction === old.direction && Math.abs(delta(t.s,old.s)) < 7) {
      t.lastGap = old.lastGap
      t.cross = old.cross
      t.honked = old.honked
      t.struck = old.struck
      t.reported = old.reported
      t.ds = delta(t.s,old.s)
      t.dx = t.offset - old.offset
      const angle = t.angle - old.angle
      t.da = Math.atan2(Math.sin(angle),Math.cos(angle))
      t.s = old.s
      t.offset = old.offset
      t.angle = old.angle
    }
    next.set(t.id,t)
  }
  game.traffic = Array.from(next.values())
  game.predictionLeft = 0.3 - latency
}

export function predictTraffic(game, dt) {
  if (!(game.predictionLeft > 0)) return
  const step = Math.min(dt, game.predictionLeft)
  for (const t of game.traffic) extrapolate(t, step)
  game.predictionLeft -= step
}

// Report only the velocity response of a car actually touched by the player.
// Its position, street, model and ID remain under server control.
export function recordHit(game, t) {
  if (game.elapsed - (t.reported ?? -1) < 0.2) return
  t.reported = game.elapsed
  t.ds = t.dx = t.da = 0
  game.trafficHits ??= []
  if (game.trafficHits.length < 6)
    game.trafficHits.push([t.id,cm(t.speed),cm(t.sideSpeed),cm(t.spin),cm(t.stun)])
}

export function requestYield(game) {
  // A single zero asks the server to find the car in front. Civilian IDs
  // start at one and clients never tell an arbitrary car to change lanes.
  game.requestYield = true
}

export function sendHits(game) {
  const hits = game.trafficHits ?? []
  if (game.requestYield && hits.length < 6) hits.push([0])
  game.requestYield = false
  game.trafficHits = []
  return hits
}
