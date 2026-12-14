// List every wall the game builds, in the order and frame used at run time,
// for the offline facade survey (scripts/geo/facade_survey.py).
// Usage: node scripts/facade-walls.mjs [output folder] [x z radius]
import { writeFileSync, mkdirSync } from 'node:fs'
import { architecture } from '../src/architecture.js'
import { terrain, evict, ground } from '../src/terrain.js'
import { probe, surveyable, footprintKey } from '../src/facades.js'
import { size } from '../src/lyon.js'

const output = process.argv[2] ?? 'F:/lyon-work/facades/walls'
const focus = process.argv.slice(3).map(Number)
mkdirSync(output, { recursive: true })
const wall = { userData: {} }
const materials = { stone: Array(4).fill(wall), church: wall, business: wall, quays: wall, hall: wall, canut: wall, renaissance: wall }
const builder = { face() {}, prop() {} }
const round = v => Math.round(v * 1000) / 1000
let current
let total = 0

probe.model = (tile, id, layout, points, indices) => {
  const groups = [...layout.groups.values()]
  const area = new Map(groups.map(g => [g, [0, 0]]))
  for (let i = 0; i < indices.length; i += 3) {
    const group = layout.faces[i / 3]
    if (!group) continue
    const a = points[indices[i]], b = points[indices[i + 1]], c = points[indices[i + 2]]
    const nx = (b[1] - a[1]) * (c[2] - a[2]) - (b[2] - a[2]) * (c[1] - a[1])
    const nz = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    const sum = area.get(group)
    // Signed area along the canonical normal (-dz, dx), and its magnitude.
    sum[0] += (-nx * group.dz + nz * group.dx) / 2
    sum[1] += Math.hypot(nx, nz) / 2
  }
  let x = 0, z = 0
  for (const p of points) { x += p[0]; z += p[2] }
  const walls = []
  for (const g of groups) {
    if (!surveyable(g)) continue
    const [signed, covered] = area.get(g)
    const mid = (g.left + g.right) / 2
    const street = ground(mid * g.dx - g.plane * g.dz, mid * g.dz + g.plane * g.dx)
    // Rotating the complete Lyon coordinate by a rounded normal shifts
    // windows by metres at the edge of town. Keep the two unit vectors.
    walls.push([g.dx, g.dz, ...[g.plane, g.left, g.right, g.base, g.top, signed, covered, street].map(round)])
  }
  total += walls.length
  current.models.push({ id, x: round(x / points.length), z: round(z / points.length), walls })
}

probe.footprint = (tile, rings, info) => {
  const walls = []
  rings.forEach((ring, r) => {
    for (let i = 0; i < ring.length; i += 2) {
      const j = (i + 2) % ring.length
      const ax = ring[i] / 10, az = ring[i + 1] / 10, bx = ring[j] / 10, bz = ring[j + 1] / 10
      walls.push([r, ax, az, bx, bz, round(ground((ax + bx) / 2, (az + bz) / 2))])
    }
  })
  total += walls.length
  current.footprints.push({
    key: footprintKey(rings), base: round(info.base), eave: round(info.eave), top: round(info.top),
    style: info.style, pitched: info.pitched ? 1 : 0, clearance: info.clearance, walls
  })
}

let tiles = 0
for (let i = -24; i < 30; i++) for (let j = -24; j < 32; j++) {
  const x = i * size, z = j * size
  if (focus.length && Math.hypot(x + size / 2 - focus[0], z + size / 2 - focus[1]) > (focus[2] ?? 500)) continue
  evict(x, z)
  const tile = terrain(x, z)
  if (!tile) continue
  current = { key: tile.key, x0: tile.x0, z0: tile.z0, models: [], footprints: [] }
  architecture(tile, builder, materials)
  if (current.models.length || current.footprints.length) {
    writeFileSync(output + '/' + tile.key + '.json', JSON.stringify(current))
  }
  if (++tiles % 300 === 0) console.log(tiles, 'tiles', total, 'walls')
}
console.log(tiles, 'tiles', total, 'walls')
