import * as T from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { bake, box, mesh, texture } from './graphics.js'
import { createDisplays } from './instruments.js'
import { windscreen } from './windscreen.js'
import { createDriver } from './driver.js'

const black = 0x0b0c11
const leather = 0x292934
const rim = 0x52525e
const yellow = 0xffbd16
const trim = new T.MeshStandardMaterial({ color: 0x747480, metalness: 0.6, roughness: 0.37 })

function rounded(parent, color, x, y, z, width, height, depth, radius) {
  const geo = new RoundedBoxGeometry(width, height, depth, 3, radius)
  return mesh(parent, geo, color, x, y, z)
}

function carbonFibre() {
  const weave = texture(64, 64, ctx => {
    ctx.fillStyle = '#17171d'
    ctx.fillRect(0, 0, 64, 64)
    for (let x = 0; x < 8; x++) {
      for (let y = 0; y < 8; y++) {
        ctx.fillStyle = (x + y) % 4 < 2 ? '#373741' : '#21212b'
        ctx.fillRect(x * 8, y * 8, 7, 8)
      }
    }
  })
  weave.wrapS = weave.wrapT = T.RepeatWrapping
  weave.repeat.set(56, 4)
  return new T.MeshStandardMaterial({ map: weave, roughness: 0.42 })
}

function cabin(displays) {
  const dash = new T.Group()
  const carbon = carbonFibre()
  // All positions are in metres, relative to the driver's neutral eye point.
  rounded(dash, leather, 0.34, -0.416, -0.826, 1.77, 0.205, 0.57, 0.046)
  rounded(dash, leather, 0.34, -0.327, -0.945, 1.77, 0.136, 0.308, 0.048)
  rounded(dash, black, 0.34, -0.565, -0.777, 1.76, 0.412, 0.46, 0.024)
  rounded(dash, carbon, 0.34, -0.32, -0.54, 1.76, 0.065, 0.026, 0.009)
  box(dash, yellow, 0.34, -0.294, -0.525, 1.75, 0.003, 0.003)
  box(dash, trim, 0.34, -0.353, -0.527, 1.75, 0.006, 0.004)
  for (let i = 0; i < 7; i++) {
    const y = -0.367 - i * 0.011
    box(dash, rim, 0.34, y, -0.537, 1.75, 0.0045, 0.027).rotation.x = 0.14
  }
  for (const x of [-0.39, 0.132, 0.55]) {
    rounded(dash, trim, x, -0.39, -0.518, 0.035, 0.009, 0.017, 0.004)
  }

  // Recessed instrument pod with a curved leather brow and yellow seam.
  rounded(dash, black, 0, -0.235, -0.742, 0.487, 0.252, 0.14, 0.055)
  const brow = new T.CatmullRomCurve3([
    new T.Vector3(-0.253, -0.31, -0.57),
    new T.Vector3(-0.22, -0.161, -0.619),
    new T.Vector3(-0.134, -0.117, -0.649),
    new T.Vector3(0, -0.109, -0.66),
    new T.Vector3(0.134, -0.117, -0.649),
    new T.Vector3(0.22, -0.161, -0.619),
    new T.Vector3(0.253, -0.31, -0.57)
  ])
  mesh(dash, new T.TubeGeometry(brow, 64, 0.017, 12), leather)
  mesh(dash, new T.TubeGeometry(brow, 64, 0.001, 6), yellow, 0, 0.005, 0.016)
  const cluster = displays.screen(dash, 0.398, 0.199)
  cluster.position.set(0, -0.231, -0.64)
  cluster.rotation.x = -0.25
  const bezel = new T.TorusGeometry(0.083, 0.0025, 12, 72)
  mesh(dash, bezel, trim, 0, -0.234, -0.635).rotation.x = -0.25
  const console = new T.Group()
  console.position.set(0.368, -0.244, -0.495)
  console.rotation.set(-0.15, -0.19, 0, 'YXZ')
  rounded(console, trim, 0, 0, -0.025, 0.248, 0.158, 0.044, 0.013)
  rounded(console, black, 0, 0, -0.01, 0.245, 0.154, 0.019, 0.009)
  displays.screen(console, 0.237, 0.142, true)
  dash.add(bake(console))

  // Windscreen frame, side doors and the visible top of the bonnet.
  for (const side of [-1, 1]) {
    const x = 0.34 + side * 0.819
    const pillar = rounded(dash, suedeColor, x, -0.01, -0.57, 0.085, 0.885, 0.096, 0.026)
    pillar.rotation.set(0.89, 0, 0.1 * side)
    const seal = rounded(dash, black, x - side * 0.045, -0.01, -0.582, 0.018, 0.88, 0.058, 0.009)
    seal.rotation.copy(pillar.rotation)
    rounded(dash, leather, x, -0.4, -0.19, 0.121, 0.365, 1.34, 0.035)
    box(dash, trim, x - side * 0.062, -0.279, -0.2, 0.005, 0.012, 1.25)
    rounded(dash, yellow, 0.34 + side * 0.785, -0.385, -1.392, 0.31, 0.21, 1.03, 0.103)
  }
  completeCabin(dash, carbon)
  rounded(dash, yellow, 0.34, -0.466, -1.556, 1.56, 0.192, 1.29, 0.064)
  for (const x of [0.085, 0.595]) {
    rounded(dash, black, x, -0.368, -1.706, 0.394, 0.027, 0.382, 0.013)
    box(dash, black, x, -0.266, -1.069, 0.545, 0.018, 0.026).rotation.y = -0.081
  }
  return bake(dash)
}

const suedeColor = 0x323340

// Side and rear views reveal the parts of the shell outside the normal field
// of view. All trim stays in the same static material batches as the dashboard.
function completeCabin(dash, carbon) {
  rounded(dash, leather, 0.34, 0.238, 0.164, 1.85, 0.108, 1.072, 0.035)
  box(dash, black, 0.34, -0.96, 0.05, 1.79, 0.11, 2.45)
  rounded(dash, leather, 0.34, -0.59, 0.91, 1.77, 0.72, 0.99, 0.055)
  rounded(dash, carbon, 0.34, -0.76, -0.079, 0.24, 0.365, 1.04, 0.052)
  rounded(dash, leather, 0.34, -0.56, 0.147, 0.224, 0.064, 0.53, 0.031)
  for (const sign of [-1, 1]) {
    const x = 0.34 + sign * 0.819
    // Door cap, release strap, armrest and the rear quarter window surround.
    box(dash, black, x, -0.63, -0.02, 0.16, 0.62, 1.42)
    box(dash, black, x, -0.216, -0.16, 0.135, 0.025, 1.31)
    rounded(dash, leather, x - sign * 0.093, -0.427, 0.01, 0.087, 0.077, 0.54, 0.027)
    box(dash, yellow, x - sign * 0.081, -0.341, -0.221, 0.019, 0.104, 0.023).rotation.x = -0.54
    box(dash, black, x, 0.173, 0.135, 0.11, 0.063, 0.91)
    box(dash, suedeColor, x, -0.021, 0.417, 0.13, 0.565, 0.107).rotation.x = -0.21
    rounded(dash, leather, x, -0.021, 0.8, 0.21, 0.49, 0.83, 0.053).rotation.x = -0.22
    box(dash, leather, x - sign * 0.029, -0.28, 1.125, 0.19, 0.311, 0.62).rotation.x = 0.3
    // Racing bucket, stitched bolsters and belt. Keep a clear sight line over
    // the driver's shoulders when looking through the back window.
    const seatX = 0.34 + sign * 0.34
    rounded(dash, black, seatX, -0.434, 0.255, 0.467, 0.628, 0.125, 0.05).rotation.x = 0.13
    rounded(dash, suedeColor, seatX, -0.701, -0.029, 0.464, 0.15, 0.518, 0.065)
    for (const side of [-1, 1]) {
      const edge = seatX + side * 0.206
      rounded(dash, leather, edge, -0.42, 0.145, 0.095, 0.54, 0.197, 0.04).rotation.x = 0.172
      box(dash, yellow, edge, -0.42, 0.044, 0.004, 0.437, 0.005).rotation.x = 0.172
    }
    box(dash, black, x - sign * 0.094, -0.108, 0.384, 0.024, 0.535, 0.043).rotation.x = -0.22
    // The dynamic forearms in driver.js end at these fixed elbow pivots.
    const elbow = new T.Vector3(sign * 0.325, -0.427, -0.045)
    const shoulder = new T.Vector3(sign * 0.185, -0.204, 0.118)
    const sleeve = mesh(dash, new T.CylinderGeometry(0.078, 0.059, elbow.distanceTo(shoulder), 16), suedeColor)
    sleeve.position.lerpVectors(elbow, shoulder, 0.5)
    sleeve.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), shoulder.sub(elbow).normalize())
    mesh(dash, new T.SphereGeometry(0.061, 16, 10), suedeColor).position.copy(elbow)
    rounded(dash, suedeColor, sign * 0.119, -0.602, -0.193, 0.162, 0.167, 0.492, 0.08).rotation.x = 0.23
    // Rear wing uprights beyond the sloping rear screen.
    box(dash, black, 0.34 + sign * 0.451, -0.164, 1.844, 0.031, 0.29, 0.081).rotation.x = 0.31
  }
  rounded(dash, suedeColor, 0.68, -0.355, 0.175, 0.291, 0.542, 0.08, 0.031).rotation.x = 0.13
  rounded(dash, black, 0.68, -0.05, 0.267, 0.326, 0.292, 0.162, 0.06)
  rounded(dash, leather, 0.68, -0.05, 0.204, 0.245, 0.216, 0.064, 0.03)
  box(dash, leather, 0.34, 0.13, 0.706, 1.72, 0.125, 0.235).rotation.x = 0.33
  box(dash, black, 0.34, -0.022, 1.843, 1.85, 0.029, 0.187)
}

function rearMirror(scene) {
  const target = new T.WebGLRenderTarget(512, 128)
  // Include the 2050 m sky dome in the reflection, including at the frame edges.
  const rear = new T.PerspectiveCamera(18, 4, 0.12, 2400)
  const material = new T.MeshBasicMaterial({ map: target.texture, color: 0xdde8fa })
  const frame = new T.Group()
  frame.position.set(0.255, 0.155, -0.602)
  frame.rotation.y = -0.23
  rounded(frame, black, 0, 0, -0.015, 0.253, 0.076, 0.026, 0.012)
  rounded(frame, leather, 0, 0.067, -0.033, 0.044, 0.124, 0.048, 0.009)
  rounded(frame, leather, 0, 0.108, 0.135, 0.055, 0.042, 0.346, 0.012).rotation.x = 0.1
  // Share the single rear render across the centre mirror and door mirrors.
  // The door glass crops the corresponding outer portion of the wide image.
  function glass(group, width, height, start, span) {
    const pane = new T.PlaneGeometry(width, height)
    const uv = pane.attributes.uv
    for (let i = 0; i < uv.count; i++) uv.setX(i, start + span * (1 - uv.getX(i)))
    mesh(group, pane, material)
    scene.add(group)
  }
  glass(frame, 0.234, 0.0585, 0, 1)
  for (const sign of [-1, 1]) {
    const wing = new T.Group()
    wing.position.set(0.34 + sign * 0.996, -0.084, -0.466)
    wing.rotation.y = sign < 0 ? 0.61 : -1.02
    rounded(wing, yellow, 0, 0, -0.041, 0.201, 0.104, 0.079, 0.037)
    rounded(wing, black, 0, 0, -0.009, 0.183, 0.092, 0.016, 0.008)
    box(scene, black, 0.34 + sign * 0.915, -0.193, -0.507, 0.188, 0.039, 0.053).rotation.z = sign * 0.54
    glass(wing, 0.165, 0.076, sign < 0 ? 0.46 : 0, 0.54)
  }

  let lastTime = -1
  let lastCar
  return (renderer, world, game, body) => {
    const { car, elapsed } = game
    if (car === lastCar && Math.abs(elapsed - lastTime) < 1 / 30) return
    lastTime = elapsed
    lastCar = car
    rear.position.set(0, 1.25, 1.6).multiply(body.scale).applyQuaternion(body.quaternion).add(body.position)
    rear.rotation.set(-0.04, Math.PI, 0, 'YXZ')
    rear.quaternion.premultiply(body.quaternion)
    renderer.setRenderTarget(target)
    renderer.render(world, rear)
    renderer.setRenderTarget(null)
  }
}

// The interior is built around the neutral driver's eye. Apply the chassis pose
// only to the exterior pass. In particular, head yaw never orbits the driver's
// offset around the centre of the car, even on a steep or banked street.
const seat = new T.Vector3(-0.35, 1.15, 0)
export function placeCockpit(camera, body, eye, look, nod, roll) {
  eye.rotation.set(nod - look.pitch, -look.yaw, roll, 'YXZ')
  camera.position.copy(seat).add(eye.position).multiply(body.scale)
    .applyQuaternion(body.quaternion).add(body.position)
  camera.quaternion.multiplyQuaternions(body.quaternion, eye.quaternion)
}

// A second perspective pass keeps sub-millimetre trim stable kilometres from
// the map origin. Both cameras share the same eye movement and field of view.
export function createCockpit(environment) {
  const scene = new T.Scene()
  const camera = new T.PerspectiveCamera(60, 1, 0.015, 4)
  const ambient = new T.HemisphereLight(0xfff8ff, 0xcac7e2, 1.4)
  const sunlight = new T.DirectionalLight(0xffe6c6, 2.2)
  scene.add(ambient, sunlight)
  scene.environment = environment
  scene.environmentIntensity = 0.48
  const displays = createDisplays()
  scene.add(cabin(displays))
  const animateDriver = createDriver(scene)
  const renderMirror = rearMirror(scene)
  const wipe = windscreen(scene)
  scene.traverse(part => {
    part.castShadow = false
    part.receiveShadow = false
  })

  const inverse = new T.Quaternion()
  return (renderer, world, worldCamera, game, eye, sky, body) => {
    ambient.intensity = T.MathUtils.lerp(0.47 + 0.98 * (1 - sky.night), 0.69, sky.shelter)
    sunlight.intensity = T.MathUtils.lerp(2.15 * sky.day * (1 - sky.cover * 0.88), 0.24, sky.shelter)
    sunlight.color.copy(sky.light)
    sunlight.position.copy(sky.sun).applyQuaternion(inverse.copy(body.quaternion).invert())
    scene.environmentIntensity = world.environmentIntensity
    camera.aspect = worldCamera.aspect
    camera.fov = worldCamera.fov
    camera.updateProjectionMatrix()
    camera.position.copy(eye.position)
    camera.quaternion.copy(eye.quaternion)
    wipe(game.elapsed, sky)
    displays.update(game)
    animateDriver(game.car)
    const shadows = renderer.shadowMap.autoUpdate
    renderer.shadowMap.autoUpdate = false
    renderMirror(renderer, world, game, body)
    renderer.autoClear = false
    renderer.clearDepth()
    renderer.render(scene, camera)
    renderer.autoClear = true
    renderer.shadowMap.autoUpdate = shadows
  }
}
