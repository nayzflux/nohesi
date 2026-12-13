import * as T from 'three'
import { halo } from './effects.js'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { mesh, box, flat, label, bake, shade, texture } from './graphics.js'

const rubber = 0x14141a
const carbon = 0x22232b
const glass = new T.MeshStandardMaterial({color: 0x182439, metalness: 0.42, roughness: 0.17})
const led = flat(0xff2033)
const running = flat(0xfff4d8)
const plate = flat(0xfff9ec)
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
  const plane = mesh(group, new T.PlaneGeometry(3.45, 6.7), shade, 0, 0.024, 0)
  plane.rotation.x = -Math.PI / 2
  return plane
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
  return { root, shell, wheels, brake, shadow: shadow(root) }
}

export function civilian(color, type) {
  const group = new T.Group()
  const height = [1.42, 1.67, 1.5, 2.22][type]
  const van = type === 3
  const rear = type === 0 ? 1.33 : 1.96
  body(group, color, [
    [-2.16, 0.79, 0.17, 0.75], [-1.87, 0.88, 0.16, 0.87],
    [1.86, 0.91, 0.16, 0.926], [2.15, 0.837, 0.2, 0.87]
  ])
  body(group, van ? color : glass, [
    [-1.42, 0.828, 0.74, 0.878], [-0.61, 0.778, 0.8, height],
    [rear - 0.37, 0.789, 0.8, height], [rear + 0.11, 0.833, 0.763, van ? height - 0.03 : 0.9]
  ])
  box(group, color, 0, height, (rear - 1) / 2, 1.38, 0.054, rear + 0.26)
  box(group, rubber, 0, 0.207, 2.12, 1.704, 0.138, 0.144)
  box(group, rubber, 0, 0.5, 2.16, 0.61, 0.183, 0.024)
  box(group, plate, 0, 0.5, 2.176, 0.473, 0.121, 0.02)
  box(group, rim, 0, 0.69, 2.16, 0.111, 0.071, 0.032)
  if (van) {
    for (const side of [-1, 1]) {
      box(group, glass, side * 0.356, 1.545, 2.083, 0.64, 0.744, 0.041)
    }
  }
  for (const side of [-1, 1]) {
    box(group, led, side * 0.627, 0.708, 2.147, 0.395, 0.151, 0.055)
    box(group, plate, side * 0.664, 0.671, 2.178, 0.226, 0.026, 0.014)
    box(group, carbon, side * 0.802, 1.06, 0.151, 0.082, 0.54, 0.104)
    box(group, running, side * 0.6, 0.578, -2.146, 0.4, 0.145, 0.06)
    box(group, color, side * 0.949, 0.951, -0.78, 0.199, 0.12, 0.157)
    for (const z of [-1.387, 1.365]) {
      mesh(group, new T.CylinderGeometry(0.33, 0.33, 0.246, 12), rubber, side * 0.804, 0.33, z).rotation.z = Math.PI / 2
      mesh(group, new T.CylinderGeometry(0.198, 0.198, 0.25, 10), rim, side * 0.807, 0.33, z).rotation.z = Math.PI / 2
    }
  }
  bake(group)
  shadow(group)
  const stop = box(group, led, 0, 0.839, 2.165, 1.422, 0.053, 0.021)
  stop.name = 'stop'
  const amber = flat(0xffb515)
  for (const side of [-1, 1]) {
    const indicator = new T.Group()
    indicator.name = side < 0 ? 'left' : 'right'
    group.add(indicator)
    for (const end of [-1, 1]) {
      const height = end > 0 ? 0.71 : 0.58
      box(indicator, amber, side * 0.765, height, end * 2.181, 0.221, 0.119, 0.036)
      halo(indicator, side * 0.765, height, end * 2.225, 0xff8800, 1.15)
    }
    box(indicator, amber, side * 0.98, 0.945, -0.69, 0.13, 0.051, 0.049)
  }
  const beams = new T.Group()
  beams.name = 'beams'
  group.add(beams)
  for (const side of [-1, 1]) {
    halo(beams, side * 0.6, 0.6, -2.2, 0xfff1d0, 1.7)
    halo(beams, side * 0.63, 0.72, 2.2, 0xff2010, 0.85)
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
