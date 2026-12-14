import * as T from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { civilian } from './cars.js'
import { halo } from './effects.js'
import { radars } from './radars.js'
import { texture } from './graphics.js'
import { vehicleScale } from './physics.js'

const blue = 0x2f6bff

function tinted(geometry, color, x, y, z) {
  geometry.translate(x, y, z)
  const tint = new T.Color(color)
  const colors = new Float32Array(geometry.attributes.position.count * 3)
  for (let i = 0; i < colors.length; i += 3) tint.toArray(colors, i)
  geometry.setAttribute('color', new T.BufferAttribute(colors, 3))
  return geometry.index ? geometry.toNonIndexed() : geometry
}

// Roadside speed camera of the turret kind: a tall mast, a dark head with
// windows on every face and a warning band at the foot.
function cameraMast() {
  const parts = [
    tinted(new T.CylinderGeometry(0.21, 0.24, 0.16, 12), 0x4a4d52, 0, 0.08, 0),
    tinted(new T.CylinderGeometry(0.085, 0.105, 3.5, 12), 0x33363b, 0, 1.75, 0),
    tinted(new T.CylinderGeometry(0.112, 0.112, 0.34, 12), 0xf0c020, 0, 1.05, 0),
    tinted(new T.CylinderGeometry(0.114, 0.114, 0.11, 12), 0x16181b, 0, 1.05, 0),
    tinted(new T.CylinderGeometry(0.24, 0.2, 0.95, 14), 0x15171a, 0, 3.95, 0),
    tinted(new T.CylinderGeometry(0.26, 0.26, 0.05, 14), 0x2b2e33, 0, 4.45, 0)
  ]
  for (let i = 0; i < 4; i++) {
    const pane = tinted(new T.BoxGeometry(0.2, 0.34, 0.02), 0x05070b, 0, 4.02, 0.225)
    parts.push(pane.rotateY(i * Math.PI / 2))
  }
  return mergeGeometries(parts)
}

const livery = texture(512, 96, ctx => {
  ctx.fillStyle = '#1f4fbf'
  ctx.fillRect(0, 58, 512, 22)
  ctx.fillStyle = '#d8262c'
  ctx.fillRect(0, 82, 512, 7)
  ctx.fillStyle = '#16388f'
  ctx.font = 'bold 50px Arial'
  ctx.textAlign = 'center'
  ctx.fillText('POLICE', 256, 46)
})

function patrolCar() {
  const group = civilian(0xf2f3f1, 1)
  const band = new T.MeshBasicMaterial({ map: livery, transparent: true, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4 })
  for (const side of [-1, 1]) {
    const panel = new T.Mesh(new T.PlaneGeometry(1.8, 0.44), band)
    panel.position.set(side * 0.915, 0.79, 0)
    panel.rotation.y = side * Math.PI / 2
    group.add(panel)
  }
  // Light bar across the roof: two blue lenses on a dark base.
  const bar = new T.Group()
  bar.position.set(0, 1.69, 0.28)
  group.add(bar)
  bar.add(new T.Mesh(new T.BoxGeometry(1.16, 0.05, 0.3), new T.MeshStandardMaterial({ color: 0x15171c, roughness: 0.5 })))
  const dark = new T.MeshStandardMaterial({ color: 0x16307a, roughness: 0.25 })
  const lit = new T.MeshBasicMaterial({ color: 0x9fc0ff })
  const lamps = [-1, 1].map(side => {
    const lens = new T.Mesh(new T.BoxGeometry(0.5, 0.11, 0.27), dark)
    lens.position.set(side * 0.3, 0.075, 0)
    bar.add(lens)
    const glow = new T.Group()
    bar.add(glow)
    const bright = new T.Mesh(new T.BoxGeometry(0.51, 0.115, 0.275), lit)
    bright.position.copy(lens.position)
    glow.add(bright)
    halo(glow, side * 0.3, 0.12, 0, blue, 3.4)
    // Repeaters in the grille and on the tailgate.
    halo(glow, side * 0.34, -0.93, -2.45, blue, 1.1)
    halo(glow, side * 0.5, -0.62, 1.86, blue, 0.9)
    return glow
  })
  group.scale.setScalar(vehicleScale)
  return {
    model: group, lamps,
    beams: group.getObjectByName('beams'), brake: group.getObjectByName('stop'),
    left: group.getObjectByName('left'), right: group.getObjectByName('right')
  }
}

// What the centre mirror shows, drawn at the top of the screen when the
// camera sits outside the car.
function rearView() {
  const target = new T.WebGLRenderTarget(768, 216, { samples: 2 })
  // Far enough to keep the sky dome in the glass.
  const rear = new T.PerspectiveCamera(24, 768 / 216, 0.3, 2400)
  const pane = new T.PlaneGeometry(2, 2)
  const uv = pane.attributes.uv
  for (let i = 0; i < uv.count; i++) uv.setX(i, 1 - uv.getX(i))
  const stage = new T.Scene()
  stage.add(new T.Mesh(pane, new T.MeshBasicMaterial({ map: target.texture, color: 0xdde8fa, depthTest: false, depthWrite: false })))
  const lens = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1)
  let box
  let last = -1
  if (typeof window !== 'undefined') window.addEventListener('resize', () => { box = null })
  return (renderer, world, body, frame, time) => {
    box ??= frame.getBoundingClientRect()
    if (box.width < 8) {
      box = null
      return
    }
    // The reflection is redrawn thirty times a second, like the mirrors of the cockpit.
    if (Math.abs(time - last) >= 1 / 30) {
      last = time
      rear.position.set(0, 1.2, 2.55).multiply(body.scale).applyQuaternion(body.quaternion).add(body.position)
      rear.rotation.set(-0.05, Math.PI, 0, 'YXZ')
      rear.quaternion.premultiply(body.quaternion)
      const shadows = renderer.shadowMap.autoUpdate
      renderer.shadowMap.autoUpdate = false
      renderer.setRenderTarget(target)
      renderer.render(world, rear)
      renderer.setRenderTarget(null)
      renderer.shadowMap.autoUpdate = shadows
    }
    renderer.setViewport(box.left, innerHeight - box.bottom, box.width, box.height)
    renderer.setScissor(box.left, innerHeight - box.bottom, box.width, box.height)
    renderer.setScissorTest(true)
    renderer.autoClear = false
    renderer.render(stage, lens)
    renderer.autoClear = true
    renderer.setScissorTest(false)
    renderer.setViewport(0, 0, innerWidth, innerHeight)
  }
}

export function createPatrolView(scene) {
  const list = radars()
  const masts = new T.InstancedMesh(cameraMast(), new T.MeshStandardMaterial({ vertexColors: true, roughness: 0.55, metalness: 0.25 }), Math.max(1, list.length))
  masts.count = list.length
  const dummy = new T.Object3D()
  list.forEach((radar, i) => {
    dummy.position.set(radar.x, radar.y, radar.z)
    dummy.rotation.y = -radar.yaw
    dummy.updateMatrix()
    masts.setMatrixAt(i, dummy.matrix)
  })
  masts.castShadow = true
  masts.frustumCulled = false
  scene.add(masts)
  const burst = halo(scene, 0, 0, 0, 0xffffff, 30)
  burst.visible = false

  const fleet = [patrolCar(), patrolCar()]
  for (const unit of fleet) {
    unit.model.visible = false
    scene.add(unit.model)
  }
  // One real light, on the leading car, throws the blue onto the road and the bodywork around it.
  const strobe = new T.PointLight(blue, 0, 60, 1.5)
  scene.add(strobe)
  const mirror = rearView()
  const frame = typeof document === 'undefined' ? null : document.getElementById('mirror')

  function update(game, lightsOn) {
    const p = game.police
    const age = p?.flash ? game.elapsed - p.flash.time : -1
    // The camera fires twice, a quarter of a second apart.
    burst.visible = age >= 0 && (age < 0.09 || (age > 0.24 && age < 0.31))
    if (burst.visible) burst.position.set(p.flash.radar.x, p.flash.radar.y + 3.95, p.flash.radar.z)
    const phase = game.elapsed % 0.64
    const sides = [phase < 0.32 && phase % 0.16 < 0.1, phase >= 0.32 && phase % 0.16 < 0.1]
    strobe.intensity = 0
    fleet.forEach((unit, i) => {
      const car = p?.cars[i]
      unit.model.visible = !!car
      if (!car) return
      unit.model.position.set(car.x, car.y + 0.018, car.z)
      unit.model.rotation.set(Math.atan(car.slope), -car.yaw, -clamp(car.turn * 0.5, -0.05, 0.05), 'YXZ')
      // The second car flashes out of step with the first.
      unit.lamps.forEach((lamp, side) => { lamp.visible = sides[(side + i) % 2] })
      unit.beams.visible = lightsOn
      unit.brake.visible = car.speed < 0.5
      unit.left.visible = unit.right.visible = false
      if (!i && (sides[0] || sides[1])) {
        strobe.position.set(car.x, car.y + 1.75, car.z)
        strobe.intensity = lightsOn ? 260 : 110
      }
    })
  }

  // The inset mirror belongs to the chase views; the cockpit has its own.
  function reflect(renderer, body, game, outside) {
    const wanted = outside && !!game.police?.cars.length
    if (frame && frame.hidden === wanted) frame.hidden = !wanted
    if (wanted && frame) mirror(renderer, scene, body, frame, game.elapsed)
  }

  return { update, reflect }
}

const clamp = (value, low, high) => Math.min(high, Math.max(low, value))
