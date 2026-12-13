import { raw, size, tileId } from './lyon.js'
import { nearest, crossing, road, axis, wrap } from './road.js'

// Traffic lights, stop and give-way signs from the map tiles, attached to the
// routes they control. Lights of one junction share a controller with two
// phases, one for each pair of opposite approaches.
const green = 15, amber = 3, clearance = 2
export const cycle = 2 * (green + amber + clearance)
const loaded = new Set()
const controllers = new Map()
export const controls = new Map()   // route id -> rules along the route
export const heads = new Map()      // "X,Z" of the map point -> rule, for the lamps

function controller(x, z, heading) {
  const key = Math.round(x / 46) * 4096 + Math.round(z / 46)
  let unit = controllers.get(key)
  if (!unit) {
    unit = { heading, offset: Math.abs(key * 7.31) % cycle }
    controllers.set(key, unit)
  }
  return unit
}

// 0 green, 1 amber, 2 red.
export function state(rule, time) {
  const t = ((time + rule.unit.offset + rule.group * cycle / 2) % cycle + cycle) % cycle
  return t < green ? 0 : t < green + amber ? 1 : 2
}

function attach(kind, x, z, name) {
  const p = nearest(x, z, -1, 16, -1, undefined, q => !q.tunnel && !q.private)
  if (!p || p.distance > p.segment.width + 3.5) return
  const q = p.segment
  const route = axis(p.s)
  for (const dir of q.one ? [1] : [1, -1]) {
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
    if (gap === Infinity) continue
    const heading = q.yaw + (dir < 0 ? Math.PI : 0)
    const rule = { kind, s: p.s, dir, x, z, y: p.y, hold: gap < 6 ? 8.5 : 1.5, name }
    if (kind === 'traffic_signals') {
      const centre = road(wrap(p.s + dir * gap))
      rule.unit = controller(centre.x, centre.z, heading)
      rule.group = Math.abs(Math.sin(heading - rule.unit.heading)) < 0.707 ? 0 : 1
    }
    if (!controls.has(route.id)) controls.set(route.id, [])
    controls.get(route.id).push(rule)
    const id = name
    if (!heads.has(id) || dir > 0) heads.set(id, rule)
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
      for (const [kind, X, Z] of tile[5]) {
        if (kind === 'traffic_signals' || kind === 'stop' || kind === 'give_way') attach(kind, X / 10, Z / 10, X + ',' + Z)
      }
    }
  }
}

// Next rule ahead of a vehicle on its route, within a distance.
export function ahead(s, direction, reach, broken) {
  const list = controls.get(axis(s).id)
  if (!list) return null
  let best = null
  for (const rule of list) {
    if (rule.dir !== direction) continue
    if (rule.kind === 'traffic_signals' && broken?.['traffic_signals:' + rule.name] !== undefined) continue
    const gap = (rule.s - s) * direction - rule.hold
    if (gap > -3 && gap < reach && (!best || gap < best.gap)) best = { rule, gap }
  }
  return best
}

export { tileId }
