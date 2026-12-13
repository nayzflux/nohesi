// Page side of scripts/model-review.mjs: served by Vite so that it shares the game modules.
import * as T from 'three'
import { signMaterial } from '../src/signs.js'

const png = canvas => canvas.toDataURL('image/png').split(',')[1]
window.atlas = () => {
  const source = signMaterial().map.image
  const copy = document.createElement('canvas')
  copy.width = copy.height = 1024
  const c = copy.getContext('2d')
  // A checked ground shows the cut-out margins.
  for (let i = 0; i < 64; i++) for (let j = 0; j < 64; j++) {
    c.fillStyle = (i + j) % 2 ? '#5d6f7c' : '#6a7d8b'
    c.fillRect(i * 16, j * 16, 16, 16)
  }
  c.drawImage(source, 0, 0, 1024, 1024)
  return png(copy)
}

// A neutral strip of pavement lit like an afternoon in the game.
let stage
function studio() {
  if (stage) return stage
  const canvas = document.createElement('canvas')
  canvas.width = 1650
  canvas.height = 1000
  const renderer = new T.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true })
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = T.PCFSoftShadowMap
  const scene = new T.Scene()
  scene.background = new T.Color(0xb9d3ea)
  scene.add(new T.HemisphereLight(0xd5e5ff, 0xb7a087, 1.55))
  const sun = new T.DirectionalLight(0xfff3df, 2.5)
  sun.position.set(-18, 34, 22)
  sun.castShadow = true
  sun.shadow.mapSize.set(4096, 4096)
  Object.assign(sun.shadow.camera, { left: -45, right: 45, top: 45, bottom: -45, near: 1, far: 120 })
  sun.shadow.bias = -0.0003
  sun.shadow.normalBias = 0.03
  scene.add(sun)
  const ground = new T.Mesh(new T.PlaneGeometry(400, 400), new T.MeshLambertMaterial({ color: 0xa9a59c }))
  ground.rotation.x = -Math.PI / 2
  ground.receiveShadow = true
  scene.add(ground)
  const camera = new T.PerspectiveCamera(30, canvas.width / canvas.height, 0.1, 500)
  stage = { canvas, renderer, scene, camera, content: new T.Group() }
  scene.add(stage.content)
  return stage
}
function shoot(eye, target, fov = 30) {
  const { renderer, scene, camera, canvas } = studio()
  camera.fov = fov
  camera.position.set(...eye)
  camera.lookAt(...target)
  camera.updateProjectionMatrix()
  renderer.render(scene, camera)
  return png(canvas)
}

window.sheet = async (name, frame) => {
  const { showcase } = await import('../src/furniture.js')
  const { batch } = await import('../src/map-mesh.js')
  const { content } = studio()
  content.clear()
  const b = batch()
  const span = showcase(b, name)
  content.add(b.finish())
  const [from, to, tall] = frame ?? span
  const middle = (from + to) / 2
  // Far enough to hold the whole row, and its tallest model, in a 30° lens.
  const reach = Math.max((to - from + 2.5) / 1.65, tall + 1) / 0.536 * 1.04
  return {
    front: shoot([middle, 1.9, reach], [middle, tall * 0.46, 0]),
    back: shoot([middle + reach * 0.3, 2.4, -reach * 0.95], [middle, tall * 0.46, 0]),
    side: shoot([from - reach * 0.42, tall * 0.5 + 1.2, reach * 0.62], [middle - (to - from) * 0.12, tall * 0.4, 0])
  }
}

window.cars = async () => {
  const { civilian } = await import('../src/cars.js')
  const { content } = studio()
  content.clear()
  const colours = [0x193354, 0xb42726, 0xddd8c9, 0x617785, 0x47454c, 0xa4462c, 0xf0f0ef, 0x245d64]
  colours.forEach((colour, i) => {
    const model = civilian(colour, i % 4)
    model.position.set((i % 4 - 1.5) * 3.4, 0.01, i < 4 ? 4.4 : -1.6)
    model.rotation.y = i < 4 ? 0.5 : Math.PI + 0.6
    for (const name of ['left', 'right', 'beams']) model.getObjectByName(name).visible = false
    content.add(model)
  })
  return {
    'cars-front': shoot([0, 3.2, 17], [0, 0.7, 1.4], 30),
    'cars-side': shoot([-17, 2.4, 7], [0, 0.7, 1.4], 30),
    'cars-top': shoot([3, 12, 14], [0, 0.4, 1.4], 30)
  }
}

let view
window.spot = async ({ x, z, range, angle, tilt, hour, weather }) => {
  const { createView } = await import('../src/view.js')
  const { photosReady } = await import('../src/facades.js')
  const { createGame } = await import('../src/game.js')
  const { nearest } = await import('../src/road.js')
  const canvas = document.querySelector('canvas')
  view ??= createView(canvas)
  const street = nearest(x, z, -1, 400)
  const game = createGame(0, { density: 0 }, street.s, false)
  // A relative angle turns around the street: 0 looks along it from behind.
  if (typeof angle === 'string') angle = -street.yaw + Number(angle.slice(1))
  view.quality(true)
  view.reset()
  let pending
  do {
    pending = view.render(game, 0, 0, false, range ? { range, angle, tilt } : null, { clock: hour, weather })
    await photosReady()
  } while (pending)
  return png(canvas)
}
