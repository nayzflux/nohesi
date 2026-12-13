import { unzlibSync } from 'fflate'
import tiles, { renders, coverings, wallFields } from './map/facades.js'
import profiles from './map/openings.js'
import previous from './map/previous-survey.js'

// Facade survey of the 2018 city model (scripts/geo/facade_*.py): for each
// building its storey height, window size, roof and style, and for each wall
// the number and position of its bays and storeys, its render and its ground
// floor. Tiles are decoded on demand and dropped with the terrain tile.
const MODEL = 10
const FOOTPRINT = 11
function inflate(encoded) {
  const raw = atob(encoded)
  const packed = new Uint8Array(raw.length)
  for (let i = 0; i < raw.length; i++) packed[i] = raw.charCodeAt(i)
  return unzlibSync(packed)
}

function decode(encoded) {
  const bytes = inflate(encoded)
  const models = bytes[0] | bytes[1] << 8
  const footprints = bytes[2] | bytes[3] << 8
  const start = 4 + models * MODEL + footprints * FOOTPRINT
  const total = (bytes.length - start) / wallFields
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

// Sparse residuals, in the same order as the packed wall records. Each
// measured axis carries a signed 5 cm shift and an unsigned opening size.
function openings(encoded) {
  const out = new Map()
  if (!encoded) return out
  const bytes = inflate(encoded)
  for (let i=0;i<bytes.length;) {
    const index = bytes[i] | bytes[i+1]<<8
    const n=bytes[i+2], m=bytes[i+3]
    i+=4
    const end=i+(n+m)*2
    out.set(index,{n,m,values:bytes.subarray(i,end)})
    i=end
  }
  return out
}

function building(data, tileKey, key, walls) {
  const found = data?.index.get(key)
  const old = previous[tileKey+key]
  // A re-baked tile may list other walls: never apply a record to the wrong one.
  if (!found && old?.count === walls) return {...old,wall:i=>old.walls[i]??null}
  if (!found || found.count !== walls) return null
  const { bytes, start, total } = data
  const { at, first } = found
  const flags = bytes[at + 1]
  // Keep joinery and ornamental details consistent around a corner,
  // independently of the two facades' measured paint or illumination.
  const seed = Math.abs((Math.imul(tileKey, 92821) ^ Math.imul(+key.slice(1), 68917)) % 997)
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
      if (n === 255) return old?.count === walls ? old.walls[i]??null : null
      const own = bytes[w + 7 * total]
      const m = bytes[w + 4 * total]
      const code = bytes[w + 6 * total]
      const detail = (code >> 2) === 1 ? (data.details ??= openings(profiles[tileKey])).get(first+i) : null
      return {
        n,m, ww:bytes[w+8*total]*.05||ww, wh:bytes[w+9*total]*.05||wh,
        profile:detail?.n===n && detail.m===m ? detail.values : undefined,
        era:bytes[at+5], source:code>>2, seed,
        storey: own ? 2.18 + own * 0.02 : storey,
        pitch: bytes[w + total] * 0.05,
        first: bytes[w + 2 * total] * 0.1,
        sill: bytes[w + 3 * total] * 0.1,
        tint: renders[bytes[w + 5 * total]],
        ground: code & 3,
        style: flags & 7
      }
    }
  }
}

function dataFor(tile) {
  if (tile.survey === undefined) tile.survey = tiles[tile.key] ? decode(tiles[tile.key]) : null
  return tile.survey
}

// Distant shells use one representative colour. This query does not build
// the wall layout, fetch the fine bay measurements or allocate a material.
export function distantPalette(tile,modelId) {
  const data = dataFor(tile)
  const key = typeof modelId === 'number' ? 'm' + modelId : modelId
  const entry = data?.index.get(key)
  if (!entry) {
    const old=previous[tile.key+key]
    return old ? {roof:old.roof,tint:Object.values(old.walls)[0]?.tint} : {}
  }
  const { bytes, start, total } = data
  const { at, first, count } = entry
  const roof = coverings[bytes[at]]
  for (let i=0;i<count;i++) {
    const w=start+first+i
    if(bytes[w]!==255)return { roof, tint:renders[bytes[w+5*total]] }
  }
  return { roof }
}

export function surveyOf(tile) {
  const data = dataFor(tile)
  return {
    model: (id, walls) => building(data, tile.key, 'm' + id, walls),
    footprint: (key, walls) => building(data, tile.key, 'f' + key, walls)
  }
}
