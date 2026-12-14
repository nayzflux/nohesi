import { network, laneOffset, trafficPose } from '../../src/road.js'
import { civilian } from '../../src/cars.js'
import { writeCity } from './city.mjs'
import { writeFileSync } from 'node:fs'

const graph = new Map()
const id = p => [Math.round(p.x * 10), Math.round(p.z * 10)].join(',')
function node(p) {
  if (!graph.has(id(p))) graph.set(id(p), { ...p, edges: [] })
  return graph.get(id(p))
}

for (const route of network) {
  for (const q of route.segments) {
    if (q.private || q.fast || q.tunnel || q.width < 2.4) continue
    if (q.a.x < 2180 || q.a.x > 3650 || q.a.z < -3100 || q.a.z > -2280) continue
    const a = node(q.a)
    const b = node(q.b)
    a.edges.push({ end: b, q, direction: 1 })
    if (!q.one) b.edges.push({ end: a, q, direction: -1 })
  }
}

function closest([x, z]) {
  const distance = p => Math.hypot(p.x - x, p.z - z)
  return [...graph.values()].sort((a, b) => distance(a) - distance(b))[0]
}

function path(start, end) {
  const cost = new Map([[start, 0]])
  const queue = new Set([start])
  const previous = new Map()
  while (queue.size) {
    const current = [...queue].reduce((a, b) => cost.get(a) < cost.get(b) ? a : b)
    if (current === end) break
    queue.delete(current)
    for (const edge of current.edges) {
      const distance = cost.get(current) + edge.q.len
      if (distance >= (cost.get(edge.end) ?? Infinity)) continue
      cost.set(edge.end, distance)
      previous.set(edge.end, { current, edge })
      queue.add(edge.end)
    }
  }
  const edges = []
  while (end !== start) {
    const step = previous.get(end)
    if (!step) throw new Error('Unreachable intersection ' + id(end))
    edges.unshift(step.edge)
    end = step.current
  }
  return edges
}

const north = [2889, -2859]
const south = [2958, -2642]
const west = [2428, -2712]
const east = [3093, -2636]
const routes = [

  [south, north, [3008, -2894], east],
  [west, [2456, -2923], [2725, -2984], north, south, [2600, -2410]]
]
function loop(points) {
  const nodes = points.map(closest)
  return nodes.flatMap((p, index) => path(p, nodes[(index + 1) % nodes.length]))
}

const paints = [0x9a2521, 0x25405b, 0xc3bfb7, 0xe7e5df]
for (const [type, color] of paints.entries()) {
  const car = civilian(color, type)
  const groups = []
  for (const mesh of car.children) {
    if (!mesh.isMesh || mesh.name || mesh.material.transparent) continue
    const geometry = mesh.geometry.index ? mesh.geometry.toNonIndexed() : mesh.geometry
    const data = geometry.attributes.position
    const positions = []
    // Centre geometry on the movable collision box, facing Unreal +X.
    for (let i = 0; i < data.count; i++) {
      positions.push(3000 - data.getZ(i), 170 + data.getY(i) - 0.75, -2700 + data.getX(i))
    }
    groups.push({
      positions,
      color: mesh.material.color.toArray(),
      roughness: mesh.material.roughness ?? 0.4,
      metallic: mesh.material.metalness ?? 0
    })
  }
  writeCity('Traffic' + type, groups)
}

function trajectory(points) {
  const samples = []
  for (const { q, direction } of loop(points)) {
    const n = Math.ceil(q.len / 2)
    for (let i = 0; i < n; i++) {
      const t = direction === 1 ? i / n : 1 - i / n
      const s = q.s + Math.max(0.001, Math.min(q.len - 0.001, q.len * t))
      const p = trafficPose({ s, offset: laneOffset(s, 0, direction) })
      samples.push([(p.x - 3000) * 100, (p.z + 2700) * 100, (p.y - 170) * 100 + 78])
    }
  }
  // Soften the transition between lane offsets at crossings.
  const at = i => samples[(i + samples.length) % samples.length]
  return samples.map((p, i) => p.map((v, k) =>
    (v * 3 + 2 * at(i - 1)[k] + 2 * at(i + 1)[k] + at(i - 2)[k] + at(i + 2)[k]) / 9
  ))
}

const data = [routes.length]
for (const route of routes) {
  const points = trajectory(route)
  data.push(points.length, ...points.flat())
}
if (!data.every(Number.isFinite)) throw new Error('Bad route')
writeFileSync(new URL('../Content/City/Traffic.bin', import.meta.url), new Float32Array(data))
