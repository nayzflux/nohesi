import * as T from 'three'
import { porsche, civilian } from './cars.js'
import { buildWorld } from './scenery.js'
import { road } from './road.js'
import { smooth, clamp } from './physics.js'
import { texture } from './graphics.js'
import { createCockpit } from './cockpit.js'
import { effects } from './effects.js'

function reflections() {
  const map = texture(512, 256, ctx => {
    const sky = ctx.createLinearGradient(0, 0, 0, 256)
    sky.addColorStop(0, '#527fd1')
    sky.addColorStop(0.47, '#fff3d4')
    sky.addColorStop(0.53, '#4b4b55')
    sky.addColorStop(1, '#252329')
    ctx.fillStyle = sky
    ctx.fillRect(0, 0, 512, 256)
    for (let x = 0; x < 512; x += 16) {
      ctx.fillStyle = x % 48 ? '#68687a' : '#373544'
      ctx.fillRect(x, 100 + 13 * Math.sin(x), 15, 47)
    }
  })
  map.mapping = T.EquirectangularReflectionMapping
  return map
}

export function createView(canvas) {
  const renderer = new T.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' })
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = T.PCFSoftShadowMap
  const scene = new T.Scene()
  scene.environment = reflections()
  scene.environmentIntensity = 0.39
  const camera = new T.PerspectiveCamera(54, 1, 0.08, 2600)
  const updateWorld = buildWorld(scene)
  const player = porsche()
  const fx = effects(scene, player)
  scene.add(player.root)
  const colors = [0x193354, 0xb42726, 0xddd8c9, 0x617785, 0x47454c, 0xa4462c, 0xf0f0ef, 0x245d64]
  const prototypes = colors.map((color, i) => civilian(color, i % 4))
  const traffic = new Map()
  const eye = new T.Vector3()
  let renderCabin
  let heading
  let fov
  let resolution = 1.5
  let push = 0
  let sway = 0
  let lean = 0
  let slope = 0
  let altitude

  function resize() {
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, resolution))
    renderer.setSize(innerWidth, innerHeight, false)
    camera.aspect = innerWidth / innerHeight
    fov = undefined
    camera.updateProjectionMatrix()
  }
  window.addEventListener('resize', resize)
  resize()

  function render(game, mode, dt, rewinding = false) {
    const { car, location } = game
    const speed = clamp(Math.abs(car.speed) / 78, 0, 1)
    player.root.position.set(car.x, car.y, car.z)
    player.root.rotation.set(Math.atan(car.grade), -car.yaw, 0, 'YXZ')
    // The camera eases over crests and dips instead of copying every station.
    slope = smooth(slope, Math.atan(car.grade), 7, dt)
    altitude = smooth(altitude ?? car.y, car.y, 22, dt)
    player.root.visible = mode < 2
    fx.update(game, rewinding)
    const [fl, fr, rl, rr] = car.wheels
    player.shell.rotation.x = (rl.travel + rr.travel - fl.travel - fr.travel) / 3.9
    player.shell.rotation.z = (fl.travel + rl.travel - fr.travel - rr.travel) / 2.6
    player.shell.position.y = -(fl.travel + fr.travel + rl.travel + rr.travel) / 4
    player.wheels.forEach((w, i) => {
      w.rotation.order = 'YXZ'
      w.rotation.x = -car.wheels[i].angle
      w.rotation.y = i < 2 ? -car.steer : 0
    })
    for (const object of traffic.values()) object.model.visible = false
    for (let i = 0; i < game.traffic.length; i++) {
      const t = game.traffic[i]
      const p = road(t.s, t.offset)
      if (Math.hypot(p.x - car.x, p.z - car.z) > 370) continue
      const type = t.type
      if (!traffic.has(i) || traffic.get(i).type !== type) {
        if (traffic.has(i)) scene.remove(traffic.get(i).model)
        const model = prototypes[type].clone()
        traffic.set(i, {
          model, type,
          brake: model.getObjectByName('stop'),
          left: model.getObjectByName('left'),
          right: model.getObjectByName('right')
        })
        scene.add(model)
      }
      const { model, brake, left, right } = traffic.get(i)
      model.visible = true
      model.position.set(p.x, p.y, p.z)
      model.rotation.set(Math.atan(p.grade) * t.direction, -p.yaw - t.angle + (t.direction < 0 ? Math.PI : 0), 0, 'YXZ')
      brake.visible = t.brake
      const flash = (t.stun ? game.elapsed : t.signalTime) % 0.66 < 0.34
      left.visible = flash && (t.stun > 0 || t.signal === -1)
      right.visible = flash && (t.stun > 0 || t.signal === 1)
    }
    // Let the chase camera follow part of the momentum through a slide.
    const slip = Math.atan2(car.lateral, Math.max(10, Math.abs(car.speed)))
    const target = car.yaw + clamp(slip * 0.44, -0.32, 0.32)
    const diff = target - (heading ?? target)
    heading = target - Math.atan2(Math.sin(diff), Math.cos(diff)) * Math.exp(-dt * 8.2)
    push = smooth(push, clamp(car.ax / 12, -1, 1), 6.8, dt)
    sway = smooth(sway, clamp(car.ay / 14, -1, 1), 5.2, dt)
    lean = smooth(lean, sway, 9.5, dt)
    const cockpit = mode === 3
    const first = mode >= 2
    const far = mode === 1
    const back = cockpit ? 0.016 * push : first ? -0.75 : (far ? 9.3 : 7) + 0.34 * push
    const height = cockpit ? 1.15 - push * 0.009 : first ? 1.24 : (far ? 3.68 : 2.47) - 0.065 * push
    const yaw = first ? car.yaw : heading
    const age = game.impact ? game.elapsed - game.impact.time : 1
    const kick = game.impact && !rewinding ? Math.min(1, game.impact.severity / 9) * Math.exp(-8 * age) : 0
    const displacement = kick * Math.sin(age * 56) * (cockpit ? 0.15 : 1)
    const offset = (cockpit ? -0.35 - sway * 0.022 : first ? 0 : -0.26 * sway) - displacement * 0.23 * (game.impact?.side || 1)
    const vibration = (car.absActive ? 0.012 : 0.004 * speed) * Math.sin(game.elapsed * 79)
    camera.position.set(
      car.x - Math.sin(yaw) * back + Math.cos(yaw) * offset,
      altitude + height + displacement * 0.19 + vibration * (cockpit ? 0.22 : 1) - Math.sin(slope) * back,
      car.z + Math.cos(yaw) * back + Math.sin(yaw) * offset
    )
    const tilt = cockpit ? -0.122 : first ? -0.035 : far ? -0.199 : -0.133
    camera.rotation.set(tilt + slope + push * 0.015 - kick * 0.031, -yaw, -lean * 0.034 + displacement * 0.036, 'YXZ')
    const narrow = Math.max(0, 1.37 - camera.aspect)
    const interiorFov = clamp(2 * Math.atan(1.02 / camera.aspect) * 180 / Math.PI, 60, 84)
    const baseFov = cockpit ? interiorFov + speed * 4 : 54 + speed * 14 + narrow * 23
    const targetFov = baseFov + push * 1.8 + (rewinding ? 8 : 0)
    fov = smooth(fov ?? targetFov, targetFov, 5, dt)
    camera.fov = fov
    camera.updateProjectionMatrix()
    const loading = updateWorld(camera, location.s, car, dt)
    renderer.render(scene, camera)
    if (cockpit) {
      renderCabin ??= createCockpit(scene.environment)
      eye.set(offset + 0.35, camera.position.y - altitude - 1.15, back)
      renderCabin(renderer, scene, camera, game, eye)
    }
    return loading
  }
  function quality(high) {
    resolution = high ? 1.5 : 0.8
    renderer.shadowMap.enabled = high
    resize()
  }
  function reset() {
    heading = undefined
    altitude = undefined
    fov = undefined
    push = sway = lean = 0
    fx.reset()
  }
  return { render, quality, reset }
}
