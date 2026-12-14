// Run from the repository root with node Unreal/Tools/streets.mjs.
// Reuse the game's surveyed alignments, draped paths and road cut geometry.
import * as THREE from 'three'
import { size } from '../../src/lyon.js'
import { terrain, surface, streets, streetBorders, water, paths } from '../../src/terrain.js'
import { decal } from '../../src/map-mesh.js'
import { paint } from '../../src/markings.js'
import { cycleMaterial } from '../../src/cycle-markings.js'
import { kit, bench, streetLamp } from '../../src/fixtures.js'
import { fixtures } from '../../src/placement.js'
import { treeProfile } from '../../src/tree.js'
import { insideCourt, drawCampusGrounds } from '../../src/campus-grounds.js'
import { localBatches, writeCity } from './city.mjs'

const within = (x, z) => x >= 2050 && x <= 3950 && z >= -3200 && z <= -2200
const groups = new Map()
const asphalt = {}
const pathBlocks = new Set()

function material(tint, collision = false, roughness = 0.82, metallic = 0, surface = 0) {
  const key = [tint, collision, roughness, metallic, surface].join('/')
  if (!groups.has(key)) {
    const color = new THREE.Color(tint).toArray()
    groups.set(key, { color, collision, roughness, metallic, surface, positions: [] })
  }
  return groups.get(key).positions
}

// Translate the browser's texture-backed surfaces to physical base colours.
// Skip transparent text and net quads, otherwise they form opaque rectangles.
function face(a, b, c, d, tint, mat, u, v, uv) {
  const x = (a[0] + b[0] + c[0]) / 3
  const z = (a[2] + b[2] + c[2]) / 3
  if (!within(x, z) || mat === paint || mat?.transparent) return
  let roughness = 0.82
  const collision = !mat?.polygonOffset
  if (mat === asphalt) {
    tint = 0x48494c
    roughness = 0.69
  } else if (mat === cycleMaterial) {
    const slot = Math.floor(uv[0] * 8)
    if (slot > 4) return
    tint = slot === 4 ? 0x747c68 : 0x984f42
  } else if (mat === water) {
    tint = 0x41676c
    roughness = 0.18
  } else if (mat?.map && mat !== decal) {
    if (mat.alphaTest) return
    tint = mat.polygonOffset ? 0x73845a : 0xa39e94
  }
  const p = material(tint, collision, roughness, 0, mat === asphalt ? 1 : 0)
  p.push(...a, ...b, ...c)
  if (d) p.push(...a, ...c, ...d)
}

// The flat tram tracks are painted in the original game. Intersect their
// transverse UV coordinates with each triangle, including at road crossings,
// to recover both rails without cutting a chord across the terrain.
function drawRails(points, uv) {
  for (const centre of [0.24, 0.76]) {
    const ends = []
    for (let i = 0; i < 3; i++) {
      const j = (i + 1) % 3
      const u = uv[2 * i]
      const v = uv[2 * j]
      if ((u < centre) === (v < centre)) continue
      const fraction = (centre - u) / (v - u)
      ends.push(points[i].map((x, axis) => x + (points[j][axis] - x) * fraction))
    }
    if (ends.length !== 2) continue
    const [a, b] = ends
    const dx = b[0] - a[0]
    const dz = b[2] - a[2]
    const length = Math.hypot(dx, dz)
    if (length < 0.005) continue
    function edge(point, offset) {
      return [
        point[0] - dz * offset / length,
        point[1] + 0.009,
        point[2] + dx * offset / length
      ]
    }
    const p = edge(a, -0.048)
    const q = edge(a, 0.048)
    const r = edge(b, 0.048)
    const s = edge(b, -0.048)
    material(0x767778, false, 0.31, 0.72).push(...p, ...q, ...r, ...p, ...r, ...s)
  }
}

function pathFace(a, b, c, d, tint, mat, u, v, uv) {
  const x = Math.floor((a[0] + b[0] + c[0]) / 12)
  const z = Math.floor((a[2] + b[2] + c[2]) / 12)
  pathBlocks.add(x * 10000 + z)
  if (mat?.map && mat.polygonOffset && mat !== cycleMaterial && uv && !d && within(a[0], a[2])) {
    drawRails([a, b, c], uv)
  }
  face(a, b, c, d, tint, mat, u, v, uv)
}

// Keep all surveyed points by kerbs and draped paths. Coarsen the open
// ground to four metres, stitching split edges to the finer grid.
function relief(x, z, step, n, h, land, fallback, openings, hidden, cuts) {
  const row = n + 1
  const fine = new Set()
  const point = k => [x + (k % row) * step, h[k], z + Math.floor(k / row) * step]
  // Interpolate lawn coverage on the same triangles that carry the paths.
  // Split the grass at a continuous contour, including on trimmed cells.
  const grass = new Set([0x829954, 0x98a26c, 0x86975a])
  const coverage = new Float32Array(h.length)
  for (let j = 0; j <= n; j++) {
    for (let i = 0; i <= n; i++) {
      let sum = 0
      for (const u of [i - 1, i]) {
        for (const v of [j - 1, j]) {
          const index = Math.max(0, Math.min(n - 1, v)) * n + Math.max(0, Math.min(n - 1, u))
          if (grass.has(land[index])) sum++
        }
      }
      coverage[j * row + i] = sum / 4
    }
  }

  function lawnWeight(p) {
    const u = (p[0] - x) / step
    const v = (p[2] - z) / step
    const i = Math.max(0, Math.min(n - 1, Math.floor(u)))
    const j = Math.max(0, Math.min(n - 1, Math.floor(v)))
    const k = j * row + i
    const upper = coverage[k] + (coverage[k + 1] - coverage[k]) * (u - i)
    const lower = coverage[k + row] + (coverage[k + row + 1] - coverage[k + row]) * (u - i)
    return upper + (lower - upper) * (v - j) - 0.53
  }

  const lawn = material(0x677c46, true)
  const paving = material(0xa9a294, true, 0.82, 0, 2)
  function groundTriangle(a, b, c) {
    const values = [lawnWeight(a), lawnWeight(b), lawnWeight(c)]
    if (Math.min(...values) >= 0) {
      lawn.push(...a, ...b, ...c)
      return
    }
    if (Math.max(...values) <= 0) {
      paving.push(...a, ...b, ...c)
      return
    }
    const corners = [a, b, c]
    const green = []
    const stone = []
    for (let i = 0; i < 3; i++) {
      const j = (i + 1) % 3
      if (values[i] >= 0) green.push(corners[i])
      else stone.push(corners[i])
      if ((values[i] >= 0) === (values[j] >= 0)) continue
      const t = values[i] / (values[i] - values[j])
      const intersection = corners[i].map((v, axis) => v + t * (corners[j][axis] - v))
      green.push(intersection)
      stone.push(intersection)
    }
    for (const polygon of [green, stone]) {
      const target = polygon === green ? lawn : paving
      target.push(...polygon[0], ...polygon[1], ...polygon[2])
      if (polygon.length === 4) target.push(...polygon[0], ...polygon[2], ...polygon[3])
    }
  }

  function groundQuad(a, b, c, d) {
    groundTriangle(a, b, c)
    groundTriangle(a, c, d)
  }

  function keep(k) {
    const [a, , b] = point(k)
    if (pathBlocks.has(a / 4 * 10000 + b / 4)) return true
    if (Math.abs(h[k + row + 1] - (h[k] + h[k + row * 2 + 2]) / 2) > 0.23) return true
    for (const cell of [k, k + 1, k + row, k + row + 1]) {
      if (hidden.has(cell) || openings?.has(cell) || cuts.has(cell)) return true
    }
    return false
  }
  for (let j = 0; j < n; j += 2) {
    for (let i = 0; i < n; i += 2) {
      const k = j * row + i
      if (keep(k)) fine.add(k)
    }
  }
  for (let j = 0; j < n; j += 2) {
    for (let i = 0; i < n; i += 2) {
      const k = j * row + i
      if (!within(x + i * step + step, z + j * step + step)) continue
      if (fine.has(k)) {
        for (const cell of [k, k + 1, k + row, k + row + 1]) {
          if (hidden.has(cell)) continue
          const tris = cuts.get(cell)
          if (tris) {
            for (let index = 0; index < tris.length; index += 3) {
              groundTriangle(tris[index], tris[index + 1], tris[index + 2])
            }
          } else {
            groundQuad(point(cell), point(cell + row), point(cell + row + 1), point(cell + 1))
          }
        }
        continue
      }
      const ring = [k]
      if (!i || fine.has(k - 2)) ring.push(k + row)
      ring.push(k + 2 * row)
      if (j === n - 2 || fine.has(k + 2 * row)) ring.push(k + 2 * row + 1)
      ring.push(k + 2 * row + 2)
      if (i === n - 2 || fine.has(k + 2)) ring.push(k + row + 2)
      ring.push(k + 2)
      if (!j || fine.has(k - 2 * row)) ring.push(k + 1)
      if (ring.length === 4) {
        groundQuad(...ring.map(point))
      } else {
        for (let t = 0; t < ring.length; t++) {
          groundTriangle(point(k + row + 1), point(ring[t]), point(ring[(t + 1) % ring.length]))
        }
      }
    }
  }
}

const obstacles = new Map()
const shapes = {
  box: new THREE.BoxGeometry(),
  drum: new THREE.CylinderGeometry(0.5, 0.5, 1, 6),
  taper: new THREE.CylinderGeometry(0.29, 0.5, 1, 6),
  trunk: new THREE.CylinderGeometry(0.29, 0.5, 1, 10, 1, true),
  crown: new THREE.IcosahedronGeometry(0.55),
  dome: new THREE.IcosahedronGeometry(0.5),
  spire: new THREE.ConeGeometry(0.5, 1, 6)
}
for (const [key, geometry] of Object.entries(shapes)) {
  if (geometry.index) shapes[key] = geometry.toNonIndexed()
}
const v = new THREE.Vector3()
const rotation = new THREE.Euler()
function prop(x, y, z, w, h, d, tint, yaw = 0, shape = 'box', pitch = 0, roll = 0) {
  if (!within(x, z)) return
  if (!obstacles.has(tint)) {
    obstacles.set(tint, { positions: [], color: new THREE.Color(tint).toArray(), collision: true })
  }
  const p = obstacles.get(tint).positions
  const vertices = shapes[shape].attributes.position
  rotation.set(pitch, -yaw, roll, 'YXZ')
  for (let i = 0; i < vertices.count; i++) {
    v.fromBufferAttribute(vertices, i)
    v.set(v.x * w, v.y * h, v.z * d).applyEuler(rotation)
    p.push(x + v.x, y + v.y, z + v.z)
  }
}

const leaves = [0x6a8739, 0x597c38, 0x738a42, 0x849e52, 0x466834, 0x52703a]
const clusters = new Map()

// Each card runs from the branch junction towards the outside of the crown.
// Keep its six vertices together for the UV pattern in City.cpp.
function tree({ x, y, z, point, kind }) {
  if (kind === 'wood' && insideCourt(x, z)) return
  const { h, diameter, thick, seed } = treeProfile(point)
  const angle = seed % 628 / 100
  prop(x, y + h * 0.31 - 0.15, z, thick, h * 0.62 + 0.3, thick, 0x584a3c, angle, 'trunk')
  const canopy = Math.min(diameter, h * 0.8)
  const shade = seed % leaves.length
  const count = kind === 'wood' ? 8 : 15
  const halfWidth = canopy * 0.41
  for (let i = 0; i < count; i++) {
    const a = angle + i * 2.4
    const layer = i / count
    const radius = canopy * 0.5 * (1 - layer ** 3)
    const top = y + h * (0.62 + 0.51 * layer + 0.055 * Math.sin(i * 3.8))
    const bottom = y + h * (0.32 + 0.23 * layer)
    const tipX = x + Math.cos(a) * radius
    const tipZ = z + Math.sin(a) * radius
    const twist = a + 0.83 * Math.cos(i * 1.75)
    const dx = Math.sin(twist) * halfWidth
    const dz = -Math.cos(twist) * halfWidth
    const lowLeft = [x - dx, bottom, z - dz]
    const lowRight = [x + dx, bottom, z + dz]
    const highLeft = [tipX - dx, top, tipZ - dz]
    const highRight = [tipX + dx, top, tipZ + dz]
    const tint = leaves[(shade + i % 2) % leaves.length]
    const key = [tint, Math.floor(x / 300), Math.floor(z / 300)].join('/')
    if (!clusters.has(key)) {
      clusters.set(key, { positions: [], color: new THREE.Color(tint).toArray() })
    }
    const p = clusters.get(key).positions
    p.push(...lowLeft, ...highLeft, ...highRight, ...lowLeft, ...highRight, ...lowRight)
  }
}

function furniture(tile) {
  for (const f of fixtures(tile)) {
    const { x, y, z, kind, yaw, side } = f
    if (!within(x, z)) continue
    const steel = 0x3c4143
    function add(offset, up, w, h, d, tint, shape) {
      prop(x + Math.cos(yaw) * offset, y + up, z + Math.sin(yaw) * offset, w, h, d, tint, yaw, shape)
    }
    if (kind === 'tree' || kind === 'wood') {
      tree(f)
    } else if (kind === 'street_lamp') {
      const lamp = kit({ prop, lamp() {} }, x, y, z, yaw)
      streetLamp(lamp, side, 'mast', 6.6)
    } else if (kind === 'bench') {
      bench(kit({ prop }, x, y, z, yaw))
    } else if (kind === 'bollard') {
      add(0, 0.42, 0.1, 1.17, 0.1, steel)
      add(0, 0.9, 0.11, 0.09, 0.11, 0xe9e9de)
    } else if (kind === 'traffic_signals') {
      add(0, 1.5, 0.14, 3.35, 0.14, steel)
      add(0, 3.25, 0.37, 1.05, 0.33, 0x191c1f)
      add(0, 3.56, 0.21, 0.21, 0.4, 0xbc2518, 'dome')
    }
  }
}

const tiles = []
for (let i = 8; i <= 16; i++) {
  for (let j = -14; j <= -10; j++) {
    tiles.push(terrain(i * size, j * size))
  }
}

const batch = { face, prop, decoration: prop, relief, terrainMesh: true }
function bake(name, draw) {
  const count = () => Array.from(groups.values()).reduce((sum, group) => sum + group.positions.length / 9, 0)
  const before = count()
  for (const tile of tiles) {
    draw(tile)
  }
  console.log(name, count() - before)
}

// Drape paths over the final cut terrain, including neighbouring tiles.
// The uncut DEM intersects sidewalks and hides parts of the cycle lane.
for (const tile of tiles) streetBorders(tile)

bake('Roads', tile => streets(tile, batch, asphalt))
bake('Paths', tile => paths(tile, { ...batch, face: pathFace }))
bake('Terrain', tile => surface(tile, batch))
bake('Grounds', tile => drawCampusGrounds(tile, batch))
bake('Furniture', furniture)
// The runtime creates a separate primitive per group. Limit the bounds
// of the dense meshes so streets behind the driver can be culled together.
function* districts() {
  for (const group of groups.values()) {
    const p = group.positions
    const divide = p.length > 90000
    const zones = new Map()
    for (let i = 0; i < p.length; i += 9) {
      const dx = p[i + 3] - p[i]
      const dy = p[i + 4] - p[i + 1]
      const dz = p[i + 5] - p[i + 2]
      const ex = p[i + 6] - p[i]
      const ey = p[i + 7] - p[i + 1]
      const ez = p[i + 8] - p[i + 2]
      const area = Math.hypot(dy * ez - dz * ey, dz * ex - dx * ez, dx * ey - dy * ex)
      if (area < 0.0001) continue
      const x = THREE.MathUtils.clamp(Math.floor((p[i] - 2050) / 475), 0, 3)
      const z = THREE.MathUtils.clamp(Math.floor((p[i + 2] + 3200) / 500), 0, 1)
      const key = divide ? x * 2 + z : 0
      if (!zones.has(key)) zones.set(key, [])
      const dest = zones.get(key)
      for (let j = 0; j < 9; j++) dest.push(p[i + j])
    }
    for (const positions of zones.values()) {
      yield { ...group, positions }
    }
  }
}

writeCity('Streets', districts())

writeCity('Foliage', clusters.values())
writeCity('Furniture', localBatches(obstacles.values()))
