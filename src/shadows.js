import * as T from 'three'

// The sun's own shadow map is sharp but only reaches a few dozen metres. Two
// wider maps carry the shadows of buildings and trees across the district.
// They are drawn by the renderer's shadow pass, like any other, but belong to
// no light of the scene: the image is darkened afterwards, from its depth, so
// no material has to know about them. A wide map changes little from one
// frame to the next and is only redrawn now and then.
//
// The shadow pass only works while the renderer is drawing a scene, so the
// maps are refreshed from inside the frame: by a mesh with nothing to show,
// drawn first, whose turn to draw is the moment to do it.
const ranges = [150, 520], every = [6, 24], size = 2048, depth = 1700

// `sun` is the light of the scene whose direction the maps follow; they are
// centred on `camera`, and only its own frames refresh them.
export function farShadows(scene, camera, sun) {
  const lights = ranges.map(range => {
    const light = new T.DirectionalLight()
    light.castShadow = true
    light.shadow.mapSize.set(size, size)
    Object.assign(light.shadow.camera, { left: -range, right: range, top: range, bottom: -range, near: 1, far: 1 + depth })
    light.shadow.camera.updateProjectionMatrix()
    return light
  })
  const drawn = ranges.map(() => ({ centre: new T.Vector3(Infinity), toward: new T.Vector3() }))
  // What the finishing pass reads. The values are kept current from inside the
  // frame, so even the first picture is drawn with the maps it has just made.
  const uniforms = {
    farNear: { value: null }, farWide: { value: null },
    toNear: { value: new T.Matrix4() }, toWide: { value: new T.Matrix4() }, toSun: { value: new T.Matrix4() },
    // Metres to a texel in each map, then one texel and one metre of depth in map units.
    farTexel: { value: new T.Vector2(2 * ranges[0] / size, 2 * ranges[1] / size) },
    farGrid: { value: new T.Vector2(1 / size, 1 / depth) },
    shadows: { value: 0 }
  }
  const matrices = [uniforms.toNear.value, uniforms.toWide.value]
  const side = new T.Vector3(), rise = new T.Vector3(), centre = new T.Vector3(), toward = new T.Vector3()
  let frame = 0

  function update(renderer) {
    frame++
    toward.copy(sun.position).sub(sun.target.position).normalize()
    side.set(toward.z, 0, -toward.x).normalize()
    rise.crossVectors(toward, side)
    ranges.forEach((range, i) => {
      const last = drawn[i]
      const moved = last.centre.distanceTo(camera.position) > range * 0.3 || last.toward.distanceTo(toward) > 0.012
      // The two maps never fall on the same frame.
      if (!moved && frame % every[i] !== i * 3) return
      // Move the map by whole texels, so that edges do not crawl as the camera advances.
      const texel = 2 * range / size
      const u = Math.round(camera.position.dot(side) / texel) * texel
      const v = Math.round(camera.position.dot(rise) / texel) * texel
      centre.copy(toward).multiplyScalar(camera.position.dot(toward)).addScaledVector(side, u).addScaledVector(rise, v)
      const light = lights[i]
      light.position.copy(centre).addScaledVector(toward, depth / 2)
      light.target.position.copy(centre)
      light.updateMatrixWorld()
      light.target.updateMatrixWorld()
      const automatic = renderer.shadowMap.autoUpdate
      renderer.shadowMap.autoUpdate = true
      renderer.shadowMap.render([light], scene, camera)
      renderer.shadowMap.autoUpdate = automatic
      last.centre.copy(camera.position)
      last.toward.copy(toward)
    })
    // From the camera's own space straight into each map.
    lights.forEach((light, i) => matrices[i].multiplyMatrices(light.shadow.matrix, camera.matrixWorld))
    // Around the car the scene's own sharper map applies; it has just been drawn for this frame.
    uniforms.toSun.value.multiplyMatrices(sun.shadow.matrix, camera.matrixWorld)
    uniforms.farNear.value = lights[0].shadow.map.texture
    uniforms.farWide.value = lights[1].shadow.map.texture
    uniforms.shadows.value = 1
  }

  const corner = new T.BufferGeometry()
  corner.setAttribute('position', new T.Float32BufferAttribute(9, 3))
  const probe = new T.Mesh(corner, new T.MeshBasicMaterial({ colorWrite: false, depthWrite: false, depthTest: false }))
  probe.frustumCulled = false
  probe.renderOrder = -30
  probe.onBeforeRender = (renderer, world, lens) => {
    if (lens === camera && renderer.shadowMap.enabled) update(renderer)
  }
  scene.add(probe)

  return uniforms
}
