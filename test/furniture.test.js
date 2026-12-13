import test from 'node:test'
import assert from 'node:assert/strict'
import { cell, cellNames, signage, signMaterial } from '../src/signs.js'
import { kit, signPost, trafficLight, streetLamp, shelter, bench, bikeRack } from '../src/fixtures.js'
import { furniture, showcase } from '../src/furniture.js'
import { terrain } from '../src/terrain.js'

// Counts what a fixture sends to the renderer, like the headless city audit.
function recorder() {
  const log = { props: [], faces: [], boards: [], lamps: [], signals: [] }
  const out = {
    prop: (...values) => log.props.push(values),
    face: (a, b, c, d, tint, material, u, v, uv) => log.faces.push({ points: [a, b, c, d], material, uv }),
    board: (...values) => log.boards.push(values),
    lamp: (...p) => log.lamps.push(p),
    signal: (...p) => log.signals.push(p)
  }
  return { log, out }
}

test('Sign sheet: every face has its own cell inside the texture', () => {
  const names = cellNames()
  assert.ok(names.length > 60)
  const taken = []
  for (const name of names) {
    const { uv: [u0, v0, u1, v1], quad, width, height, back } = cell(name)
    assert.ok(u0 >= 0 && v0 >= 0 && u1 <= 1 && v1 <= 1 && u1 > u0 && v1 > v0, name)
    assert.ok(quad[0] > width && quad[1] > height, name)
    if (back) assert.ok(cell('back-' + back), name)
    for (const [a, b, c, d] of taken) assert.ok(u1 <= a || u0 >= c || v1 <= b || v0 >= d, name + ' overlaps')
    taken.push([u0, v0, u1, v1])
  }
  // French sizes: a 75 cm roundel, an 80 cm octagon, a triangle of 90 cm.
  assert.equal(cell('b14-30').width, 0.75)
  assert.equal(cell('stop').back, 'oct')
  assert.equal(cell('cedez').back, 'down')
})

test('OpenStreetMap traffic_sign values become French signs', () => {
  assert.deepEqual(signage('FR:B1,M9v2'), [{ face: 'b1', mirror: false, panel: 'm9v2' }])
  assert.deepEqual(signage('FR:AB3a'), [{ face: 'cedez', mirror: false }])
  assert.deepEqual(signage('maxspeed', 50), [{ face: 'b14-50' }])
  assert.deepEqual(signage('FR:B3,M4f[3.5 t],B14_[70],M9z[Rappel]')[0], { face: 'b0', mirror: false, panel: 'rappel' })
  assert.deepEqual(signage('FR:B30;B1,M9v2').map(sign => sign.face), ['b30', 'b1'])
  assert.equal(signage('fr:b6a1,m6c(sauf_livraison_de_8h_à_19h_les_jours_ouvrables_maxi_30min)')[0].panel, 'livraisons')
  assert.equal(signage('FR:B13(3.5t),M6f(sauf riverains et services publics)')[0].panel, 'riverains')
  assert.deepEqual(signage('FR:B21-2'), [{ face: 'b21', mirror: true }])
  assert.equal(signage('fr:E60(Rue Marie Louise (1909-1960) et Anne Marie Soucelier, Déportées)')[0].plate,
    'Rue Marie Louise (1909-1960) et Anne Marie Soucelier, Déportées')
  assert.deepEqual(signage('fr:EB10(Lyon)'), [{ town: 'Lyon' }])
  assert.deepEqual(signage('city_limit'), [{ town: '' }])
  assert.deepEqual(signage('variable_message'), [])
  assert.deepEqual(signage(undefined), [])
  for (const [sign] of [signage('FR:A16(12%)'), signage('FR:C20a'), signage('fr:B52')]) assert.ok(cell(sign.face))
})

test('A sign is one post and two faces, with its lower edge at 2.3 m', () => {
  const { log, out } = recorder()
  signPost(kit(out, 10, 2, -4, 0.7), [{ face: 'stop' }])
  assert.equal(log.props.length, 1)
  assert.equal(log.faces.length, 2)
  const [front, back] = log.faces
  assert.equal(front.material, signMaterial())
  const low = Math.min(...front.points.map(p => p[1])) - 2
  assert.ok(low > 2.2 && low < 2.3)
  // Post of 76 mm; printed face towards oncoming traffic, reverse the other way.
  assert.equal(log.props[0][3], 0.076)
  const normal = ({ points: [a, b, c] }) => (b[2] - a[2]) * (c[1] - a[1])
  assert.ok(normal(front) * normal(back) < 0)
  assert.deepEqual(back.uv.slice(0, 2), [cell('back-oct').uv[0], cell('back-oct').uv[1]])
  const stacked = recorder()
  signPost(kit(stacked.out, 0, 0, 0, 0), signage('FR:B30;B1,M9v2'))
  assert.equal(stacked.log.props.length, 1)
  assert.equal(stacked.log.faces.length, 6)
})

test('Traffic light: three lamps facing the driver, repeater and pedestrian head', () => {
  const { log, out } = recorder()
  trafficLight(kit(out, 0, 0, 0, 0), 1, true, true)
  assert.equal(log.signals.length, 3)
  // Red on top, then amber, then green, 43 cm in front of the post.
  assert.ok(log.signals[0][1] > log.signals[1][1] && log.signals[1][1] > log.signals[2][1])
  assert.ok(log.signals.every(([x, y, z]) => Math.abs(x) < 1e-9 && y > 2.5 && z > 0.4))
  assert.ok(log.props.length <= 16)
  assert.ok(log.props.some(([, y, , w, h]) => w < 0.13 && h === 0.4 && y === 1.5))
})

test('Lamps report their light source; shelters stay inside their plot', () => {
  for (const [style, height] of [['lantern'], ['mast', 6.6], ['mast', 8], ['crosse', 10]]) {
    const { log, out } = recorder()
    streetLamp(kit(out, 0, 0, 0, 0), 1, style, height)
    assert.equal(log.lamps.length, 1)
    assert.ok(log.props.length <= 7)
    // The arm reaches over the road, to the left of a lamp on the right-hand pavement.
    assert.ok(style === 'lantern' ? log.lamps[0][0] === 0 : log.lamps[0][0] < -1)
    assert.ok(log.lamps[0][1] > 3.5)
  }
  const { log, out } = recorder()
  shelter(kit(out, 0, 0, 0, 0), 'bus', 'Bellecour', 4)
  // placement.js reserves 1.5 m across and 3.35 m along for a shelter.
  for (const [x, , z, w, , d] of log.props) {
    assert.ok(Math.abs(x) + w / 2 <= 0.76 && Math.abs(z) + d / 2 <= 1.68)
  }
  assert.ok(log.props.length <= 16)
  const seat = recorder()
  bench(kit(seat.out, 0, 0, 0, 0))
  for (const [x, , z, w, , d] of seat.log.props) assert.ok(Math.abs(x) < 0.35 && Math.abs(z) + d / 2 <= 0.99)
  const rack = recorder()
  bikeRack(kit(rack.out, 0, 0, 0, 0), 3, () => false)
  assert.equal(rack.log.faces.length, 0)
})

test('Tile furniture keeps its contracts with the scenery', () => {
  // Bellecour, Cours Gambetta and a stretch of the ring road.
  for (const [x, z] of [[-100, -150], [1558, 689], [5740, 886]]) {
    const tile = terrain(x, z)
    const shapes = new Set(), materials = new Set()
    const batch = {
      prop(px, py, pz, w, h, d, tint, yaw = 0, shape = 'box', pitch = 0, roll = 0) {
        assert.ok([px, py, pz, w, h, d, yaw, pitch, roll].every(Number.isFinite))
        shapes.add(shape)
      },
      face(a, b, c, d, tint, material, u, v, uv) {
        assert.ok([a, b, c, ...(d ? [d] : [])].every(p => p.length === 3 && Number.isFinite(p[0] + p[1] + p[2])))
        if (material === signMaterial()) assert.ok(uv.every(t => t >= 0 && t <= 1))
        materials.add(material)
      }
    }
    furniture(tile, batch)
    assert.ok(Array.isArray(tile.claimed))
    assert.equal((batch.signals?.length ?? 0), 9 * (batch.signalKeys?.length ?? 0))
    assert.equal((batch.lamps?.length ?? 0) % 3, 0)
    // Box, drum, dome, taper and foliage; lettering, shop glass, sign sheet and shelter glazing.
    for (const shape of shapes) assert.ok(['box', 'drum', 'dome', 'taper', 'foliage'].includes(shape), shape)
    assert.ok(shapes.size + materials.size <= 9)
  }
})

test('The model sheet builds every fixture away from the map', () => {
  for (const row of ['signs', 'signs2', 'lights', 'gantry', 'transit', 'small']) {
    let props = 0, faces = 0
    const [from, to, tall] = showcase({ prop: () => props++, face: () => faces++ }, row)
    assert.ok(to > from && tall > 2)
    assert.ok(props > 5 && faces > 0, row)
  }
})
