// Run from the repository root with node Unreal/Tools/buildings.mjs.
// Use the game's near geometry, including the measured campus landmarks,
// instead of flattening the building footprints into extruded blocks.
import { readFileSync } from 'node:fs'
import * as THREE from 'three'
import { FontLoader } from 'three/addons/loaders/FontLoader.js'
import { architecture } from '../../src/architecture.js'
import { probe } from '../../src/facades.js'
import { size } from '../../src/lyon.js'
import { terrain } from '../../src/terrain.js'
import { entranceProfile } from '../../src/opening-relief.js'
import { localBatches, writeCity } from './city.mjs'

const west = 2050
const east = 3950
const north = -3200
const south = -2200

function inside(x, z) {
  return x >= west && x <= east && z >= north && z <= south
}

// Use a shared set of finishes for the thousands of subtly different
// survey colours. Keep the warm brick, concrete, zinc and enamel distinct.
const palette = [
  0x242729, 0x34383b, 0x414951, 0x555757, 0x646765, 0x737573,
  0x828381, 0x929798, 0xa2a39f, 0xb3b6b5, 0xced3d1, 0xe7ebeb,
  0x55453d, 0x756960, 0x858078, 0x959085, 0xa7a195, 0xb9b4a8,
  0xcac6b9, 0xd8d5ca, 0xe7e2d6, 0xf3f0e9, 0xffffff,
  0x873936, 0x8e5840, 0xa86345, 0xb37c61, 0xc3916d, 0xd7b684,
  0xc4a08c, 0xdac5ac, 0xe9d6bc, 0xefdfd1, 0xf5c240, 0xcf3a29,
  0x243b4c, 0x324d5f, 0x476479, 0x567388, 0x65727a, 0x82919c,
  0x9ca6ae, 0x9eb7c1, 0x17618a, 0x344c6b, 0x35685d, 0x9cac56
]
const mapped = new Map()
const groups = new Map()

function colourDistance(a, b) {
  const r = (a >> 16) - (b >> 16)
  const g = ((a >> 8) & 255) - ((b >> 8) & 255)
  const blue = (a & 255) - (b & 255)
  return r * r + g * g + blue * blue
}

function paint(tint, collision = false, glass = false) {
  if (!mapped.has(tint)) {
    const nearest = palette.reduce((best, sample) => {
      if (colourDistance(sample, tint) < colourDistance(best, tint)) return sample
      return best
    })
    mapped.set(tint, nearest)
  }
  const hex = mapped.get(tint)
  const key = [hex, collision, glass].join('/')
  if (!groups.has(key)) {
    const metal = [0x9ca6ae, 0x65727a, 0x414951, 0x34383b].includes(hex)
    const color = new THREE.Color(hex).multiplyScalar(glass ? 0.62 : 0.85)
    groups.set(key, {
      color: color.toArray(),
      roughness: glass ? 0.12 : metal ? 0.38 : 0.81,
      metallic: glass ? 0.34 : metal ? 0.65 : 0,
      collision,
      positions: []
    })
  }
  return groups.get(key).positions
}

// Only let car-height geometry participate in the collision cook.
// Leave the space under the overhead galleries open.
function face(a, b, c, d, tint, material, u, v, uv) {
  const vertices = d ? [a, b, c, d] : [a, b, c]
  if (!vertices.every(([x, y, z]) => inside(x, z))) return
  if (material?.alphaTest > 0) {
    if (material.alphaTest === 0.38 && uv) {
      sign(a, b, d, tint, uv)
    }
    return
  }
  const glass = Boolean(material?.userData.glazing)
  const bottom = Math.min(...vertices.map(point => point[1]))
  const top = Math.max(...vertices.map(point => point[1]))
  const solid = !glass && top > 163 && bottom < 177 && top - bottom > 0.3
  const positions = paint(tint, solid, glass)
  positions.push(...a, ...b, ...c)
  if (d) positions.push(...a, ...c, ...d)
}

const box = new THREE.BoxGeometry()
const drum = new THREE.CylinderGeometry(0.5, 0.5, 1, 12)
const transform = new THREE.Object3D()
const point = new THREE.Vector3()

function prop(x, y, z, width, height, depth, tint, yaw = 0, shape = 'box', pitch = 0, roll = 0) {
  if (!inside(x, z)) return
  transform.position.set(x, y, z)
  transform.rotation.set(pitch, -yaw, roll, 'YXZ')
  transform.scale.set(width, height, depth)
  transform.updateMatrix()

  const geometry = shape === 'drum' ? drum : box
  const vertices = []
  for (let i = 0; i < geometry.attributes.position.count; i++) {
    point.fromBufferAttribute(geometry.attributes.position, i)
    point.applyMatrix4(transform.matrix)
    if (!inside(point.x, point.z)) return
    vertices.push(point.toArray())
  }
  const pier = shape !== 'joinery' && height > 1 && width > 0.15 && depth > 0.15
  const solid = pier && y - height / 2 < 177 && y + height / 2 > 163
  const positions = paint(tint, solid)
  for (const index of geometry.index.array) {
    positions.push(...vertices[index])
  }
}

// The browser paints one row per sign on the campus-kit atlas.
// Triangulate actual lettering here so Unreal needs no Canvas2D.
const names = [
  'BU', 'CPE', 'I-FACTORY', 'BIBLIOTHÈQUE MARIE CURIE', 'INSA DE LYON',
  'IRÈNE JOLIOT-CURIE', 'LA ROTONDE', 'QUAI 43', 'ATRIUM', 'CONDORCET',
  'DOUBLE MIXTE', 'GALILÉE', 'MDE', 'LE PATIO', 'INSA LYON', 'DÉAMBULATOIRE'
]
const fontPath = import.meta.resolve('three/examples/fonts/helvetiker_bold.typeface.json')
const font = new FontLoader().parse(JSON.parse(readFileSync(new URL(fontPath), 'utf8')))

function sign(a, b, d, tint, uv) {
  const name = names[Math.round((1 - uv[1]) * names.length) - 1]
  const geometry = new THREE.ShapeGeometry(font.generateShapes(name, 1), 4)
  geometry.computeBoundingBox()
  const bounds = geometry.boundingBox
  const positions = paint(tint)
  for (const index of geometry.index.array) {
    point.fromBufferAttribute(geometry.attributes.position, index)
    bounds.getParameter(point, point)
    for (let axis = 0; axis < 3; axis++) {
      const along = (b[axis] - a[axis]) * point.x
      const up = (d[axis] - a[axis]) * (0.12 + 0.76 * point.y)
      positions.push(a[axis] + along + up)
    }
  }
  geometry.dispose()
}

// The Three.js shader draws the surveyed openings in the wall UV frame.
// Bake that measurement table to actual reflective panes and mullions.
const glazing = [0x324d5f, 0x476479, 0x243b4c, 0x567388]
let openings = 0

function windows(wall) {
  if (wall.row === undefined || !wall.bands || wall.inclined) return
  const side = wall.record.scan.side
  if (!side) return
  const { left, plane, dx, dz, base } = wall

  function panel(u, v, w, h, offset, positions) {
    const distance = plane + side * offset
    const x = (left + u) * dx - distance * dz
    const z = (left + u) * dz + distance * dx
    const endX = x + w * dx
    const endZ = z + w * dz
    const y = base + v
    if (!inside(x, z) || !inside(endX, endZ)) return
    positions.push(x, y, z, endX, y, endZ, endX, y + h, endZ)
    positions.push(x, y, z, endX, y + h, endZ, x, y + h, z)
  }

  for (const row of wall.bands) {
    for (const opening of row) {
      const { x, y, w, h } = opening
      if (w < 0.17 || h < 0.17) continue
      const u = x - w / 2
      const depth = opening.reveal ? -entranceProfile(opening).d : 0
      const seed = Math.abs(Math.round((left + x) * 23 + y * 13))
      const glass = paint(glazing[seed % glazing.length], false, true)
      const frame = paint(0x34383b)
      panel(u, y, w, h, depth + 0.024, frame)
      panel(u + 0.045, y + 0.05, w - 0.09, h - 0.1, depth + 0.036, glass)
      if (w > 1.15) panel(x - 0.017, y, 0.034, h, depth + 0.048, frame)
      if (h > 2.2) panel(u, y + h - 0.5, w, 0.04, depth + 0.05, frame)
      openings++
    }
  }
}

const masonry = { userData: {} }
const materials = {
  stone: Array(4).fill(masonry),
  church: masonry,
  business: masonry,
  quays: masonry,
  hall: masonry,
  canut: masonry,
  renaissance: masonry
}
const batch = { face, prop, decoration: prop }
const walls = new Set()
probe.wall = (tile, kind, id, index, wall) => {
  walls.add(wall.surface ?? wall)
}
for (let i = Math.floor(west / size); i <= Math.floor(east / size); i++) {
  for (let j = Math.floor(north / size); j <= Math.floor(south / size); j++) {
    const tile = terrain(i * size, j * size)
    if (!tile) continue
    architecture(tile, batch, materials)
    for (const wall of walls) windows(wall)
    walls.clear()
  }
}
delete probe.wall
if (openings === 0) throw new Error('Missing surveyed openings')
// The survey contains a few slivers at clipped wall edges. Reject these
// at float32 precision before the physics mesh is cooked.
function removeSlivers(positions) {
  const a = new THREE.Vector3()
  const b = new THREE.Vector3()
  const c = new THREE.Vector3()
  function read(vertex, index) {
    vertex.set(
      Math.fround((positions[index] - 3000) * 100),
      Math.fround((positions[index + 1] - 170) * 100),
      Math.fround((positions[index + 2] + 2700) * 100)
    )
  }
  let end = 0
  for (let i = 0; i < positions.length; i += 9) {
    read(a, i)
    read(b, i + 3)
    read(c, i + 6)
    if (b.sub(a).cross(c.sub(a)).lengthSq() < 0.0001) continue
    if (end !== i) positions.copyWithin(end, i, i + 9)
    end += 9
  }
  positions.length = end
}

for (const group of groups.values()) removeSlivers(group.positions)
writeCity('Buildings', localBatches(groups.values()))
