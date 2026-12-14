import * as T from 'three'

// The whole sky is one shader on a dome that follows the camera. The caller
// supplies the colours of the hour (horizon, mid sky, zenith, clouds), where
// the sun stands, how overcast it is and how far the night has come.
//
// The clouds are a real volume: a layer of heaps between two altitudes, marched
// along each line of sight and lit through their own thickness. The pipeline
// follows the one described by Lovis Odin's Cloud Lab (seeded masses, erosion
// by a tileable 3D noise, Beer-Lambert shadowing and forward scattering after
// Henyey and Greenstein, several scattering orders after Wrenninge), cut down
// to what a background needs. Marching every pixel of every frame would cost
// too much, and the sky changes slowly: the result is kept in a map of the
// whole upper hemisphere, redrawn one strip per frame.

// Small deterministic generator, so the same sky comes back on every visit.
function randomiser(seed) {
  return () => {
    seed = seed + 0x6d2b79f5 | 0
    let t = Math.imul(seed ^ seed >>> 15, 1 | seed)
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t
    return ((t ^ t >>> 14) >>> 0) / 4294967296
  }
}

// Tileable cellular noise: one point per cell, the value falls with the
// distance to the nearest. Summed over a few scales it gives rounded lumps.
function cellular(size, count, random) {
  const points = Float32Array.from({ length: count ** 3 * 3 }, random)
  const out = new Float32Array(size ** 3)
  let n = 0
  for (let z = 0; z < size; z++) {
    for (let y = 0; y < size; y++) {
      for (let x = 0; x < size; x++) {
        const px = (x + 0.5) / size * count, py = (y + 0.5) / size * count, pz = (z + 0.5) / size * count
        const cx = Math.floor(px), cy = Math.floor(py), cz = Math.floor(pz)
        let best = 9
        for (let k = cz - 1; k <= cz + 1; k++) {
          const slab = (k + count) % count * count
          for (let j = cy - 1; j <= cy + 1; j++) {
            const row = (slab + (j + count) % count) * count
            for (let i = cx - 1; i <= cx + 1; i++) {
              const at = 3 * (row + (i + count) % count)
              const dx = i + points[at] - px, dy = j + points[at + 1] - py, dz = k + points[at + 2] - pz
              const square = dx * dx + dy * dy + dz * dz
              if (square < best) best = square
            }
          }
        }
        out[n++] = 1 - Math.min(1, Math.sqrt(best))
      }
    }
  }
  return out
}

function blend(layers, weights) {
  const out = new Float32Array(layers[0].length)
  let low = Infinity, high = -Infinity
  for (let i = 0; i < out.length; i++) {
    for (let k = 0; k < layers.length; k++) out[i] += layers[k][i] * weights[k]
    low = Math.min(low, out[i])
    high = Math.max(high, out[i])
  }
  for (let i = 0; i < out.length; i++) out[i] = (out[i] - low) / (high - low)
  return out
}

// Red: the broad lumps that give a heap its shape. Green: the crumbs that eat its edges.
function noiseVolume() {
  const size = 32, random = randomiser(1869)
  const lumps = blend([2, 4, 8].map(count => cellular(size, count, random)), [0.56, 0.29, 0.15])
  const crumbs = blend([5, 10].map(count => cellular(size, count, random)), [0.62, 0.38])
  const data = new Uint8Array(size ** 3 * 2)
  for (let i = 0; i < lumps.length; i++) {
    data[2 * i] = lumps[i] * 255
    data[2 * i + 1] = crumbs[i] * 255
  }
  const texture = new T.Data3DTexture(data, size, size, size)
  texture.format = T.RGFormat
  texture.wrapS = texture.wrapT = texture.wrapR = T.RepeatWrapping
  texture.minFilter = texture.magFilter = T.LinearFilter
  texture.unpackAlignment = 1
  texture.needsUpdate = true
  return texture
}

// Tileable map of the weather over the region. Red: where the masses are.
// Green: how high each one climbs.
function weatherMap() {
  const size = 256, random = randomiser(4127)
  const field = periods => {
    const out = new Float32Array(size * size)
    periods.forEach((period, octave) => {
      const lattice = Float32Array.from({ length: period * period }, random)
      const weight = 0.5 ** octave
      for (let y = 0; y < size; y++) {
        for (let x = 0; x < size; x++) {
          const u = x / size * period, v = y / size * period
          const i = Math.floor(u), j = Math.floor(v)
          const fu = (u - i) ** 2 * (3 - 2 * (u - i)), fv = (v - j) ** 2 * (3 - 2 * (v - j))
          const a = lattice[j * period + i], b = lattice[j * period + (i + 1) % period]
          const c = lattice[(j + 1) % period * period + i], d = lattice[(j + 1) % period * period + (i + 1) % period]
          out[y * size + x] += weight * (a + (b - a) * fu + (c - a + (a - b - c + d) * fu) * fv)
        }
      }
    })
    return blend([out], [1])
  }
  const masses = field([4, 8, 16, 32, 64]), heights = field([3, 7, 15])
  const data = new Uint8Array(size * size * 2)
  for (let i = 0; i < masses.length; i++) {
    data[2 * i] = masses[i] * 255
    data[2 * i + 1] = heights[i] * 255
  }
  const texture = new T.DataTexture(data, size, size, T.RGFormat)
  texture.wrapS = texture.wrapT = T.RepeatWrapping
  texture.minFilter = texture.magFilter = T.LinearFilter
  texture.unpackAlignment = 1
  texture.needsUpdate = true
  return texture
}

const marching = `
  precision highp sampler3D;
  uniform sampler3D volume;
  uniform sampler2D weather;
  uniform vec3 lamp, lampColor, skyTop, skyLow, haze;
  uniform float cover, time, night, size, steps, dither, shift;

  const float earth = 6371000., base = 1500., pi = 3.14159265;

  float ceiling() { return mix(3100., 4300., cover); }

  // How much cloud there is at a point, from 0 to 1. The cheap form leaves out
  // the crumbling of the edges; shadows do not need it.
  float cloud(vec3 p, bool fine) {
    float h = (length(p + vec3(0., earth, 0.)) - earth - base) / (ceiling() - base);
    if (h <= 0. || h >= 1.) return 0.;
    vec2 drift = time * vec2(.00021, .00007);
    vec2 w = texture2D(weather, p.xz / 31000. + drift).rg;
    float limit = mix(.57, .17, cover);
    float amount = smoothstep(limit, limit + .26, w.r);
    if (amount <= 0.) return 0.;
    // Flat underneath, rounded on top, and each mass with its own height.
    float crown = mix(.42, 1., w.g * w.g) * mix(.8, 1., cover);
    float fill = amount * smoothstep(0., .07, h) * (1. - smoothstep(crown * .45, crown, h));
    float lumps = texture(volume, p / 3470. + vec3(drift.x * 9., time * .0005, drift.y * 9.)).r;
    float d = clamp((lumps - (1. - fill)) / max(fill, .001), 0., 1.);
    if (fine && d > 0.) {
      // Air drawn into the edges: the crumbs rise and slide against the wind.
      float crumbs = texture(volume, p / 1000. + time * vec3(.0022, -.0036, .0015)).g;
      d = clamp(d - crumbs * .42 * (1. - d), 0., 1.);
    }
    return d;
  }

  float phase(float c, float g) {
    return (1. - g * g) / pow(1. + g * g - 2. * g * c, 1.5);
  }

  void main() {
    // The map holds the upper hemisphere, flattened so that the horizon is the unit circle.
    vec2 q = gl_FragCoord.xy / size * 2. - 1.;
    float r2 = dot(q, q);
    if (r2 > 1.03) { gl_FragColor = vec4(0.); return; }
    float y = (1. - r2) / (1. + r2);
    vec3 d = normalize(vec3(q.x * (1. + y), max(y, .002), q.y * (1. + y)));

    // Where the line of sight enters and leaves the layer, on a round Earth.
    float lift = earth * d.y;
    float near = -lift + sqrt(lift * lift + 2. * earth * base + base * base);
    float top = ceiling();
    float far = -lift + sqrt(lift * lift + 2. * earth * top + top * top);
    // Low on the horizon the layer is tens of kilometres deep: the haze hides
    // the far part, so the samples are kept for the near one.
    far = min(far, near + mix(22000., 12000., cover));
    float step = (far - near) / steps;
    float sigma = mix(.0105, .016, cover);
    float toward = dot(d, lamp);
    // Start each ray at its own depth, so the steps do not show as layers.
    float grain = mix(.5, fract(shift + 52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))), dither);

    vec3 light = vec3(0.);
    float clear = 1., reach = 0.;
    for (float i = 0.; i < steps; i++) {
      float t = near + (i + grain) * step;
      vec3 p = d * t;
      float density = cloud(p, dither > .5);
      if (density <= 0.) continue;
      // Thickness of cloud between this point and the lamp.
      float tau = 0.;
      tau += cloud(p + lamp * 70., false) * 110.;
      tau += cloud(p + lamp * 220., false) * 210.;
      tau += cloud(p + lamp * 520., false) * 420.;
      tau += cloud(p + lamp * 1150., false) * 800.;
      tau *= sigma;
      // Light scattered once keeps its direction and dies quickly in the
      // cloud; each further order spreads wider and reaches deeper.
      float energy = 0., weight = 1., depth = 1., lobe = .74;
      for (int order = 0; order < 3; order++) {
        energy += weight * exp(-tau * depth) * min(phase(toward, lobe), 2.3);
        weight *= .52;
        depth *= .36;
        lobe *= .45;
      }
      float h = clamp((length(p + vec3(0., earth, 0.)) - earth - base) / (top - base), 0., 1.);
      // Light from the sky above and from the ground haze below; a city glows under its night clouds.
      vec3 ambient = mix(skyLow * .5, skyTop * .72 + skyLow * .2, h) * (1. - .5 * density * (1. - h)) * (1. - .22 * cover);
      ambient += vec3(.07, .05, .036) * .42 * night * (1. - h) * (1. - h);
      vec3 lit = lampColor * energy * .58 + ambient;
      float through = exp(-density * sigma * step);
      light += clear * (1. - through) * lit;
      reach += clear * (1. - through) * t;
      clear *= through;
      if (clear < .015) break;
    }
    float alpha = 1. - clear;
    // Distant clouds sink into the haze of the horizon.
    float fog = 1. - exp(-reach / max(alpha, .0001) / mix(40000., 24000., cover));
    light = mix(light, haze * alpha, fog);
    float edge = smoothstep(.0, .035, y);
    gl_FragColor = vec4(light, alpha) * edge;
  }
`

const fragment = `
  varying vec3 direction;
  uniform vec3 sun, zenith, mid, low, cloudTint;
  uniform float glow, night, cover, time;
  uniform sampler2D clouds;
  uniform float texel;

  // Hashes without sin(): they stay random for large arguments, where
  // sin-based ones fall into rows on some graphics cards.
  float hash(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * .1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
  }
  vec3 hash3(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * vec3(.1031, .1030, .0973));
    q += dot(q, q.yxz + 33.33);
    return fract((q.xxy + q.yzz) * q.zyx);
  }
  float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3. - 2. * f);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x),
               mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
  }
  const mat2 turn = mat2(.8, .6, -.6, .8);
  float wisps(vec2 p) {
    float sum = 0., weight = .5;
    for (int i = 0; i < 4; i++) {
      sum += weight * noise(p);
      p = turn * p * 2.3 + 5.1;
      weight *= .5;
    }
    return sum;
  }

  // One face of a cube around the viewer, cut into cells with at most one
  // star each. The star sits anywhere inside its cell, so no two line up.
  vec3 starLayer(vec2 face, float seed, float cells, float share, float size) {
    vec2 grid = face * cells;
    vec2 cell = floor(grid);
    vec3 rnd = hash3(cell + seed);
    if (rnd.z > share) return vec3(0.);
    vec3 more = hash3(cell + seed + 71.3);
    // Never thinner than a pixel, or the star would flicker as the view turns.
    float wide = max(size, min(.3, .9 * length(fwidth(grid))));
    vec2 place = .5 + (rnd.xy - .5) * (1. - 2.2 * wide);
    float core = 1. - smoothstep(0., wide, length(grid - cell - place));
    // A few bright stars, many faint ones.
    float bright = (.16 + .84 * more.x * more.x * more.x) * size * size / (wide * wide);
    float twinkle = .82 + .18 * sin(time * (1.6 + 3.4 * more.y) + more.z * 6.283);
    vec3 tint = mix(vec3(1., .86, .7), vec3(.72, .84, 1.), more.y);
    return tint * core * core * bright * twinkle;
  }
  vec3 stars(vec3 d) {
    vec3 a = abs(d);
    vec2 face;
    float seed;
    if (a.y >= a.x && a.y >= a.z) { face = d.xz / a.y; seed = d.y > 0. ? 0. : 400.; }
    else if (a.x >= a.z) { face = d.zy / a.x; seed = d.x > 0. ? 800. : 1200.; }
    else { face = d.xy / a.z; seed = d.z > 0. ? 1600. : 2000.; }
    // Cells of even size on the sphere, not squeezed towards the cube corners.
    face = atan(face) * 1.2732;
    return starLayer(face, seed, 24., .42, .1) + .5 * starLayer(face, seed + 37., 66., .3, .15);
  }

  void main() {
    vec3 d = normalize(direction);
    float up = max(0., d.y);
    vec3 sunDir = normalize(sun);
    float toward = max(0., dot(d, sunDir));
    float distanceSun = length(d - sunDir);
    float dusk = max(0., 1. - abs(sunDir.y - .06) / .3) * (1. - night * .6);
    float clear = 1. - cover;

    // Air: pale at the horizon, deeper overhead, a touch darker below the skyline.
    vec3 c = mix(low, mid, pow(smoothstep(0., .4, up), .8));
    c = mix(c, zenith, smoothstep(.28, .96, up));
    c = mix(c, low * .8, smoothstep(0., -.3, d.y));
    // Low sun: a warm band along the horizon on its side, the pink belt and
    // the blue shadow of the Earth on the other.
    c += vec3(1., .5, .2) * .5 * glow * dusk * exp(-up * 7.5) * toward * toward;
    float away = max(0., -dot(normalize(d.xz + 1e-4), normalize(sunDir.xz + 1e-4)));
    float belt = dusk * clear * away * away * (1. - night);
    c = mix(c, vec3(.86, .56, .62), belt * .42 * exp(-pow((up - .15) / .075, 2.)));
    c = mix(c, c * vec3(.66, .74, .92), belt * .5 * exp(-up * 22.));
    // The glow of the city under a night sky.
    c += vec3(.17, .13, .1) * night * exp(-abs(d.y) * 9.) * .13;

    // Night: stars, the pale band of the Milky Way, the moon.
    vec3 moonDir = -sunDir;
    float moon = length(d - moonDir);
    vec3 heaven = vec3(0.);
    if (night > .01 && d.y > -.05) {
      float seen = night * night * smoothstep(.015, .26, d.y);
      float milky = exp(-pow(dot(d, normalize(vec3(.42, .55, -.72))) * 3.6, 2.));
      float dust = milky * wisps(d.xz * 5. + d.y * 3.);
      heaven += vec3(.5, .56, .78) * dust * dust * .34 * seen;
      heaven += stars(d) * seen * (1. + 1.6 * dust);
      heaven *= 1. - .85 * exp(-moon * 7.);
    }
    vec3 east = normalize(cross(moonDir, vec3(0., 1., 0.)));
    vec2 onMoon = vec2(dot(d, east), dot(d, cross(east, moonDir))) * 22.;
    float seas = .78 + .22 * smoothstep(.35, .7, noise(onMoon * 2.3 + 3.) * .6 + noise(onMoon * 5.1) * .4);
    float disc = 1. - smoothstep(.044, .049, moon);
    heaven += vec3(.8, .86, 1.) * night * (disc * seas + .2 * exp(-moon * 11.) + .018 * exp(-moon * 3.2));

    // A veil of ice streaks far above the heaps.
    vec2 wind = time * vec2(.006, .002);
    float veil = smoothstep(.5, .86, wisps(turn * d.xz / (up + .3) * vec2(.7, 3.1) + wind * .6 + 21.)) * smoothstep(.04, .3, d.y);
    c = mix(c, mix(cloudTint, vec3(1., .78, .62), .5 * dusk), veil * .3 * clear * (1. - .7 * night));
    c += heaven * (1. - .6 * veil);

    // Sun: wide and tight halos, then the disc.
    c += vec3(1., .49, .12) * .47 * glow * exp(-distanceSun * 4.);
    c += vec3(1., .8, .48) * .5 * glow * exp(-distanceSun * 14.);
    vec3 face = mix(vec3(1., .62, .3), vec3(1., 1., .86), smoothstep(-.02, .3, sunDir.y));
    // Far brighter than the screen can show: the film curve and the halo take it from there.
    c = mix(c, face * 3.2, (1. - smoothstep(.031, .036, distanceSun)) * step(-.03, sunDir.y) * clear);

    // The marched clouds hide what lies behind them and add their own light.
    // Four taps between the texels of the map average out the dither of the march.
    vec4 heap = vec4(0.);
    if (d.y > 0.) {
      vec2 at = d.xz / (1. + d.y) * .5 + .5;
      vec3 o = vec3(texel * .5, -texel * .5, 0.);
      heap = .25 * (texture2D(clouds, at + o.xx) + texture2D(clouds, at + o.xy) + texture2D(clouds, at + o.yx) + texture2D(clouds, at + o.yy));
    }
    c = c * (1. - heap.a) + heap.rgb;

    gl_FragColor = vec4(c, 1.);
    #include <colorspace_fragment>
  }
`

// Keeps the map of the marched clouds up to date. One strip per frame is
// enough while the hour drifts; a jump of hour or weather redraws it at once.
// Every pass starts its rays at other depths and is averaged with what the
// map already holds, which adds up to a much finer march than any single one.
function cloudMap(uniforms) {
  const stage = new T.Scene()
  const lens = new T.Camera()
  const strips = 24
  let target, material, column = 0, round = 0, cover, seen, full, first
  const lamp = new T.Vector3(), before = new T.Vector3(), tint = new T.Color()

  function prepare(renderer) {
    const gl = renderer.getContext()
    const info = gl.getExtension('WEBGL_debug_renderer_info')
    // A software renderer gets a smaller map and a shorter march, without the
    // dither and the crumbled edges that so few samples cannot resolve.
    const slow = /swiftshader|llvmpipe|software/i.test(info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : '')
    const size = slow ? 512 : 1408
    full = slow ? 16 : 30
    first = slow ? 1 : 4
    target = new T.WebGLRenderTarget(size, size, { type: T.HalfFloatType, depthBuffer: false })
    target.scissorTest = true
    material = new T.ShaderMaterial({
      depthTest: false, depthWrite: false,
      blending: T.CustomBlending, blendSrc: T.ConstantAlphaFactor, blendDst: T.OneMinusConstantAlphaFactor,
      uniforms: {
        shift: { value: 0 },
        volume: { value: noiseVolume() }, weather: { value: weatherMap() }, size: { value: size }, steps: { value: full }, dither: { value: slow ? 0 : 1 },
        lamp: { value: lamp }, lampColor: { value: new T.Color() }, skyTop: { value: new T.Color() },
        skyLow: { value: new T.Color() }, haze: { value: new T.Color() }, cover: { value: 0 }, time: { value: 0 }, night: { value: 0 }
      },
      vertexShader: 'void main() { gl_Position = vec4(position.xy, 0., 1.); }',
      fragmentShader: marching
    })
    const triangle = new T.BufferGeometry()
    triangle.setAttribute('position', new T.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3))
    const sheet = new T.Mesh(triangle, material)
    sheet.frustumCulled = false
    stage.add(sheet)
    uniforms.clouds.value = target.texture
    uniforms.texel.value = 1 / size
  }

  return renderer => {
    if (!target) prepare(renderer)
    const u = material.uniforms
    lamp.copy(uniforms.sun.value).normalize()
    // Under the moon the clouds are lit from the other side of the sky.
    if (lamp.y < -0.06) lamp.negate()
    const jump = cover !== uniforms.cover.value || lamp.distanceTo(before) > 0.04
    if (!jump && seen === uniforms.time.value) return
    seen = uniforms.time.value
    u.cover.value = uniforms.cover.value
    u.time.value = uniforms.time.value
    u.night.value = uniforms.night.value
    // Moonlight is weak but not nothing: it still picks out the tops.
    u.lampColor.value.copy(uniforms.cloudTint.value).multiplyScalar(1.12).add(tint.setRGB(0.035, 0.045, 0.075).multiplyScalar(uniforms.night.value))
    u.skyTop.value.copy(uniforms.zenith.value).lerp(uniforms.mid.value, 0.5)
    u.skyLow.value.copy(uniforms.low.value)
    u.haze.value.copy(uniforms.low.value)
    const size = target.width
    // How many passes to draw now, and how much each counts against the map.
    let passes = 1, share = 0.3
    if (jump) {
      // The whole map at once: averaged over a few passes the first time, then
      // as a quick sketch that the following strips refine, so dragging the hour stays fluid.
      passes = cover === undefined ? first : 1
      share = 1
      u.steps.value = cover === undefined ? full : full / 2
      cover = uniforms.cover.value
      before.copy(lamp)
      column = 0
      target.scissor.set(0, 0, size, size)
    } else {
      u.steps.value = full
      // Follow the lamp a strip at a time; the next jump is measured from here.
      const width = Math.ceil(size / strips)
      target.scissor.set(column * width, 0, width, size)
      column = (column + 1) % strips
      if (!column) {
        before.copy(lamp)
        round++
      }
    }
    const current = renderer.getRenderTarget(), clearing = renderer.autoClear, shadows = renderer.shadowMap.autoUpdate
    renderer.autoClear = false
    renderer.shadowMap.autoUpdate = false
    renderer.setRenderTarget(target)
    for (let i = 0; i < passes; i++) {
      u.shift.value = (round + i) * 0.618034 % 1
      material.blendAlpha = jump ? 1 / (i + 1) : share
      renderer.render(stage, lens)
    }
    round += passes - 1
    renderer.setRenderTarget(current)
    renderer.autoClear = clearing
    renderer.shadowMap.autoUpdate = shadows
  }
}

export function sky(scene) {
  const material = new T.ShaderMaterial({
    side: T.BackSide,
    depthWrite: false,
    uniforms: {
      time: { value: 0 },
      cover: { value: 0 },
      sun: { value: new T.Vector3(0.35, 0.163, -0.92).normalize() },
      zenith: { value: new T.Color() }, mid: { value: new T.Color() }, low: { value: new T.Color() },
      cloudTint: { value: new T.Color() }, glow: { value: 1 }, night: { value: 0 }, clouds: { value: null }, texel: { value: 0 }
    },
    vertexShader: `
      varying vec3 direction;
      void main() {
        direction = position;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
      }
    `,
    fragmentShader: fragment
  })
  const dome = new T.Mesh(new T.SphereGeometry(2050, 32, 24), material)
  dome.renderOrder = -10
  dome.onBeforeRender = cloudMap(material.uniforms)
  scene.add(dome)
  return dome
}
