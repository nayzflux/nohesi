import { writeFileSync, mkdirSync } from 'node:fs'

const origin = [3000, 170, -2700]
const directory = new URL('../Content/City/', import.meta.url)

// A campus-wide mesh invalidates shadows far beyond the visible streets.
// Partition repeated finishes without cutting individual triangles.
export function* localBatches(groups) {
  for (const group of groups) {
    const cells = new Map()
    const p = group.positions
    for (let i = 0; i < p.length; i += 9) {
      const col = Math.floor((p[i] - 2050) / 240)
      const row = Math.floor((p[i + 2] + 3200) / 250)
      const key = col * 16 + row
      if (!cells.has(key)) cells.set(key, [])
      const points = cells.get(key)
      for (let j = 0; j < 9; j++) {
        points.push(p[i + j])
      }
    }
    for (const positions of cells.values()) {
      yield { ...group, positions }
    }
  }
}

export function writeCity(name, groups) {
  const batches = Array.from(groups).filter(group => group.positions.length)
  const buffers = []
  const header = Buffer.alloc(8)
  header.write('DOU1')
  header.writeUInt32LE(batches.length, 4)
  buffers.push(header)

  let triangles = 0
  for (const group of batches) {
    const { positions, color, roughness = 0.8, metallic = 0, collision } = group
    if (positions.length % 9 || color.length !== 3) {
      throw new Error('Expected complete triangles with RGB material')
    }
    const batch = Buffer.alloc(28)
    batch.writeUInt32LE(positions.length / 3)
    // Bit zero enables collision. Bits 1-2 choose the ground finish.
    const flags = (collision ? 1 : 0) | ((group.surface ?? 0) << 1)
    batch.writeUInt32LE(flags, 4)
    const properties = [...color, roughness, metallic]
    properties.forEach((value, i) => {
      if (!Number.isFinite(value)) throw new Error('Invalid surface')
      batch.writeFloatLE(value, 8 + 4 * i)
    })

    const vertices = new Float32Array(positions.length)
    for (let i = 0; i < positions.length; i += 3) {
      vertices[i] = (positions[i] - origin[0]) * 100
      vertices[i + 1] = (positions[i + 2] - origin[2]) * 100
      vertices[i + 2] = (positions[i + 1] - origin[1]) * 100
    }
    if (!vertices.every(Number.isFinite)) throw new Error('Invalid coordinate')
    buffers.push(batch, Buffer.from(vertices.buffer))
    triangles += positions.length / 9
  }
  mkdirSync(directory, { recursive: true })
  writeFileSync(new URL(name + '.bin', directory), Buffer.concat(buffers))
  console.log(name, batches.length, 'groups,', triangles, 'triangles')
}
