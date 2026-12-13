import { movement, vehiclePose } from './transit-path.js'
import { unpack } from './lyon.js'
import { stationTracks } from './stations.js'
import rails from './map/tram.js'
import { waterHeight } from './splash.js'
import { terrain, ground } from './terrain.js'
import { trackHeight } from './paths.js'
import { laneCount, laneOffset, nearest, road } from './road.js'
import { clamp } from './physics.js'

// The same rigid bodies are sampled at the physics tick and at draw time.
// Each tram section includes half the flexible gangway on either end.
export const tramLength = 9.16, busLength = 11.5
const tramParts = ['cab', 'middle', 'tail']
// A room uses the common simulation clock, even if a driver entered
// through the local live-transit URL. Restore their feed on leaving.
let inRoom=false, localFeed=[]
export let liveVehicles = []
export function roomTransit(active){
  inRoom=active
  liveVehicles=active?[]:localFeed
}
export function updateTransit(vehicles, stamp = performance.now()) {
  const old = new Map(localFeed.map(v => [v.id, v]))
  localFeed = vehicles.map(v => {
    const prev = old.get(v.id)
    // Some polls repeat the previous measurement. Finish the running
    // interpolation instead of jumping to its destination or restarting it.
    if(prev?.recorded && v.recorded<=prev.recorded && prev.line===v.line)return prev
    const distance = prev ? Math.hypot(prev.x - v.x, prev.z - v.z) : Infinity
    const from = distance < (v.tram?1250:800) && prev.line===v.line && prev.tram===v.tram ? prev : v
    // Do not turn a stationary bus around on GPS jitter or a stale bearing.
    const stopped=distance<2 && from===prev && prev.dir===v.dir
    const bearing=stopped ? prev.bearing : v.bearing
    // Tram reports can repeat for nearly a minute between fresh GPS fixes.
    const duration=clamp(v.recorded-from.recorded||15000,Math.max(15000,from===prev?distance*40:0),v.tram?60000:36000)
    const active=from.motion&&!from.parked&&stamp<from.stamp+from.duration
    const previous=active ? from.motion.point(from.motion.length*((stamp-from.stamp)/from.duration-1)) : from.motion?.end
    const start=active&&!stopped ? previous : from
    return { ...v, stamp, bearing, duration, fromX:start.x, fromZ:start.z, previous,
      parked:stopped ? (prev.parked??prev.motion) : undefined }
  })
  if(!inRoom)liveVehicles=localFeed
}

// Long continuous OSM sections used by the offline timetable.
const sections = unpack(rails).map((flat, i) => {
  const points = []
  let length = 0
  for (let j = 0; j < flat.length; j += 2) {
    const x = flat[j] / 10, z = flat[j + 1] / 10
    if (j) length += Math.hypot(x - points.at(-1).x, z - points.at(-1).z)
    points.push({ x, z, s: length })
  }
  const xs = points.map(p => p.x), zs = points.map(p => p.z)
  return { points, length, phase: i * 117.3,
    left: Math.min(...xs), right: Math.max(...xs), top: Math.min(...zs), bottom: Math.max(...zs) }
})

function sample(track, s) {
  const i = track.points.findIndex(p => p.s >= s)
  const a = track.points[i - 1], b = track.points[i]
  const t = (s - a.s) / (b.s - a.s)
  return { x: a.x + (b.x - a.x) * t, z: a.z + (b.z - a.z) * t }
}

// A road crossing can split a bridge into two height-tagged ways, with
// a short untagged connector between them. Interpolate only if both ends
// meet the elevated track exactly, never across adjacent parallel rails.
const railsByTile = new WeakMap()
function tramTracks(tile) {
  if (railsByTile.has(tile)) return railsByTile.get(tile)
  const tracks = stationTracks(tile).filter(p => p.kind === 'tram')
  const heights = new Map()
  const key = p => Math.round(p.x * 10) * 200000 + Math.round(p.z * 10)
  for (const p of tracks) if (p.y != null) {
    heights.set(key(p.a), p.y)
    heights.set(key(p.b), p.y + p.rise)
  }
  const result = tracks.map(p => {
    if (p.y != null || p.len > 25) return p
    const y = heights.get(key(p.a)), end = heights.get(key(p.b))
    return Math.abs(y - end) < p.len * .12 ? { ...p, y, rise: end - y } : p
  })
  railsByTile.set(tile, result)
  return result
}

function onRail(x, z, yaw, range) {
  const tile = terrain(x, z)
  const c = Math.cos(yaw), s = Math.sin(yaw)
  let best = range ** 2, match
  if (tile) for (const p of tramTracks(tile)) {
    const t = clamp((x - p.a.x) * p.dx + (z - p.a.z) * p.dz, 0, p.len)
    const u = p.a.x + t * p.dx, v = p.a.z + t * p.dz
    const cost = (u - x) ** 2 + (v - z) ** 2 + 5 * (c * p.dx + s * p.dz) ** 2
    if (cost >= best) continue
    best = cost
    match = { x: u, z: v, yaw: Math.atan2(p.dx, -p.dz) + (p.dx * s - p.dz * c < 0 ? Math.PI : 0),
      y: p.y == null ? undefined : p.y + p.rise * t / p.len }
  }
  return match
}

function tram(result, speed, line, point) {
  let a = point(tramLength / 2)
  for (let i = 0; i < tramParts.length; i++) {
    const b = point(-(i + .5) * tramLength)
    const dx = a.x - b.x, dz = a.z - b.z
    result.push({ x: (a.x + b.x) / 2, z: (a.z + b.z) / 2, y: (a.y + b.y) / 2,
      yaw: Math.atan2(dx, -dz), pitch: Math.atan2(a.y - b.y, Math.hypot(dx, dz)),
      kind: tramParts[i], line, speed, halfWidth: 1.21, halfLength: tramLength / 2 })
    a = b
  }
}

function fitStreet(p,official){
  const q=nearest(p.x,p.z,-1,official?9:16,-1,undefined,
    s=>Math.abs(Math.cos(s.yaw-p.yaw))>.83 && (!s.tunnel||official&&s.major),undefined,p.yaw)
  if(!q)return {...p,y:ground(p.x,p.z)}
  const direction=Math.cos(q.yaw-p.yaw)<0?-1:1
  const pose=road(q.s,laneOffset(q.s,laneCount(q.s)-1,direction))
  // Keep the longitudinal position from SYTRAL. Only align laterally,
  // tapering corrections when the vehicle uses a separate busway.
  const c=Math.cos(p.yaw),s=Math.sin(p.yaw)
  const offset=(pose.x-p.x)*c+(pose.z-p.z)*s
  const shift=offset*clamp(((official?7:10)-Math.abs(offset))/5,0,1)
  return {x:p.x+c*shift,z:p.z+s*shift,y:pose.y}
}
function fitRail(p,official){
  const rail=onRail(p.x,p.z,p.yaw,official?5:12)
  if(!rail || Math.cos(rail.yaw-p.yaw)<.75)return {...p,y:trackHeight(p.x,p.z)}
  const c=Math.cos(p.yaw),s=Math.sin(p.yaw)
  const shift=(rail.x-p.x)*c+(rail.z-p.z)*s
  return {x:p.x+c*shift,z:p.z+s*shift,y:rail.y??trackHeight(rail.x,rail.z)}
}

// The SIRI provider assigns Bus references to the four Navigône boats.
// No compass bearing is supplied. For the first observation estimate the
// local channel tangent from open-water chords. Outbound heads upstream.
function riverBearing(v){
  let best=-1, heading=0
  for(let i=-11;i<=11;i++){
    const angle=i*Math.PI/24
    let score=0
    for(const sign of [-1,1]){
      for(let d=12;d<=144;d+=12){
        if(waterHeight(v.x+sign*d*Math.sin(angle),v.z-sign*d*Math.cos(angle))==null)break
        score+=1/d
      }
    }
    score-=.001*Math.abs(i)
    if(score>best){best=score;heading=i*7.5}
  }
  return heading+(v.dir===-1?180:0)
}

function live(result,v,t){
  if(v.line==='7601'){
    if(!v.motion){
      if(!v.parked && v.fromX===v.x && v.fromZ===v.z)v.bearing=riverBearing(v)
      v.motion=v.parked??movement(v,p=>({...p,y:0}))
    }
    const p=vehiclePose(v.motion,v.parked?1:t)
    const y=waterHeight(p.x,p.z)
    if(y!=null)result.push({...p,y,pitch:0,kind:'boat',line:'Navigône',halfWidth:3,halfLength:12})
    return
  }
  const motion=v.motion??=v.parked??movement(v,v.tram?fitRail:fitStreet)
  const pose=vehiclePose(motion,v.parked?1:t)
  if(v.tram)tram(result,pose.speed,v.line,d=>motion.point(pose.s+d))
  else {
    // A bad fix or an unmatched chord across a bend in the river must
    // never put a coach onto the surface of the water or create a ghost hit.
    if(waterHeight(pose.x,pose.z)!=null){
      const deck=nearest(pose.x,pose.z,-1,18,-1,undefined,
        q=>(q.bridge||q.tunnel)&&Math.abs(Math.cos(q.yaw-pose.yaw))>.78,1.5,pose.yaw)
      if(!deck)return
      pose.y=deck.y
    }
    result.push({...pose,kind:'bus',line:v.line,halfWidth:1.24,halfLength:busLength/2})
  }
}

export function transitNear(center, time, radius, now = performance.now(), includeBoats = true) {
  const result = []
  if (liveVehicles.length) {
    for (const v of liveVehicles) {
      if(!includeBoats && v.line==='7601')continue
      const t = clamp((now - v.stamp) / v.duration, 0, 1)
      const dx = v.x - v.fromX, dz = v.z - v.fromZ
      const x = v.fromX + dx * t, z = v.fromZ + dz * t
      // A bend can take the vehicle well away from the straight GPS chord.
      const reach = radius + (v.tram ? 42 : 24) + (v.trace ? .65*Math.hypot(dx,dz) : 0)
      if ((center.x - x) ** 2 + (center.z - z) ** 2 > reach ** 2) continue
      const start=result.length
      live(result,v,t)
      const actual=result[start]
      if(actual && Math.hypot(center.x-actual.x,center.z-actual.z)>radius+(v.tram?42:24))result.length=start
    }
    return result
  }
  const reach = radius + 2 * tramLength
  for (const track of sections) {
    if (center.x < track.left - reach || center.x > track.right + reach ||
        center.z < track.top - reach || center.z > track.bottom + reach) continue
    const distance = (time * 8 + track.phase) % (track.length + 150)
    if (distance < 29 || distance > track.length - tramLength / 2) continue
    const head = sample(track, distance)
    if ((center.x - head.x) ** 2 + (center.z - head.z) ** 2 > reach ** 2) continue
    tram(result, 8, 'TCL', offset => {
      const p = sample(track, distance + offset)
      const q = sample(track, distance + offset - 1)
      const rail = onRail(p.x, p.z, Math.atan2(p.x - q.x, q.z - p.z), 1)
      p.y = rail?.y ?? trackHeight(p.x, p.z)
      return p
    })
  }
  return result
}
