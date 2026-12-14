import { surfaceY } from './surface.js'
import { network, junctions, segmentAt, axis, road, nearest, zone, width } from './road.js'

// Route guidance over the street graph: junctions are nodes, the stretches of
// road between two junctions are edges weighted by travel time.
let graph
const seconds = (q, distance) => distance / (q.fast ? 27 : q.major ? 13.5 : 9) * (q.private ? 6 : 1)
const wrapAngle = a => Math.atan2(Math.sin(a), Math.cos(a))

// The long loop alternates between dual and single carriageways.
function reversible(route, from, length) {
  if (length === 0) return true
  if (!route.loop) return !segmentAt(from).one
  for (const q of route.segments) {
    if (!q.one) continue
    const distance = from >= q.s + q.len ? from - q.s - q.len : from - q.s - q.len + route.size
    if (distance + .00001 < length || (from > q.s && from < q.s + q.len)) return false
  }
  return true
}

function build() {
  const edges = new Map()
  const idOf = new Map()
  // Decks crossing at the same spot are different nodes: split entries by altitude.
  for (const [key, entries] of junctions) {
    const sorted = [...entries].sort((a, b) => a.y - b.y)
    let level = 0
    sorted.forEach((e, i) => {
      if (i && e.y - sorted[i - 1].y > 1.65) level++
      idOf.set(e.id + ':' + e.s, key * 8 + level)
    })
  }
  const add = (from, edge) => {
    if (!edges.has(from)) edges.set(from, [])
    edges.get(from).push(edge)
  }
  for (const route of network) {
    const stops = route.nodes.map(n => ({ s: n.s, node: idOf.get(route.id + ':' + n.s) }))
    const pairs = stops.slice(1).map((b, i) => [stops[i], b, b.s - stops[i].s])
    if (route.loop && stops.length > 1) pairs.push([stops.at(-1), stops[0], route.size - (stops.at(-1).s - stops[0].s)])
    for (const [a, b, length] of pairs) {
      if (length <= 0 || a.node === undefined || b.node === undefined) continue
      const q = segmentAt(a.s + Math.min(length / 2, 1))
      const time = seconds(q, length)
      add(a.node, { to: b.node, id: route.id, a: a.s, b: b.s, time, length, forward: true })
      if (!q.one && reversible(route,b.s,length)) add(b.node, { to: a.node, id: route.id, a: b.s, b: a.s, time, length, forward: false })
    }
  }
  return { edges, idOf }
}

// On a one-way street leave via the downstream junction, but enter
// via the upstream one. A destination can lie beyond the last junction.
function hops(s, arriving = false) {
  const route = axis(s)
  const q = segmentAt(s)
  const out = []
  for (const forward of [true, false]) {
    const downstream = forward !== arriving
    const n = downstream
      ? route.nodes.find(n => n.s >= s) ?? (route.loop && route.nodes[0])
      : route.nodes.findLast(n => n.s <= s) ?? (route.loop && route.nodes.at(-1))
    if (!n) continue
    const node = graph.idOf.get(route.id + ':' + n.s)
    if (node === undefined) continue
    const a = arriving ? n.s : s, b = arriving ? s : n.s
    let length = forward ? b - a : a - b
    if (length < 0) length += route.size
    if (!forward && !reversible(route,a,length)) continue
    out.push({ node, id: route.id, a, b, length, time: seconds(q, length), forward })
  }
  return out
}

// A worksite can change between requests. Never write these local costs
// into the shared edge cache used by races and offline route previews.
function timeOf(piece, sites) {
  if (!sites) return piece.time
  return piece.time + sites.delay(piece.a, piece.forward ? 1 : -1, piece.length)
}

function search(from, heading, to, sites) {
  graph ??= build()
  const { edges } = graph
  const best = new Map()
  const via = new Map()
  const heap = []
  const push = (cost, node) => {
    heap.push([cost, node])
    let i = heap.length - 1
    while (i > 0) {
      const parent = (i - 1) >> 1
      if (heap[parent][0] <= heap[i][0]) break
      [heap[parent], heap[i]] = [heap[i], heap[parent]]
      i = parent
    }
  }
  const pop = () => {
    const top = heap[0]
    const last = heap.pop()
    if (heap.length) {
      heap[0] = last
      let i = 0
      while (true) {
        let small = i
        for (const child of [2 * i + 1, 2 * i + 2]) if (child < heap.length && heap[child][0] < heap[small][0]) small = child
        if (small === i) break
        [heap[small], heap[i]] = [heap[i], heap[small]]
        i = small
      }
    }
    return top
  }
  // Leaving against the current heading costs a U-turn.
  for (const hop of hops(from)) {
    const cost = timeOf(hop, sites) + (!hop.length || hop.forward === (heading > 0) ? 0 : 9)
    if (cost < (best.get(hop.node) ?? Infinity)) {
      best.set(hop.node, cost)
      via.set(hop.node, { piece: hop, from: null })
      push(cost, hop.node)
    }
  }
  // The destination is reached from either junction around it.
  const goals = new Map()
  for (const hop of hops(to, true)) {
    const prev = goals.get(hop.node)
    if (!prev || timeOf(hop, sites) < timeOf(prev, sites)) goals.set(hop.node, hop)
  }
  const route = axis(from)
  let finish = null
  if (route === axis(to)) {
    const q = segmentAt(from)
    for (const forward of [true, false]) {
      let length = forward ? to - from : from - to
      if (length < 0 && route.loop) length += route.size
      if (length < 0 || (!forward && !reversible(route,from,length))) continue
      const time = seconds(q, length)
      const goal = { id: route.id, a: from, b: to, length, time, forward }
      const cost = timeOf(goal, sites) + (forward === (heading > 0) ? 0 : 9)
      if (!finish || cost < finish.cost) finish = { cost, node: null, goal }
    }
  }
  // A destination only metres behind on a two-way road is already in reach.
  if (finish && finish.goal.length < 20) return [finish.goal]
  while (heap.length) {
    const [cost, node] = pop()
    if (cost > (best.get(node) ?? Infinity)) continue
    if (finish && cost >= finish.cost) break
    const goal = goals.get(node)
    if (goal) {
      const arrival = cost + timeOf(goal, sites)
      if (!finish || arrival < finish.cost) finish = { cost: arrival, node, goal }
    }
    for (const edge of edges.get(node) || []) {
      const next = cost + timeOf(edge, sites)
      if (next < (best.get(edge.to) ?? Infinity)) {
        best.set(edge.to, next)
        via.set(edge.to, { piece: edge, from: node })
        push(next, edge.to)
      }
    }
  }
  if (!finish) return null
  const pieces = [finish.goal]
  for (let node = finish.node; node !== null;) {
    const step = via.get(node)
    pieces.push(step.piece)
    node = step.from
  }
  return pieces.reverse()
}

// Guidance from a position on the network to another, as a polyline with distances and turns.
export function guide(from, heading, to, label = '', sites) {
  const pieces = search(from, heading, to, sites)
  if (!pieces) return null
  const points = [], turns = []
  let total = 0, duration = 0, last
  const legs = pieces.filter(piece=>piece.length >= .001)
  for (const [j,piece] of legs.entries()) {
    // Stay centred in the chosen lane past side streets. Move toward the
    // centre only when changing roads, and at the trip endpoints.
    const joins = other => other?.id === piece.id && other.forward === piece.forward
    const throughStart = joins(legs[j-1]), throughEnd = joins(legs[j+1])
    const route = network[piece.id]
    const direction = piece.forward ? 1 : -1
    const steps = Math.ceil(piece.length / 3)
    const before = points.length
    for (let i = 0; i <= steps; i++) {
      let s = piece.a + direction * piece.length * i / steps
      if (route.loop) s = route.start + ((s - route.start) % route.size + route.size) % route.size
      const q = segmentAt(s)
      // Taper the lane offset into the shared junction. Adjacent streets of
      // any width meet at the same point instead of leaving a diagonal gap.
      const taper = Math.min(1, throughStart ? 1 : piece.length*i/steps/8, throughEnd ? 1 : piece.length*(steps-i)/steps/8)
      const p = road(s, q.one || q.lanes === 1 ? 0 : direction * width(s) * .5 * taper)
      const yaw = p.yaw + (direction < 0 ? Math.PI : 0)
      if (last) {
        const gap = Math.hypot(p.x - last.x, p.z - last.z)
        if (gap < 0.02) continue
        total += gap
      }
      last = { x: p.x, y: surfaceY(q,p.x,p.z), z: p.z, yaw, at: total, s }
      points.push(last)
    }
    duration += timeOf(piece, sites)
    if (before && points.length > before) {
      const a = points[before - 1], b = points[Math.min(points.length - 1, before + 1)]
      const turn = wrapAngle(b.yaw - points[Math.max(0,before-2)].yaw)
      if (Math.abs(turn) > 0.42) turns.push({ at: a.at, turn, name: zone(b.s) })
    }
  }
  const end = road(to)
  if (!points.length) points.push({...end, s: to, at: 0})
  // Make both sides of the ribbon turn together, even across a junction.
  for (let i = 0; i < points.length; i++) {
    const a = points[Math.max(0,i-1)], b = points[Math.min(points.length-1,i+1)]
    if (a !== b) points[i].yaw = Math.atan2(b.x - a.x, a.z - b.z)
  }
  const firstYaw = road(from).yaw + (heading < 0 ? Math.PI : 0)
  const initial = wrapAngle(points[0].yaw - firstYaw)
  if (total > 5 && Math.abs(initial) > 2.35) turns.unshift({ at: 0, turn: initial, name: zone(from) })
  return { points, turns, total, duration, index: 0, to, label, x: end.x, y: end.y, z: end.z, off: 0 }
}

// A city-edge inbound carriageway (e.g. A42) may have no entry inside
// the map. Only propose the adjacent, named carriageway at the same level.
export function itinerary(game, target) {
  const {s,yaw} = game.location
  const heading = Math.cos(game.car.yaw-yaw)<0 ? -1 : 1
  const to = target.to ?? target.s
  const direct = guide(s,heading,to,target.label,game.worksites)
  if (direct || !segmentAt(to).one) return direct
  const p = road(to)
  const other = nearest(p.x,p.z,axis(to).id,22,-1,p.y,
    q=>q.one && !q.private && q.name===zone(to) && Math.cos(p.yaw-q.yaw)<-.85)
  if (!other) return null
  const alternate = guide(s,heading,other.s,target.label,game.worksites)
  if (alternate) alternate.shifted = true
  return alternate
}

// Project onto segments, not just vertices. Height keeps a car on the
// upper deck from completing a route to a tunnel directly beneath it.
export function projectRoute(route, x, z, y) {
  const { points } = route
  let best = Infinity, here = 0, index = route.index
  let distance = Infinity, vertical = Infinity
  for (let i = Math.max(0, route.index - 16); i < Math.min(points.length, route.index + 60); i++) {
    const a = points[i], b = points[i+1] ?? a
    const dx = b.x - a.x, dz = b.z - a.z
    const t = Math.max(0,Math.min(1,((x-a.x)*dx+(z-a.z)*dz)/(dx*dx+dz*dz || 1)))
    const d = (a.x+t*dx-x)**2 + (a.z+t*dz-z)**2
    const h = y === undefined ? 0 : Math.abs(a.y+t*(b.y-a.y)-y)
    const cost = d + h*h*16
    if (cost < best) {
      best = cost
      index = i
      here = a.at + t*(b.at-a.at)
      distance = Math.sqrt(d)
      vertical = h
    }
  }
  return {index,here,distance,vertical}
}

export function follow(route, x, z, y) {
  const {index,here,distance,vertical}=projectRoute(route,x,z,y)
  route.index = index
  route.off = distance
  const next = route.turns.find(t => t.at > here - 4)
  const remaining = route.total - here
  return {
    remaining,
    duration: route.total ? route.duration * remaining / route.total : 0,
    lost: distance > 30 || (distance < 10 && vertical > 3.2),
    arrived: remaining < 16 && distance < 15 && vertical < 2.5,
    turn: next ? { distance: Math.max(0, next.at - here), angle: next.turn, name: next.name } : null
  }
}

export const metres = d => d >= 995 ? (d/1000).toFixed(1).replace('.', ',')+' km' : Math.round(d/5)*5+' m'
export const estimate = seconds => seconds < 60 ? '< 1 min' : Math.round(seconds/60)+' min'

// Closest drivable point to a spot picked on the plan.
export function pick(x, z) {
  return nearest(x, z, -1, 160, -1, undefined, q => !q.private && !q.tunnel) ?? nearest(x, z, -1, 400)
}
