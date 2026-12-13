import { network, junctions, segmentAt, axis, road, nearest, zone } from './road.js'

// Route guidance over the street graph: junctions are nodes, the stretches of
// road between two junctions are edges weighted by travel time.
let graph

function build() {
  const edges = new Map()
  const idOf = new Map()
  // Decks crossing at the same spot are different nodes: split entries by altitude.
  for (const [key, entries] of junctions) {
    const sorted = [...entries].sort((a, b) => a.y - b.y)
    let level = 0
    sorted.forEach((e, i) => {
      if (i && e.y - sorted[i - 1].y > 2.5) level++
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
      const time = length / (q.fast ? 27 : q.major ? 13.5 : 9) * (q.private ? 6 : 1)
      add(a.node, { to: b.node, id: route.id, a: a.s, b: b.s, time, length })
      if (!q.one) add(b.node, { to: a.node, id: route.id, a: b.s, b: a.s, time, length })
    }
  }
  return { edges, idOf }
}

// Ways out of a point on a road: to the next junction, and back to the previous one on a two-way street.
function hops(s) {
  const route = axis(s)
  const q = segmentAt(s)
  const speed = q.fast ? 27 : q.major ? 13.5 : 9
  const out = []
  const after = route.nodes.find(n => n.s >= s) ?? (route.loop ? route.nodes[0] : null)
  const before = [...route.nodes].reverse().find(n => n.s <= s) ?? (route.loop ? route.nodes.at(-1) : null)
  if (after) {
    const length = after.s >= s ? after.s - s : route.size - (s - after.s)
    out.push({ node: graph.idOf.get(route.id + ':' + after.s), id: route.id, a: s, b: after.s, length, time: length / speed, forward: true })
  }
  if (before && !q.one) {
    const length = before.s <= s ? s - before.s : route.size - (before.s - s)
    out.push({ node: graph.idOf.get(route.id + ':' + before.s), id: route.id, a: s, b: before.s, length, time: length / speed, forward: false })
  }
  return out
}

function search(from, heading, to) {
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
    const cost = hop.time + (hop.forward === heading > 0 ? 0 : 9)
    if (cost < (best.get(hop.node) ?? Infinity)) {
      best.set(hop.node, cost)
      via.set(hop.node, { piece: hop, from: null })
      push(cost, hop.node)
    }
  }
  // The destination is reached from either junction around it.
  const goals = new Map()
  for (const hop of hops(to)) if (hop.forward || !segmentAt(to).one) goals.set(hop.node, hop)
  for (const hop of hops(to)) if (!hop.forward) goals.set(hop.node, hop)
  const same = axis(from).id === axis(to).id
  let finish = null
  if (same) {
    const q = segmentAt(from)
    const ahead = (to - from) * heading
    if (ahead > 0 && (heading > 0 || !q.one)) finish = { cost: ahead / 13, node: null }
  }
  while (heap.length) {
    const [cost, node] = pop()
    if (cost > (best.get(node) ?? Infinity)) continue
    if (finish && cost >= finish.cost) break
    const goal = goals.get(node)
    if (goal && (!finish || cost + goal.time < finish.cost)) finish = { cost: cost + goal.time, node, goal }
    for (const edge of edges.get(node) || []) {
      const next = cost + edge.time
      if (next < (best.get(edge.to) ?? Infinity)) {
        best.set(edge.to, next)
        via.set(edge.to, { piece: edge, from: node })
        push(next, edge.to)
      }
    }
  }
  if (!finish) return null
  if (finish.node === null) return [{ id: axis(from).id, a: from, b: to }]
  const pieces = [{ id: finish.goal.id, a: finish.goal.b, b: to }]
  for (let node = finish.node; node !== null;) {
    const step = via.get(node)
    pieces.unshift({ id: step.piece.id, a: step.piece.a, b: step.piece.b })
    node = step.from
  }
  return pieces
}

// Guidance from a position on the network to another, as a polyline with distances and turns.
export function guide(from, heading, to, label = '') {
  const pieces = search(from, heading, to)
  if (!pieces) return null
  const points = []
  const turns = []
  let total = 0
  let last
  for (const piece of pieces) {
    const route = network[piece.id]
    let span = piece.b - piece.a
    // On the ring the short way round may cross its seam.
    if (route.loop && segmentAt(piece.a).one && span < 0) span += route.size
    const direction = span < 0 ? -1 : 1
    const steps = Math.max(1, Math.ceil(Math.abs(span) / 6))
    const before = points.length
    for (let i = 0; i <= steps; i++) {
      let s = piece.a + span * i / steps
      if (route.loop) s = route.start + ((s - route.start) % route.size + route.size) % route.size
      const q = segmentAt(s)
      const p = road(s, q.one ? 0 : direction * q.width / 2)
      const yaw = p.yaw + (direction < 0 ? Math.PI : 0)
      if (last) {
        const gap = Math.hypot(p.x - last.x, p.z - last.z)
        if (gap < 0.3 && i === 0) continue
        total += gap
      }
      last = { x: p.x, y: p.y, z: p.z, yaw, at: total, s }
      points.push(last)
    }
    if (before && points.length > before) {
      const a = points[before - 1], b = points[Math.min(points.length - 1, before + 1)]
      const turn = Math.atan2(Math.sin(b.yaw - a.yaw), Math.cos(b.yaw - a.yaw))
      if (Math.abs(turn) > 0.42) turns.push({ at: a.at, turn, name: zone(b.s) })
    }
  }
  const end = road(to)
  return { points, turns, total, index: 0, to, label, x: end.x, y: end.y, z: end.z, off: 0 }
}

// Follow the car along the route: returns what the driver needs to know now.
export function follow(route, x, z) {
  const { points } = route
  let best = Infinity
  let index = route.index
  for (let i = Math.max(0, route.index - 6); i < Math.min(points.length, route.index + 45); i++) {
    const d = (points[i].x - x) ** 2 + (points[i].z - z) ** 2
    if (d < best) {
      best = d
      index = i
    }
  }
  route.index = index
  route.off = Math.sqrt(best)
  const here = points[index].at
  const next = route.turns.find(t => t.at > here - 4)
  return {
    remaining: route.total - here,
    lost: route.off > 48,
    arrived: route.total - here < 22 && route.off < 30,
    turn: next ? { distance: Math.max(0, next.at - here), angle: next.turn, name: next.name } : null
  }
}

// Closest drivable point to a spot picked on the plan.
export function pick(x, z) {
  return nearest(x, z, -1, 160, -1, undefined, q => !q.private && !q.tunnel) ?? nearest(x, z, -1, 400)
}
