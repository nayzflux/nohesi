import * as T from 'three'
import { Pass, FullScreenQuad } from 'three/addons/postprocessing/Pass.js'

// Light that spills: the halo around anything brighter than the screen can
// show, and the shafts the sun throws between buildings and through trees.
// Both are worked out on small copies of the frame and handed to the last
// pass as textures, so they cost a fraction of a full-screen effect.
const vertex = `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = vec4(position.xy, 0., 1.);
  }`

// Halve the image. The first step keeps only what is brighter than the threshold.
const shrink = `
  uniform sampler2D map;
  uniform vec2 texel;
  uniform float threshold;
  varying vec2 vUv;
  vec3 take(vec2 uv) {
    // A glint of sun on glass is thousands of times too bright: cap it, or it floods the frame.
    vec3 c = min(texture2D(map, uv).rgb, vec3(4.5));
    if (threshold > 0.) c *= smoothstep(threshold, threshold * 1.7 + .12, max(c.r, max(c.g, c.b)));
    return c;
  }
  void main() {
    vec3 c = 4. * take(vUv) + take(vUv + texel) + take(vUv - texel) + take(vUv + texel * vec2(1., -1.)) + take(vUv + texel * vec2(-1., 1.));
    gl_FragColor = vec4(c / 8., 1.);
  }`

// Spread a smaller copy back over the larger one.
const grow = `
  uniform sampler2D map;
  uniform vec2 texel;
  varying vec2 vUv;
  void main() {
    vec2 h = texel * .5;
    vec3 c = texture2D(map, vUv + vec2(-2. * h.x, 0.)).rgb + texture2D(map, vUv + vec2(2. * h.x, 0.)).rgb
      + texture2D(map, vUv + vec2(0., 2. * h.y)).rgb + texture2D(map, vUv + vec2(0., -2. * h.y)).rgb
      + 2. * (texture2D(map, vUv + h).rgb + texture2D(map, vUv - h).rgb
      + texture2D(map, vUv + vec2(h.x, -h.y)).rgb + texture2D(map, vUv + vec2(-h.x, h.y)).rgb);
    gl_FragColor = vec4(c / 12., 1.);
  }`

// The open sky around the sun is the source of the shafts; everything else blocks them.
const source = `
  uniform sampler2D map, depthMap;
  uniform vec2 sun;
  uniform float aspect;
  varying vec2 vUv;
  void main() {
    float open = step(.99999, texture2D(depthMap, vUv).r);
    vec2 away = (vUv - sun) * vec2(aspect, 1.);
    vec3 c = min(texture2D(map, vUv).rgb, vec3(6.));
    gl_FragColor = vec4(c * open * exp(-dot(away, away) * 5.5), 1.);
  }`

// Each pass smears towards the sun over an eighth of the reach of the one before.
const smear = `
  uniform sampler2D map;
  uniform vec2 sun;
  uniform float reach;
  varying vec2 vUv;
  void main() {
    vec2 stride = (sun - vUv) * reach / 8.;
    vec3 c = vec3(0.);
    for (int i = 0; i < 8; i++) c += texture2D(map, vUv + stride * float(i)).rgb;
    gl_FragColor = vec4(c / 8., 1.);
  }`

const material = (fragmentShader, uniforms, blending = T.NoBlending) => new T.ShaderMaterial({
  vertexShader: vertex, fragmentShader, uniforms, blending, depthTest: false, depthWrite: false
})

export class GlowPass extends Pass {
  constructor(levels = 5) {
    super()
    this.needsSwap = false
    this.threshold = 1.1
    // Where the sun stands on the screen (0 to 1 each way) and how strongly it shines into the lens.
    this.sun = new T.Vector2(0.5, 0.5)
    this.shafts = 0
    const target = () => new T.WebGLRenderTarget(1, 1, { type: T.HalfFloatType, depthBuffer: false })
    this.levels = Array.from({ length: levels }, target)
    this.beams = [target(), target()]
    this.down = material(shrink, { map: { value: null }, texel: { value: new T.Vector2() }, threshold: { value: 0 } })
    this.up = material(grow, { map: { value: null }, texel: { value: new T.Vector2() } }, T.AdditiveBlending)
    this.mask = material(source, { map: { value: null }, depthMap: { value: null }, sun: { value: this.sun }, aspect: { value: 1 } })
    this.blur = material(smear, { map: { value: null }, sun: { value: this.sun }, reach: { value: 1 } })
    this.quad = new FullScreenQuad()
  }

  get bloom() { return this.levels[0].texture }
  get rays() { return this.beams[1].texture }

  setSize(width, height) {
    this.levels.forEach((level, i) => level.setSize(Math.max(1, width >> i + 1), Math.max(1, height >> i + 1)))
    for (const beam of this.beams) beam.setSize(Math.max(1, width >> 2), Math.max(1, height >> 2))
    this.mask.uniforms.aspect.value = width / height
  }

  draw(renderer, shader, target) {
    this.quad.material = shader
    renderer.setRenderTarget(target)
    this.quad.render(renderer)
  }

  render(renderer, writeBuffer, readBuffer) {
    const clearing = renderer.autoClear
    renderer.autoClear = false
    // Down the ladder, then back up, each step adding to the one above it.
    let from = readBuffer
    this.levels.forEach((level, i) => {
      const u = this.down.uniforms
      u.map.value = from.texture
      u.texel.value.set(1 / from.width, 1 / from.height)
      u.threshold.value = i ? 0 : this.threshold
      this.draw(renderer, this.down, level)
      from = level
    })
    for (let i = this.levels.length - 1; i > 0; i--) {
      const small = this.levels[i]
      this.up.uniforms.map.value = small.texture
      this.up.uniforms.texel.value.set(1 / small.width, 1 / small.height)
      this.draw(renderer, this.up, this.levels[i - 1])
    }
    if (this.shafts > 0) {
      this.mask.uniforms.map.value = readBuffer.texture
      this.mask.uniforms.depthMap.value = readBuffer.depthTexture
      this.draw(renderer, this.mask, this.beams[0])
      // Three smears of eight taps make five hundred and twelve samples along each shaft.
      ;[0.92, 0.92 / 8, 0.92 / 64].forEach((reach, i) => {
        this.blur.uniforms.map.value = this.beams[i % 2].texture
        this.blur.uniforms.reach.value = reach
        this.draw(renderer, this.blur, this.beams[(i + 1) % 2])
      })
    }
    renderer.setRenderTarget(null)
    renderer.autoClear = clearing
  }

  dispose() {
    for (const item of [...this.levels, ...this.beams]) item.dispose()
    for (const item of [this.down, this.up, this.mask, this.blur]) item.dispose()
    this.quad.dispose()
  }
}
