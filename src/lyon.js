import { treePoints } from './tree-survey.js'
import { unzlibSync, strFromU8 } from 'fflate'
import tiles from './map/tiles.js'
import { equipmentPoints } from './equipment.js'
import { inventoryPoints } from './inventory.js'
import { fittingPoints } from './fittings.js'
import { signpostPoints } from './signposts.js'
import { sportsPoints } from './map/sports.js'

// The offline build embeds compressed strings. Decode scenery only near the car.
export function unpack(encoded) {
  const raw = atob(encoded)
  const bytes = new Uint8Array(raw.length)
  for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i)
  return JSON.parse(strFromU8(unzlibSync(bytes)))
}

export const size = 240
export const tileId = (x, z) => Math.floor(x / size) * 1000 + Math.floor(z / size)

// Decoded tiles are shared by the scenery and the traffic rules.
const decoded = new Map()
export const hasTile = key => key in tiles
export function raw(key) {
  let tile = decoded.get(key)
  if (!tile && tiles[key]) {
    tile = unpack(tiles[key])
    // Surveyed pole IDs refer to the unmodified source indices. Merge
    // municipal furniture only after those poles have been attached.
    tile[5] = treePoints(key, inventoryPoints(key, equipmentPoints(key, tile[5])))
    tile[5] = sportsPoints(key,tile[5])
    tile[5] = fittingPoints(key,tile[5])
    tile[5] = signpostPoints(key,tile[5])
    decoded.set(key, tile)
  }
  return tile
}
export const release = key => decoded.delete(key)
