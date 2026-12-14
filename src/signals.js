import { crosswalks } from './pavement.js'
import { raw, size, tileId } from './lyon.js'
import { nearest, crossing, road, axis, wrap, delta } from './road.js'

// Traffic lights, stop and give-way signs from the map tiles, attached to the
// routes they control. Lights of one junction share a controller with two
// phases, one for each pair of opposite approaches.
const green = 15, amber = 3, clearance = 2
export const cycle = 2 * (green + amber + clearance)
const loaded = new Set()
const controllers = new Map()
export const controls = new Map()   // route id -> rules along the route
export const heads = new Map()      // "X,Z" of the map point -> rule, for the lamps

function controller(x, z) {
  const i = Math.round(x / 46), j = Math.round(z / 46)
  const key = i * 4096 + j
  let unit = controllers.get(key)
  if (!unit) {
    // The first player to load a tile must not choose the green approach.
    // The road closest to the fixed cell centre is the same on every host.
    const reference = nearest(i*46, j*46, -1, 50, -1, undefined, q => !q.tunnel && !q.private)
    unit = { heading:reference?.yaw ?? 0, offset: Math.abs(key * 7.31) % cycle }
    controllers.set(key, unit)
  }
  return unit
}

// 0 green, 1 amber, 2 red.
export function state(rule, time) {
  const t = ((time + rule.unit.offset + rule.group * cycle / 2) % cycle + cycle) % cycle
  return t < green ? 0 : t < green + amber ? 1 : 2
}

// Where OSM supplies a B1 but the centreline is still bidirectional,
// infer the prohibited entry only on a single block with a clear mouth.
// Do not extrapolate a roadside plate across intervening junctions.
const prohibited = new Map()
export function entryDirection(p) {
  if (!p || p.distance > p.segment.width + 1.5) return 0
  if (p.segment.one) return -1
  const route=axis(p.s)
  if (route.loop || route.size<20 || route.size>100 ||
      route.nodes.some(n => n.s>route.start+1 && n.s<route.end-1)) return 0
  if (p.s-route.start<9) return 1
  if (route.end-p.s<9) return -1
  return 0
}

export function forbiddenEntry(s, direction) {
  return prohibited.get(axis(s).id)?.has(direction) ?? false
}

// A controlled pedestrian crossing need not meet a second motor road.
// Require the actual painted crossing on this same approach and deck.
// Inspect only touching tiles, without depending on their loading order.
const walks = new WeakMap()
function pedestrianCrossing(p,x,z) {
  let nearest, distance=12
  for(let i=Math.floor((x-18)/size);i<=Math.floor((x+18)/size);i++) {
    for(let j=Math.floor((z-18)/size);j<=Math.floor((z+18)/size);j++) {
      const key=i*1000+j, tile=raw(key)
      if(!tile)continue
      if(!walks.has(tile))walks.set(tile,crosswalks({key,points:tile[5]}))
      for(const mark of walks.get(tile)) {
        const d=Math.abs(delta(mark.s,p.s))
        if(d>=distance || Math.abs(mark.centre.y-p.y)>1.4)continue
        nearest=mark
        distance=d
      }
    }
  }
  return nearest
}

// Shared by the survey generator and the live controller. Reject a hint
// during compilation when there is no corresponding approach to control.
export function controlApproaches(kind, p, x, z) {
  const q = p.segment
  const route = axis(p.s)
  const directions = q.one ? [1] : [1,-1]
  const approaches = []
  for (const dir of directions) {
    // The rule applies to the direction that reaches a crossing street shortly after it.
    let gap = Infinity
    for (let d = 0; d <= 34 && gap === Infinity; d += 3) {
      const s = p.s + dir * d
      if (!route.loop && (s < route.start || s > route.end)) {
        if (d < 16) gap = d
        break
      }
      const spot = road(wrap(s))
      if (crossing(spot.x, spot.z, p.s, 0.5)) gap = d
    }
    if (gap !== Infinity) approaches.push({dir, gap})
  }
  if (!approaches.length && kind==='traffic_signals' && !q.fast) {
    const walk=pedestrianCrossing(p,x,z)
    if(walk)for(const dir of directions)approaches.push({dir,walk})
  }
  return approaches
}

function attach(kind, x, z, name, source=kind, surveyed, signpost) {
  const p = nearest(x, z, -1, 16, -1, undefined, q => !q.tunnel && !q.private)
  if (!p || p.distance > p.segment.width + 3.5) return
  const q=p.segment,route=axis(p.s)
  const approaches=controlApproaches(kind,p,x,z)
  // An explicit OSM approach, verified against the road heading, cancels
  // the spurious reverse rule. Keep existing controls on an unmatched
  // approach if a later street rebuild changes the projection.
  const dirHint=signpost?.dir
  const directional=dirHint && approaches.some(a=>a.dir===dirHint) &&
    Math.cos(q.yaw-signpost.heading)*dirHint>.94
  const facing=q.one ? 1 : surveyed?.[2] || (p.offset<-.35?-1:1)
  for(const {dir,gap,walk} of approaches) {
    if(directional && dir!==dirHint)continue
    const heading = q.yaw + (dir < 0 ? Math.PI : 0)
    const hold=walk ? walk.width+2 : gap < 6 ? 8.5 : 1.5
    const rule = { kind, source, s: walk?.s ?? p.s, dir, x, z, y: p.y, hold, name }
    if(walk)rule.pedestrian=true
    if (kind === 'traffic_signals') {
      const centre = walk?.centre ?? road(wrap(p.s + dir * gap))
      rule.unit = controller(centre.x, centre.z)
      rule.group = Math.abs(Math.sin(heading - rule.unit.heading)) < 0.707 ? 0 : 1
    }
    if (!controls.has(route.id)) controls.set(route.id, [])
    controls.get(route.id).push(rule)
    const id = name
    if (!heads.has(id) || dir === facing) heads.set(id, rule)
  }
}

// Read the rules of every tile around a point; each tile is decoded once.
export function scan(x, z, radius = 460) {
  for (let i = Math.floor((x - radius) / size); i <= Math.floor((x + radius) / size); i++) {
    for (let j = Math.floor((z - radius) / size); j <= Math.floor((z + radius) / size); j++) {
      const key = i * 1000 + j
      if (loaded.has(key)) continue
      loaded.add(key)
      const tile = raw(key)
      if (!tile) continue
      for (const [kind, X, Z, extra,,, surveyed,,signpost] of tile[5]) {
        if (signpost?.visual) continue
        if (kind === 'stop' && extra) continue // named railway or subway station
        if (kind === 'traffic_signals' || kind === 'stop' || kind === 'give_way') attach(kind, X / 10, Z / 10, X + ',' + Z,kind,surveyed,signpost)
        if (kind !== 'sign') continue
        const code = extra?.split(/[,;(]/)[0].toLowerCase().replace(/^fr:/,'')
        if (code==='ab3a'||code==='ab4') attach(code==='ab4'?'stop':'give_way', X/10,Z/10,X+','+Z,'sign',surveyed,signpost)
        if (code==='b1'||code==='no_entry') {
          const p=nearest(X/10,Z/10,-1,12,-1,undefined,q=>!q.tunnel&&!q.private)
          const dir=entryDirection(p)
          if (!dir || p.segment.one) continue
          const id=axis(p.s).id
          if (!prohibited.has(id)) prohibited.set(id,new Set())
          prohibited.get(id).add(dir)
        }
      }
    }
  }
}

// Resolve by the original decimetre identity, even after relocation.
export function signalFor(X,Z) {
  scan(X/10,Z/10,.11) // rounded IDs can land just across a tile border
  const rule=heads.get(X+','+Z)
  return rule?.kind==='traffic_signals' ? rule : undefined
}

// The attachment and its OSM source point keep the same ID even when
// placement offsets the post to the kerb. Never mutate the shared rules
// (the driver can rewind and two sessions can have different damage).
function missing(broken, rule) {
  return !!broken?.size && broken.has((rule.source ?? rule.kind) + ':' + rule.name)
}

export function signalBroken(game, rule) {
  return missing(game.broken, rule)
}

// Next surviving rule ahead of a vehicle on its route, within a distance.
export function ahead(s, direction, reach, broken) {
  const list = controls.get(axis(s).id)
  if (!list) return null
  let best = null
  for (const rule of list) {
    if (rule.dir !== direction) continue
    // On the ring, the next control can be just past the zero coordinate.
    const gap = delta(rule.s, s) * direction - rule.hold
    if (gap > -3 && gap < reach && (!best || gap < best.gap) && !missing(broken,rule)) best = { rule, gap }
  }
  return best
}

// The physical head is built top down (red, amber, green).
export function lampIndex(rule, time) {
  return rule ? 2 - state(rule, time) : time % 1.2 < .6 ? 1 : -1
}

export { tileId }
