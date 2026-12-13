// What is under a wheel anywhere on the map: the common road surface, the
// pavement beside it, or open ground.
import { roadAt } from './surface.js'
import { landHeight, inWater } from './terrain.js'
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
  return result
}

export const sunk = (x, z) => inWater(x, z)
