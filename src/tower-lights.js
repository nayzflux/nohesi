import * as T from 'three'
import { detailed } from './architecture.js'
import { airScale } from './live.js'

// The two towers of the Part-Dieu that are lit in colour at night. The crown
// of Incity, its last floors and its spire, shows the air quality forecast in
// the colours of the Atmo index. The pyramid of the Crayon is washed by rows
// of colour projectors that play one programme after another.
const towers = [
  { name: 'incity', x: 1355, z: -614, depth: 41, sloped: false },
  { name: 'pencil', x: 1560, z: -359, depth: 30, sloped: true }
]

// The part of a face above a height.
function above(points, base) {
  const kept = []
  for (let i = 0; i < points.length; i++) {
    const p = points[i], q = points[(i + 1) % points.length]
    if (p[1] >= base) kept.push(p)
    if (p[1] >= base !== q[1] >= base) {
      const t = (base - p[1]) / (q[1] - p[1])
      kept.push([p[0] + (q[0] - p[0]) * t, base, p[2] + (q[2] - p[2]) * t])
    }
  }
  return kept
}

// The lit skin of the top of a tower: the walls of its last metres, or its
// sloping roof, lifted just clear of the model. Each point also carries its
// place on the skin: metres along the face, metres above the foot of the lit
// part, and the side of the tower the face looks out from, as a share of a turn.
export function crown(model, depth, sloped) {
  const top = model.coords.reduce((most, p) => Math.max(most, p[1]), -Infinity), base = top - depth
  const faces = []
  let foot = top
  for (let i = 0; i < model.idx.length; i += 3) {
    const [a, b, c] = [0, 1, 2].map(k => model.coords[model.idx[i + k]])
    let nx = (b[1] - a[1]) * (c[2] - a[2]) - (b[2] - a[2]) * (c[1] - a[1])
    let ny = (b[2] - a[2]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[2] - a[2])
    let nz = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    const size = Math.hypot(nx, ny, nz)
    if (!(size > 1e-6)) continue
    nx /= size
    ny /= size
    nz /= size
    const steep = Math.abs(ny)
    // A roof that barely slopes is a terrace, not a face of the pyramid.
    if (sloped ? steep < 0.15 || steep > 0.9 : steep > 0.3) continue
    const cut = above([a, b, c], base)
    if (cut.length < 3) continue
    // A roof is lit from above. A wall is lit on both sides: the side turned
    // inwards stays hidden inside the tower.
    if (sloped && ny < 0) {
      nx = -nx
      ny = -ny
      nz = -nz
    }
    for (const p of cut) foot = Math.min(foot, p[1])
    faces.push({ cut, nx, ny, nz })
    if (!sloped) faces.push({ cut, nx: -nx, ny: -ny, nz: -nz })
  }
  const position = [], place = []
  for (const { cut, nx, ny, nz } of faces) {
    const flat = Math.hypot(nx, nz) || 1, tx = nz / flat, tz = -nx / flat
    const side = Math.atan2(nx, nz) / (2 * Math.PI) + 0.5
    for (let k = 1; k + 1 < cut.length; k++) {
      for (const p of [cut[0], cut[k], cut[k + 1]]) {
        position.push(p[0] + nx * 0.35, p[1] + ny * 0.35, p[2] + nz * 0.35)
        place.push((p[0] - model.x) * tx + (p[2] - model.z) * tz, p[1] - foot, side)
      }
    }
  }
  return { position, place, height: top - foot }
}

// The colour of the light for a class of the Atmo index. The diodes run at
// full power whatever the hue; only the darkest classes are kept dimmer, so
// that deep red still reads as worse than red.
export function airTint(level) {
  const color = new T.Color(airScale[Math.min(5, Math.max(0, Math.round(level)))].color)
  return color.multiplyScalar(1 / Math.max(color.r, color.g, color.b) ** 0.6)
}

const vertex = /* glsl */`
attribute vec3 place;
varying vec3 vPlace;
#include <fog_pars_vertex>
void main() {
  vPlace = place;
  vec4 mvPosition = modelViewMatrix * vec4(position, 1.);
  gl_Position = projectionMatrix * mvPosition;
  #include <fog_vertex>
}`

const head = /* glsl */`
uniform float time, power, height;
varying vec3 vPlace;
#include <common>
#include <fog_pars_fragment>
// Light carries through haze further than a wall does.
float through() {
  #ifdef USE_FOG
    #ifdef FOG_EXP2
      return mix(1., exp(-fogDensity * fogDensity * vFogDepth * vFogDepth), .8);
    #else
      return mix(1., 1. - smoothstep(fogNear, fogFar, vFogDepth), .8);
    #endif
  #else
    return 1.;
  #endif
}`

const tail = /* glsl */`
  gl_FragColor = vec4(light * power * through(), 1.);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`

// Incity: a line of diodes at every floor of the crown, in the colour of the air.
const incity = head + /* glsl */`
uniform vec3 tint;
uniform float level;
void main() {
  float floors = vPlace.y / 3.6;
  // From far away the lines merge into an even glow of the same strength.
  float wide = clamp(fwidth(floors) * 1.5, .14, .5);
  float line = (1. - smoothstep(wide * .45, wide, abs(fract(floors) - .5))) * (.14 / wide);
  // A swell climbs the crown, quicker as the air gets worse.
  float swell = .68 + .32 * sin(6.2832 * (vPlace.y / 16. - time * mix(.05, .45, level / 5.)));
  // Bad air makes the whole crown throb.
  float throb = 1. - smoothstep(2.5, 5., level) * .55 * (.5 + .5 * sin(time * (1.6 + level * .5)));
  vec3 light = tint * (.3 + 4.5 * line) * swell * throb;
` + tail

// The Crayon: one pool of light per projector, and five programmes in turn.
const pencil = head + /* glsl */`
const float shows = 5., lasts = 16.;
vec3 hue(float h, float s, float v) {
  vec3 k = abs(fract(h + vec3(0., 2. / 3., 1. / 3.)) * 6. - 3.) - 1.;
  return v * mix(vec3(1.), clamp(k, 0., 1.), s);
}
float chance(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}
vec3 show(float id, float rise, float side, float luck) {
  // A rainbow turning round the four faces.
  if (id < .5) return hue(side + rise * .35 - time * .07, .9, 1.);
  // Bands of one colour climbing to the tip.
  if (id < 1.5) return hue(.58 + .12 * sin(time * .11), .85, .2 + .8 * pow(.5 + .5 * sin(6.2832 * (rise * 2.5 - time * .35)), 2.));
  // The red and the blue of the city chasing each other round the pyramid.
  if (id < 2.5) return mix(vec3(1., .04, .06), vec3(.04, .16, 1.), smoothstep(.45, .55, abs(fract(side + rise * .25 - time * .09) * 2. - 1.)));
  // A warm glow where projectors flare white one by one.
  if (id < 3.5) return hue(.06 + .04 * luck, .9, .45) + vec3(1.1) * pow(.5 + .5 * sin(time * (1.3 + luck * 2.6) + luck * 40.), 20.);
  // A colour filling the pyramid from its base, a new one each time.
  float turn = time * .1;
  return hue(floor(turn) * .19 + .3, .88, .1 + .9 * smoothstep(0., .1, fract(turn) * 1.35 - rise));
}
void main() {
  vec2 grid = vec2(vPlace.x / 3., vPlace.y / 2.9);
  vec2 cell = floor(grid);
  float rise = (cell.y + .5) * 2.9 / height;
  float luck = chance(cell + vPlace.z * 17.);
  // The pool of each projector; from far away they blend into one wash.
  float pool = 1. - smoothstep(.12, .62, length(fract(grid) - .5));
  pool = mix(pool, .42, clamp(max(fwidth(grid.x), fwidth(grid.y)) * 1.6, 0., 1.));
  float turn = time / lasts, id = mod(floor(turn), shows);
  vec3 colour = mix(show(mod(id + shows - 1., shows), rise, vPlace.z, luck), show(id, rise, vPlace.z, luck), smoothstep(0., .14, fract(turn)));
  vec3 light = colour * (.35 + 1.5 * pool);
` + tail

// Adds the lights of both towers to the scene. They follow the street
// lighting: off by day, on at dusk.
export function towerLights(scene, models = detailed) {
  const shared = { time: { value: 0 }, power: { value: 0 } }
  const tint = { value: airTint(1) }, level = { value: 1 }
  const meshes = []
  let drawn = false
  for (const tower of towers) {
    // The tallest model standing there is the tower.
    const model = models.filter(m => Math.hypot(m.x - tower.x, m.z - tower.z) < 45)
      .map(m => ({ m, top: m.coords.reduce((most, p) => Math.max(most, p[1]), -Infinity) })).sort((a, b) => b.top - a.top)[0]?.m
    if (!model) continue
    const skin = crown(model, tower.depth, tower.sloped)
    if (!skin.position.length) continue
    const geometry = new T.BufferGeometry()
    geometry.setAttribute('position', new T.Float32BufferAttribute(skin.position, 3))
    geometry.setAttribute('place', new T.Float32BufferAttribute(skin.place, 3))
    const material = new T.ShaderMaterial({
      uniforms: { ...T.UniformsUtils.clone(T.UniformsLib.fog), ...shared, height: { value: skin.height }, tint, level },
      vertexShader: vertex, fragmentShader: tower.sloped ? pencil : incity,
      fog: true, transparent: true, depthWrite: false, blending: T.AdditiveBlending, side: T.DoubleSide,
      polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4
    })
    const mesh = new T.Mesh(geometry, material)
    mesh.name = 'lights-' + tower.name
    mesh.renderOrder = 6
    mesh.visible = false
    mesh.onBeforeRender = () => { drawn = true }
    scene.add(mesh)
    meshes.push(mesh)
  }
  return {
    // `seconds` runs the programmes, `night` is how far the street lighting
    // is on, `air` the class of the air quality forecast, from 0 to 5.
    update(seconds, night, air = 1) {
      drawn = false
      // A whole number of rounds of the programmes, to keep the clock short.
      shared.time.value = seconds % 1600
      shared.power.value = night
      if (level.value !== air) {
        level.value = air
        tint.value.copy(airTint(air))
      }
      for (const mesh of meshes) mesh.visible = night > 0.03
    },
    // Whether a lit tower was on screen in the last frame, and so still moving.
    lit: () => drawn
  }
}
