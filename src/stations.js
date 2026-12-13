import { size } from './lyon.js'
import { terrain, walkHeight } from './terrain.js'
import { trackHeight } from './paths.js'
import { volume, obstructs, prism } from './clearance.js'

// Paths are stored by section midpoint. The station point can be in the
// next tile, and usually lies on the centreline of the track itself.
const rails = new WeakMap()
export function stationTracks(tile) {
  if (rails.has(tile)) return rails.get(tile)
  const tracks = []
  for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) {
    const neighbor = terrain(tile.x0 + i * size, tile.z0 + j * size)
    for (const [kind, width, bridge, line, levels] of neighbor?.paths ?? []) {
      if (kind !== 'tram' && kind !== 'rail') continue
      for (let n = 2; n < line.length; n += 2) {
        const x = line[n - 2] / 10, z = line[n - 1] / 10
        const dx = line[n] / 10 - x, dz = line[n + 1] / 10 - z
        const len = Math.hypot(dx, dz)
        if (len < .05) continue
        tracks.push({ kind, a: { x, y: 0, z }, b: { x: x + dx, y: 0, z: z + dz }, len, dx: dx / len, dz: dz / len,
          y: levels && levels[n / 2 - 1] / 10 + (bridge ? .045 : 0) + .017,
          rise: levels && (levels[n / 2] - levels[n / 2 - 1]) / 10,
          width: Math.max(width / 20, kind === 'tram' ? 1.38 : 1.8), grade: 0 })
      }
    }
  }
  rails.set(tile, tracks)
  return tracks
}

function project(x, z, track) {
  const { a, dx, dz, len } = track
  const t = Math.max(0, Math.min(len, (x - a.x) * dx + (z - a.z) * dz))
  const px = a.x + dx * t, pz = a.z + dz * t
  return { x: px, z: pz, yaw: Math.atan2(dx, -dz), distance: Math.hypot(px - x, pz - z) }
}

export function crossesTrack(box, tracks) {
  return tracks.some(q => prism(box.corners, q, .04, -Infinity, Infinity))
}

// Reserve an oriented strip instead of excluding an entire plaza within
// the platform's half-length, including the opposite platform.
export function onPlatform(anchor, x, z, radius) {
  const dx = x - anchor.x, dz = z - anchor.z
  const c = Math.cos(anchor.yaw), s = Math.sin(anchor.yaw)
  return Math.abs(dx * c + dz * s) < anchor.platform.width / 2 + radius &&
    Math.abs(dx * s - dz * c) < anchor.platform.length / 2 + radius
}

// The canopy sits on a level central section. At either end a sloped
// approach meets the local walking surface, even on an inclined street.
export function tramPlatform(x, z, tracks, claimed, inBuilding) {
  let axis
  for (const track of tracks) {
    if (track.kind !== 'tram') continue
    const p = project(x, z, track)
    if (p.distance < (axis?.distance ?? 3)) axis = p
  }
  if (!axis) return
  const local = tracks.filter(q => project(x, z, q).distance < 30)
  for (const length of [38, 28, 20, 17, 14]) for (const width of [2.7, 2.15, 1.8]) {
    for (const edge of [1.50, 1.66]) for (const shift of [0, -3, 3, -6, 6]) for (const side of [1, -1]) {
      const yaw = axis.yaw + (side < 0 ? Math.PI : 0)
      const c = Math.cos(yaw), s = Math.sin(yaw)
      const tx = axis.x + s * shift, tz = axis.z - c * shift
      const offset = edge + width / 2
      const px = tx + c * offset, pz = tz + s * offset
      const box = volume(px, 0, pz, width, 4, length, yaw)
      if (crossesTrack(box, local)) continue
      const y = trackHeight(tx, tz) + .34
      for (const p of box.corners) p[1] = y + 1.25
      if (obstructs(box, .16, -.32, 4.2)) continue
      const platform = { width, length, ramp: 3.5, tips: [] }
      const anchor = { x: px, y, z: pz, yaw, side: 1, platform }
      const half = length / 2
      const count = Math.ceil(half / (width * .65))
      let clear = true
      for (let n = -count; n <= count; n++) {
        const w = half * n / count
        const u = px + w * s, v = pz - w * c
        const h = walkHeight(u, v)
        if (h > y - .06 || h < y - .72 || inBuilding(u, v, y - .4, width * .62, 3.9) ||
            claimed.some(a => onPlatform(a, u, v, width * .62))) {
          clear = false
          break
        }
        if (Math.abs(n) === count) {
          platform.tips.push(h - y)
          platform.ramp = Math.max(platform.ramp, (y - h) / .08)
        }
      }
      // Leave at least 7 m of flat boarding area under the canopy.
      if (clear && platform.ramp <= half - 3.5) return anchor
    }
  }
}
