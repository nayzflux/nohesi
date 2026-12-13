import * as T from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { bake, box, mesh, texture } from './graphics.js'
import { createDisplays } from './instruments.js'
import { windscreen } from './windscreen.js'
import { createDriver } from './driver.js'
import { centreHeight, shellOffset } from './chassis.js'
import { vehicleScale } from './physics.js'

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
  rounded(dash, leather, 0.34, 0.238, -0.15, 1.85, 0.108, 0.444, 0.035)
  rounded(dash, yellow, 0.34, -0.466, -1.556, 1.56, 0.192, 1.29, 0.064)
  for (const x of [0.085, 0.595]) {
    rounded(dash, black, x, -0.368, -1.706, 0.394, 0.027, 0.382, 0.013)
    box(dash, black, x, -0.266, -1.069, 0.545, 0.018, 0.026).rotation.y = -0.081
  }
  return bake(dash)
}

const suedeColor = 0x323340

function rearMirror(scene) {
  const target = new T.WebGLRenderTarget(512, 128)
  const rear = new T.PerspectiveCamera(18, 4, 0.12, 800)
  const material = new T.MeshBasicMaterial({ map: target.texture, color: 0xdde8fa })
  const frame = new T.Group()
  frame.position.set(0.255, 0.155, -0.602)
  frame.rotation.y = -0.23
  rounded(frame, black, 0, 0, -0.015, 0.253, 0.076, 0.026, 0.012)
  rounded(frame, leather, 0, 0.067, -0.033, 0.044, 0.124, 0.048, 0.009)
  const glass = new T.PlaneGeometry(0.234, 0.0585)
  const uv = glass.attributes.uv
  for (let i = 0; i < uv.count; i++) uv.setX(i, 1 - uv.getX(i))
  mesh(frame, glass, material)
  scene.add(frame)

  let lastTime = -1
  let lastCar
  return (renderer, world, game, orientation) => {
    const { car, elapsed } = game
    if (car === lastCar && Math.abs(elapsed - lastTime) < 1 / 30) return
    lastTime = elapsed
    lastCar = car
    const rearDistance = 1.6 * vehicleScale
    rear.position.set(0, 1.25 * vehicleScale - centreHeight, rearDistance + shellOffset)
    rear.position.applyQuaternion(orientation).add(new T.Vector3(car.x, car.y + centreHeight, car.z))
    rear.rotation.set(-0.04, Math.PI, 0, 'YXZ')
    rear.quaternion.premultiply(orientation)
    renderer.setRenderTarget(target)
    renderer.render(world, rear)
    renderer.setRenderTarget(null)
  }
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
  return (renderer, world, worldCamera, game, eye, sky, orientation) => {
    inverse.copy(orientation).invert()
    ambient.intensity = T.MathUtils.lerp(0.47 + 0.98 * (1 - sky.night), 0.69, sky.shelter)
    sunlight.intensity = T.MathUtils.lerp(2.15 * sky.day * (1 - sky.cover * 0.88), 0.24, sky.shelter)
    sunlight.color.copy(sky.light)
    sunlight.position.copy(sky.sun).applyQuaternion(inverse)
    scene.environmentIntensity = world.environmentIntensity
    camera.aspect = worldCamera.aspect
    camera.fov = worldCamera.fov
    camera.updateProjectionMatrix()
    camera.position.copy(eye)
    camera.quaternion.multiplyQuaternions(inverse, worldCamera.quaternion)
    wipe(game.elapsed, sky)
    displays.update(game)
    animateDriver(game.car)
    const shadows = renderer.shadowMap.autoUpdate
    renderer.shadowMap.autoUpdate = false
    renderMirror(renderer, world, game, orientation)
    renderer.autoClear = false
    renderer.clearDepth()
    renderer.render(scene, camera)
    renderer.autoClear = true
    renderer.shadowMap.autoUpdate = shadows
  }
}
