import * as T from 'three'
import { halo } from './effects.js'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { mesh, box, flat, label, bake, shade, texture } from './graphics.js'

const rubber = 0x14141a
const carbon = 0x22232b
const glass = new T.MeshStandardMaterial({color: 0x182439, metalness: 0.42, roughness: 0.17})
const led = flat(0xff2033)
const running = flat(0xfff4d8)
const rim = 0x696970

// A cross-section is [longitudinal position, half-width, bottom, crown height].
function body(parent, material, sections, taper = 0.75) {
  const verts = []
  const indices = []
  const profile = [
    [-0.84, 0], [-0.99, 0.15], [-1, 0.55], [-0.97, 0.81], [-0.91, 0.94],
    [-taper, 1], [0, 1.015], [taper, 1], [0.91, 0.94], [0.97, 0.81],
    [1, 0.55], [0.99, 0.15], [0.84, 0]
  ]
  const n = profile.length
  sections.forEach(([z, width, low, high], i) => {
    for (const [x, y] of profile) verts.push(x * width, low + (high - low) * y, z)
    if (i === 0) return
    for (let j = 0; j < n; j++) {
      const a = (i - 1) * n + j
      const b = (i - 1) * n + (j + 1) % n
      indices.push(a, a + n, b, b, a + n, b + n)
    }
  })
  const end = (sections.length - 1) * n
  for (let i = 1; i < n - 1; i++) {
    indices.push(0, i, i + 1, end, end + i + 1, end + i)
  }
  const geo = new T.BufferGeometry()
  geo.setAttribute('position', new T.Float32BufferAttribute(verts, 3))
  geo.setIndex(indices)
  geo.computeVertexNormals()
  return mesh(parent, geo, material)
}

function tire(detail) {
  const wheel = new T.Group()
  mesh(wheel, new T.CylinderGeometry(0.351, 0.351, 0.3, detail ? 36 : 14), rubber).rotation.z = Math.PI / 2
  mesh(wheel, new T.CylinderGeometry(0.245, 0.245, 0.31, 24), rim).rotation.z = Math.PI / 2
  if (detail) {
    for (const side of [-1, 1]) {
      mesh(wheel, new T.TorusGeometry(0.25, 0.014, 6, 32), carbon, side * 0.161).rotation.y = Math.PI / 2
      for (let i = 0; i < 10; i++) {
        const a = i * Math.PI / 5
        box(wheel, carbon, side * 0.166, Math.cos(a) * 0.13, Math.sin(a) * 0.13, 0.024, 0.25, 0.032).rotation.x = a + 0.15
      }
    }
  }
  return bake(wheel)
}

function shadow(group) {
  mesh(group, new T.PlaneGeometry(3.45, 6.7), shade, 0, 0.024, 0).rotation.x = -Math.PI / 2
}

export function porsche() {
  const root = new T.Group()
  const shell = new T.Group()
  root.add(shell)
  const yellow = new T.MeshStandardMaterial({ color: 0xffb400, roughness: 0.21, metalness: 0.13, emissive: 0x311a00 })
  const brake = flat(0xee1328)
  brake.color.multiplyScalar(2.6)
  const rounded = (mat, x, y, z, w, h, d, radius) =>
    mesh(shell, new RoundedBoxGeometry(w, h, d, 3, radius), mat, x, y, z)

  body(shell, yellow, [
    [-2.32, 0.73, 0.15, 0.47], [-2.22, 0.905, 0.13, 0.61],
    [-1.94, 0.968, 0.15, 0.765], [-1.43, 0.986, 0.17, 0.84],
    [-0.84, 0.927, 0.16, 0.81], [0, 0.906, 0.14, 0.80],
    [0.73, 0.97, 0.14, 0.866], [1.315, 1.035, 0.13, 0.92],
    [1.82, 1.026, 0.14, 0.9], [2.12, 0.963, 0.155, 0.863],
    [2.27, 0.87, 0.195, 0.839], [2.315, 0.713, 0.25, 0.796]
  ])
  body(shell, glass, [
    [-1.22, 0.8, 0.7, 0.805], [-0.48, 0.753, 0.736, 1.218],
    [-0.21, 0.732, 0.74, 1.293], [0.4, 0.74, 0.758, 1.29],
    [0.75, 0.752, 0.79, 1.232], [1.21, 0.754, 0.81, 1.08],
    [1.82, 0.745, 0.835, 0.905]
  ], 0.8)
  body(shell, carbon, [
    [-0.46, 0.599, 1.193, 1.238], [-0.16, 0.654, 1.24, 1.314],
    [0.41, 0.655, 1.229, 1.318], [0.78, 0.619, 1.161, 1.24]
  ])
  for (const side of [-1, 1]) {
    const s = side
    const pillar = rounded(yellow, s * 0.67, 1.066, 1.175, 0.148, 0.09, 1.33, 0.04)
    pillar.rotation.x = 0.313
    pillar.rotation.y = 0.066 * s
    rounded(yellow, s * 0.655, 1.254, 0.086, 0.086, 0.085, 0.85, 0.04)
    box(shell, yellow, s * 0.69, 1.005, -0.793, 0.071, 0.075, 0.91).rotation.x = -0.54
    box(shell, carbon, s * 0.93, 0.831, -0.54, 0.26, 0.052, 0.076)
    rounded(carbon, s * 1.097, 0.894, -0.54, 0.225, 0.141, 0.235, 0.065)
    rounded(0x8996a6, s * 1.1, 0.9, -0.428, 0.16, 0.083, 0.011, 0.005)
    box(shell, carbon, s * 0.97, 0.141, 0, 0.104, 0.088, 2.98)
    box(shell, carbon, s * 0.964, 0.477, 0.728, 0.043, 0.322, 0.35).rotation.x = -0.32
    for (const z of [-1.39, 1.34]) {
      const arch = mesh(shell, new T.TorusGeometry(0.378, 0.033, 8, 36, Math.PI), rubber, s * (z > 0 ? 1.012 : 0.96), 0.34, z)
      arch.rotation.y = Math.PI / 2
    }
    rounded(running, s * 0.705, 0.66, -2.104, 0.345, 0.21, 0.22, 0.1).rotation.x = -0.47
    rounded(carbon, s * 0.63, 0.354, -2.237, 0.443, 0.215, 0.134, 0.04)
    // Rear bumper vents, reflectors and aero blades
    const vent = rounded(rubber, s * 0.809, 0.4, 2.247, 0.253, 0.303, 0.074, 0.04)
    vent.rotation.y = s * 0.45
    for (let i = 0; i < 4; i++) {
      box(shell, carbon, s * 0.813, 0.314 + i * 0.057, 2.285, 0.243, 0.016, 0.033).rotation.y = s * 0.45
    }
    box(shell, led, s * 0.799, 0.558, 2.29, 0.239, 0.023, 0.033).rotation.y = s * 0.43
    box(shell, carbon, s * 0.995, 0.31, 1.955, 0.052, 0.372, 0.39).rotation.x = -0.28
    const lamp = rounded(rubber, s * 0.79, 0.731, 2.256, 0.402, 0.126, 0.102, 0.047)
    lamp.rotation.y = s * 0.45
    rounded(brake, s * 0.785, 0.761, 2.308, 0.383, 0.051, 0.04, 0.018).rotation.y = s * 0.45
    for (let i = 0; i < 7; i++) {
      box(shell, carbon, s * (0.057 + 0.075 * i), 0.943, 1.864, 0.042, 0.042, 0.418).rotation.x = 0.155
    }
    // Swan-neck wing mounts
    box(shell, carbon, s * 0.479, 1.18, 1.877, 0.056, 0.612, 0.138).rotation.x = -0.247
    box(shell, carbon, s * 0.479, 1.466, 1.949, 0.073, 0.064, 0.323).rotation.x = 0.18
    box(shell, rubber, s * 1.012, 1.39, 2.037, 0.046, 0.257, 0.575).rotation.x = -0.21
    box(shell, yellow, s * 1.012, 1.5, 2.036, 0.049, 0.018, 0.555).rotation.x = -0.21
  }
  rounded(carbon, 0, 1.369, 2.043, 2.025, 0.069, 0.438, 0.033).rotation.x = -0.14
  box(shell, carbon, 0, 1.43, 2.245, 2, 0.067, 0.173).rotation.x = -0.25
  label(shell, 'P O R S C H E', 0, 1.434, 2.34, 0.69, 0.059, '#e1e3e3')
  rounded(carbon, 0, 0.902, 1.91, 1.13, 0.049, 0.474, 0.024).rotation.x = 0.139
  rounded(rubber, 0, 0.732, 2.312, 1.397, 0.124, 0.048, 0.021)
  box(shell, brake, 0, 0.76, 2.34, 1.35, 0.027, 0.021)
  label(shell, 'P O R S C H E', 0, 0.703, 2.341, 0.72, 0.059, '#f4f3ef')
  label(shell, 'GT3 RS', 0, 0.608, 2.325, 0.413, 0.096, '#181820', null, 'italic 900 106px Arial')
  rounded(carbon, 0, 0.418, 2.315, 0.717, 0.211, 0.039, 0.019)
  label(shell, '  LY-992-RS  ', 0, 0.421, 2.337, 0.54, 0.133, '#121622', '#ebe9dc', 'bold 85px Arial')
  for (const s of [-1, 1]) box(shell, 0x15419d, s * 0.249, 0.42, 2.341, 0.041, 0.132, 0.01)
  rounded(rubber, 0, 0.239, 2.202, 1.827, 0.152, 0.38, 0.055)
  rounded(carbon, 0, 0.308, 2.303, 1.439, 0.052, 0.096, 0.025)
  for (const side of [-1, 1]) {
    rounded(carbon, side * 0.927, 0.685, 2.182, 0.185, 0.037, 0.094, 0.018).rotation.y = side * 0.39
    rounded(0x42424a, side * 0.617, 0.219, 2.388, 0.473, 0.019, 0.021, 0.009)
  }
  for (const x of [-0.71, -0.54, -0.36, 0.36, 0.54, 0.71]) {
    box(shell, carbon, x, 0.184, 2.294, 0.032, 0.184, 0.279).rotation.x = -0.2
  }
  for (const x of [-0.124, 0.124]) {
    mesh(shell, new T.TorusGeometry(0.081, 0.014, 10, 30), rim, x, 0.222, 2.422)
    mesh(shell, new T.CircleGeometry(0.077, 30), flat(0x090810), x, 0.222, 2.421)
  }
  bake(shell)
  const wheels = []
  for (const z of [-1.39, 1.34]) {
    for (const side of [-1, 1]) {
      const wheel = tire(true)
      wheel.position.set(side * (z < 0 ? 0.84 : 0.884), 0.35, z)
      root.add(wheel)
      wheels.push(wheel)
    }
  }
  shadow(root)
  return { root, shell, wheels, brake }
}

// Traffic. Each body is one skin stretched over cross-sections taken along the car, the
// way a low-poly car is modelled by hand. A section is ten points up the right half:
// under the sill, sill, waist, shoulder line, middle of the lamps, window sill, top of
// the side glass, roof rail, roof, centre line. Windows, lamps, pillars and trims are
// cells of that grid painted in another material, so they sit flush with the bodywork.
const alloy = new T.MeshStandardMaterial({ color: 0xc3c7cd, metalness: 0.5, roughness: 0.34 })
const ruby = flat(0xae0e1e)
const lit = color => new T.MeshBasicMaterial({ color, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -6 })
const braking = lit(0xff2a36)
const amber = lit(0xffb515)
const lacquers = new Map()
function lacquer(color) {
  if (!lacquers.has(color)) lacquers.set(color, new T.MeshStandardMaterial({ color, metalness: 0.22, roughness: 0.4 }))
  return lacquers.get(color)
}

// Value at z of a profile written [z, value, z, value…], straight between its points.
function along(profile, z) {
  if (!profile.length) return profile
  let i = 0
  while (i < profile.length - 4 && z > profile[i + 2]) i += 2
  const t = Math.min(1, Math.max(0, (z - profile[i]) / (profile[i + 2] - profile[i])))
  return profile[i + 1] + (profile[i + 3] - profile[i + 1]) * t
}

// Skin entries are [material, from z, to z, first strip, last strip]; strips count from
// the sill (0) to the roof (8), and the flat ends lie just beyond the nose and the tail,
// one centimetre further for each column towards the centre line.
const kinds = [
  { // City hatchback
    w: [-2.08, 0.5, -2.06, 0.64, -1.99, 0.76, -1.87, 0.835, -1.62, 0.872, -1, 0.885, 1.2, 0.885, 1.8, 0.862, 1.91, 0.835, 1.97, 0.78, 2.01, 0.66],
    yb: [-2.08, 0.24, -1.87, 0.2, -1.62, 0.19, 1.7, 0.19, 2.01, 0.25],
    sh: [-2.08, 0.52, -1.87, 0.57, -1.3, 0.72, 1, 0.76, 1.8, 0.8, 2.01, 0.8],
    belt: [-2.08, 0.635, -1.87, 0.705, -1.3, 0.845, -0.98, 0.895, -0.28, 0.915, 1.05, 0.955, 1.5, 0.972, 2.01, 0.972],
    top: [-2.08, 0.655, -1.99, 0.705, -1.87, 0.752, -1.3, 0.9, -0.98, 0.955, -0.28, 1.425, 0.25, 1.452, 1.05, 1.437, 1.5, 1.385, 1.95, 1.035, 2.01, 1],
    tw: [-0.98, 0.76, -0.28, 0.6, 1.05, 0.59, 1.5, 0.575, 1.95, 0.7],
    radius: 0.315, tread: 0.205, gap: 0.05, lip: 0.04, spokes: 5, axles: [-1.3, 1.29], handles: [0.2, 0.9],
    rear: [0.62], screen: [-0.98, -0.28], hatch: [1.5, 1.95], spoiler: true,
    skin: [
      ['dark', -9, -1.87, 0], ['dark', 1.91, 9, 0], ['dark', -9, -2.06, 1], ['dark', -9, -2.08, 3, 4],
      ['alloy', -2.08, -1.84, 4], ['white', -2.08, -1.84, 3], ['blink', -2.06, -1.84, 3],
      ['glass', -0.98, -0.28, 7, 8], ['glass', -0.84, 1.03, 5], ['dark', 0.3, 0.375, 5],
      ['dark', -0.805, -0.795, 1, 4], ['dark', 0.333, 0.343, 1, 4], ['dark', 1.025, 1.035, 1, 4],
      ['glass', 1.53, 1.95, 7, 8],
      ['red', 1.8, 2.025, 3, 4], ['alloy', 2.015, 2.025, 3], ['stop', 1.8, 2.025, 4], ['blink', 1.91, 2.025, 3]
    ]
  },
  { // Crossover
    w: [-2.14, 0.52, -2.12, 0.66, -2.05, 0.78, -1.93, 0.855, -1.7, 0.893, -1, 0.905, 1.3, 0.905, 1.86, 0.885, 1.98, 0.855, 2.06, 0.79, 2.11, 0.66],
    yb: [-2.14, 0.31, -1.93, 0.27, -1.7, 0.26, 1.8, 0.26, 2.11, 0.32],
    sh: [-2.14, 0.66, -1.93, 0.72, -1.33, 0.84, 1, 0.87, 1.86, 0.9, 2.11, 0.9],
    belt: [-2.14, 0.8, -1.93, 0.86, -1.33, 0.99, -0.95, 1.03, -0.3, 1.05, 1.1, 1.09, 1.62, 1.1, 2.11, 1.1],
    top: [-2.14, 0.82, -2.05, 0.875, -1.93, 0.915, -1.33, 1.045, -0.95, 1.09, -0.3, 1.6, 0.3, 1.64, 1.2, 1.63, 1.66, 1.585, 2.03, 1.17, 2.11, 1.13],
    tw: [-0.95, 0.8, -0.3, 0.63, 1.2, 0.62, 1.66, 0.61, 2.03, 0.72],
    radius: 0.355, tread: 0.235, gap: 0.055, lip: 0.05, spokes: 5, axles: [-1.33, 1.3], handles: [0.2, 0.97],
    front: [0.6], rear: [0.6], screen: [-0.95, -0.3], hatch: [1.66, 2.03], spoiler: true, rails: true,
    skin: [
      ['dark', -9, 9, 0], ['dark', -9, -1.79, 1], ['dark', 1.76, 9, 1], ['alloy', -9, -2.155, 0], ['alloy', 2.125, 9, 0],
      ['dark', -9, -2.14, 3, 4], ['alloy', -2.14, -1.86, 4], ['white', -2.14, -1.86, 3], ['blink', -2.12, -1.86, 3],
      ['glass', -0.95, -0.3, 7, 8], ['glass', -0.82, 1.6, 5], ['dark', 0.3, 0.38, 5], ['dark', 1.07, 1.15, 5],
      ['dark', -0.785, -0.775, 1, 4], ['dark', 0.335, 0.345, 1, 4], ['dark', 1.105, 1.115, 1, 4],
      ['glass', 1.69, 2.03, 7, 8],
      ['dark', 2.125, 9, 3, 4], ['red', 1.9, 2.125, 3, 4], ['alloy', 2.115, 2.125, 3], ['stop', 1.9, 2.125, 4], ['blink', 1.98, 2.125, 3]
    ]
  },
  { // Saloon
    w: [-2.16, 0.5, -2.14, 0.64, -2.07, 0.77, -1.95, 0.845, -1.7, 0.885, -1, 0.9, 1.2, 0.9, 1.88, 0.875, 2.02, 0.84, 2.1, 0.77, 2.15, 0.64],
    yb: [-2.16, 0.23, -1.95, 0.19, -1.7, 0.18, 1.8, 0.18, 2.15, 0.25],
    sh: [-2.16, 0.5, -1.95, 0.55, -1.36, 0.7, 1, 0.74, 1.9, 0.79, 2.15, 0.79],
    belt: [-2.16, 0.62, -1.95, 0.69, -1.36, 0.82, -0.92, 0.875, -0.15, 0.895, 1, 0.93, 1.6, 0.96, 2.15, 0.955],
    top: [-2.16, 0.64, -2.07, 0.69, -1.95, 0.735, -1.36, 0.875, -0.92, 0.93, -0.15, 1.385, 0.35, 1.42, 0.95, 1.4, 1.62, 1.025, 2.1, 1, 2.15, 0.985],
    tw: [-0.92, 0.78, -0.15, 0.6, 0.95, 0.585, 1.62, 0.74, 2.15, 0.74],
    radius: 0.33, tread: 0.215, gap: 0.05, lip: 0.04, spokes: 7, axles: [-1.36, 1.31], handles: [0.04, 0.83],
    front: [0.55], rear: [0.55], screen: [-0.92, -0.15], hatch: [0.95, 1.62],
    skin: [
      ['dark', -9, -1.95, 0], ['dark', 2.02, 9, 0], ['dark', -9, -2.14, 1],
      ['alloy', -2.175, -1.84, 4], ['white', -2.175, -1.84, 3], ['blink', -2.14, -1.84, 3],
      ['glass', -0.92, -0.15, 7, 8], ['glass', -0.78, 1.14, 5], ['dark', 0.14, 0.215, 5], ['dark', 0.93, 0.985, 5],
      ['dark', -0.805, -0.795, 1, 4], ['dark', 0.173, 0.183, 1, 4], ['dark', 0.955, 0.965, 1, 4],
      ['glass', 0.98, 1.6, 7, 8],
      ['red', 1.88, 9, 4], ['red', 2.02, 2.165, 3], ['alloy', 2.155, 2.165, 3], ['stop', 1.88, 2.165, 4], ['blink', 2.02, 2.165, 3]
    ]
  },
  { // Small van
    w: [-2.15, 0.54, -2.13, 0.68, -2.06, 0.79, -1.94, 0.86, -1.72, 0.893, -1.1, 0.905, 1.9, 0.905, 2.04, 0.9, 2.1, 0.87, 2.135, 0.8],
    yb: [-2.15, 0.27, -1.94, 0.23, -1.72, 0.22, 1.9, 0.22, 2.135, 0.26],
    sh: [-2.15, 0.66, -1.94, 0.72, -1.36, 0.8, 2.135, 0.8],
    belt: [-2.15, 0.86, -1.94, 0.93, -1.36, 1.03, -1.05, 1.08, 2.135, 1.08],
    top: [-2.15, 0.9, -2.06, 0.955, -1.94, 0.995, -1.36, 1.1, -1.05, 1.15, -0.42, 1.83, 0, 1.9, 1.9, 1.9, 2.06, 1.885, 2.135, 1.85],
    tw: [-1.05, 0.8, -0.42, 0.74, 0, 0.77, 2.135, 0.77],
    cut: [1.9, 0.8, 2.06, 0.5],
    radius: 0.325, tread: 0.205, gap: 0.06, lip: 0.05, spokes: 0, axles: [-1.36, 1.36], handles: [-0.05, 0.2],
    rear: [0.9, 0.8], screen: [-1.05, -0.42], van: true,
    skin: [
      ['dark', -9, 9, 0], ['dark', -9, -1.795, 1, 2], ['dark', 2.04, 9, 1],
      ['dark', -9, -2.15, 3], ['alloy', -2.15, -1.9, 3, 4], ['blink', -2.06, -1.9, 3, 4],
      ['glass', -1.05, -0.42, 7, 8], ['glass', -0.93, 0.02, 5],
      ['dark', -0.865, -0.855, 1, 4], ['dark', 0.075, 0.085, 1, 5], ['dark', 0.975, 0.985, 1, 5],
      ['red', 2.06, 2.15, 4, 5], ['alloy', 2.14, 2.15, 4], ['stop', 2.06, 2.15, 5], ['blink', 2.06, 2.15, 4], ['glass', 2.16, 9, 5]
    ]
  }
]

function coachwork(kind) {
  const { w, yb, sh, belt, top, tw, cut = 0.8, radius, gap, lip, axles, skin } = kind
  const nose = w[0]
  const tail = w.at(-2)
  const section = z => {
    const half = along(w, z), low = along(yb, z), line = along(sh, z), sill = along(belt, z)
    const rise = along(top, z) - sill, share = along(cut, z)
    const rail = Math.min(along(tw, z), half - 0.085)
    const ring = [
      [half - 0.085, low], [half - 0.026, low + 0.065], [half, low + (line - low) * 0.55], [half - 0.003, line],
      [half - 0.02, line + (sill - line) * 0.4], [half - 0.04, sill],
      [rail + 0.04, sill + rise * share], [rail - 0.03, sill + rise * (0.75 + share / 4)],
      [rail * 0.5, sill + rise], [0, sill + rise + 0.012]
    ]
    // Wheel arches: the sill climbs over the wheel, its upper edge a little further out.
    for (const axle of axles) {
      const d = Math.abs(z - axle), inner = radius + gap, outer = inner + lip
      if (d > outer - 0.001) continue
      ring[1][1] = Math.max(ring[1][1], radius + Math.sqrt(outer * outer - d * d))
      if (d < inner + 0.001) ring[0] = [half - 0.045, Math.max(low, radius + Math.sqrt(Math.max(0, inner * inner - d * d)))]
      for (let j = 2; j < 6; j++) ring[j][1] = Math.max(ring[j][1], ring[j - 1][1] + 0.012)
    }
    return ring
  }
  // Stations: every bend of a profile, every edge of the skin, and the wheel arches.
  const cuts = []
  for (const profile of [w, yb, sh, belt, top, tw, cut]) {
    for (let i = 0; i < profile.length; i += 2) cuts.push(profile[i])
  }
  for (const [, from, to] of skin) cuts.push(from, to)
  for (const axle of axles) {
    const inner = radius + gap
    for (const d of [inner + lip, inner, inner * 0.866, inner * 0.5]) cuts.push(axle - d, axle + d)
    cuts.push(axle)
  }
  const stations = []
  for (const z of cuts.sort((a, b) => a - b)) {
    if (z >= nose && z <= tail && !(z - stations.at(-1) < 0.002)) stations.push(z)
  }
  const rings = stations.map(z => section(z).map(([x, y]) => [x, y, z]))

  const faces = []
  const quad = (z, j, ...corners) => {
    let key = 'paint', stop = false, blink = false
    for (const [name, from, to, first, last = first] of skin) {
      if (z < from || z > to || j < first || j > last) continue
      if (name === 'stop') stop = true
      else if (name === 'blink') blink = true
      else key = name
    }
    for (const [a, b, c] of [[0, 1, 2], [0, 2, 3]]) {
      for (const side of [1, -1]) {
        const p = [a, side > 0 ? b : c, side > 0 ? c : b].map(i => new T.Vector3(corners[i][0] * side, corners[i][1], corners[i][2]))
        const normal = p[1].clone().sub(p[0]).cross(p[2].clone().sub(p[0]))
        if (normal.lengthSq() > 1e-12) faces.push({ key, stop, blink, side, p, normal, facing: normal.clone().normalize() })
      }
    }
  }
  for (let i = 1; i < rings.length; i++) {
    const a = rings[i - 1], b = rings[i]
    for (let j = 0; j < 9; j++) quad((a[0][2] + b[0][2]) / 2, j, a[j], a[j + 1], b[j + 1], b[j])
  }
  // Flat ends, in columns from the outline to the centre line.
  for (const [ring, columns = [], end] of [[rings[0], kind.front, -1], [rings.at(-1), kind.rear, 1]]) {
    const edges = [1, ...columns, 0]
    for (let k = 1; k < edges.length; k++) {
      for (let j = 0; j < 9; j++) {
        const [o1, o2, i1, i2] = [[j, k - 1], [j + 1, k - 1], [j, k], [j + 1, k]].map(([j, k]) => [ring[j][0] * edges[k], ring[j][1], ring[j][2]])
        if (end < 0) quad(nose - 0.01 * k, j, i1, i2, o2, o1)
        else quad(tail + 0.01 * k, j, i1, o1, o2, i2)
      }
    }
  }
  // Rounded where the skin bends gently, creased where it folds by more than 50°.
  const meeting = new Map()
  const spot = v => Math.round(v.x * 1e4) + '/' + Math.round(v.y * 1e4) + '/' + Math.round(v.z * 1e4)
  for (const face of faces) {
    for (const v of face.p) meeting.has(spot(v)) ? meeting.get(spot(v)).push(face) : meeting.set(spot(v), [face])
  }
  const parts = {}
  const lamps = { stop: [[], []], '-1': [[], []], 1: [[], []] }
  const normal = new T.Vector3()
  for (const face of faces) {
    const lists = [parts[face.key] ??= [[], []]]
    if (face.stop) lists.push(lamps.stop)
    if (face.blink) lists.push(lamps[face.side])
    for (const v of face.p) {
      normal.set(0, 0, 0)
      for (const other of meeting.get(spot(v))) if (other.facing.dot(face.facing) > 0.64) normal.add(other.normal)
      normal.normalize()
      for (const [positions, normals] of lists) {
        positions.push(v.x, v.y, v.z)
        normals.push(normal.x, normal.y, normal.z)
      }
    }
  }
  const solid = ([positions, normals]) => {
    const geo = new T.BufferGeometry()
    geo.setAttribute('position', new T.Float32BufferAttribute(positions, 3))
    geo.setAttribute('normal', new T.Float32BufferAttribute(normals, 3))
    return geo
  }
  for (const key in parts) parts[key] = solid(parts[key])
  for (const key in lamps) lamps[key] = solid(lamps[key])
  return { parts, lamps, section, nose, tail }
}

// Tyre and wheel turned around the x axis, the outer face towards +x.
function rolling(kind) {
  if (kind.wheel) return kind.wheel
  const { radius, tread, spokes } = kind
  const half = tread / 2
  const seat = radius * 0.65
  const wheel = new T.Group()
  const turned = (material, ...points) => {
    mesh(wheel, new T.LatheGeometry(points.map(([r, y]) => new T.Vector2(r, y)), 14), material).rotation.z = -Math.PI / 2
  }
  turned(rubber, [radius - 0.03, -half], [radius, 0.03 - half], [radius, half - 0.03], [radius - 0.03, half], [seat, half])
  turned(alloy, [seat, half], [seat - 0.014, half - 0.024])
  turned(spokes ? rubber : alloy, [seat - 0.014, half - 0.024], [0.001, half - 0.045])
  for (let i = 0; i < spokes; i++) {
    const a = i * 2 * Math.PI / spokes
    const spoke = mesh(wheel, new T.PlaneGeometry(spokes > 5 ? 0.034 : 0.058, seat - 0.02), alloy, half - 0.022, Math.cos(a) * seat * 0.49, Math.sin(a) * seat * 0.49)
    spoke.rotation.set(a, Math.PI / 2, 0)
  }
  mesh(wheel, new T.CircleGeometry(spokes ? 0.058 : 0.075, 8), spokes ? alloy : rubber, half - 0.019, 0, 0).rotation.y = Math.PI / 2
  return kind.wheel = bake(wheel).children.map(part => part.geometry)
}

// French plate: black on white between the blue European band and the blue local one.
const plates = new Map()
function registration(seed) {
  if (plates.has(seed)) return plates.get(seed)
  let state = seed % 2147483647
  const draw = (set, count) => Array.from({ length: count }, () => {
    state = (state * 16807 + 11) % 2147483647
    return set[state % set.length]
  }).join('')
  const text = draw('ABCDEFGHJKLMNPQRSTVWXYZ', 2) + '-' + draw('0123456789', 3) + '-' + draw('ABCDEFGHJKLMNPQRSTVWXYZ', 2)
  const map = texture(384, 80, ctx => {
    ctx.fillStyle = '#f3f3ec'
    ctx.fillRect(0, 0, 384, 80)
    ctx.fillStyle = '#1c3f9b'
    ctx.fillRect(0, 0, 36, 80)
    ctx.fillRect(348, 0, 36, 80)
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillStyle = '#f3f3ec'
    ctx.font = 'bold 26px Arial'
    ctx.fillText('F', 18, 60)
    ctx.fillText('69', 366, 60)
    ctx.fillStyle = '#f3c92b'
    for (let i = 0; i < 12; i++) ctx.fillRect(17 + 10 * Math.cos(i * Math.PI / 6), 21 + 10 * Math.sin(i * Math.PI / 6), 2.5, 2.5)
    ctx.fillStyle = '#13141b'
    ctx.font = 'bold 62px Arial'
    ctx.fillText(text, 192, 44, 296)
  })
  plates.set(seed, new T.MeshBasicMaterial({ map, color: 0xe6e6e6 }))
  return plates.get(seed)
}

export function civilian(color, type) {
  const kind = kinds[type]
  const group = new T.Group()
  const paintwork = lacquer(color)
  const { parts, lamps, section, nose, tail } = coachwork(kind)
  const skins = { paint: paintwork, glass, dark: rubber, alloy, white: running, red: ruby }
  for (const key in parts) mesh(group, parts[key], skins[key])
  const { radius, tread, axles, screen, hatch, van } = kind
  const width = z => along(kind.w, z)
  const roof = z => along(kind.top, z)
  const sill = z => along(kind.belt, z)

  // Dark tub behind the wheels and under the floor: the skin has no inside.
  body(group, rubber, [nose + 0.12, axles[0] - 0.5, axles[0] + 0.5, axles[1] - 0.5, axles[1] + 0.5, tail - 0.12].map(z =>
    [z, Math.min(0.62, width(z) - 0.17), along(kind.yb, z) - 0.01, Math.min(2 * radius + kind.gap + 0.05, sill(z) - 0.07)]))
  const [tyre, disc] = rolling(kind)
  for (const z of axles) {
    for (const side of [-1, 1]) {
      const x = side * (width(z) - 0.045 - tread / 2)
      mesh(group, tyre, rubber, x, radius, z).rotation.y = side < 0 ? Math.PI : 0
      mesh(group, disc, alloy, x, radius, z).rotation.y = side < 0 ? Math.PI : 0
    }
  }

  // Number plates, badges, mirrors and wipers.
  const front = section(nose)
  const back = section(tail)
  const number = registration(color + type * 7919)
  mesh(group, new T.PlaneGeometry(0.5, 0.105), number, 0, (front[2][1] + front[3][1]) / 2, nose - 0.008).rotation.y = Math.PI
  mesh(group, new T.PlaneGeometry(0.5, 0.105), number, van ? -0.24 : 0, (back[2][1] + back[3][1]) / 2 + 0.01, tail + 0.008)
  mesh(group, new T.CircleGeometry(0.046, 10), alloy, 0, (front[3][1] + front[5][1]) / 2, nose - 0.006).rotation.y = Math.PI
  mesh(group, new T.CircleGeometry(0.046, 10), alloy, van ? -0.24 : 0, (back[3][1] + back[5][1]) / 2, tail + 0.006)
  for (const side of [-1, 1]) {
    const z = screen[0] + 0.27
    const x = side * (width(z) + 0.055)
    box(group, van ? rubber : paintwork, x, sill(z) + 0.075, z, 0.15, van ? 0.17 : 0.105, 0.09)
    box(group, rubber, x - side * 0.03, sill(z) + 0.02, z, 0.09, 0.03, 0.06)
    box(group, rubber, side * 0.26 - 0.16, roof(screen[0] + 0.05) + 0.022, screen[0] + 0.05, 0.5, 0.014, 0.026)
    box(group, ruby, side * back[1][0] * 0.62, back[1][1] + 0.06, tail + 0.003, 0.13, 0.026, 0.012)
  }
  for (const z of kind.handles) {
    const ring = section(z)
    for (const side of [-1, 1]) box(group, van ? rubber : paintwork, side * (ring[4][0] - 0.002), ring[4][1] + 0.035, z, 0.026, 0.028, 0.115)
  }
  // Third brake light, unlit; its glow belongs to the stop lamps.
  let third
  if (van) {
    third = [0, 1.795, tail + 0.004, 0.22, 0.026, 0.014]
    box(group, rubber, 0.2, 1.2, tail + 0.002, 0.012, 1.3, 0.008)
    box(group, paintwork, 0.2, 1.3, tail + 0.004, 0.1, 0.46, 0.008)
    box(group, rubber, 0.13, 0.97, tail + 0.012, 0.11, 0.032, 0.024)
    for (const side of [-1, 1]) {
      box(group, rubber, side * (width(0) + 0.004), 0.54, 0, 0.022, 0.075, 1.74)
      box(group, rubber, side * (width(1.5) - 0.023), 1.0, 1.49, 0.016, 0.024, 0.94)
    }
    for (const z of [-0.05, 0.85, 1.75]) {
      box(group, rubber, 0, roof(z) + 0.075, z, 1.56, 0.028, 0.05)
      for (const side of [-1, 1]) box(group, rubber, side * 0.7, roof(z) + 0.015, z, 0.04, 0.12, 0.05)
    }
  } else {
    const [end, base] = hatch
    third = [0, roof(end) - 0.012, end + 0.105, 0.32, 0.018, 0.012]
    if (kind.spoiler) {
      box(group, paintwork, 0, roof(end) - 0.006, end + 0.03, 2 * along(kind.tw, end) - 0.07, 0.03, 0.15).rotation.x = 0.1
      const z = base - 0.06
      box(group, rubber, 0.04, roof(z) + 0.022, z, 0.36, 0.014, 0.022)
    } else third = [0, roof(end + 0.07) + 0.012, end + 0.07, 0.3, 0.012, 0.03]
    box(group, rubber, 0, roof(end - 0.22) + 0.03, end - 0.22, 0.05, 0.04, 0.14)
    box(group, rubber, 0, back[2][1], tail, back[2][0] * 1.96, 0.009, 0.007)
    if (!kind.rails) box(group, alloy, 0.43, back[0][1] + 0.012, tail - 0.03, 0.1, 0.045, 0.1)
    if (kind.rails) {
      for (const side of [-1, 1]) {
        box(group, alloy, side * 0.565, roof(0.6) + 0.035, 0.67, 0.036, 0.028, 1.7)
        for (const z of [-0.1, 0.67, 1.44]) box(group, alloy, side * 0.565, roof(z) + 0.022, z, 0.036, 0.075, 0.09)
      }
    }
  }
  box(group, ruby, ...third)
  bake(group)
  shadow(group)

  const glowing = new T.Group()
  mesh(glowing, lamps.stop, braking)
  box(glowing, braking, third[0], third[1], third[2] + 0.002, third[3] + 0.004, third[4] + 0.004, third[5])
  const stop = bake(glowing).children[0]
  stop.castShadow = false
  stop.name = 'stop'
  group.add(stop)
  const corner = section(nose + 0.08)
  const rump = section(tail - 0.06)
  for (const side of [-1, 1]) {
    const indicator = new T.Group()
    indicator.name = side < 0 ? 'left' : 'right'
    group.add(indicator)
    mesh(indicator, lamps[side], amber)
    halo(indicator, side * corner[3][0], corner[3][1], nose + 0.02, 0xff8800, 1.15)
    halo(indicator, side * rump[3][0], rump[4][1], tail + 0.02, 0xff8800, 1.15)
    const z = screen[0] + 0.27
    box(indicator, amber, side * (width(z) + 0.13), sill(z) + 0.08, z - 0.03, 0.03, 0.03, 0.05)
  }
  const beams = new T.Group()
  beams.name = 'beams'
  group.add(beams)
  for (const side of [-1, 1]) {
    halo(beams, side * corner[4][0] * 0.92, corner[4][1], nose - 0.04, 0xfff1d0, 1.7)
    halo(beams, side * rump[4][0] * 0.94, rump[van ? 5 : 4][1], tail + 0.05, 0xff2010, 0.85)
  }
  pool(beams, 0, -8.5, 5.2, 13, 0xffe9bd, 0.34)
  return group
}

// Patch of light a car throws on the road ahead.
const spread = texture(64, 128, ctx => {
  // An ellipse that fades out before the edges of the quad, without a hard cut near the bumper.
  ctx.translate(32, 64)
  ctx.scale(0.5, 1)
  const g = ctx.createRadialGradient(0, 0, 2, 0, 0, 64)
  g.addColorStop(0, '#ffffffff')
  g.addColorStop(0.53, '#ffffff70')
  g.addColorStop(1, '#ffffff00')
  ctx.fillStyle = g
  ctx.fillRect(-64, -64, 128, 128)
})
export function pool(parent, x, z, width, length, color, opacity) {
  const material = new T.MeshBasicMaterial({
    map: spread, color, transparent: true, opacity, depthWrite: false, blending: T.AdditiveBlending,
    polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -6
  })
  const patch = mesh(parent, new T.PlaneGeometry(width, length), material, x, 0.06, z)
  patch.rotation.x = -Math.PI / 2
  return patch
}
