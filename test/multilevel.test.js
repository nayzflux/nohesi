import test from 'node:test'
import assert from 'node:assert/strict'
import { road, segmentAt } from '../src/road.js'
import { landHeight, reachesStreet, stride } from '../src/terrain.js'
import { clip } from '../src/polygons.js'
import { shapes, streetSurface } from '../src/pavement.js'
import { vergeHeight } from '../src/verge.js'
import { sample } from '../src/surface.js'
import { inspectTile, roadIndex } from '../scripts/street-audit.mjs'

test('Caluire clears the asphalt at the shared shoulder of the parallel bores', () => {
  const q = segmentAt(13137), asphalt = {}, triangles = []
  assert.ok(q.tunnel)
  streetSurface(q, {
    prop() {},
    face(a, b, c, d, ink, material) {
      if (material === asphalt) triangles.push(a, b, c)
    }
  }, asphalt)
  // Compare the actual triangle fan to the terrain grid. The nominal
  // centreline here is half a metre higher than the blended shoulder.
  for (let d = -1; d <= 1; d += .125) {
    const x = 1910.15 + d * q.dx, z = -3369.92 + d * q.dz
    const y = vergeHeight(triangles, x, z)
    assert.ok(Number.isFinite(y))
    assert.ok(sample(q, x, z).y - y > .4)
    assert.ok(landHeight(x, z, false) < y - .3, 'Terrain in tunnel at ' + [x, z])
  }
})

test('A terrain sample cuts only its six incident triangles, including touching edges', () => {
  const reaches = p => {
    const x = p.map(v => v[0]), z = p.map(v => v[1])
    const box = [Math.min(...x), Math.max(...x), Math.min(...z), Math.max(...z)]
    return reachesStreet([{ p, box }], 0, 0, 2)
  }
  // Both outlines overlap the bounding square. The first is beyond
  // x-z = 2, the second is separated by the street's own diagonal.
  assert.ok(!reaches([[1.5, -1.6], [1.8, -1.6], [1.8, -1.4], [1.5, -1.4]]))
  assert.ok(!reaches([[1.6, 2.8], [2.8, 1.6], [2.8, 2.8]]))
  assert.ok(reaches([[2, 2], [3, 2], [2, 3]]))
  assert.ok(reaches([[-2, -2], [-1.6, -2], [-2, -1.6]]))
})

test('Street reach agrees with explicit clipping at sloped and mitred junctions', () => {
  for (const s of [622300041, 1927100005, 490300030, 13137]) {
    const q = segmentAt(s), outlines = shapes(q).lane
    let covered = 0
    for (let i = -8; i <= 8; i++) for (let j = -8; j <= 8; j++) {
      const x = q.a.x + i + .193, z = q.a.z + j - .271
      const fan = [[-1,-1], [0,-1], [1,0], [1,1], [0,1], [-1,0]]
        .map(([u, v]) => [x + u * stride, z + v * stride])
      const expected = outlines.some(({ p }) => clip(p, fan))
      assert.equal(reachesStreet(outlines, x, z, stride), expected, 'Sample at ' + [x, z])
      if (expected) covered++
    }
    assert.ok(covered > 0 && covered < 289)
  }
})

test('Lateral penetration is measured from the tapered edge at the contact station', () => {
  const q = segmentAt(707300076)
  assert.ok(q.a.half - q.b.half > .9)
  for (const t of [.2, .8]) {
    const audit = inspectTile(-3997, roadIndex([[q]]))
    const p = road(q.s + t * q.len)
    const point = (side, h) => [p.x - q.dz * side, p.y + h, p.z + q.dx * side]
    audit.batch.face(point(1, .6), point(2, .6), point(1.5, 1.8), null, 0xaa9b88)
    const [hit] = audit.hits.values()
    const half = q.a.half * (1 - t) + q.b.half * t
    assert.ok(hit && Math.abs(hit.depth - (half - 1.5)) < 1e-6)
  }
})

test('A taper cannot move the 90 cm tunnel centreline threshold in the clearance report', () => {
  const q = segmentAt(490300059)
  const p = road(q.s + q.len * .25)
  const at = (offset, d) => [
    p.x + q.dx * d - q.dz * offset,
    p.y + d * q.grade + 1.9,
    p.z + q.dz * d + q.dx * offset
  ]
  for (const offset of [.899, .901]) {
    const audit = inspectTile(8000, roadIndex([[q]]))
    audit.batch.face(at(offset - .2, -.25), at(offset + .2, -.25), at(offset, .5),
      null, 0xffffff, audit.asphalt)
    const [hit] = audit.hits.values()
    assert.ok(hit?.covered)
    assert.equal(hit.blocking, offset < .9)
  }
})
