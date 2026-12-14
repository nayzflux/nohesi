import test from 'node:test'
import assert from 'node:assert/strict'
import { nearbySegments, road, segmentAt } from '../src/road.js'
import { surfaceY, roadAt } from '../src/surface.js'
import { contains } from '../src/polygons.js'
import { lanes, streetSurface } from '../src/pavement.js'
import { cutaway } from '../src/structures.js'
import { inspectTile, roadIndex } from '../scripts/street-audit.mjs'

test('Joining ramps agree even where survey profiles diverge by over two metres', () => {
  for (const [x, z, s, t] of [
    [1946.78158, 65.94947, 1927100005, 489800443],
    [5015.0616, 3238.1259, 834000480, 198504885]
  ]) {
    const a = segmentAt(s), b = segmentAt(t)
    // Repeat the independently surveyed discrepancy even when a new
    // profile pack has already corrected the original data at this site.
    const flat = (q, height) => ({ ...q, a: { ...q.a, y: height }, b: { ...q.b, y: height } })
    const left = flat(a, 165), right = flat(b, 167.24)
    left.around = { partners: [right], adjacent: [] }
    right.around = { partners: [left], adjacent: [] }
    assert.ok(Math.abs(surfaceY(left, x, z) - surfaceY(right, x, z)) < .01)
    const y = surfaceY(a, x, z)
    assert.ok(Math.abs(y - surfaceY(b, x, z)) < .01)
    const tyre = roadAt(x, z, y)
    assert.ok(tyre && !tyre.walk && Math.abs(tyre.y - y) < .02)
  }
})

test('Surface blending is continuous across the mitre near the end of a shared approach', () => {
  const a = segmentAt(495100062), b = segmentAt(495100072)
  assert.equal(a.b, b.a)
  const { x, z, nx, nz, half } = b.a
  for (const side of [-.98, -.49, 0, .49, .98]) {
    const px = x + nx * half * side, pz = z + nz * half * side
    assert.ok(Math.abs(surfaceY(a, px, pz) - surfaceY(b, px, pz)) < .001)
  }
})

test('Actual Part-Dieu and eastern ring triangles stay under their wheels through a merge', () => {
  for (const [cx, cz] of [[1946, 66], [5015, 3238]]) {
    let checked = 0
    const asphalt = {}
    for (const q of nearbySegments(cx, cz, 20)) {
      streetSurface(q, {
        prop() {},
        face(a, b, c, d, ink, material) {
          if (material !== asphalt) return
          // Sample near each edge too. A triangle can look fine at the
          // centre while one long diagonal cuts through a curved shoulder.
          for (const [u, v] of [[1 / 3, 1 / 3], [.49, .49], [.49, .02], [.02, .49]]) {
            const point = k => a[k] * u + b[k] * v + c[k] * (1 - u - v)
            const x = point(0), y = point(1), z = point(2)
            const tyre = roadAt(x, z, y)
            assert.ok(tyre && Math.abs(tyre.y - y) < .10, 'Wheel lost its deck at ' + x + ', ' + z)
            checked++
          }
        }
      }, asphalt)
    }
    assert.ok(checked > 200)
  }
})

test('Parallel carriageways beside a retaining wall remain separate and traversable', () => {
  const x = 3216.00809, z = 5135.94983
  const side = surfaceY(segmentAt(1054300117), x, z)
  const main = surfaceY(segmentAt(1054000008), x, z)
  assert.ok(main - side > 2)
  for (const start of [1054300117, 1054000008]) {
    let level
    for (let d = -5; d <= 30; d += .25) {
      const p = road(start + d)
      const tyre = roadAt(p.x, p.z, level ?? p.y)
      assert.ok(tyre && !tyre.walk)
      if (level !== undefined) assert.ok(Math.abs(tyre.y - level) < .08)
      level = tyre.y
    }
  }
})

test('The Vivier-Merle portal leaves the neighbouring carriageway near street level', () => {
  // A nominal shoulder overlap used to force 4.65 m of vertical
  // clearance here, pushing the boulevard more than 3 m above grade.
  for (const [start, end] of [[489800403, 489800448], [1927100000, 1927100023]]) {
    let previous
    for (let s = start; s <= end; s += .5) {
      const p = road(s)
      const y = surfaceY(segmentAt(s), p.x, p.z)
      assert.ok(Math.abs(y - 167.45) < .45)
      if (previous !== undefined) assert.ok(Math.abs(previous - y) < .03)
      previous = y
    }
  }
})

test('A tunnel exit hands coincident asphalt to exactly one carriageway', () => {
  const decks = [segmentAt(489800419), segmentAt(490300030)]
  const pieces = decks.flatMap(q => lanes(q))
  for (const [x, z] of [[1945.52338, 45.41651], [1944.21525, 49.37452]]) {
    assert.equal(pieces.filter(({ p }) => contains(p, x, z)).length, 1)
  }
  // Here the two lanes are side by side in an open cut. The surface
  // road must not overlap the ramp at the height of the vehicle.
  const owner = decks.filter(q => lanes(q).some(({ p }) => contains(p, 1945.0089, 42.3013)))
  assert.deepEqual(owner, [decks[1]])
  // Both carriageways must still be present under the actual roof.
  const covered = [segmentAt(489800384), segmentAt(490300073)]
  for (const q of covered) assert.ok(lanes(q).some(({ p }) => contains(p, 1939.8, 10)))
  assert.ok(surfaceY(covered[0], 1939.8, 10) - surfaceY(covered[1], 1939.8, 10) > 4.5)
})

test('The Vivier-Merle open cut preserves the roof boundary and clearance along both shoulders', () => {
  const lower = [segmentAt(490300030), segmentAt(490300044)]
  for (const q of lower) assert.ok(cutaway(q))
  assert.ok(!cutaway(segmentAt(490300059)))
  const audit = inspectTile(8000, roadIndex([lower]))
  for (const s of [489800392, 489800403, 489800419]) {
    streetSurface(segmentAt(s), audit.batch, audit.asphalt)
  }
  assert.ok(audit.counts.surface > 0)
  assert.deepEqual([...audit.hits.values()].filter(hit => hit.kind === 'surface'), [])
})
