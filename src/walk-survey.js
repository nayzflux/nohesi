// Surface observations only. Routing and access remain the responsibility of
// the road graph. A paved passage can terminate at a flight of stairs.
import { unpack } from './lyon.js'
import survey, { roads } from './map/walk-survey.js'

// lyon_profiles.widths stores the stone family from revetementchaussee in
// section[3]. Only refine that family where the section was also identified.
export function roadPaving(edge) {
  if (edge?.section?.[3] !== 1) return
  const sections = roads[edge.name]
  if (sections && edge.a && edge.b && !edge.tunnel && !edge.bridge) {
    const x = (edge.a.x + edge.b.x) * 5, z = (edge.a.z + edge.b.z) * 5
    for (const [left, top, right, bottom, surface] of sections) {
      if (x >= left - 5 && x <= right + 5 && z >= top - 5 && z <= bottom + 5) return surface
    }
  }
  return 'sett'
}

const decoded = new WeakMap()
function read(tile) {
  if (!tile || !survey[tile.key]) return
  if (decoded.has(tile)) return decoded.get(tile)
  const byPoints = new Map()
  for (const row of unpack(survey[tile.key])) {
    const [index, kind] = row
    const source = tile.paths[index]
    if (source?.[0] !== kind || source[2] || source[4]) continue
    const points = source[3]
    if (kind === 'steps') {
      const [, , x, z, u, v, heights] = row
      if (points[0] === x && points[1] === z && points.at(-2) === u && points.at(-1) === v) {
        byPoints.set(points, heights)
      }
      continue
    }
    // The survey index alone cannot survive regeneration of an OSM tile.
    const [, , hash, surface, width, line, widths, levels, handrail, gates] = row
    let h = 2166136261
    for (const v of points) h = Math.imul(h ^ v, 16777619)
    if ((h >>> 0) !== hash) continue
    const axis = line ? line.map(cm => cm / 10) : points
    byPoints.set(points, {
      surface, handrail, width: width / 100, points: axis,
      widths: widths ? widths.map(cm => cm / 100) : Array(axis.length / 2).fill(width / 100),
      levels: levels && levels.map(cm => cm / 10),
      barriers: gates.map(([x, z, yaw, kind]) => ({ x: x / 100, z: z / 100, yaw: yaw / 1000, kind }))
    })
  }
  decoded.set(tile, byPoints)
  return byPoints
}

// As in paths.controls: points and levels in dm. Widths are full widths
// in metres, aligned with the supplied points. Null levels mean drape.
export function walkSurvey(tile, path) {
  if (!path || path[0] === 'steps' || path[2] || path[4] || path[6]) return
  return read(tile)?.get(path[3])
}

// Keep the centimetre convention and direction of step-survey.js.
export function stairLevels(tile, path) {
  if (path?.[0] !== 'steps' || path[2] || path[4]) return
  return read(tile)?.get(path[3])
}
