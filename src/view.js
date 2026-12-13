import * as T from 'three'
import { porsche, civilian, pool } from './cars.js'
import { buildWorld } from './scenery.js'
import { road } from './road.js'
import { smooth, clamp } from './physics.js'
import { texture } from './graphics.js'
import { createCockpit } from './cockpit.js'
import { effects, halo } from './effects.js'
import { guidance } from './guide.js'
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js'
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js'
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js'
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js'

// Sense of speed: the edges of the picture stretch away from the centre,
// colours fringe slightly and the corners darken.
const rush = {
  uniforms: { tDiffuse: { value: null }, amount: { value: 0 }, shade: { value: 0.2 } },
  vertexShader: `
    varying vec2 vUv;
    void main() {
      vUv = uv;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
    }`,
  fragmentShader: `
    uniform sampler2D tDiffuse;
    uniform float amount, shade;
    varying vec2 vUv;
    void main() {
      vec2 d = vUv - .5;
      float r = length(d);
      float pull = amount * smoothstep(.1, .75, r) * .07;
      vec3 c = vec3(0.);
      for (int i = 0; i < 9; i++) c += texture2D(tDiffuse, vUv - d * pull * float(i) / 8.).rgb;
      c /= 9.;
      c.r = mix(c.r, texture2D(tDiffuse, vUv - d * (pull + amount * .006 * r)).r, .5);
      c.b = mix(c.b, texture2D(tDiffuse, vUv + d * amount * .004 * r).b, .5);
      c *= 1. - shade * smoothstep(.32, .95, r);
      gl_FragColor = vec4(c, 1.);
    }`
}
import { ground } from './terrain.js'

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
  const camera = new T.PerspectiveCamera(54, 1, 0.09, 2400)
  const updateWorld = buildWorld(scene)
  const player = porsche()
  const fx = effects(scene, player)
  scene.add(player.root)
  const colors = [0x193354, 0xb42726, 0xddd8c9, 0x617785, 0x47454c, 0xa4462c, 0xf0f0ef, 0x245d64]
  const prototypes = colors.map((color, i) => civilian(color, i % 4))
  const traffic = new Map()
  const eye = new T.Vector3()
  const updateGuide = guidance(scene)
  // Headlights of the player's car: a real light for the road, lenses and a pool for the look.
  const lamps = new T.Group()
  player.root.add(lamps)
  const beam = new T.SpotLight(0xfff0d2, 0, 85, 0.5, 0.7, 1.2)
  beam.position.set(0, 0.75, -1.9)
  beam.target.position.set(0, 0, -30)
  lamps.add(beam, beam.target)
  const lenses = [-1, 1].map(side => halo(lamps, side * 0.72, 0.66, -2.2, 0xfff3da, 1))
  const wash = pool(lamps, 0, -9.5, 6, 15, 0xffeccb, 0.4)
  // Streaks of air rushing past at high speed.
  const streaks = new T.InstancedMesh(new T.PlaneGeometry(0.03, 1), new T.MeshBasicMaterial({
    color: 0xffffff, transparent: true, opacity: 0, depthWrite: false, blending: T.AdditiveBlending, side: T.DoubleSide
  }), 80)
  streaks.frustumCulled = false
  scene.add(streaks)
  const wisps = Array.from({ length: 80 }, () => new T.Vector3(0, -999, 0))
  const dummy = new T.Object3D()
  const composer = new EffectComposer(renderer, new T.WebGLRenderTarget(1, 1, { samples: 4, type: T.HalfFloatType }))
  composer.addPass(new RenderPass(scene, camera))
  const blur = new ShaderPass(rush)
  composer.addPass(blur)
  composer.addPass(new OutputPass())
  let rushAmount = 0
  let sharp = true
  let renderCabin
  let heading
  let fov
  let resolution = 1.5
  let push = 0
  let sway = 0
  let lean = 0
  let daylight

  function resize() {
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, resolution))
    renderer.setSize(innerWidth, innerHeight, false)
    composer.setPixelRatio(Math.min(window.devicePixelRatio, resolution))
    composer.setSize(innerWidth, innerHeight)
    camera.aspect = innerWidth / innerHeight
    fov = undefined
    camera.updateProjectionMatrix()
  }
  window.addEventListener('resize', resize)
  resize()

  function render(game, mode, dt, rewinding = false, orbit, extra = {}) {
    const look = extra.look ?? { yaw: 0, pitch: 0 }
    const { car, location } = game
    const speed = clamp(Math.abs(car.speed) / 78, 0, 1)
    const base = road(location.s)
    // The eased slope kept by the simulation avoids a nod at every joint of the road profile.
    const pitch = Math.atan(car.grade ?? base.grade * Math.cos(car.yaw - base.yaw))
    player.root.position.set(car.x, base.y + 0.025, car.z)
    player.root.rotation.set(pitch, -car.yaw, 0, 'YXZ')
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
    const dark = daylight ? daylight.night + daylight.dusk * 0.5 : 0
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
          model, type, beams: model.getObjectByName('beams'),
          brake: model.getObjectByName('stop'),
          left: model.getObjectByName('left'),
          right: model.getObjectByName('right')
        })
        scene.add(model)
      }
      const { model, brake, left, right, beams } = traffic.get(i)
      model.visible = true
      let px = p.x, pz = p.z
      let turn = p.yaw + t.angle + (t.direction < 0 ? Math.PI : 0)
      if (t.blend > 0) {
        // Through a junction the car sweeps from the street it left to the one it joined.
        const k = t.blend * t.blend * (3 - 2 * t.blend)
        px += (t.bx - px) * k
        pz += (t.bz - pz) * k
        turn += Math.atan2(Math.sin(t.byaw - turn), Math.cos(t.byaw - turn)) * k
      }
      model.position.set(px, p.y + 0.025, pz)
      model.rotation.order = 'YXZ'
      model.rotation.x = Math.atan(p.grade * t.direction)
      model.rotation.y = -turn
      brake.visible = t.brake
      const blink = game.elapsed % 0.66 < 0.34
      const flash = (t.stun ? game.elapsed : t.signalTime) % 0.66 < 0.34
      left.visible = (flash && (t.stun > 0 || t.signal === -1)) || (blink && t.turn === -1 && !t.signal)
      right.visible = (flash && (t.stun > 0 || t.signal === 1)) || (blink && t.turn === 1 && !t.signal)
      beams.visible = dark > 0.25 || (t.flash > 0 && game.elapsed % 0.3 < 0.17)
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
    const yaw = (first ? car.yaw : heading) + look.yaw
    const age = game.impact ? game.elapsed - game.impact.time : 1
    const kick = game.impact && !rewinding ? Math.min(1, game.impact.severity / 9) * Math.exp(-8 * age) : 0
    const displacement = kick * Math.sin(age * 56) * (cockpit ? 0.15 : 1)
    const offset = (cockpit ? -0.35 - sway * 0.022 : first ? 0 : -0.26 * sway) - displacement * 0.23 * (game.impact?.side || 1)
    const vibration = (car.absActive ? 0.012 : 0.004 * speed) * Math.sin(game.elapsed * 79)
    camera.position.set(
      car.x - Math.sin(yaw) * back + Math.cos(yaw) * offset,
      base.y - back * Math.sin(pitch) + height + displacement * 0.19 + vibration * (cockpit ? 0.22 : 1) + (first ? 0 : back * Math.sin(look.pitch) * 0.9),
      car.z + Math.cos(yaw) * back + Math.sin(yaw) * offset
    )
    const tilt = cockpit ? -0.122 : first ? -0.035 : far ? -0.199 : -0.133
    camera.rotation.set(tilt + pitch * Math.cos(look.yaw) - look.pitch + push * 0.015 - kick * 0.031, -yaw, -lean * 0.034 + displacement * 0.036, 'YXZ')
    const narrow = Math.max(0, 1.37 - camera.aspect)
    const interiorFov = clamp(2 * Math.atan(1.02 / camera.aspect) * 180 / Math.PI, 60, 84)
    const baseFov = cockpit ? interiorFov + speed * 4 : 54 + speed * 14 + narrow * 23
    const targetFov = baseFov + push * 1.8 + (rewinding ? 8 : 0)
    fov = smooth(fov ?? targetFov, targetFov, 5, dt)
    camera.fov = fov
    if (orbit) {
      const {range,angle,tilt}=orbit
      const focus=[[1564,-362,52],[-863,-499,20],[-1210,2800,18],[-126,15,4],[97,-1095,16]]
        .find(([x,z])=>Math.hypot(car.x-x,car.z-z)<235)
      const [x,z,height]=focus ?? [car.x,car.z,3]
      const y=ground(x,z)+height
      const radius=range*Math.cos(tilt)
      camera.position.set(x+Math.sin(angle)*radius,y+range*Math.sin(tilt),z+Math.cos(angle)*radius)
      camera.lookAt(x,y,z)
      camera.fov=55
    }
    camera.updateProjectionMatrix()
    daylight = updateWorld(camera, location.s, game.elapsed, orbit, extra.clock)
    updateGuide(orbit ? null : extra.route, game.elapsed)
    // Headlights come on at dusk; a flash is a short, much brighter burst.
    const night = daylight.night + daylight.dusk * 0.5
    const burst = game.elapsed - (game.flashTime ?? -9) < 0.28
    beam.intensity = (night > 0.25 ? 190 * Math.min(1, night * 1.4) : 0) + (burst ? 260 : 0)
    wash.visible = night > 0.25 || burst
    wash.material.opacity = burst ? 0.75 : 0.42
    for (const lens of lenses) {
      lens.visible = night > 0.25 || burst
      lens.scale.setScalar(burst ? 3.4 : 1.25)
    }
    // Air streaks: reborn ahead of the camera, left behind as the car passes them.
    const fast = Math.abs(car.speed)
    const wanted = !orbit && extra.fx !== false ? clamp((fast - 24) / 50, 0, 1) : 0
    rushAmount = smooth(rushAmount, wanted + (extra.fx !== false ? clamp(push, 0, 1) * 0.25 * clamp(fast / 30, 0, 1) : 0), 4, dt)
    streaks.material.opacity = Math.min(0.5, rushAmount * 0.6)
    streaks.visible = rushAmount > 0.03
    if (streaks.visible) {
      const fx = Math.sin(car.yaw), fz = -Math.cos(car.yaw)
      const length = 1 + fast * 0.07
      for (let i = 0; i < wisps.length; i++) {
        const w = wisps[i]
        const ahead = (w.x - camera.position.x) * fx + (w.z - camera.position.z) * fz
        if (ahead < -4 || ahead > 95 || Math.abs(w.y - camera.position.y) > 9) {
          const side = (Math.random() < 0.5 ? -1 : 1) * (2.6 + Math.random() * 13)
          const far = 40 + Math.random() * 50
          w.set(camera.position.x + fx * far - fz * side, camera.position.y - 1.6 + Math.random() * 6, camera.position.z + fz * far + fx * side)
        }
        dummy.position.copy(w)
        dummy.rotation.set(Math.PI / 2 - pitch, -car.yaw, 0, 'YXZ')
        dummy.scale.set(1, length, 1)
        dummy.updateMatrix()
        streaks.setMatrixAt(i, dummy.matrix)
      }
      streaks.instanceMatrix.needsUpdate = true
    }
    if (sharp && !orbit) {
      blur.uniforms.amount.value = rushAmount
      blur.uniforms.shade.value = extra.fx === false ? 0 : 0.16 + 0.3 * rushAmount + 0.12 * night
      composer.render()
    } else renderer.render(scene, camera)
    if (cockpit) {
      renderCabin ??= createCockpit(scene.environment)
      eye.set(offset + 0.35, camera.position.y - base.y - 1.15, back)
      renderCabin(renderer, scene, camera, game, eye)
    }
    // More frames are needed while map tiles are still being built.
    return daylight.pending
  }
  function quality(high) {
    resolution = high ? 1.5 : 0.8
    sharp = high
    renderer.shadowMap.enabled = high
    resize()
  }
  function reset() {
    heading = undefined
    fov = undefined
    push = sway = lean = 0
    fx.reset()
  }
  return { render, quality, reset }
}
