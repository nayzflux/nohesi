import tiles from './map/tree-survey.js'
import garden from './map/squares-garden.js'

// Keep position-based damage IDs and array indices stable. Only OSM trees
// without a measured size receive a new profile. Additional trunks come last.
export function treePoints(key, points) {
  const data = tiles[key]
  const extra = garden.trees[key]
  if (!data) return extra ? points.concat(extra) : points
  const i = Math.round(key / 1000), j = key - i * 1000
  const buffer = atob(data)
  const updates = new Map()
  const result = points.slice()
  for (let k = 0; k < buffer.length; k += 6) {
    const u = buffer.charCodeAt(k) | buffer.charCodeAt(k + 1) << 8
    const v = buffer.charCodeAt(k + 2) | buffer.charCodeAt(k + 3) << 8
    const x = (u & 32767) + i * 2400, z = v + j * 2400
    const h = buffer.charCodeAt(k + 4) / 5, d = buffer.charCodeAt(k + 5) / 5
    if (u & 32768) updates.set(x + ',' + z, [h, d])
    else result.push(['tree', x, z, h, d])
  }
  if (updates.size) points.forEach((point, index) => {
    if (point[0] !== 'tree' || point[3] !== '') return
    const dims = updates.get(point[1] + ',' + point[2])
    if (!dims) return
    const copy = point.slice()
    ;[copy[3], copy[4]] = dims
    result[index] = copy
  })
  if (extra) result.push(...extra)
  return result
}
