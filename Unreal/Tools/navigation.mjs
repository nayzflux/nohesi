// Export the same measured centre lines and one-way restrictions as the web game.
import { network } from '../../src/road.js'
import { writeFileSync } from 'node:fs'

const graph = new Map()
const inside = p => p.x > 2060 && p.x < 3940 && p.z > -3190 && p.z < -2210

function junction(p) {
  const key = [Math.round(p.x * 10), Math.round(p.z * 10)].join(',')
  if (!graph.has(key)) {
    graph.set(key, { ...p, width: 0, out: new Set(), incoming: new Set() })
  }
  return graph.get(key)
}

function connect(a, b) {
  a.out.add(b)
  b.incoming.add(a)
}

for (const route of network) {
  for (const q of route.segments) {
    if (q.private || q.tunnel || q.fast || q.width < 2.4) continue
    if (!inside(q.a) || !inside(q.b)) continue
    const a = junction(q.a)
    const b = junction(q.b)
    if (a === b) continue
    a.width = Math.max(a.width, q.width)
    b.width = Math.max(b.width, q.width)
    connect(a, b)
    if (!q.one) connect(b, a)
  }
}

function closest(nodes, x, z) {
  const distance = p => Math.hypot(p.x - x, p.z - z)
  return nodes.reduce((a, b) => distance(a) < distance(b) ? a : b)
}

// Clipping Lyon at the map limits leaves some isolated segments. Offer
// destinations only where both the outward and return routes are possible.
const all = Array.from(graph.values())
const home = closest(all, 2931, -2721)
function reachable(direction) {
  const seen = new Set([home])
  for (const p of seen) {
    for (const next of p[direction]) seen.add(next)
  }
  return seen
}

const forward = reachable('out')
const backward = reachable('incoming')
const nodes = all.filter(p => forward.has(p) && backward.has(p))
nodes.forEach((p, index) => {
  p.index = index
  p.links = [...p.out].filter(q => forward.has(q) && backward.has(q))
})

const distance = (a, b) => Math.hypot(a.x - b.x, a.z - b.z)

function path(start, end) {
  const cost = new Map([[start, 0]])
  const queue = new Set([start])
  const previous = new Map()
  while (queue.size) {
    const current = [...queue].reduce((a, b) => cost.get(a) < cost.get(b) ? a : b)
    if (current === end) break
    queue.delete(current)
    for (const next of current.links) {
      const length = cost.get(current) + distance(current, next)
      if (length >= (cost.get(next) ?? Infinity)) continue
      cost.set(next, length)
      previous.set(next, current)
      queue.add(next)
    }
  }
  const route = []
  while (end !== start) {
    if (!end) throw new Error('Unreachable race gate')
    route.unshift(end)
    end = previous.get(end)
  }
  return route
}

const west = [2428, -2712]
const north = [2889, -2859]
const south = [2958, -2642]
const east = [3093, -2636]
const races = [
  [[2931, -2721], south, [2620, -2410], west],
  [[2931, -2721], north, [3008, -2894], east, south, [2931, -2721]],
  [[2931, -2721], south, [2600, -2410], west, [2456, -2923], [2725, -2984], north, [2931, -2721]]
]

const data = [0x3156414e, nodes.length]
for (const p of nodes) {
  data.push((p.x - 3000) * 100, (p.z + 2700) * 100, (p.y - 170) * 100, p.width * 100)
  data.push(p.links.length, ...p.links.map(q => q.index))
}

data.push(races.length)
for (const race of races) {
  const knots = race.map(([x, z]) => closest(nodes, x, z))
  const track = [knots[0]]
  for (const end of knots.slice(1)) track.push(...path(track.at(-1), end))
  const length = track.slice(1).reduce((sum, p, i) => sum + distance(p, track[i]), 0)
  if (track.some((p, i) => i > 1 && p === track[i - 2])) throw new Error('U-turn')
  console.log(track.length, 'vertices,', Math.round(length), 'm')
  data.push(track.length, ...track.map(p => p.index))
}

if (!data.every(Number.isFinite)) throw new Error('Invalid road vertex')
const target = new URL('../Content/City/Navigation.bin', import.meta.url)
writeFileSync(target, Int32Array.from(data, Math.round))
console.log(nodes.length, 'routable vertices')

