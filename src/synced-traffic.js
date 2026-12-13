import { clamp, trafficHalfWidth } from './physics.js'
import { bounds, delta, wrap, segmentAt } from './road.js'

const cm = value => Math.round(value * 100)
const milli = value => Math.round(value * 1000)

// Keep the road coordinate (which also identifies a deck) rather than
// broadcasting a world transform. The optional tail preserves the approach
// during the 750 ms blend from one street to the next.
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
  if (t.blend > 0) row.push(milli(t.blend),cm(t.bx),cm(t.by),cm(t.bz),milli(t.byaw),milli(t.bgrade))
  return row
}

function decode(row) {
  const [id,s,offset,type,direction,speed,sideSpeed,angle,spin,stun,signal,turn,brake,flash,time,blend] = row
  const t = { id, s:wrap(s/100), offset:offset/100, type, direction, speed:speed/100,
    sideSpeed:sideSpeed/100, angle:angle/1000, spin:spin/100, stun:stun/100, signal,
    turn, brake:!!brake, flash:flash/100, signalTime:time/100, blend:(blend || 0)/1000,
    lastGap:0, cross:null, ds:0, dx:0, da:0 }
  if (blend) {
    t.bx=row[16]/100
    t.by=row[17]/100
    t.bz=row[18]/100
    t.byaw=row[19]/1000
    t.bgrade=row[20]/1000
  }
  return t
}

// Preserve world heading at polyline seams. Local yaw is measured in the
// street segment's frame, which can change instantly underneath the car.
export function steerAcrossSeam(t, previous) {
  const q = segmentAt(t.s)
  if (previous === q) return
  const change = previous.yaw - q.yaw
  // At a tight corner the normal rotates abruptly. On the outside lane
  // this can shift an offset centre by several metres in a single frame.
  // Extend the incoming lane tangent and ease across the missing arc.
  const shift = Math.abs(2 * t.offset * Math.sin(change / 2))
  if (shift > .18 && (t.blend < .32 || shift > 1.5)) {
    const d = delta(t.s,previous.s)
    t.bx = previous.a.x + previous.dx*d - previous.dz*t.offset
    t.bz = previous.a.z + previous.dz*d + previous.dx*t.offset
    t.by = previous.a.y + previous.grade*d
    t.byaw = previous.yaw + t.angle + (t.direction < 0 ? Math.PI : 0)
    t.bgrade = previous.grade*t.direction
    t.blend = 1
  }
  t.angle += Math.atan2(Math.sin(change),Math.cos(change))
}

// Carry the incoming tangent through a turn instead of pausing on the last
// point before the blend accelerates abruptly down the next street.
export function advanceTurn(t, dt) {
  if (!(t.blend > 0)) return
  const travel = t.speed * dt
  const aim = segmentAt(t.s).yaw + (t.direction < 0 ? Math.PI : 0) - t.byaw
  t.byaw += clamp(Math.atan2(Math.sin(aim),Math.cos(aim)) * 2.8, -1.6, 1.6) * dt
  t.bx += travel * Math.sin(t.byaw)
  t.bz -= travel * Math.cos(t.byaw)
  t.by += travel * t.bgrade
  t.blend = Math.max(0, t.blend - dt / 0.75)
}

function extrapolate(t, dt) {
  const weight = 1 - Math.exp(-18 * dt)
  const previous = segmentAt(t.s)
  t.s = wrap(t.s + t.speed * t.direction * dt + t.ds * weight)
  t.offset = bounds(t.s, t.offset + t.sideSpeed * dt + t.dx * weight, trafficHalfWidth + 0.05)
  steerAcrossSeam(t, previous)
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
  // view.js pools meshes by array slot. Keep surviving vehicles in place.
  const traffic = Array(next.size)
  for (let i=0; i<traffic.length && i<game.traffic.length; i++) {
    const id = game.traffic[i].id
    if (!next.has(id)) continue
    traffic[i] = next.get(id)
    next.delete(id)
  }
  const added = next.values()
  for (let i=0; i<traffic.length; i++) traffic[i] ??= added.next().value
  game.traffic = traffic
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
