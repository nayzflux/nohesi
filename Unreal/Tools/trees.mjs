// Run from the repository root with node Unreal/Tools/trees.mjs.
import { writeFileSync } from 'node:fs'
import { size } from '../../src/lyon.js'
import { terrain, streetBorders } from '../../src/terrain.js'
import { fixtures } from '../../src/placement.js'
import { treeProfile } from '../../src/tree.js'
import { insideCourt } from '../../src/campus-grounds.js'

const tiles = []
for (let i = 8; i <= 16; i++) {
  for (let j = -14; j <= -10; j++) {
    tiles.push(terrain(i * size, j * size))
  }
}
for (const tile of tiles) streetBorders(tile)

const positions = []
for (const tile of tiles) {
  for (const { x, y, z, point, kind } of fixtures(tile)) {
    if (kind !== 'tree' && kind !== 'wood') continue
    if (x < 2050 || x > 3950 || z < -3200 || z > -2200) continue
    if (kind === 'wood' && insideCourt(x, z)) continue
    const { h, diameter, seed, habit } = treeProfile(point, true)
    const wide = diameter > h * 0.6 || ['plane', 'umbrella', 'oak'].includes(habit?.shape)
    positions.push((x - 3000) * 100, (z + 2700) * 100, (y - 170) * 100,
      diameter * 100, h * 100, seed % 360, wide ? 1 : 0)
  }
}
if (!positions.length || !positions.every(Number.isFinite)) throw new Error('Invalid tree data')
writeFileSync(new URL('../Content/City/Trees.bin', import.meta.url), new Float32Array(positions))
console.log('Placed trees:', positions.length / 7)
