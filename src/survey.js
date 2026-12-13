import { unzlibSync } from 'fflate'
import tiles, { renders, coverings } from './map/facades.js'

// Facade survey of the 2018 city model (scripts/geo/facade_*.py): for each
// building its storey height, window size, roof and style, and for each wall
// the number and position of its bays and storeys, its render and its ground
// floor. Tiles are decoded on demand and dropped with the terrain tile.
const MODEL = 10
const FOOTPRINT = 11
const FIELDS = 8

function decode(encoded) {
  const raw = atob(encoded)
  const packed = new Uint8Array(raw.length)
  for (let i = 0; i < raw.length; i++) packed[i] = raw.charCodeAt(i)
  const bytes = unzlibSync(packed)
  const models = bytes[0] | bytes[1] << 8
  const footprints = bytes[2] | bytes[3] << 8
  const start = 4 + models * MODEL + footprints * FOOTPRINT
  const total = (bytes.length - start) / FIELDS
  const index = new Map()
  let first = 0
  function entry(key, at) {
    const count = bytes[at] | bytes[at + 1] << 8
    index.set(key, { at: at + 2, first, count })
    first += count
  }
  for (let i = 0; i < models; i++) {
    const at = 4 + i * MODEL
    entry('m' + (bytes[at] | bytes[at + 1] << 8), at + 2)
  }
  for (let i = 0; i < footprints; i++) {
    const at = 4 + models * MODEL + i * FOOTPRINT
    entry('f' + (bytes[at] | bytes[at + 1] << 8 | bytes[at + 2] << 16), at + 3)
  }
  return { bytes, index, start, total }
}

function building(data, key, walls) {
  const found = data?.index.get(key)
  // A re-baked tile may list other walls: never apply a record to the wrong one.
  if (!found || found.count !== walls) return null
  const { bytes, start, total } = data
  const { at, first } = found
  const flags = bytes[at + 1]
  const storey = 2.2 + bytes[at + 2] * 0.02
  const ww = bytes[at + 3] * 0.05
  const wh = bytes[at + 4] * 0.05
  return {
    roof: bytes[at] === 255 ? undefined : coverings[bytes[at]],
    style: flags & 7,
    pitched: !!(flags & 8),
    shops: !!(flags & 16),
    storey,
    wall(i) {
      const w = start + first + i
      const n = bytes[w]
      if (n === 255) return null
      const own = bytes[w + 7 * total]
      return {
        n, ww, wh,
        storey: own ? 2.18 + own * 0.02 : storey,
        pitch: bytes[w + total] * 0.05,
        first: bytes[w + 2 * total] * 0.1,
        sill: bytes[w + 3 * total] * 0.1,
        m: bytes[w + 4 * total],
        tint: renders[bytes[w + 5 * total]],
        ground: bytes[w + 6 * total],
        style: flags & 7
      }
    }
  }
}

export function surveyOf(tile) {
  if (tile.survey === undefined) tile.survey = tiles[tile.key] ? decode(tiles[tile.key]) : null
  const data = tile.survey
  return {
    model: (id, walls) => building(data, 'm' + id, walls),
    footprint: (key, walls) => building(data, 'f' + key, walls)
  }
}
