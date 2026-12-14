import * as T from 'three'

// Drops wrap in a moving volume. Their positions depend only on world space
// and simulation time, including when rewinding or reviewing a fixed view.
export function rainfall(scene) {
  const vertices = []
  for (let i = 1; i <= 5600; i++) {
    const x = (i * 0.754877666 % 1) * 44
    const y = (i * 0.569840296 % 1) * 22
    const z = (i * 0.438579021 % 1) * 44
    vertices.push(x, y, z, x, y, z)
  }
  const geometry = new T.BufferGeometry()
  geometry.setAttribute('position', new T.Float32BufferAttribute(vertices, 3))
  const material = new T.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    uniforms: {
      time: { value: 0 },
      light: { value: 1 },
      velocity: { value: new T.Vector3() }
    },
    vertexShader: `
      uniform float time;
      uniform vec3 velocity;
      varying float opacity;
      void main() {
        vec3 fall = vec3(1.7, -13. - fract(position.x) * 4., 0.7);
        vec3 size = vec3(44., 22., 44.);
        vec3 p = mod(position + fall * time - cameraPosition, size) - size * .5;
        float tail = float(gl_VertexID % 2);
        float dist = length(p);
        opacity = (.18 - .14 * tail) * smoothstep(1.6, 5., dist) * (1. - smoothstep(13., 22., dist));
        p -= tail * (fall - velocity) * .019;
        gl_Position = projectionMatrix * viewMatrix * vec4(cameraPosition + p, 1.);
      }
    `,
    fragmentShader: `
      uniform float light;
      varying float opacity;
      void main() {
        gl_FragColor = vec4(vec3(.58, .69, .79) * light, opacity);
        #include <colorspace_fragment>
      }
    `
  })
  const drops = new T.LineSegments(geometry, material)
  drops.frustumCulled = false
  scene.add(drops)
  return (game, sky, orbit) => {
    drops.visible = sky.rain && !sky.inside && !orbit
    if (!drops.visible) return
    const { car } = game
    material.uniforms.time.value = game.elapsed
    material.uniforms.light.value = 1 - sky.night * 0.76
    material.uniforms.velocity.value.set(Math.sin(car.yaw) * car.speed, 0, -Math.cos(car.yaw) * car.speed)
  }
}

// A fixed light budget covers nearby fixtures. Fade against the first unused
// lamp's distance to keep the illumination continuous when priorities swap.
export function streetLighting(scene) {
  const lights = Array.from({ length: 6 }, () => {
    const light = new T.PointLight(0xffcd86, 0, 15, 2)
    scene.add(light)
    return light
  })
  const focus = new T.Vector3()
  return (camera, groups, intensity, inside, high) => {
    for (const light of lights) {
      light.visible = high
      light.intensity = 0
    }
    if (!high || !intensity) return
    camera.getWorldDirection(focus).multiplyScalar(8).add(camera.position)
    const nearby = []
    for (const group of groups) {
      if (!group.visible) continue
      const points = inside ? group.userData.tubes : group.userData.lamps
      if (!points) continue
      for (let i = 0; i < points.length; i += 3) {
        const x = points[i]
        const y = points[i + 1]
        const z = points[i + 2]
        const distance = Math.hypot(x - focus.x, y - focus.y, z - focus.z)
        if (distance < 45) nearby.push({ x, y, z, distance, reading: inside ? undefined : group.userData.readings?.[i/3] })
      }
    }
    nearby.sort((a, b) => a.distance - b.distance)
    const limit = nearby[lights.length]?.distance ?? 45
    for (let i = 0; i < lights.length && i < nearby.length; i++) {
      const { x, y, z, distance, reading } = nearby[i]
      const light = lights[i]
      light.position.set(x, y - 0.34, z)
      light.color.set(inside ? 0xffe6be : reading?.color ?? 0xffca82)
      light.intensity = intensity * (inside ? 24 : 82*(reading?.intensity??1)) * Math.min(1, (limit - distance) / 5)
    }
  }
}
