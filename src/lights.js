import * as T from 'three'
import { walls } from './facades.js'
import { trafficPose } from './road.js'
import { texture } from './graphics.js'
import { landHeight } from './terrain.js'

// Everything that shines in the city lights what stands around it: street
// lamps and tunnel tubes, the lit lamp of a traffic light, the headlights and
// tail lights of the traffic. A renderer cannot afford hundreds of real
// lights, so the few dozen nearest are handed to the finishing pass, which
// knows the depth and the slope of every pixel and adds their light there.
const lamps = 24, heads = 6, beams = 7, tails = 3, count = lamps + heads + beams + tails

// A light source seen from afar: the small bright face of the lamp, not a
// ball of glow. What it lights, and its cone in the air, come from the finishing pass.
const spark = texture(64, 64, ctx => {
  const g = ctx.createRadialGradient(32, 32, 0, 32, 32, 32)
  g.addColorStop(0, '#ffffffff')
  g.addColorStop(0.1, '#ffffffd0')
  g.addColorStop(0.24, '#ffffff48')
  g.addColorStop(0.55, '#ffffff10')
  g.addColorStop(1, '#ffffff00')
  ctx.fillStyle = g
  ctx.fillRect(0, 0, 64, 64)
})

export function lightField(scene, camera) {
  const uniforms = {
    // In the camera's space: where each light is and how far it reaches;
    // its colour times its strength, and how narrow its beam is (the cosine
    // of the half-angle; -1 for a light that shines all round, -2 for a
    // lantern, which also glows in the air around it); where the beam points.
    lightAt: { value: Array.from({ length: count }, () => new T.Vector4()) },
    lightHue: { value: Array.from({ length: count }, () => new T.Vector4()) },
    lightAim: { value: Array.from({ length: count }, () => new T.Vector3()) },
    lightCount: { value: 0 }
  }
  // The scene lights its nearest lamps with a handful of real point lights.
  // With the finishing pass they are all lit there instead, and these rest.
  const spare = scene.children.filter(child => child.isPointLight && child.distance === 15)
  const focus = new T.Vector3(), tint = new T.Color(), place = new T.Vector3(), aim = new T.Vector3()
  const found = { lamps: [], heads: [], beams: [], tails: [] }
  let halo

  function keep(list, limit, entry) {
    // Nearest first; one more than the budget, to fade the last against it.
    let i = list.length
    while (i > 0 && list[i - 1].distance > entry.distance) i--
    if (i > limit) return
    list.splice(i, 0, entry)
    if (list.length > limit + 1) list.pop()
  }

  function emit(n, { x, y, z, reach, r, g, b, spread = -1, ax = 0, ay = -1, az = 0 }, power) {
    place.set(x, y, z).applyMatrix4(camera.matrixWorldInverse)
    uniforms.lightAt.value[n].set(place.x, place.y, place.z, reach)
    uniforms.lightHue.value[n].set(r * power, g * power, b * power, spread)
    uniforms.lightAim.value[n].copy(aim.set(ax, ay, az).transformDirection(camera.matrixWorldInverse))
  }

  // `strength` is how far the street lighting is on, `headlights` whether cars drive with theirs.
  // `ahead` is how far in front of the camera the scene of interest lies.
  function update(game, strength, inside, headlights, ahead = 22) {
    for (const light of spare) light.visible = false
    // Windows and street lamps become sources brighter than the screen: the halo pass does the rest.
    for (const wall of walls) wall.emissiveIntensity *= 1.2
    for (const list of Object.values(found)) list.length = 0
    camera.getWorldDirection(focus).multiplyScalar(ahead).add(camera.position)
    for (const group of scene.children) {
      const data = group.userData
      if (!group.visible || data.x === undefined || Math.abs(data.x - focus.x) > 260 || Math.abs(data.z - focus.z) > 260) continue
      const points = strength > 0.02 && (inside ? data.tubes : data.lamps)
      if (points) {
        // How high each lamp stands above the ground tells a road mast from a lantern.
        const heights = inside ? null : data.lampRise ??= Float32Array.from({ length: points.length / 3 }, (v, n) => points[3 * n + 1] - landHeight(points[3 * n], points[3 * n + 2]))
        for (let i = 0; i < points.length; i += 3) {
          const x = points[i], y = points[i + 1], z = points[i + 2]
          const distance = Math.hypot(x - focus.x, y - focus.y, z - focus.z)
          if (distance > 135) continue
          const reading = inside ? null : data.readings?.[i / 3]
          tint.set(inside ? 0xffe6be : reading?.color ?? 0xffca82)
          const level = reading?.intensity ?? 1
          if (inside) {
            // A tunnel tube shines all round.
            keep(found.lamps, lamps, { x, y: y - 0.3, z, distance, reach: 16, r: tint.r, g: tint.g, b: tint.b, power: 1.7 })
          } else if (heights[i / 3] < 6.5) {
            // A lantern on a short post, in a square or a park: light all
            // round, enough to draw its pool on the ground from across the square.
            keep(found.lamps, lamps, { x, y: y - 0.15, z, distance, reach: 19, r: tint.r, g: tint.g, b: tint.b, spread: -2, power: 6 * level })
          } else {
            // A road lamp on a tall mast throws a wide cone down.
            keep(found.lamps, lamps, { x, y: y - 0.3, z, distance, reach: 38, r: tint.r, g: tint.g, b: tint.b, spread: 0.12, power: 4 * level })
          }
        }
        if (!halo && data.lamps) halo = group.children.find(child => child.isPoints && child.material.vertexColors && child.material.blending === T.AdditiveBlending)?.material
      }
      const signals = data.signals
      if (signals) {
        const at = signals.geometry.attributes.position, hue = signals.geometry.attributes.color
        for (let i = 0; i < at.count; i++) {
          const r = hue.getX(i), g = hue.getY(i), b = hue.getZ(i)
          if (r + g + b < 0.5) continue
          const x = at.getX(i), y = at.getY(i), z = at.getZ(i)
          const distance = Math.hypot(x - focus.x, y - focus.y, z - focus.z)
          if (distance < 70) keep(found.heads, heads, { x, y, z, distance, reach: 9, r, g, b, power: 0.55 })
        }
      }
    }
    if (headlights) {
      for (const t of game.traffic) {
        const p = trafficPose(t)
        const distance = Math.hypot(p.x - focus.x, p.y - focus.y, p.z - focus.z)
        if (distance > 120) continue
        const turn = p.yaw + (t.angle ?? 0) + (t.direction < 0 ? Math.PI : 0)
        const fx = Math.sin(turn), fz = -Math.cos(turn)
        keep(found.beams, beams, { x: p.x + fx * 1.9, y: p.y + 0.62, z: p.z + fz * 1.9, distance, reach: 34, r: 1, g: 0.93, b: 0.78, spread: 0.8, ax: fx, ay: -0.09, az: fz, power: 2.2 })
        keep(found.tails, tails, { x: p.x - fx * 1.9, y: p.y + 0.7, z: p.z - fz * 1.9, distance, reach: 6, r: 1, g: 0.07, b: 0.03, power: t.brake ? 0.9 : 0.4 })
      }
    }
    let n = 0
    for (const [name, limit] of [['lamps', lamps], ['heads', heads], ['beams', beams], ['tails', tails]]) {
      const list = found[name]
      // The furthest one kept fades out as the next comes into range, so none pops.
      const edge = list[limit]?.distance ?? Infinity
      for (let i = 0; i < list.length && i < limit; i++) {
        const entry = list[i]
        emit(n++, entry, entry.power * (name === 'lamps' ? strength : 1) * Math.min(1, (edge - entry.distance) / 12))
      }
    }
    uniforms.lightCount.value = n
    if (halo && halo.map !== spark) {
      halo.map = spark
      halo.size = 1.3
      halo.color.setScalar(1.6)
      // The glow is drawn half a metre nearer the eye than the bulb: seen
      // from the side or from above, the globe of a lantern hid its own light.
      halo.onBeforeCompile = shader => {
        shader.vertexShader = shader.vertexShader.replace('#include <project_vertex>',
          'vec4 mvPosition = modelViewMatrix * vec4(transformed, 1.);\nmvPosition.xyz -= normalize(mvPosition.xyz) * .55;\ngl_Position = projectionMatrix * mvPosition;')
      }
      halo.needsUpdate = true
    }
  }

  return { uniforms, update }
}
