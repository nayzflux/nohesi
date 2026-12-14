import { vehicleScale } from './physics.js'
import * as T from 'three'
import { clamp } from './physics.js'
import { mesh, texture } from './graphics.js'

const glow = texture(96, 96, ctx => {
  const gradient = ctx.createRadialGradient(48, 48, 0, 48, 48, 48)
  // A small core and a faint skirt: the halo pass spreads what is bright.
  gradient.addColorStop(0, '#ffffffff')
  gradient.addColorStop(0.1, '#ffffffd0')
  gradient.addColorStop(0.24, '#ffffff48')
  gradient.addColorStop(0.55, '#ffffff10')
  gradient.addColorStop(1, '#ffffff00')
  ctx.fillStyle = gradient
  ctx.fillRect(0, 0, 96, 96)
})

export function halo(parent, x, y, z, color, size) {
  const sprite = new T.Sprite(new T.SpriteMaterial({
    map: glow, color, blending: T.AdditiveBlending, depthWrite: false
  }))
  sprite.scale.setScalar(size)
  sprite.position.set(x, y, z)
  parent.add(sprite)
  return sprite
}

function pool(scene, count, make) {
  const objects = Array.from({ length: count }, () => {
    const obj = make()
    obj.visible = false
    scene.add(obj)
    return obj
  })
  let index = 0
  return {
    add(time, life) {
      const obj = objects[index]
      index = (index + 1) % count
      obj.visible = true
      obj.userData = { time, life }
      return obj
    },
    update(time, draw) {
      for (const obj of objects) {
        const { time: born, life } = obj.userData
        const age = time - born
        if (age < 0 || age > life) obj.visible = false
        if (obj.visible) draw(obj, age, age / life)
      }
    },
    clear() {
      for (const obj of objects) obj.visible = false
    }
  }
}

function brakes(player) {
  const lamps = []
  const exhaust = []
  const reflections = []
  for (const side of [-1, 1]) {
    const light = halo(player.shell, side * 0.77, 0.75, 2.37, 0xff210a, 1.18)
    light.scale.y = 0.65
    lamps.push(light)
    const flare = halo(player.root, side * 0.125, 0.225, 2.56, 0xff8a30, 0.59)
    exhaust.push(flare)
    const mat = new T.MeshBasicMaterial({
      map: glow, color: 0xff1806, transparent: true, depthWrite: false, blending: T.AdditiveBlending
    })
    const patch = mesh(player.root, new T.PlaneGeometry(1.7, 3.2), mat, side * 0.75, 0.035, 2.56)
    patch.rotation.x = -Math.PI / 2
    reflections.push(patch)
  }
  return car => {
    const power = Math.sqrt(car.brakePressure)
    player.brake.color.setRGB(1, 0.01 + power * 0.35, 0.015 + power * 0.14)
    for (const lamp of lamps) lamp.material.opacity = 0.1 + power * 0.88
    for (const patch of reflections) patch.material.opacity = power * (0.32 + car.brakeHeat * 0.25)
    for (const flare of exhaust) flare.visible = car.shiftTime > 0.02 && car.throttle > 0.8
  }
}

function tyreContact(car, index) {
  const x = (index % 2 ? 0.84 : -0.84) * vehicleScale
  const z = (index < 2 ? -1.39 : 1.34) * vehicleScale
  return new T.Vector3(
    car.x + x * Math.cos(car.yaw) - z * Math.sin(car.yaw),
    (car.wheels[index].patchY ?? car.y - z * car.grade) + 0.046,
    car.z + x * Math.sin(car.yaw) + z * Math.cos(car.yaw)
  )
}

export function effects(scene, player) {
  const updateBrakes = brakes(player)
  const smoke = pool(scene, 70, () => new T.Sprite(new T.SpriteMaterial({
    map: glow, color: 0xe7e6ea, transparent: true, depthWrite: false
  })))
  const strip = new T.PlaneGeometry(1, 1)
  const tracks = pool(scene, 700, () => new T.Mesh(strip, new T.MeshBasicMaterial({
    color: 0x131014, transparent: true, depthWrite: false
  })))
  const sparks = pool(scene, 60, () => new T.Sprite(new T.SpriteMaterial({
    color: 0xffb647, blending: T.AdditiveBlending, depthWrite: false
  })))
  let contacts = []
  let lastImpact
  let lastSmoke = 0

  function emitTyres(car, time) {
    for (let i = 0; i < 4; i++) {
      const wheel = car.wheels[i]
      // Hard braking marks the road even when the ABS keeps the wheels turning.
      const braking = car.brakePressure > 0.5 && Math.abs(car.speed) > 4 ? car.brakePressure * (car.absActive ? 0.36 : 0.66) : 0
      const intensity = Math.max(wheel.scrub, braking)
      const previous = contacts[i]
      const point = tyreContact(car, i)
      contacts[i] = wheel.load < 200 ? null : point
      if (intensity < 0.08 || !previous || wheel.load < 200) continue
      const distance = previous.distanceTo(point)
      if (distance > 0.01 && distance < 6) {
        const mark = tracks.add(time, 24)
        mark.position.lerpVectors(previous, point, 0.5)
        const incline = Math.asin(clamp((point.y - previous.y) / distance, -1, 1))
        mark.rotation.set(-Math.PI / 2 - incline, Math.atan2(point.x - previous.x, point.z - previous.z), 0, 'YXZ')
        mark.scale.set(0.24 * vehicleScale, distance + 0.03, 1)
        mark.userData.strength = intensity
      }
      if (time - lastSmoke < 0.036 || wheel.scrub < 0.15) continue
      const cloud = smoke.add(time, 0.66 + Math.random() * 0.6)
      const velocity = new T.Vector3(Math.random() - 0.5, 0.9, Math.random() - 0.5)
      velocity.x += Math.sin(car.yaw) * car.speed * 0.13
      velocity.z -= Math.cos(car.yaw) * car.speed * 0.13
      const origin = point.clone()
      origin.y += 0.29
      Object.assign(cloud.userData, { origin, velocity, intensity })
      cloud.material.rotation = Math.random() * Math.PI
    }
    if (time - lastSmoke >= 0.036) lastSmoke = time
  }

  function emitImpact(impact) {
    const power = clamp(impact.severity / 10, 0, 1)
    if (power < 0.035) return
    const origin = new T.Vector3(impact.x, impact.y + 0.42, impact.z)
    for (let i = 0; i < 8 + power * 35; i++) {
      const spark = sparks.add(impact.time, 0.18 + Math.random() * 0.48)
      const velocity = new T.Vector3(Math.random() - 0.5, Math.random() * 0.65, Math.random() - 0.5)
      velocity.multiplyScalar(5 + power * 7)
      const speed = impact.forward * 0.62
      velocity.x += Math.sin(impact.yaw) * speed
      velocity.z -= Math.cos(impact.yaw) * speed
      spark.scale.set(0.029, 0.15 + Math.random() * 0.15, 1)
      spark.material.rotation = Math.atan2(velocity.z, velocity.y)
      Object.assign(spark.userData, { origin, velocity })
    }
  }

  function update(game, rewinding) {
    const { car, elapsed, impact } = game
    updateBrakes(car)
    if (!rewinding) {
      emitTyres(car, elapsed)
      if (impact && impact !== lastImpact && elapsed - impact.time < 0.12) emitImpact(impact)
    } else {
      contacts = []
      lastSmoke = elapsed
    }
    lastImpact = impact
    smoke.update(elapsed, (cloud, age, fraction) => {
      const { intensity, origin, velocity } = cloud.userData
      cloud.position.copy(origin).addScaledVector(velocity, age)
      const size = (0.71 + age * 2.65) * (0.67 + intensity)
      cloud.scale.set(size, size * 0.55, 1)
      cloud.material.opacity = (1 - fraction) ** 2 * intensity * 0.83
    })
    tracks.update(elapsed, (mark, age, fraction) => {
      mark.material.opacity = mark.userData.strength * Math.min(1, (1 - fraction) * 4) * 0.64
    })
    sparks.update(elapsed, (spark, age, fraction) => {
      const { origin, velocity } = spark.userData
      spark.position.copy(origin).addScaledVector(velocity, age)
      spark.position.y = Math.max(origin.y - 0.39, spark.position.y - age * age * 8)
      spark.material.opacity = 1 - fraction ** 2
    })
  }
  function reset() {
    contacts = []
    lastSmoke = 0
    smoke.clear()
    sparks.clear()
    tracks.clear()
  }
  return { update, reset }
}
