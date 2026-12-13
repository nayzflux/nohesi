// Seams of the common road surface: height disagreement across every cut
// between two streets, and area covered twice or not at all.
import { roadTiles, nearbySegments } from '../src/road.js'
import { lanes, shapes } from '../src/pavement.js'
import { surfaceY, sample, partners, adjacent } from '../src/surface.js'
import { contains, covered } from '../src/polygons.js'

const [x0, z0, radius] = process.argv.slice(2).map(Number)
const every = Number.isFinite(x0) ? 1 : 12
const bins = [.012, .03, .08, .2, 1, Infinity], counts = bins.map(() => 0)
const worst = []
let segments = 0, cuts = 0, n = 0
for (const [, list] of roadTiles) {
  if (n++ % every) continue
  for (const q of list) {
    if (Number.isFinite(x0) && Math.hypot(q.a.x - x0, q.a.z - z0) > (radius || 120)) continue
    segments++
    for (const { p } of lanes(q)) for (let i = 0; i < p.length; i++) {
      const u = p[i], v = p[(i + 1) % p.length], label = u[2]
      if (label.k !== 'cut') continue
      const span = covered(u, v, label.p)
      if (!span) continue
      cuts++
      const at = t => [u[0] + (v[0] - u[0]) * t, u[1] + (v[1] - u[1]) * t]
      const width = span[1] - span[0]
      for (const [x, z] of [at(span[0] + width * .02), at(span[1] - width * .02)]) {
        const gap = Math.abs(surfaceY(q, x, z) - surfaceY(label.q, x, z))
        counts[bins.findIndex(b => gap < b)]++
        if (gap > .03) worst.push({ gap: +gap.toFixed(3), x: +x.toFixed(4), z: +z.toFixed(4), a: +q.s.toFixed(2), b: +label.q.s.toFixed(2),
          own: +sample(q, x, z).y.toFixed(2), other: +sample(label.q, x, z).y.toFixed(2),
          mine: partners(q).length, theirs: partners(label.q).length,
          mutual: partners(q).includes(label.q) && partners(label.q).includes(q) })
      }
    }
  }
}
// Every point of a carriageway belongs to exactly one street of its level.
let points = 0, doubled = 0, empty = 0
const lost = [], exceptions = []
n = 0
for (const [, list] of roadTiles) {
  if (n++ % every) continue
  for (const q of list) {
    if (Number.isFinite(x0) && Math.hypot(q.a.x - x0, q.a.z - z0) > (radius || 120)) continue
    const around = nearbySegments((q.a.x + q.b.x) / 2, (q.a.z + q.b.z) / 2, q.len / 2 + 30)
    const pieces = around.flatMap(j => lanes(j).map(piece => ({ ...piece, q: j })))
    for (const shape of shapes(q).lane) {
      const c = shape.p.reduce((s, v) => [s[0] + v[0] / shape.p.length, s[1] + v[1] / shape.p.length], [0, 0])
      for (const [i, v] of shape.p.entries()) {
        const w = shape.p[(i + 1) % shape.p.length]
        const x = c[0] + (v[0] * .61 + w[0] * .39 - c[0]) * .93, z = c[1] + (v[1] * .61 + w[1] * .39 - c[1]) * .93
        const y = sample(q, x, z).y
        const owners = pieces.filter(piece => contains(piece.p, x, z, -1e-4) && Math.abs(sample(piece.q, x, z).y - y) < 1.7)
        // Keep the original raw profile test and resolve its exceptions on
        // the shared surface. The interior test shrinks each polygon by a
        // tenth of a millimetre, so adjacent facets can both miss a sample.
        if (owners.length !== 1) {
          const height=surfaceY(q,x,z)
          const rendered=pieces.filter(p=>contains(p.p,x,z) && Math.abs(surfaceY(p.q,x,z)-height)<.03)
          exceptions.push({x,z,axis:q.s,raw:owners.length,surface:rendered.length,
            ids:rendered.map(p=>p.q.s).join(' ')})
        }
        points++
        if (owners.length > 1) doubled++
        if (!owners.length) {
          empty++
          if (lost.length < 8) lost.push({ x: +x.toFixed(4), z: +z.toFixed(4), s: +q.s.toFixed(2), sub: shape.sub })
        }
      }
    }
  }
}
console.log({ points, doubled, empty })
if (lost.length) console.table(lost)
if(exceptions.length)console.table(exceptions.slice(0,20))
worst.sort((a, b) => b.gap - a.gap)
// Beyond a metre the two streets are on different levels and the renderer
// builds a wall between them: a slip road leaving for a trémie, for instance.
console.log({ segments, cuts, bins: Object.fromEntries(bins.map((b, i) => [b === Infinity ? 'wall' : '<' + b, counts[i]])) })
console.table(worst.slice(0, 14))
