// Cost of the street furniture, without a WebGL context: instances, faces, draw calls
// (one per shape and per material) and build time per tile.
//   node scripts/furniture-budget.mjs [x z radius]
import { terrain, evict } from '../src/terrain.js'
import { size } from '../src/lyon.js'
import { architecture } from '../src/architecture.js'
import { furniture } from '../src/furniture.js'
const wall = { userData: {} }
const materials = { stone: Array(4).fill(wall), church: wall, business: wall, quays: wall, hall: wall, canut: wall, renaissance: wall }
const focus = process.argv.slice(2).map(Number)
let tiles = 0, props = 0, faces = 0, calls = 0, worst = 0, time = 0, signals = 0, lamps = 0, labelled = 0
const shapes = {}, mats = new Map()
for (let i = -24; i < 30; i++) for (let j = -24; j < 32; j++) {
  const x = i * size, z = j * size
  if (focus.length && Math.hypot(x + size / 2 - focus[0], z + size / 2 - focus[1]) > (focus[2] ?? 500)) continue
  evict(x, z)
  const tile = terrain(x, z)
  if (!tile) continue
  // Storefronts need the fronts registered by the buildings of the tile.
  architecture(tile, { face() {}, prop() {}, relief() {} }, materials)
  tiles++
  const used = new Set(), materialsUsed = new Set()
  const batch = {
    prop(x, y, z, w, h, d, c, yaw = 0, shape = 'box', pitch = 0, roll = 0) {
      if (![x, y, z, w, h, d, yaw, pitch, roll].every(Number.isFinite)) throw Error('Invalid instance in ' + tile.key)
      props++
      shapes[shape] = (shapes[shape] ?? 0) + 1
      used.add(shape)
    },
    face(a, b, c, d, tint, material, u, v, uv) {
      if ([a, b, c, ...(d ? [d] : [])].some(p => p.length !== 3 || !Number.isFinite(p[0] + p[1] + p[2]))) throw Error('Invalid face in ' + tile.key)
      if (uv && uv.some(t => !(t >= -1e-6 && t <= 1 + 1e-6) && !material?.map?.wrapS)) throw Error('UV outside the sheet in ' + tile.key)
      faces++
      materialsUsed.add(material)
    }
  }
  const start = performance.now()
  furniture(tile, batch)
  time += performance.now() - start
  if ((batch.signals?.length ?? 0) !== 9 * (batch.signalKeys?.length ?? 0)) throw Error('Signal lamps and keys differ in ' + tile.key)
  signals += batch.signalKeys?.length ?? 0
  lamps += (batch.lamps?.length ?? 0) / 3
  const n = used.size + materialsUsed.size
  calls += n
  worst = Math.max(worst, n)
}
console.log({ tiles, props, faces, 'draw calls per tile': +(calls / tiles).toFixed(2), worst, 'ms per tile': +(time / tiles).toFixed(2), signals, lamps, shapes })
