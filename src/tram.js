import * as T from 'three'
import { batch } from './map-mesh.js'
import { texture } from './graphics.js'
import { navigone } from './navigone.js'
import { busLength, tramLength, transitNear, updateTransit } from './transit.js'

export { liveVehicles } from './transit.js'

async function poll() {
  try {
    const response = await fetch('/tcl.json', { headers: { 'X-Rhone': '1' } })
    if (!response.ok) throw Error()
    const { vehicles } = await response.json()
    updateTransit(vehicles)
  } catch {
    updateTransit([])
  } finally {
    setTimeout(poll, 16000)
  }
}

const ivory = 0xf3f2ea, red = 0xcd192d, rubber = 0x171b23, steel = 0x87919b
const glass = 0x29414f, sky = 0x456479, trim = 0x303842
const light = new T.MeshBasicMaterial({ vertexColors: true, side: T.DoubleSide })
const displays = new Map()
const badge = new T.MeshLambertMaterial({ side: T.DoubleSide, map: texture(256, 96, c => {
  c.fillStyle = '#cf1729'
  c.fillRect(0, 0, 256, 96)
  c.fillStyle = '#fff'
  c.font = 'italic 900 91px Arial'
  c.textAlign = 'center'
  c.fillText('TCL', 127, 80)
}) })
function display(line) {
  if (displays.has(line)) return displays.get(line)
  const map = texture(512, 96, c => {
    c.fillStyle = '#0d1318'
    c.fillRect(0, 0, 512, 96)
    c.font = 'bold 73px monospace'
    c.textAlign = 'center'
    c.fillStyle = '#ffbd4a'
    c.fillText(line === 'TCL' ? 'TCL  LYON' : line + '  TCL', 256, 73, 466)
    c.fillStyle = '#10161677'
    for (let y = 0; y < 96; y += 5) c.fillRect(0, y, 512, 1)
    for (let x = 0; x < 512; x += 5) c.fillRect(x, 0, 1, 96)
  })
  const material = new T.MeshBasicMaterial({ map, side: T.DoubleSide })
  displays.set(line, material)
  return material
}

// Loft the cab from sill to roof. The tram has a rounded projecting nose,
// the bus an upright windscreen and a shallow chamfer at the corners.
function cab({ face, prop }, bus, rear, width, end) {
  const nose = (bus ? busLength : tramLength) / 2
  // height, setback, half-width of the flat area, paint up to the next ring
  const rows = [
    [.16, .22, .71, trim], [.32, .04, .79, ivory],
    [.57, 0, .86, bus ? red : ivory], [.87, 0, .87, red],
    [1.01, .01, .88, rubber], [1.1, .02, .87, glass],
    [1.88, bus ? .035 : .16, .88, sky], [2.41, bus ? .05 : .32, .87, rubber],
    [2.79, bus ? .075 : .47, .83, ivory], [2.95, bus ? .25 : .72, .76, steel]
  ]
  function ring([y, d, w], s) {
    const z = d - nose
    return [[0, y, z], [s * w, y, z], [s * (width - .1), y, z + (bus ? .09 : .21)], [s * width, y, end]]
  }
  for (const s of [-1, 1]) {
    for (let i = 0; i < rows.length; i++) {
      const a = ring(rows[i], s)
      const b = i + 1 < rows.length ? ring(rows[i + 1], s) : a.map(([x, y]) => [x, y, end])
      for (let j = 0; j < 3; j++) {
        const pillar = j === 1 && i >= 4 && i <= 7
        face(a[j], a[j + 1], b[j + 1], b[j], pillar ? rubber : rows[i][3])
      }
    }
    const x = s * .69, z = -nose - .012
    prop(x, .719, z, .39, .202, .032, rubber)
    const lamp = (l, r, bottom, top, tint) =>
      face([s * l, bottom, z - .02], [s * r, bottom, z - .02], [s * r, top, z - .02], [s * l, top, z - .02], tint, light)
    lamp(.53, .78, .68, .775, rear ? 0xff1624 : 0xfff5d2)
    lamp(.81, .86, .65, .786, 0xff9a26)
  }
  // Facing the front of a vehicle modelled nose towards -Z, left is +X.
  const plate = (y, d, w) => [w, y, d - nose - .01]
  face(plate(2.435, bus ? .05 : .33, .79), plate(2.435, bus ? .05 : .33, -.79),
    plate(2.745, bus ? .068 : .45, -.79), plate(2.745, bus ? .068 : .45, .79), 0xffffff, display('TCL'))
  prop(0, .422, -nose + .012, .94, .09, .051, rubber)
  if (bus) prop(0, .721, -nose - .013, .46, .104, .03, ivory)
  else face([.226, .63, -nose - .006], [-.226, .63, -nose - .006],
    [-.226, .8, -nose - .006], [.226, .8, -nose - .006], 0xffffff, badge)
  prop(0, 1.15, -nose + .017, 1.47, .029, .04, rubber, 0, 'box', 0, .054)
}

// Insulated glazing, upper vents and split doors with yellow push buttons.
function sides({ prop, face }, bus, width, start, end) {
  for (const s of [-1, 1]) {
    const door = (z, w) => {
      prop(s * (width + .002), 1.48, z, .024, 2.4, w, rubber)
      for (const f of [-1, 1]) {
        const centre = z + f * w / 4
        prop(s * (width + .015), 1.53, centre, .012, 2.13, w / 2 - .09, glass)
        prop(s * (width + .023), 1.07, centre, .008, .053, w / 2 - .09, steel)
        prop(s * (width + .023), 1.29, z + f * .105, .02, .077, .077, 0xffbe24)
      }
      prop(s * (width + .019), .35, z, .03, .055, w, 0xffcf53)
    }
    const window = (a, b) => {
      const n = Math.ceil((b - a) / 1.62)
      for (let j = 0; j < n; j++) {
        const w = (b - a) / n
        const z = a + w * (j + .5)
        const x = s * (width + .005)
        prop(x, 1.92, z, .012, 1.37, w - .07, glass)
        prop(x, 2.45, z, .018, .25, w - .07, sky)
        prop(x, 2.29, z, .02, .04, w - .065, rubber)
        const pane = (u, y) => [x + s * .008, y, z + u * w]
        face(pane(-.45, 1.28), pane(-.26, 1.28), pane(.14, 2.26), pane(-.05, 2.26), 0x345360)
      }
    }
    let from = start
    const doors = bus ? s > 0 ? [-4.47, .14, 4.18] : [] : [-1.42, 2.47]
    const w = bus ? 1.23 : 1.47
    for (const z of doors) {
      window(from, z - w / 2)
      door(z, w)
      from = z + w / 2
    }
    window(from, end)
    const mark = (y, d) => [s * (width + .009), y, (bus ? -1.65 : .41) + d * s]
    face(mark(.55, .34), mark(.55, -.34), mark(.806, -.34), mark(.806, .34), 0xffffff, badge)
  }
}

function collector({ prop }) {
  // Hinged lower arm, upper fork and the carbon contact strip.
  const arm = (x, y, z, h, d) =>
    prop(x, y + h / 2, z + d / 2, .055, .061, Math.hypot(h, d), trim, 0, 'box', -Math.atan2(h, d))
  for (const s of [-1, 1]) {
    prop(s * .3, 3.19, -.3, .12, .26, .12, rubber)
    arm(s * .3, 3.32, -.3, .87, 1.4)
    arm(s * .3, 4.19, 1.1, .74, -1.67)
  }
  prop(0, 4.19, 1.1, .72, .09, .11, steel)
  prop(0, 4.94, -.57, 1.56, .055, .21, trim)
}

function vehicle(kind) {
  if (kind === 'boat') return navigone()
  const kit = batch(), { prop } = kit
  const bus = kind === 'bus', middle = kind === 'middle'
  const start = bus ? -5.33 : middle ? -4.25 : -3.49
  const end = bus ? 5.51 : 4.25
  const width = bus ? 1.22 : 1.19
  const centre = (start + end) / 2, span = end - start
  prop(0, 1.555, centre, 2 * width, 2.79, span, ivory)
  prop(0, 1.92, centre, 2 * width + .004, 1.5, span, rubber)
  prop(0, bus ? .8 : 1.01, centre, 2 * width + .006, bus ? .46 : .17, span, red)
  prop(0, .21, centre, 2 * width - .04, .18, span, trim)
  prop(0, 2.76, centre, 2 * width + .006, .08, span, red)
  prop(0, 3.01, centre, 2 * width - .2, .13, span - .12, steel)
  prop(0, 3.14, centre + (middle ? -2.45 : .68), 1.84, .19, middle ? 2.1 : 4, 0xc3c9c8)
  for (let j = 0; j < 8; j++) {
    prop(0, 3.24, centre + (middle ? -2.98 : -.12) + .15 * j, 1.38, .025, .078, trim)
  }
  sides(kit, bus, width, start, end)
  if (!middle) cab(kit, bus, kind === 'tail', width, start)
  if (bus) {
    for (const s of [-1, 1]) {
      for (const z of [-3.16, 3.01]) {
        const disc = (x, r, tint) => prop(x * s, .466, z, r, .22, r, tint, 0, 'drum', 0, Math.PI / 2)
        disc(1.116, .966, rubber)
        disc(1.14, .93, 0x22252c)
        disc(1.152, .59, steel)
        disc(1.16, .32, trim)
      }
      prop(1.29 * s, 2.46, -5.33, .46, .046, .053, rubber)
      prop(1.49 * s, 2.27, -5.33, .14, .41, .115, trim)
      prop(.97 * s, 1.08, 5.66, .16, .66, .14, 0xca172b)
    }
    prop(0, 1.54, 5.6, 2.41, 2.63, .18, ivory)
    prop(0, 2.16, 5.68, 2.28, 1.21, .08, glass)
    prop(0, .45, 5.66, 2.42, .41, .18, trim)
    prop(0, .48, 5.754, .49, .115, .01, 0xffd973)
    for (let j = 0; j < 8; j++) prop(0, .82 + .076 * j, 5.702, 1.52, .035, .04, rubber)
  } else {
    if (middle) collector(kit)
    for (const side of middle ? [1, -1] : [1]) {
      prop(0, 1.54, side * 4.39, 2.04, 2.51, .43, trim)
      for (let i = 0; i < 4; i++) prop(0, 1.54, side * (4.265 + .089 * i), 2.18, 2.59, .043, 0x555d63)
    }
    for (const z of [-2.57, 2.57]) {
      prop(0, .2, z, 1.9, .245, 1.97, rubber)
      for (const s of [-1, 1]) for (const d of [-.64, .64]) {
        prop(.72 * s, .26, z + d, .52, .14, .52, rubber, 0, 'drum', 0, Math.PI / 2)
      }
    }
  }
  const group = kit.finish()
  for (const mesh of group.children) {
    if (mesh.material === display('TCL')) mesh.name = 'display'
    else if (mesh.material !== light) mesh.castShadow = true
  }
  return group
}

export function trams(scene) {
  const pool = new Map()
  if (typeof location !== 'undefined' && location.protocol === 'http:' && location.hostname === '127.0.0.1' &&
      new URLSearchParams(location.search).get('tcl') === '1') poll()
  return (camera, time) => {
    for (const entry of pool.values()) entry.used = 0
    for (const p of transitNear(camera.position, time, 330)) {
      if (!pool.has(p.kind)) pool.set(p.kind, { used: 0, models: [] })
      const entry = pool.get(p.kind)
      const i = entry.used++
      if (!entry.models[i]) {
        entry.models[i] = i ? entry.models[0].clone() : vehicle(p.kind)
        scene.add(entry.models[i])
      }
      const obj = entry.models[i]
      obj.visible = true
      obj.position.set(p.x, p.y, p.z)
      if (p.kind === 'boat') {
        obj.rotation.set(p.pitch ?? 0, -p.yaw, 0, 'YXZ')
        const wake = obj.getObjectByName('wake')
        wake.visible = p.speed > .35
        if (wake.visible) wake.scale.z = Math.min(1, p.speed / 4) * (.98 + .02 * Math.sin(time * 4))
        continue
      }
      const back = p.kind === 'tail'
      obj.rotation.set(back ? -p.pitch : p.pitch, -p.yaw + (back ? Math.PI : 0), 0, 'YXZ')
      const sign = obj.getObjectByName('display')
      if (sign) sign.material = display(p.line)
    }
    for (const { used, models } of pool.values()) {
      for (let i = used; i < models.length; i++) models[i].visible = false
    }
  }
}
