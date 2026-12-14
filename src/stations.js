import { size } from './lyon.js'
import { terrain, walkHeight } from './terrain.js'
import { pathProfiles } from './path-profiles.js'
import { trackHeight } from './paths.js'
import { volume, obstructs, prism } from './clearance.js'
import { traces, byStop } from './map/platforms.js'
import { platforms } from './map/track-survey.js'

// Paths are stored by section midpoint. The station point can be in the
// next tile, and usually lies on the centreline of the track itself.
const rails = new WeakMap()
export function stationTracks(tile) {
  if (rails.has(tile)) return rails.get(tile)
  const tracks = []
  for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) {
    const neighbor = terrain(tile.x0 + i * size, tile.z0 + j * size)
    for (const [kind, width, bridge, line, levels] of pathProfiles(neighbor)) {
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

// OSM tram_stop points mark the train. Match the closest parallel edge of
// the passenger platform, which can be a line or an island polygon.
function nearbyPlatforms(x, z) {
  return byStop[Math.round(x * 10) + ',' + Math.round(z * 10)]
}

export function coveredPlatform(x, z) {
  return nearbyPlatforms(x, z)?.every(i => traces[i][1])
}

export function platformSurvey(x, z, axis) {
  const ids = nearbyPlatforms(x, z)
  if (!ids || !axis) return
  const c = Math.cos(axis.yaw), s = Math.sin(axis.yaw)
  let best
  for (const index of ids) {
    const [id, tunnel, points] = traces[index]
    const line = points.map(([X, Z]) => {
      const dx = X / 10 - axis.x, dz = Z / 10 - axis.z
      return { u: dx * c + dz * s, w: dx * s - dz * c }
    })
    for (let i = 1; i < line.length; i++) {
      const a = line[i - 1], b = line[i]
      const du = b.u - a.u, dw = b.w - a.w
      if (Math.abs(dw) < 2 || Math.abs(du) > .22 * Math.abs(dw)) continue
      const t = Math.max(0, Math.min(1, -a.w / dw))
      const u = a.u + t * du, w = a.w + t * dw
      const distance = Math.hypot(u, w)
      if (Math.abs(u) < .25 || Math.abs(u) > 5 || distance >= (best?.distance ?? 10)) continue
      const along = line.map(p => p.w * Math.sign(u))
      best = { id, tunnel, side: Math.sign(u), distance, low: Math.min(...along), high: Math.max(...along),
        closed: points[0][0] === points.at(-1)[0] && points[0][1] === points.at(-1)[1] }
    }
  }
  if (!best || best.tunnel || !platforms[best.id]) return best
  // Only accept the measured boarding lip on the already identified
  // platform side. Ramp returns and transverse ends are not boarding edges.
  let score = Infinity
  for (const p of platforms[best.id]) {
    let a
    for (let i=0; i<p.length; i+=2) {
      const dx=p[i]/100-axis.x, dz=p[i+1]/100-axis.z
      const b={u:(dx*c+dz*s)*best.side, w:(dx*s-dz*c)*best.side}
      if (a) {
        const dw=b.w-a.w, du=b.u-a.u
        if (Math.abs(dw)>1.5 && Math.abs(du)<.09*Math.abs(dw)) {
          const t=Math.max(0,Math.min(1,-a.w/dw))
          const edge=a.u+t*du, distance=Math.abs(a.w+t*dw)
          if (edge>=1.48 && edge<=1.78 && distance<4 && distance<score) {
            best.edge=edge
            score=distance
          }
        }
      }
      a=b
    }
  }
  return best
}

export function stopAxis(x, z, tracks) {
  let axis
  for (const track of tracks) {
    if (track.kind !== 'tram') continue
    const p = project(x, z, track)
    if (p.distance < (axis?.distance ?? 3)) axis = p
  }
  return axis
}

// For a platform too narrow for a raised deck, put the compact totem
// on the mapped side and parallel to the tracks before trying the street.
export function tramMarker(x, z, tracks, attempt) {
  const axis = stopAxis(x, z, tracks)
  const survey = platformSurvey(x, z, axis)
  if (!survey || survey.tunnel) return
  const { side, low, high } = survey
  const c = Math.cos(axis.yaw), s = Math.sin(axis.yaw)
  for (const w of [0, -2, 2, -4, 4]) {
    if (w < low || w > high) continue
    for (const u of [2.2, 1.75, 2.8]) {
      const marker = attempt(axis.x + side*(u*c+w*s), axis.z + side*(u*s-w*c), axis.yaw, side)
      if (marker) return marker
    }
  }
}

// The canopy sits on a level central section. At either end a sloped
// approach meets the local walking surface, even on an inclined street.
export function tramPlatform(x, z, tracks, claimed, inBuilding) {
  const axis = stopAxis(x, z, tracks)
  if (!axis) return
  const survey = platformSurvey(x, z, axis)
  if (survey?.tunnel) return
  const local = tracks.filter(q => project(x, z, q).distance < 30)
  // Only an outline between two parallel tracks can board on both sides.
  // A closed outline on the outer pavement (Jean Macé) is a side platform.
  let span = Infinity
  if (survey?.closed) {
    const c = Math.cos(axis.yaw), s = Math.sin(axis.yaw)
    for (const q of local) {
      if (q.kind !== 'tram' || Math.abs(c*q.dx + s*q.dz) > .15) continue
      const p = project(axis.x, axis.z, q)
      const across = ((p.x-axis.x)*c + (p.z-axis.z)*s) * survey.side
      if (across > 4.8 && across < 9 && p.distance < across+.1) span = Math.min(span, across)
    }
  }
  const island = Number.isFinite(span)
  if (island && claimed.some(a => a.platform.source === survey.id && Math.hypot(x - a.x, z - a.z) < 17)) return
  const sides = survey ? [survey.side] : [1, -1]
  const edges = survey?.edge && !island ? [survey.edge, 1.50, 1.66] : [1.50, 1.66]
  const widths = island ? [span - 3, span - 3.2, span - 3.4] : [2.7, 2.15, 1.8]
  for (const length of [38, 34, 30, 26, 22, 20, 18, 17]) for (const width of widths) {
    for (const edge of edges) for (const shift of [0, -3, 3, -6, 6]) for (const side of sides) {
      if (width < 1.8) continue
      // The end ramps may extend beyond the mapped boarding edge.
      if (survey && (shift - length/2 < survey.low - 7 || shift + length/2 > survey.high + 7)) continue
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
      const platform = { width, length, ramp: 3.5, tips: [], ends: [], source: survey?.id, island }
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
          const left = walkHeight(u - c * width/2, v - s * width/2) - y
          const right = walkHeight(u + c * width/2, v + s * width/2) - y
          if (Math.max(left, right) > -.02 || Math.min(left, right) < -.8) {
            clear = false
            break
          }
          platform.tips.push(h - y)
          platform.ends.push([left, right])
          platform.ramp = Math.max(platform.ramp, -Math.min(left, right, h-y) / .08)
        }
      }
      // Leave at least 7 m of flat boarding area under the canopy.
      if (!clear || platform.ramp > half - 3.5) continue
      // On bends, a tangent can leave the track well before the last
      // door. Try a shorter platform instead of extending across a gap.
      const flat = half - platform.ramp
      if (survey && (shift - flat < survey.low - 1 || shift + flat > survey.high + 1)) continue
      const served = (island ? [-1, 1] : [-1]).every(dir => [-flat, 0, flat].every(w => {
        const x = px + dir * c * width/2 + s * w, z = pz + dir * s * width/2 - c * w
        return local.some(q => q.kind === 'tram' && project(x, z, q).distance <= 1.8)
      }))
      if (served) return anchor
    }
  }
}
