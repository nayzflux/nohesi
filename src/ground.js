import { walkSurface } from './walk-contact.js'
import { quatreVentsSurface } from './fourviere.js'
import { stadiumSurface } from './sports-ground.js'
import { lugdunumSurface } from './lugdunum.js'
import { squarePool } from './squares.js'
// What is under a wheel anywhere on the map: the common road surface, the
// pavement beside it, or open ground.
import { roadAt } from './surface.js'
import { landHeight, inWater } from './terrain.js'
import { rhonePoolSurface } from './rhone-pool.js'
export { blockAt } from './placement.js'

const result = { y: 0, q: null, walk: false, land: false }

export function groundAt(x, z, level, rise, drop) {
  let road = roadAt(x, z, level, rise, drop)
  // The closest *road* below a verge can be a tunnel deep in the hill.
  // Land between that deck and the tyre takes precedence. Conversely, do
  // not lift a driver already inside the bore up onto the hill.
  let land
  if (road && road.y < level-0.45) {
    land = landHeight(x,z)
    if (land > road.y+.03 && land <= level+(rise??.35)) road = undefined
  }
  result.q = road?.q ?? null
  result.walk = !!road?.walk
  result.land = !road
  result.y = road ? road.y : land ?? landHeight(x, z)
  if (!road) result.y = walkSurface(x,z,result.y,level)
  if (!road) result.y = rhonePoolSurface(x, z, result.y)
  if (!road) result.y = lugdunumSurface(x, z, result.y)
  if (!road) result.y = stadiumSurface(x,z,result.y,level)
  if (!road) result.y = quatreVentsSurface(x,z,result.y,level)
  return result
}

export const sunk = (x, z) => !squarePool(x,z) && inWater(x, z)
