import { cell, signMaterial, glazing } from './signs.js'

// Street furniture of Lyon, built from instanced unit shapes and faces of the
// sign sheet. Grand Lyon paints its furniture "gris 900 sablé"; sign posts
// stay galvanised.
const zinc = 0x9ba3a5
const anthracite = 0x2f3337
const black = 0x131518
const pale = 0xe6e5df
const wood = 0x99683c
const tclRed = 0xd4141f
const glow = 0xfff0c6

// Local frame of one fixture: u to the right of the traffic that faces it,
// v up, w ahead. A face with turn 0 looks at oncoming drivers.
export function kit(out, x, y, z, yaw) {
  const c = Math.cos(yaw), s = Math.sin(yaw)
  const at = (u, v, w) => [x + c * u + s * w, y + v, z + s * u - c * w]
  function add(u, v, w, across, up, along, tint, shape = 'box', pitch = 0, roll = 0, turn = 0) {
    const p = at(u, v, w)
    out.prop(p[0], p[1], p[2], across, up, along, tint, yaw + turn, shape, pitch, roll)
  }
  function quad(material, u, v, w, width, height, turn, tint, uv) {
    const angle = yaw + turn
    const dx = Math.cos(angle) * width / 2, dz = Math.sin(angle) * width / 2, h = height / 2
    const [px, py, pz] = at(u, v, w)
    out.face([px - dx, py - h, pz - dz], [px + dx, py - h, pz + dz], [px + dx, py + h, pz + dz],
      [px - dx, py + h, pz - dz], tint, material, 1, 1, uv)
  }
  function show(name, u, v, w, { turn = 0, mirror = false, scale = 1, tint = 0xffffff, width, height } = {}) {
    const { quad: size, uv: [a, b, e, d] } = cell(name)
    quad(signMaterial(), u, v, w, width ?? size[0] * scale, height ?? size[1] * scale, turn, tint,
      mirror ? [e, b, a, b, a, d, e, d] : [a, b, e, b, e, d, a, d])
  }
  // A sign plate held in front of its post: printed face and galvanised reverse.
  function sign(name, v, { mirror = false, scale = 1, turn = 0, u = 0, w = 0, gap = 0.05 } = {}) {
    const info = cell(name)
    const nu = -Math.sin(turn), nw = -Math.cos(turn)
    show(name, u + nu * gap, v, w + nw * gap, { turn, mirror, scale })
    if (!info.back) return
    show('back-' + info.back, u + nu * (gap - 0.004), v, w + nw * (gap - 0.004),
      { turn: turn + Math.PI, width: info.quad[0] * scale, height: info.quad[1] * scale })
  }
  function pane(u0, w0, u1, w1, low, high) {
    out.face(at(u0, low, w0), at(u1, low, w1), at(u1, high, w1), at(u0, high, w0), 0xffffff, glazing())
  }
  function panel(a, b, c, d, tint) {
    out.face(at(...a), at(...b), at(...c), at(...d), tint)
  }
  function label(text, style, u, v, w, width, height, turn = 0, depth = 0.03) {
    const p = at(u, v, w)
    out.board(text, style, p[0], p[1], p[2], yaw + turn, width, height, depth)
  }
  return { add, show, sign, pane, panel, label, at, lamp: (u, v, w) => out.lamp(...at(u, v, w)), signal: (u, v, w) => out.signal(...at(u, v, w)) }
}

// Faces of one support, the first on top, with the lower edge at 2.3 m as in
// built-up areas. Each entry is {face, mirror, panel}.
export function signPost(k, list) {
  let level = 2.3
  const placed = []
  for (const item of [...list].reverse()) {
    if (item.panel) {
      const { height } = cell(item.panel)
      placed.push([item.panel, level + height / 2])
      level += height + 0.035
    }
    const { height } = cell(item.face)
    placed.push([item.face, level + height / 2, item.mirror])
    level += height + 0.05
  }
  const top = level - (cell(list[0].face).back === 'up' ? 0.22 : 0.09)
  k.add(0, top / 2, 0, 0.076, top, 0.076, zinc, 'drum')
  for (const [name, v, mirror] of placed) k.sign(name, v, { mirror })
}

export function townSign(k, name, leaving) {
  k.add(0, 1.36, 0, 0.076, 2.72, 0.076, zinc, 'drum')
  k.label(name, leaving ? '@leave' : '@town', 0, 2.52, -0.05, 1.08, 0.42, 0, 0.02)
}

export function streetPlate(k, name) {
  k.add(0, 1.4, 0, 0.06, 2.8, 0.06, zinc, 'drum')
  k.label(name, '@plate', 0, 2.56, -0.042, 0.76, 0.38, 0, 0.012)
  k.label(name, '@plate', 0, 2.56, 0.042, 0.76, 0.38, Math.PI, 0.012)
}

// French signal: dark post, black head with deep visors, a small repeater at
// the height of a driver's eyes and the pedestrian lights facing the crossing.
// side says where the pavement is (1: right of the traffic); arterial heads
// get the white-edged contrast board.
const dim = [0x4c1a1c, 0x4d3513, 0x12402a]
export function trafficLight(k, side, arterial, cyclists, ways = []) {
  // Local direction panels stacked above the head: ahead, then left, then right.
  ways.forEach((text, i) => k.label(text, '@way', 0, 3.68 + (ways.length - 1 - i) * 0.29, -0.062, 1.28, 0.26, 0, 0.02))
  if (ways.length) k.add(0, 3.45 + ways.length * 0.145, 0, 0.105, ways.length * 0.29 + 0.06, 0.105, anthracite, 'drum')
  k.add(0, 0.55, 0, 0.17, 1.1, 0.17, anthracite, 'drum')
  k.add(0, 2.26, 0, 0.105, 2.32, 0.105, anthracite, 'drum')
  k.add(0, 3.43, 0, 0.13, 0.04, 0.13, anthracite, 'drum')
  if (arterial) {
    k.add(0, 2.95, -0.06, 0.56, 1.26, 0.022, black)
    k.show('contrast', 0, 2.95, -0.073)
  }
  k.add(0, 2.95, -0.155, 0.3, 0.98, 0.2, black)
  for (let i = 0; i < 3; i++) {
    const v = 3.26 - i * 0.31
    k.add(0, v, -0.325, 0.25, 0.14, 0.25, black, 'drum', Math.PI / 2)
    k.add(0, v, -0.392, 0.2, 0.2, 0.06, dim[i], 'dome')
    k.signal(0, v, -0.435)
  }
  k.add(0, 1.5, -0.1, 0.12, 0.4, 0.1, black)
  for (let i = 0; i < 3; i++) k.add(0, 1.62 - i * 0.12, -0.152, 0.07, 0.07, 0.03, dim[i], 'dome')
  k.add(-side * 0.125, 2.24, 0, 0.14, 0.48, 0.24, black)
  k.show('ped', -side * 0.198, 2.24, 0, { turn: side * Math.PI / 2 })
  if (cyclists) k.sign('m12', 1.85, { gap: 0.06 })
}

// Returns nothing; reports the position of the light source through k.lamp.
// 'mast': tapered anthracite column with a short arm and a flat LED head, the
// model of the avenues. 'crosse': tall galvanised column bent over a fast
// road. 'lantern': cast column and round lantern of the old streets.
export function streetLamp(k, side, style, height) {
  const t = -side
  if (style === 'lantern') {
    k.add(0, 0.26, 0, 0.26, 0.52, 0.26, anthracite, 'drum')
    k.add(0, 0.56, 0, 0.2, 0.08, 0.2, anthracite, 'drum')
    k.add(0, 2.03, 0, 0.15, 2.86, 0.15, anthracite, 'taper')
    k.add(0, 3.49, 0, 0.15, 0.07, 0.15, anthracite, 'drum')
    k.add(0, 3.78, 0, 0.38, 0.5, 0.38, glow, 'taper', 0, Math.PI)
    k.add(0, 4.1, 0, 0.5, 0.15, 0.5, anthracite, 'taper')
    k.add(0, 4.2, 0, 0.11, 0.13, 0.11, anthracite, 'dome')
    k.lamp(0, 3.85, 0)
    return
  }
  if (style === 'crosse') {
    const h = height
    k.add(0, 0.5, 0, 0.27, 1, 0.27, zinc, 'drum')
    k.add(0, (h - 0.2) / 2, 0, 0.21, h - 2.2, 0.21, zinc, 'taper')
    k.add(t * 0.27, h - 0.72, 0, 0.12, 1.16, 0.12, zinc, 'drum', 0, -t * 0.5)
    k.add(t * 1.25, h - 0.08, 0, 0.1, 1.6, 0.1, zinc, 'drum', 0, -t * 1.37)
    k.add(t * 2.25, h + 0.1, 0, 0.9, 0.13, 0.34, zinc, 'box', 0, t * 0.2)
    k.add(t * 2.3, h + 0.035, 0, 0.6, 0.03, 0.24, glow, 'box', 0, t * 0.2)
    k.lamp(t * 2.3, h - 0.05, 0)
    return
  }
  const h = height
  k.add(0, 0.45, 0, 0.2, 0.9, 0.2, anthracite, 'drum')
  k.add(0, (h + 0.9) / 2, 0, 0.15, h - 0.9, 0.15, anthracite, 'taper')
  k.add(t * 0.56, h + 0.05, 0, 1.2, 0.055, 0.07, anthracite, 'box', 0, t * 0.12)
  k.add(t * 1.3, h + 0.15, 0, 0.66, 0.08, 0.28, anthracite, 'box', 0, t * 0.12)
  k.add(t * 1.32, h + 0.1, 0, 0.5, 0.02, 0.2, glow, 'box', 0, t * 0.12)
  k.lamp(t * 1.32, h, 0)
}

// Motorway gantry: a lattice beam over the carriageway, hung with blue boards.
// The post stands at the origin; the beam reaches `span` metres to the left.
export function gantry(k, span, text, twin) {
  k.add(0, 3.95, 0, 0.3, 7.9, 0.3, zinc)
  if (twin) k.add(-span, 3.95, 0, 0.3, 7.9, 0.3, zinc)
  for (const v of [6.55, 7.75]) k.add(-span / 2, v, 0, span + 0.3, 0.12, 0.16, zinc)
  const bays = Math.max(2, Math.round(span / 1.5))
  for (let i = 1; i < bays; i++) k.add(-span * i / bays, 7.15, 0, 0.07, 1.1, 0.07, zinc)
  const width = Math.min(span - 0.8, 7.2)
  k.label(text, '@gantry', -span / 2, 7.15, -0.1, width, width / 4, 0, 0.05)
}

// The fixtures below are laid out with the carriageway on the -u side.

// TCL stop post: white mast, red head with the mode badge on both sides, the
// stop name and the timetable case.
export function stopPost(k, mode, name, u = 0, w = 0) {
  const head = mode === 'tram' ? 0x7b2c8c : tclRed
  k.add(u, 1.22, w, 0.08, 2.44, 0.08, pale)
  k.add(u, 2.72, w, 0.12, 0.58, 0.62, head)
  k.add(u, 1.52, w, 0.12, 0.72, 0.5, anthracite)
  for (const side of [-1, 1]) {
    const turn = -side * Math.PI / 2
    k.show(mode === 'bus' ? 'bus' : mode, u + side * 0.064, 2.72, w, { turn })
    k.show('timetable', u + side * 0.064, 1.52, w, { turn })
    if (name) k.label(name, '@stop', u + side * 0.062, 2.31, w, 0.62, 0.155, turn, 0.02)
  }
}

// Bus shelter of the TCL network: anthracite frame, glazed back, a
// double-sided poster case at the downstream end and the stop post upstream.
export function shelter(k, mode, name, seed) {
  const frame = anthracite
  for (const w of [-0.9, 1.6]) k.add(0.6, 1.22, w, 0.07, 2.44, 0.07, frame)
  k.add(-0.02, 2.47, 0.34, 1.4, 0.06, 2.64, frame)
  k.add(-0.02, 2.51, 0.34, 1.3, 0.03, 2.54, 0x7d878c)
  k.add(0.6, 0.2, 0.35, 0.04, 0.05, 2.5, frame)
  k.pane(0.6, -0.87, 0.6, 1.57, 0.22, 2.44)
  if (name) k.label(name, '@stop', -0.725, 2.37, 0.34, 2.3, 0.15, Math.PI / 2, 0.02)
  // Poster case on two short legs.
  k.add(-0.02, 1.23, 1.56, 1.3, 1.9, 0.13, frame)
  for (const u of [-0.56, 0.5]) k.add(u, 0.14, 1.56, 0.07, 0.28, 0.09, frame)
  const posters = ['poster-lumieres', 'poster-guignol', 'poster-rhone']
  k.show(posters[seed % 3], -0.02, 1.23, 1.49, { turn: 0 })
  k.show(posters[(seed + 1) % 3], -0.02, 1.23, 1.63, { turn: Math.PI })
  // Bench, timetable and network map against the glass.
  k.add(0.34, 0.47, 0.25, 0.34, 0.05, 1.6, wood)
  for (const w of [-0.4, 0.9]) k.add(0.36, 0.23, w, 0.05, 0.46, 0.2, frame)
  k.show('timetable', 0.585, 1.5, -0.45, { turn: Math.PI / 2 })
  k.show('plan', 0.585, 1.5, 0.35, { turn: Math.PI / 2 })
  stopPost(k, mode, name, -0.52, -1.34)
}

// In a narrow shared street, use a freestanding tram information totem.
// Its feet, enamel head and inset map all fit the compact stop reservation.
export function tramTotem(k, name) {
  for (const w of [-.32, .32]) k.add(0, 1.22, w, .14, 2.44, .075, zinc)
  k.add(0, 1.53, 0, .18, 1.66, .64, anthracite)
  k.add(0, 2.61, 0, .22, .76, .76, 0x7b2c8c)
  k.add(0, 2.98, 0, .23, .04, .78, pale)
  for (const dir of [-1, 1]) {
    const turn = -dir * Math.PI / 2
    k.show('tram', dir * .115, 2.61, 0, { turn, scale: 1.24 })
    k.show(dir < 0 ? 'plan' : 'timetable', dir * .095, 1.51, 0, { turn, width: .56, height: .66 })
    if (name) k.label(name, '@stop', dir * .105, 2.08, 0, .76, .205, turn, .02)
  }
}

// Tramway. The local origin is at boarding height and -u faces the tracks.
// The two end ramps descend to independently surveyed pavement heights.
export function tramStation(k, name, { width, length, ramp, tips, ends, island }) {
  const half = width / 2, end = length / 2, flat = end - ramp
  const concrete = 0xa39e92, stone = 0xcac6b9, violet = 0x7b2c8c, frame = 0x39464d
  k.add(0, -.42, 0, width, .84, 2 * flat, concrete)
  const faces = island ? [-1, 1] : [-1]
  for (const [i, dir] of [-1, 1].entries()) {
    const w = dir * flat, tip = dir * end, h = tips[i]
    // Sample both edges of the ramp as well as its centre. Often the
    // pavement behind the platform is higher than the track bed.
    for (const [j, side] of [-1, 1].entries()) {
      const u = side * half, v = ends?.[i][j] ?? h
      k.panel([0, 0, w], [u, 0, w], [u, v, tip], [0, h, tip], stone)
      k.panel([u, 0, w], [u, v, tip], [u, -.84, tip], [u, -.84, w], concrete)
      if (faces.includes(side)) {
        const inner = u - side * .13, drop = v + (h - v) * .13 / half
        k.panel([u, .006, w], [inner, .006, w], [inner, drop + .006, tip], [u, v + .006, tip], pale)
      }
    }
  }
  // Pale nosing, a yellow setback line and ribbed tactile slabs.
  for (const side of faces) {
    k.add(side * (half - .065), -.045, 0, .13, .102, flat * 2, pale)
    k.add(side * (half - .19), .004, 0, .07, .008, flat * 2, 0xffc445)
    for (let i = 0; i < 4; i++) k.add(side * (half - .31 - i * .058), .006, 0, .045, .012, flat * 2, stone)
  }
  const bays = Math.ceil(flat * 2 / 1.5)
  for (let i = 1; i < bays; i++) {
    k.add(.13, .001, flat * (2 * i / bays - 1), width - .26, .002, .018, 0x817e75)
  }

  // Cantilevered wing roof with a violet fascia and continuous downlight.
  const span = width - .18, post = island ? 0 : span / 2
  for (const w of [-2.4, -.8, .8, 2.4]) {
    k.add(post, 1.36, w, .105, 2.72, .105, frame)
    k.add(0, 2.66, w, span, .105, .09, frame)
    for (const side of faces) k.add(post + side * .28, 2.41, w, .075, .73, .075, zinc, 'box', 0, -side * .86)
  }
  for (const dir of [-1, 1]) k.add(dir * span / 4, 2.723 + span * .022, 0,
    span * .51, .09, 5.38, 0x9caeb3, 'box', 0, dir * -.09)
  for (const side of faces) {
    k.add(side * span / 2, 2.66, 0, .09, .18, 5.4, violet)
    k.add(side * (span / 2 - .16), 2.59, 0, .09, .035, 5.24, glow)
  }
  k.add(post, .2, 0, .06, .08, 4.8, frame)
  k.pane(post, -2.4, post, 2.4, .24, 2.62)
  for (const v of [1.01, 1.09]) k.add(post, v, 0, .012, .025, 4.8, pale)
  if (name) for (const dir of [-1, 1]) {
    k.label(name, '@stop', dir * (span / 2 + .055), 2.47, 0, 3.64, .29, -dir * Math.PI / 2)
  }
  // Keep the boarding strip open, with seating, a network map and a
  // validator against the rear glass. Narrow platforms omit the seat.
  if (width > 2 && !island) {
    k.add(post - .26, .47, -.68, .39, .07, 2.58, wood)
    for (const w of [-1.76, .4]) k.add(post - .23, .23, w, .14, .46, .09, frame)
    k.add(post - .06, .77, -.68, .045, .29, 2.58, wood)
  }
  k.show('plan', post - .025, 1.61, 1.56, { turn: Math.PI / 2 })
  k.show('timetable', post - .025, 1.61, -1.6, { turn: Math.PI / 2 })
  k.add(post - .07, .54, 2.91, .13, 1.08, .13, frame)
  k.add(post - .07, 1.2, 2.91, .23, .38, .25, tclRed)
  k.add(post - .19, 1.25, 2.91, .024, .17, .18, black)
  k.add(post - .07, 1.62, -3, .15, 3.24, .24, frame)
  k.add(post - .07, 3.2, -3, .22, .76, .76, violet)
  for (const dir of [-1, 1]) k.show('tram', post - .07 + dir * .115, 3.2, -3,
    { turn: -dir * Math.PI / 2, scale: 1.28 })
}

// Metro entrance: the red cube with its white M on a tall mast.
export function metroTotem(k, name) {
  k.add(0, 1.36, 0, 0.14, 2.72, 0.14, anthracite)
  k.add(0, 3, 0, 0.56, 0.56, 0.56, tclRed)
  for (let i = 0; i < 4; i++) {
    const turn = i * Math.PI / 2
    k.show('metro', -Math.sin(turn) * 0.283, 3, -Math.cos(turn) * 0.283, { turn })
  }
  if (!name) return
  k.label(name, '@stop', 0, 2.5, -0.075, 0.78, 0.17, 0, 0.01)
  k.label(name, '@stop', 0, 2.5, 0.075, 0.78, 0.17, Math.PI, 0.01)
}

// Lyon bench: wooden slats on two cast legs, the back towards the buildings.
export function bench(k) {
  for (const w of [-0.74, 0.74]) {
    k.add(-0.19, 0.22, w, 0.05, 0.44, 0.06, anthracite)
    k.add(0.2, 0.43, w, 0.05, 0.9, 0.06, anthracite, 'box', 0, -0.2)
    k.add(0, 0.41, w, 0.46, 0.045, 0.06, anthracite)
    k.add(-0.02, 0.64, w, 0.44, 0.04, 0.05, anthracite)
  }
  for (const u of [-0.17, -0.04, 0.09]) k.add(u, 0.455, 0, 0.115, 0.035, 1.78, wood)
  for (const [u, v] of [[0.203, 0.6], [0.23, 0.735]]) k.add(u, v, 0, 0.035, 0.115, 1.78, wood, 'box', 0, -0.2)
}

// Litter bin of the Vigipirate years: a hoop and its lid on a post, with a
// translucent green bag.
export function bin(k) {
  k.add(0.19, 0.5, 0, 0.05, 1, 0.05, anthracite)
  k.add(0, 0.6, 0, 0.36, 0.62, 0.36, 0x9dbd97, 'taper', 0, Math.PI)
  k.add(0, 0.92, 0, 0.4, 0.045, 0.4, anthracite, 'drum')
  k.add(0, 0.985, 0, 0.42, 0.13, 0.42, 0x3d5a45, 'dome')
}

// Anti-parking post with its ball and the contrast band asked for by the
// accessibility rules.
export function bollard(k) {
  k.add(0, 0.5, 0, 0.085, 1, 0.085, anthracite, 'drum')
  k.add(0, 0.87, 0, 0.092, 0.08, 0.092, pale, 'drum')
  k.add(0, 1.03, 0, 0.12, 0.12, 0.12, anthracite, 'dome')
}

// Bayard post fountain, cast in Lyon and painted green.
export function fountain(k) {
  const green = 0x1f5a3d
  k.add(0, 0.02, -0.12, 0.46, 0.04, 0.6, 0x3a3d40)
  k.add(0, 0.09, 0, 0.3, 0.18, 0.3, green, 'drum')
  k.add(0, 0.6, 0, 0.26, 0.86, 0.26, green, 'taper')
  k.add(0, 1.04, 0, 0.2, 0.06, 0.2, green, 'drum')
  k.add(0, 1.09, 0, 0.17, 0.14, 0.17, green, 'dome')
  k.add(0, 0.72, -0.13, 0.045, 0.045, 0.16, 0xb49a52)
  k.add(0, 0.9, -0.09, 0.06, 0.06, 0.04, 0xb49a52, 'dome')
}

const liveries = [0x1e6aa8, 0xb0392e, 0x2f7a4a, 0xd9a520, 0x3b3f45, 0xe9e7e0]
// The frame and wheels are one cut-out seen from either side; only the
// handlebar and the saddle have a width.
function bicycle(k, w, seed) {
  const tint = liveries[seed % liveries.length]
  k.show('bike', 0, 0.525, w, { tint })
  k.show('bike', 0, 0.525, w, { tint, turn: Math.PI, mirror: true })
  k.add(0.335, 0.985, w, 0.035, 0.035, 0.46, 0x1b1c1f)
  k.add(-0.235, 0.955, w, 0.25, 0.045, 0.12, 0x1b1c1f)
}

// Three hoops of the Grand Lyon pattern. A bicycle is locked to some of them
// where room(u, w) says both of its wheels are clear of walls and traffic.
export function bikeRack(k, seed, room) {
  for (const w of [-0.62, 0, 0.62]) {
    for (const u of [-0.36, 0.36]) k.add(u, 0.4, w, 0.05, 0.8, 0.05, anthracite, 'drum')
    k.add(0, 0.8, w, 0.05, 0.77, 0.05, anthracite, 'drum', 0, Math.PI / 2)
    k.add(0, 0.42, w, 0.72, 0.035, 0.035, anthracite)
  }
  const park = (w, n) => {
    if (room(-0.84, w) && room(0.84, w)) bicycle(k, w, n)
  }
  if (seed % 3 !== 2) park(seed % 2 ? 0.1 : -0.52, seed)
  if (seed % 5 === 0) park(0.72, seed + 3)
}
