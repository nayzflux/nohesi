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
  const { civilian, porsche } = await import('../src/cars.js')
  const { texture } = await import('../src/graphics.js')
  const { content, scene } = studio()
  content.clear()
  // The same kind of sky as the game for the reflections of paint and glass.
  scene.environment = texture(512, 256, ctx => {
    const sky = ctx.createLinearGradient(0, 0, 0, 256)
    sky.addColorStop(0, '#527fd1')
    sky.addColorStop(0.47, '#fff3d4')
    sky.addColorStop(0.53, '#4b4b55')
    sky.addColorStop(1, '#252329')
    ctx.fillStyle = sky
    ctx.fillRect(0, 0, 512, 256)
  })
  scene.environment.mapping = T.EquirectangularReflectionMapping
  scene.environmentIntensity = 0.39
  const colours = [0x193354, 0xb42726, 0xddd8c9, 0x617785, 0x47454c, 0xa4462c, 0xf0f0ef, 0x245d64]
  const models = colours.map((colour, i) => {
    const model = civilian(colour, i % 4)
    // The second colour of each type brakes and signals; the first one drives on.
    for (const name of ['left', 'right', 'beams', 'stop']) model.getObjectByName(name).visible = i > 3 && (name === 'stop' || name === 'left')
    content.add(model)
    return model
  })
  // Shows one colour of each type (or all eight), placed by spot(type, index).
  const place = (set, spot) => models.forEach((model, i) => {
    model.visible = set === undefined || set === i >> 2
    const [x, z, turn = 0, size = 1] = spot(i % 4, i)
    model.position.set(x, 0.01, z)
    model.rotation.y = turn
    model.scale.setScalar(size)
  })
  const shots = {}
  for (const set of [0, 1]) {
    const tag = set ? '2' : ''
    // In a row, nose away from the camera as in traffic, then facing it.
    place(set, type => [(type - 1.5) * 2.6, 0])
    shots['cars-rear' + tag] = shoot([0.7, 2.3, 11.6], [0, 0.72, 0], 30)
    shots['cars-front' + tag] = shoot([-0.7, 2.1, -11.6], [0, 0.72, 0], 30)
    // Three quarters, rear then front.
    place(set, type => [(type - 1.5) * 3.9, 0, -0.8])
    shots['cars-quarter-rear' + tag] = shoot([0, 2.7, 17.5], [0, 0.7, 0], 30)
    place(set, type => [(type - 1.5) * 3.9, 0, Math.PI - 0.8])
    shots['cars-quarter-front' + tag] = shoot([0, 2.7, 17.5], [0, 0.7, 0], 30)
    // Profiles, two by two.
    for (const pair of [0, 2]) {
      place(set, type => [type >> 1 === pair >> 1 ? 0 : 80, (type % 2 - 0.5) * 4.7])
      shots['cars-side' + tag + '-' + pair] = shoot([17.2, 1.3, 0], [0, 0.95, 0], 30)
    }
  }
  place(undefined, (type, i) => [(type - 1.5) * 2.6, i < 4 ? 0 : -5.2])
  shots['cars-top'] = shoot([0.01, 20, -2.6], [0, 0, -2.6], 30)
  // The player's eye: the chase camera of the game, at the scale of the game.
  const lanes = [[-3.1, -9], [0, -8], [3.1, -11], [-3.1, -24], [0, -21], [3.1, -27], [0, -38], [-3.1, -50]]
  for (const shift of [0, 4]) {
    place(undefined, (type, i) => [...lanes[(i + shift) % 8], 0, 0.84])
    shots['cars-chase' + (shift ? '2' : '')] = shoot([0, 2.13, 5.9], [0, 2.13 - Math.tan(0.158) * 10, -4.1], 54)
  }
  // The player's car, from the front first.
  content.clear()
  const player = porsche()
  content.add(player.root)
  shots['player-front'] = shoot([-2.6, 1.25, -5.6], [0, 0.55, -0.6], 30)
  shots['player-nose'] = shoot([0, 1.1, -6.4], [0, 0.55, 0], 30)
  shots['player-rear'] = shoot([2.9, 1.7, 5.8], [0, 0.6, 0.4], 30)
  shots['player-top'] = shoot([-1.5, 5.2, -5.2], [0, 0.4, -0.7], 30)
  return shots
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
