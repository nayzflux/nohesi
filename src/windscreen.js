import * as T from 'three'
import { box } from './graphics.js'

// All coordinates are in the plane of the windscreen. A bead is visible
// only after its arrival and until the next pass of the corresponding blade.
export function windscreen(scene) {
  const glass = new T.Group()
  glass.position.set(0.34, -0.245, -0.912)
  glass.rotation.x = 0.89
  scene.add(glass)
  const blades = []
  const points = []
  const phases = []
  const start = 0.06
  const sweep = 1.48
  for (const pivot of [-0.025, 0.699]) {
    const blade = new T.Group()
    glass.add(blade)
    blade.position.set(pivot, 0, 0)
    box(blade, 0x15161a, -0.18, 0.014, 0.012, 0.36, 0.009, 0.012).rotation.z = -0.075
    box(blade, 0x080a0b, -0.384, 0.005, 0.003, 0.56, 0.014, 0.007)
    box(blade, 0x36393d, -0.38, 0.011, 0.007, 0.46, 0.004, 0.006)
    blades.push(blade)
    for (let i = 1; i <= 1050; i++) {
      const x = (0.75487766 * i + pivot * 2) % 1 * 0.724
      const y = (0.56984029 * i % 1) * 0.59
      if (y > 0.53 || x < 0) continue
      points.push(pivot - x, y, 0)
      const radius = Math.hypot(x, y)
      const fraction = (Math.atan2(y, x) - start) / sweep
      const swept = radius > 0.1 && radius < 0.664 && fraction > 0 && fraction < 1
      phases.push(swept ? Math.acos(1 - 2 * fraction) / (2 * Math.PI) : -1)
    }
  }
  const beads = new T.BufferGeometry()
  beads.setAttribute('position', new T.Float32BufferAttribute(points, 3))
  beads.setAttribute('wipe', new T.Float32BufferAttribute(phases, 1))
  const material = new T.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    uniforms: { cycle: { value: 0 }, light: { value: 1 } },
    vertexShader: `
      attribute float wipe;
      uniform float cycle;
      varying float strength;
      void main() {
        float randomSeed = fract(sin(float(gl_VertexID) * 13.77) * 2748.3);
        float phase = fract(cycle);
        float since = min(fract(phase - wipe), fract(phase + wipe));
        float arrival = randomSeed * .91;
        strength = wipe < 0. ? .62 : smoothstep(arrival, arrival + .035, since);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
        gl_PointSize = (2.4 + randomSeed * 4.5) * strength;
      }
    `,
    fragmentShader: `
      uniform float light;
      varying float strength;
      void main() {
        vec2 p = (gl_PointCoord - .5) * vec2(2.4, 2.);
        float r = length(p);
        if (r > 1.) discard;
        float edge = smoothstep(.5, .92, r);
        float shine = 1. - smoothstep(.11, .38, length(p + vec2(.22, .43)));
        vec3 color = vec3(.015) + light * (shine + max(0., p.y) * edge * .86);
        gl_FragColor = vec4(color, strength * (.09 + edge * .21 + shine * .6));
        #include <colorspace_fragment>
      }
    `
  })
  glass.add(new T.Points(beads, material))
  return (time, sky) => {
    glass.visible = sky.rain && !sky.inside
    if (!glass.visible) return
    const cycle = time / 1.52
    material.uniforms.cycle.value = cycle
    material.uniforms.light.value = 1 - sky.night * 0.72
    for (const blade of blades) {
      blade.rotation.z = -start - sweep * (1 - Math.cos(cycle * Math.PI * 2)) / 2
    }
  }
}
