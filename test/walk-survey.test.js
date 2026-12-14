import test from 'node:test'
import assert from 'node:assert/strict'
import { raw, unpack } from '../src/lyon.js'
import survey from '../src/map/walk-survey.js'
import tiles from '../src/map/tiles.js'
import { pathProfiles, pathMeasurement } from '../src/path-profiles.js'
import { roadPaving, stairLevels, walkSurvey } from '../src/walk-survey.js'

const key = -5998
const tile = { key, paths: raw(key)[4] }
const paths = pathProfiles(tile)
const walk = index => walkSurvey(tile, paths[index])

test('Génovéfains retains two independent pedestrian ribbons and the surveyed chicane', () => {
  const ramp = walk(39)
  const side = walk(1)
  assert.equal(paths[39][0], 'footway')
  assert.equal(ramp.surface, 'cobble')
  assert.equal(side.surface, 'asphalt')
  assert.equal(side.handrail, -1)
  assert.equal(ramp.handrail, 0)
  assert.equal(ramp.barriers.length, 1)
  const obstacle = ramp.barriers[0]
  assert.equal(obstacle.kind, 'cycle_barrier')
  assert.ok(Math.hypot(obstacle.x + 1357.53, obstacle.z - 506.62) < .02)
  for (const path of [ramp, side]) {
    assert.equal(path.levels.length * 2, path.points.length)
    assert.equal(path.widths.length, path.levels.length)
    assert.ok(path.levels.at(-1) - path.levels[0] > 129)
    assert.ok(path.levels.every((h, i) => !i || h >= path.levels[i-1] - .15))
  }
  // Compare centres on a normal through a measured PCRS kerb station.
  // At this grade two samples with the same x would be a metre apart
  // longitudinally, enough to conceal the step up to the asphalt strip.
  function section(path) {
    const p = path.points
    const along = i => (p[2*i]/10+1326)*.912 + (p[2*i+1]/10-519.235)*.41
    for (let i=1; i<path.levels.length; i++) {
      const a = along(i-1), b = along(i)
      if (a < 0 || b > 0) continue
      const t = a/(a-b)
      const lerp = v => v[i-1]*(1-t)+v[i]*t
      return { y: lerp(path.levels)/10, z: (p[2*i-1]*(1-t)+p[2*i+1]*t)/10, w: lerp(path.widths) }
    }
    assert.fail('Missing survey section')
  }
  const a = section(ramp)
  const b = section(side)
  assert.ok(a.w > 3.45 && a.w < 4)
  assert.ok(b.w > .9 && b.w < 1.4)
  assert.ok(Math.abs((b.z-a.z)/.912 - (b.w+a.w)/2) < .12)
  assert.ok(Math.abs(a.y - 233.13) < .10)
  assert.ok(b.y - a.y > .06 && b.y - a.y < .22)
})

test('The only stair flight is east of Choulans, meeting the asphalt connector', () => {
  assert.equal(paths[0][0], 'steps')
  assert.equal(paths[0][6].cuts.length, 15)
  assert.equal(walk(0), undefined)
  const [a, b] = stairLevels(tile, paths[0])
  assert.ok(Math.abs(a - 22455) < 10 && Math.abs(b - 22725) < 10)
  assert.ok(Math.abs(walk(3).levels.at(-1)*10 - a) < 10)
  assert.equal(stairLevels(tile, paths[39]), undefined)
})

test('Walk surveys skip bridges, independent ramp fits and stale or repacked paths', () => {
  const p = paths[39]
  assert.equal(walkSurvey(tile, [p[0], p[1], 1, p[3]]), undefined)
  assert.equal(walkSurvey(tile, [...p.slice(0, 4), null, null, {}]), undefined)
  const changed = { key, paths: tile.paths.slice() }
  const points = p[3].slice()
  points[4]++
  changed.paths[39] = [...p.slice(0, 3), points]
  assert.equal(walkSurvey(changed, changed.paths[39]), undefined)
  assert.equal(walkSurvey({ paths }, p), undefined)
})

test('The paved lower Génovéfains section does not recolour its asphalt continuation', () => {
  const edge = { name:'Montée des Génovefains', a:{x:-1200,z:587}, b:{x:-1203,z:584} }
  assert.equal(roadPaving({ ...edge, section:[17,0,20,1,0,34] }), 'cobble')
  assert.equal(roadPaving({ ...edge, section:[12,18,30,0,0,40] }), undefined)
  assert.equal(roadPaving(edge), undefined)
  assert.equal(roadPaving({ section:[0,0,20,1] }), 'sett')
})

test('Every measured walk resolves to a current path with aligned stations and unique barriers', () => {
  const obstacles = new Set()
  for (const [id, data] of Object.entries(survey)) {
    const tile = { key:Number(id), paths:unpack(tiles[id])[4] }
    const paths = pathProfiles(tile)
    for (const [i, kind] of unpack(data)) {
      const path = paths[i], label = `tile ${id} path ${i}`
      if (kind === 'steps') {
        const heights = stairLevels(tile, path)
        const measured = pathMeasurement(path)
        assert.ok(path[6]?.cuts.length && measured?.laser, label)
        assert.deepEqual(measured.cuts, path[6].cuts, label)
        assert.deepEqual(measured.levels, heights, label)
        assert.ok(heights?.length === 2 && heights.every(y => y > 14000 && y < 55000), label)
        continue
      }
      const w = walkSurvey(tile, path)
      assert.ok(w, label)
      assert.equal(w.points.length, 2*w.widths.length, label)
      assert.ok(w.widths.every(width => width > 0 && width <= 12), label)
      if (w.levels) {
        assert.equal(w.levels.length, w.widths.length, label)
        for (let j=1; j<w.levels.length; j++) {
          const dx = w.points[2*j] - w.points[2*j-2], dz = w.points[2*j+1] - w.points[2*j-1]
          assert.ok(Math.abs(w.levels[j]-w.levels[j-1]) <= .36*Math.hypot(dx,dz)+.16, label)
        }
      }
      for (const {kind,x,z} of w.barriers) {
        const key = [kind,x,z].join('/')
        assert.ok(!obstacles.has(key), label)
        obstacles.add(key)
      }
    }
  }
})
