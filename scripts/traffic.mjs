import { askToPass, moveTraffic, planTraffic, populate } from '../src/game.js'
import { collideFleet, collideTransitFleet } from '../src/collisions.js'
import { nearest, trafficPose } from '../src/road.js'
import { release, size } from '../src/lyon.js'
import { clamp } from '../src/physics.js'
import { trafficRow } from '../src/synced-traffic.js'

const distance = (a,b) => Math.hypot(a.x-b.x, a.z-b.z)

function refresh(fleet, now, drivers) {
  fleet.traffic = fleet.traffic.filter(t => {
    if (t.leaving) return false
    const p = trafficPose(t)
    return drivers.some(d => distance(d.car,p) < 650)
  })
  for (const driver of drivers) {
    fleet.car = driver.car
    populate(fleet, driver.initial, drivers)
  }
  for (const t of fleet.traffic) t.id ??= fleet.nextId++
  fleet.centres = new Map(drivers.map(d => [d.id,{ x:d.car.x, z:d.car.z }]))
  fleet.refresh = now + 400
  fleet.plan = 0
}

function step(room, fleet, now) {
  const drivers = []
  let fill = now >= fleet.refresh
  for (const player of room.players.values()) {
    if (!player.pose || now-(player.poseAt ?? player.last) > 1800) continue
    const centre = fleet.centres.get(player.id)
    const initial = !centre || distance(player.pose,centre) > 400
    if (initial && ![...fleet.centres.values()].some(p => distance(player.pose,p) < 280)) fill = true
    drivers.push({ id:player.id, car:player.pose, initial })
  }
  if (fill) refresh(fleet, now, drivers)
  // Advance the room once, independently of how many clients poll it.
  // Limit catch-up after a sleeping tab or a stalled connection.
  fleet.at = Math.max(fleet.at, now-300)
  while (fleet.at + 50 <= now) {
    fleet.at += 50
    fleet.elapsed = (fleet.at - room.createdAt) / 1000
    if (fleet.at >= fleet.plan) {
      for (const d of drivers) {
        const {x,y,z,yaw} = d.car
        d.location = nearest(x,z,-1,22,-1,y,undefined,undefined,yaw)
      }
      planTraffic(fleet, drivers)
      // Signals keep their own compact controls once scanned. The server
      // never draws the surrounding buildings, so release decoded scenery.
      for (const {car} of drivers) {
        const x = Math.floor(car.x / size), z = Math.floor(car.z / size)
        for (let i=x-3; i<=x+3; i++) for (let j=z-3; j<=z+3; j++) release(i * 1000 + j)
      }
      fleet.plan = fleet.at + 100
    }
    moveTraffic(fleet, 0.05)
    if (fleet.traffic.some(t => t.leaving)) fleet.traffic = fleet.traffic.filter(t => !t.leaving)
    collideFleet(fleet.traffic)
    collideTransitFleet(fleet)
  }
}

function applyHits(fleet, car, now, hits) {
  if (!Array.isArray(hits) || hits.length > 6) return
  for (const hit of hits) {
    if (!Array.isArray(hit)) continue
    if (hit.length === 1 && hit[0] === 0) {
      askToPass(fleet.traffic, car)
      continue
    }
    if (hit.length !== 5 || !hit.every(Number.isSafeInteger)) continue
    const [id,speed,side,spin,stun] = hit
    const t = fleet.traffic.find(t => t.id === id)
    if (!t || now - t.hitAt < 180 || stun < 40 || stun > 220) continue
    const p = trafficPose(t)
    // Allow a short network delay between contact and reporting it. Separate
    // bridge decks from the quays and streets beneath.
    const reach = 6 + Math.min(7, 0.12 * (Math.abs(t.speed) + Math.abs(car.speed)))
    if (distance(car,p) > reach || Math.abs(car.y-p.y) > 2.2) continue
    t.hitAt = now
    t.speed = clamp(speed/100, -25, 65)
    t.sideSpeed = clamp(side/100, -14, 14)
    t.spin = clamp(spin/100, -5, 5)
    t.stun = stun/100
  }
}

export function trafficFrame(room, player, now, hits) {
  if (!(room.density > 0) || !player.pose) return []
  const fleet = room.fleet ??= {
    at:now, refresh:0, centres:new Map(), nextId:1, traffic:[], density:room.density,
    seed:78213, elapsed:0, honks:[]
  }
  fleet.broken = room.broken
  step(room, fleet, now)
  applyHits(fleet, player.pose, now, hits)
  const nearby = []
  for (const t of fleet.traffic) {
    const d = distance(player.pose, trafficPose(t))
    if (d < 480) nearby.push({d,t})
  }
  const age = Math.max(0, now - fleet.at) / 1000
  const limit = Math.round(45 * Math.max(1, room.density ** 1.65))
  return nearby.sort((a,b) => a.d-b.d).slice(0,limit).map(({t}) => trafficRow(t, age))
}
