import { createWorksiteView } from './worksites-view.js'
import { visibility } from './horizon.js'
import { farLight } from './far-look.js'
import * as T from 'three'
import { porsche, posePlayer, civilian, pool } from './cars.js'
import { rainfall } from './weather.js'
import { optics } from './optics.js'
import { createRaceView } from './race-view.js'
import { buildWorld } from './scenery.js'
import { road, trafficPose, segmentAt } from './road.js'
import { surfaceY } from './surface.js'
import { smooth, clamp, vehicleScale } from './physics.js'
import { texture } from './graphics.js'
import { createCockpit, placeCockpit } from './cockpit.js'
import { effects, halo } from './effects.js'
import { spray, waterHeight } from './splash.js'
import { guidance } from './guide.js'
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js'
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js'
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js'
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js'

import { ground, landHeight } from './terrain.js'
import { tunnelReach } from './collisions.js'
import { blockAt } from './placement.js'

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

export function createView(canvas, settle = false) {
  const renderer = new T.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' })
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = T.PCFSoftShadowMap
  const scene = new T.Scene()
  scene.environment = reflections()
  scene.environmentIntensity = 0.39
  const camera = new T.PerspectiveCamera(54, 1, 0.09, visibility.far)
  const updateWorld = buildWorld(scene, settle)
  const rain = rainfall(scene)
  const player = porsche()
  player.root.scale.setScalar(vehicleScale)
  const fx = effects(scene, player)
  const updateSpray = spray(scene)
  // The contact patch follows the road, not the sprung body during a jump.
  const patch = player.contactShadow
  patch.scale.copy(player.root.scale)
  scene.add(player.root, patch)
  const colors = [0x193354, 0xb42726, 0xddd8c9, 0x617785, 0x47454c, 0xa4462c, 0xf0f0ef, 0x245d64]
  const prototypes = colors.map((color, i) => {
    const model = civilian(color, i % 4)
    model.scale.setScalar(vehicleScale)
    return model
  })
  // Reuse a model of the right type even when streaming changes the order
  // of the fleet. Removing one car used to rebuild every following mesh.
  const traffic = prototypes.map(() => ({ models: [], used: 0 }))

  function civilianModel(type) {
    const fleet = traffic[type]
    if (fleet.used === fleet.models.length) {
      const model = prototypes[type].clone()
      fleet.models.push({
        model,
        beams: model.getObjectByName('beams'),
        brake: model.getObjectByName('stop'),
        left: model.getObjectByName('left'),
        right: model.getObjectByName('right')
      })
      scene.add(model)
    }
    return fleet.models[fleet.used++]
  }

  const eye = new T.Object3D()
  const updateGuide = guidance(scene)
  const raceView = createRaceView(scene)
  const worksiteView = createWorksiteView(scene)
  // Headlights of the player's car: a real light for the road, lenses and a pool for the look.
  const lamps = new T.Group()
  scene.add(lamps)
  lamps.scale.setScalar(vehicleScale)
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
  composer.readBuffer.depthTexture = new T.DepthTexture(1, 1)
  composer.readBuffer.texture.generateMipmaps = true
  composer.readBuffer.texture.minFilter = T.LinearMipmapLinearFilter
  // RenderPass writes the input buffer. ShaderPass and OutputPass swap
  // twice, so only that input needs multisampling, depth and mipmaps.
  composer.writeBuffer.samples = 0
  composer.writeBuffer.depthBuffer = false
  const post = new ShaderPass(optics)
  composer.addPass(post)
  composer.addPass(new OutputPass())
  let rushAmount = 0
  let sharp = true
  let renderCabin
  let heading
  let arm = 1
  let tumble = 0
  let fov
  let resolution = 1.5
  let push = 0
  let sway = 0
  let lean = 0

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
    raceView(extra.race,dt)
    const look = extra.look ?? { yaw: 0, pitch: 0 }
    const { car, location, splash } = game
    // Keep the lens above the river, even when the last view was in-car.
    if(splash && mode>=2)mode=0
    const speed = clamp(Math.abs(car.speed) / 78, 0, 1)
    const base = road(location.s)
    // Keep an eased slope for the chase camera and the road contact shadow.
    // The cockpit, mirror and lamps inherit the simulated chassis orientation.
    const pitch = Math.atan(car.grade ?? base.grade * Math.cos(car.yaw - base.yaw))
    posePlayer(player, car, pitch)
    player.root.visible = mode < 2
    patch.visible = player.root.visible && !splash
    patch.position.set(car.x, (car.groundY ?? car.y) + 0.024, car.z)
    patch.rotation.set(pitch, -car.yaw, Math.atan(car.bank ?? 0), 'YXZ')
    patch.rotateX(-Math.PI / 2)
    fx.update(game, rewinding || !!splash)
    for (const fleet of traffic) {
      fleet.used = 0
      for (const object of fleet.models) object.model.visible = false
    }
    for (const t of game.traffic) {
      const p = trafficPose(t)
      if (Math.hypot(p.x - car.x, p.z - car.z) > 370) continue
      // Civilians stand on the same surface as everything else at a junction.
      if (!t.join && !t.blend) p.y = surfaceY(segmentAt(t.s), p.x, p.z)
      const { model, brake, left, right, beams } = civilianModel(t.type)
      model.visible = true
      const turn = p.yaw + t.angle + (t.direction < 0 ? Math.PI : 0)
      model.position.set(p.x, p.y + 0.018, p.z)
      model.rotation.order = 'YXZ'
      model.rotation.x = Math.atan(p.grade * t.direction)
      model.rotation.y = -turn
      brake.visible = t.brake
      const blink = game.elapsed % 0.66 < 0.34
      const flash = (t.stun ? game.elapsed : t.signalTime) % 0.66 < 0.34
      left.visible = (flash && (t.stun > 0 || t.signal === -1)) || (blink && t.turn === -1 && !t.signal)
      right.visible = (flash && (t.stun > 0 || t.signal === 1)) || (blink && t.turn === 1 && !t.signal)
      beams.visible = t.flash > 0 && game.elapsed % 0.3 < 0.17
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
    // The chassis pivot rises above the roof on inversion. Keep the
    // vehicle in frame without rotating the horizon along with the body.
    tumble = first ? 0 : smooth(tumble, car.tumbled ? 1 : 0, 9, dt)
    const afloat = splash ? 1-Math.exp(-4*(game.elapsed-splash.time)) : 0
    const back = vehicleScale * (cockpit ? 0.016 * push : first ? -0.75 : (far ? 9.3 : 7) + 0.34 * push) + afloat*1.35 + tumble*.85
    const height = vehicleScale * (cockpit ? -push * 0.009 : first ? 1.24 : (far ? 3.7 : 2.53) - 0.065 * push)
    const yaw = (first ? car.yaw : heading) + look.yaw
    const age = game.impact ? game.elapsed - game.impact.time : 1
    const kick = game.impact && !rewinding ? Math.min(1, game.impact.severity / 9) * Math.exp(-8 * age) : 0
    const displacement = kick * Math.sin(age * 56) * (cockpit ? 0.15 : 1)
    const offset = (cockpit ? -sway * 0.022 : first ? 0 : -0.26 * sway) - displacement * 0.23 * (game.impact?.side || 1)
    const vibration = (car.absActive ? 0.012 : 0.004 * speed) * Math.sin(game.elapsed * 79)
    if (cockpit) {
      // Local movement is measured from the seat, independent of where the driver looks.
      eye.position.set(offset, height + displacement * 0.19 + vibration * 0.22, back).divideScalar(vehicleScale)
    } else {
      camera.position.set(
        car.x - Math.sin(yaw) * back + Math.cos(yaw) * offset,
        car.y - back * Math.sin(pitch) + height + displacement * 0.19 + vibration + (first ? 0 : back * Math.sin(look.pitch) * 0.9),
        car.z + Math.cos(yaw) * back + Math.sin(yaw) * offset
      )
    }
    if(splash)camera.position.y=splash.y+height+1.6*afloat
    // Trace the boom from the roof. Retract immediately against a wall at a
    // hairpin, then ease out. A hillside above a bore isn't a camera blocker.
    if (!first && !orbit) {
      let reach = tunnelReach(car,camera.position)
      const p = camera.position, roof = (splash?.y??car.y) + 1.52
      const steps = segmentAt(location.s).tunnel ? 0 : Math.ceil(back / .43)
      for (let i = 1; i <= steps*reach; i++) {
        const t = i / steps
        const x = car.x + (p.x-car.x)*t, z = car.z + (p.z-car.z)*t
        const y = roof + (p.y-roof)*t
        if (blockAt(x,z,y-.2,.38,.45) || (landHeight(x,z)>y-.32 && waterHeight(x,z)===undefined)) {
          reach = Math.max(.09,(i-1)/steps)
          break
        }
      }
      arm = Math.min(reach,smooth(arm,reach,5,dt))
      p.set(car.x+(p.x-car.x)*arm, roof+(p.y-roof)*arm, car.z+(p.z-car.z)*arm)
    } else arm = 1
    const tilt = cockpit ? -0.122 : first ? -0.035 : (far ? -0.213 : -0.158) - .13*(1-arm) - .18*tumble
    const nod = tilt + push * 0.015 - kick * 0.031
    const roll = -lean * 0.034 + displacement * 0.036
    if (cockpit) placeCockpit(camera, player.root, eye, look, nod, roll)
    else {
      const cameraPitch = splash ? -.11-.15*afloat : pitch*Math.cos(look.yaw)
      camera.rotation.set(nod + cameraPitch - look.pitch, -yaw, roll, 'YXZ')
    }
    const narrow = Math.max(0, 1.37 - camera.aspect)
    const interiorFov = clamp(2 * Math.atan(1.02 / camera.aspect) * 180 / Math.PI, 60, 84)
    const baseFov = cockpit ? interiorFov + speed * 4 : 51 + speed * 14 + narrow * 23
    const targetFov = baseFov + push * 1.8 + (rewinding ? 8 : 0)
    fov = smooth(fov ?? targetFov, targetFov, 5, dt)
    camera.fov = fov + 16*(1-arm)
    if (orbit) {
      const {range,angle,tilt}=orbit
      const focus=[[1564,-362,52],[-863,-499,20],[-1210,2800,18],[-113.4,-4.1,4],[97,-1095,16]]
        .find(([x,z])=>Math.hypot(car.x-x,car.z-z)<235)
      const [x,z,height]=focus ?? [car.x,car.z,3]
      const y=ground(x,z)+height
      const radius=range*Math.cos(tilt)
      camera.position.set(x+Math.sin(angle)*radius,y+range*Math.sin(tilt),z+Math.cos(angle)*radius)
      camera.lookAt(x,y,z)
      camera.fov=55
    }
    camera.updateProjectionMatrix()
    const daylight = updateWorld(camera, location.s, game.elapsed, orbit, extra.clock, extra.weather, sharp && !orbit, game.broken)
    render.ready = !daylight.waiting
    if (!render.ready) return true
    farLight.value=daylight.windows??0
    rain(game, daylight, orbit)
    updateSpray(game,daylight)
    updateGuide(orbit || splash ? null : extra.route, game.elapsed, car)
    worksiteView(game.worksites,camera.position)
    // Headlights come on at dusk; a flash is a short, much brighter burst.
    const night = daylight.night + daylight.dusk * 0.5
    const lightsOn = night > 0.25 || daylight.rain || daylight.inside
    lamps.visible = !splash
    lamps.position.copy(player.root.position)
    lamps.quaternion.copy(player.root.quaternion)
    if (lightsOn) {
      for (const fleet of traffic) {
        for (const { beams } of fleet.models) beams.visible = true
      }
    }
    const burst = game.elapsed - (game.flashTime ?? -9) < 0.28
    beam.intensity = (lightsOn ? 125 + 50 * night : 0) + (burst ? 240 : 0)
    wash.visible = lightsOn || burst
    wash.material.opacity = burst ? 0.38 : 0.095
    for (const lens of lenses) {
      lens.visible = !first && (lightsOn || burst)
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
      camera.updateMatrixWorld()
      const uniforms = post.uniforms
      uniforms.depthMap.value = composer.readBuffer.depthTexture
      uniforms.lens.value.set(camera.projectionMatrix.elements[0], camera.projectionMatrix.elements[5])
      uniforms.clips.value.set(camera.near, camera.far)
      uniforms.up.value.set(0, 1, 0).transformDirection(camera.matrixWorldInverse)
      uniforms.horizon.value.copy(daylight.low)
      uniforms.dark.value = T.MathUtils.lerp(night, 1, daylight.shelter)
      uniforms.amount.value = rushAmount
      uniforms.shade.value = extra.fx === false ? 0 : 0.16 + 0.3 * rushAmount + 0.12 * night
      composer.render()
    } else renderer.render(scene, camera)
    if (cockpit) {
      renderCabin ??= createCockpit(scene.environment)
      renderCabin(renderer, scene, camera, game, eye, daylight, player.root)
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
    arm = 1
    heading = undefined
    fov = undefined
    push = sway = lean = tumble = 0
    fx.reset()
  }
  return { render, quality, reset }
}
