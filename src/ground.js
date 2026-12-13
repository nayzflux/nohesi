// What is under a wheel anywhere on the map: the common road surface, the
// pavement beside it, or open ground.
import { roadAt } from './surface.js'
import { landHeight, inWater } from './terrain.js'
export { blockAt } from './placement.js'

const result = { y: 0, q: null, walk: false, land: false }

export function groundAt(x, z, level, rise, drop) {
  const road = roadAt(x, z, level, rise, drop)
  result.q = road?.q ?? null
  result.walk = !!road?.walk
  result.land = !road
  result.y = road ? road.y : landHeight(x, z)
  return result
}

export const sunk = (x, z) => inWater(x, z)
