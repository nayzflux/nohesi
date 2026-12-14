// The city beyond the streets being driven is one coloured mesh per sector,
// with no textures. Seen across the river it stood next to detailed blocks
// as bare boxes and green gems. This gives it the same reading from afar:
// walls carry rows of windows, drawn by the material from the position of
// each pixel on its wall, and a tree is a few uneven masses of foliage.

// How far the windows of the city are lit, from 0 by day to 1 at night.
export const farLight = { value: 0 }

// The lit windows of a wall seen from afar. Close enough, every bay of 2.7 m
// and storey of 3.05 m shows its pane and a third of them are lit. Further
// out a pane is smaller than a pixel: summed up, the wall turned into one
// yellow sheet. Windows are gathered instead, two by two then four by four,
// and fewer of the groups are lit, so that the mass stays dark and pricked
// with lights, one in five of them a cold white. Past that only a trace is left.
const windows = `
  uniform float farLit;
  float farHash(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * .1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
  }
  // 'glass' is how much of the pixel is window pane, lit or not.
  vec3 farWindows(vec3 place, vec3 face, out float glass) {
    vec2 cell = vec2(dot(place.xz, normalize(vec2(-face.z, face.x) + 1e-5)) / 2.7, place.y / 3.05);
    float small = fwidth(cell.x) + fwidth(cell.y);
    vec2 at = fract(cell);
    glass = mix(.26, step(.25, at.x) * step(at.x, .75) * step(.28, at.y) * step(at.y, .8), 1. - smoothstep(.4, 1.1, small));
    float group = clamp(exp2(ceil(log2(max(small / .5, 1.)))), 1., 4.);
    vec2 wide = cell / group, spot = fract(wide), id = floor(wide) + group * 7.;
    float pane = step(.25, spot.x) * step(spot.x, .75) * step(.28, spot.y) * step(spot.y, .8);
    float lit = step(farHash(id), .34 / group);
    vec3 hue = mix(vec3(1., .78, .46), vec3(.86, .9, 1.), step(.8, farHash(id + 19.)));
    return farLit * mix(vec3(1., .8, .52) * .012, hue * pane * lit, 1. - smoothstep(.5, 1.2, small / group));
  }`

// For the furthest ring, where walls are not told from the rest: every
// upright face that is not foliage carries the same points of light.
export function farGlow(material) {
  material.onBeforeCompile = shader => {
    shader.uniforms.farLit = farLight
    shader.vertexShader = shader.vertexShader
      .replace('void main() {', 'varying vec3 vPlace;\nvoid main() {')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvPlace = (modelMatrix * vec4(position, 1.)).xyz;')
    shader.fragmentShader = shader.fragmentShader
      .replace('void main() {', 'varying vec3 vPlace;' + windows + '\nvoid main() {')
      .replace('#include <emissivemap_fragment>', `
        #include <emissivemap_fragment>
        vec3 farFace = normalize(cross(dFdx(vPlace), dFdy(vPlace)));
        if (abs(farFace.y) < .4 && diffuseColor.g < max(diffuseColor.r, diffuseColor.b) * 1.08) {
          float farGlass;
          totalEmissiveRadiance += farWindows(vPlace, farFace, farGlass) * 1.5;
        }`)
  }
}

// `material` shades meshes whose vertices carry a `wall` attribute: 1 on the
// walls of buildings, 0 on roofs, ground, roads and trees.
export function farFacade(material) {
  material.onBeforeCompile = shader => {
    shader.uniforms.farLit = farLight
    shader.vertexShader = shader.vertexShader
      .replace('void main() {', 'attribute float wall;\nvarying float vWall;\nvarying vec3 vPlace;\nvoid main() {')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvWall = wall;\nvPlace = (modelMatrix * vec4(position, 1.)).xyz;')
    shader.fragmentShader = shader.fragmentShader
      .replace('void main() {', 'varying float vWall;\nvarying vec3 vPlace;\nvec3 farLamp = vec3(0.);' + windows + '\nvoid main() {')
      .replace('#include <color_fragment>', `
        #include <color_fragment>
        if (vWall > .5) {
          vec3 face = normalize(cross(dFdx(vPlace), dFdy(vPlace)));
          if (abs(face.y) < .4) {
            float glass;
            farLamp = farWindows(vPlace, face, glass);
            diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.13, .17, .22), glass * .72);
          }
        }`)
      .replace('#include <emissivemap_fragment>', `
        #include <emissivemap_fragment>
        totalEmissiveRadiance += farLamp * 1.5;`)
  }
}

// A tree of the far city: a short trunk and two to four masses of foliage,
// each a lopsided pair of rings closed by a tip, lighter above than below.
// `out` is a mesh under construction with vertex(), triangle() and quad().
export function farTree(out, x, y, z, h, diameter, tint, seed) {
  let state = seed % 2147483646 + 1
  const random = () => (state = state * 16807 % 2147483647) / 2147483647
  const r = diameter * 0.5
  const broad = diameter / h > 0.66, slender = diameter / h < 0.4
  const masses = slender ? 2 : broad ? 4 : 3
  for (let m = 0; m < masses; m++) {
    const top = m === masses - 1
    const turn = seed + m * 2.4
    // The last mass crowns the tree; the others stand off the trunk around it.
    const reach = top ? r * 0.12 : r * (slender ? 0.2 : 0.42) * (0.75 + 0.5 * random())
    const cx = x + Math.cos(turn) * reach, cz = z + Math.sin(turn) * reach
    const width = r * (top ? (slender ? 0.8 : 0.62) : 0.6) * (0.85 + 0.3 * random())
    const foot = y + h * (top ? 0.5 : 0.3 + 0.2 * random())
    const tall = h * (top ? 0.5 : 0.36) * (0.9 + 0.25 * random())
    const apex = out.vertex(cx + (random() - 0.5) * width * 0.4, foot + tall, cz + (random() - 0.5) * width * 0.4, tint, 1)
    const under = out.vertex(cx, foot - tall * 0.08, cz, tint, 0.34)
    const lower = [], upper = []
    for (let i = 0; i < 5; i++) {
      const a = i * Math.PI * 0.4 + turn
      const w = width * (0.8 + 0.4 * random())
      lower.push(out.vertex(cx + Math.cos(a) * w, foot + tall * (0.24 + 0.1 * random()), cz + Math.sin(a) * w, tint, 0.5 + 0.12 * random()))
      upper.push(out.vertex(cx + Math.cos(a + 0.5) * w * 0.86, foot + tall * (0.6 + 0.12 * random()), cz + Math.sin(a + 0.5) * w * 0.86, tint, 0.8 + 0.14 * random()))
    }
    for (let i = 0; i < 5; i++) {
      const k = (i + 1) % 5
      out.triangle(lower[i], lower[k], under)
      out.quad(lower[i], upper[i], upper[k], lower[k])
      out.triangle(upper[i], apex, upper[k])
    }
  }
  for (const [a, b] of [[0.18, 0], [0, 0.18]]) out.quad(
    out.vertex(x - a, y - 1.6, z - b, 0x645345), out.vertex(x + a, y - 1.6, z + b, 0x645345),
    out.vertex(x + a * 0.7, y + h * 0.54, z + b * 0.7, 0x645345), out.vertex(x - a * 0.7, y + h * 0.54, z - b * 0.7, 0x645345))
}
