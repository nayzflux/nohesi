import * as T from 'three'

// The last pass over the frame, where the light is finished from what the
// picture and its depth already hold:
// - reflections on water and wet asphalt (the opaque scene keeps a surface tag
//   in alpha; only those two launch rays, into the same resolved frame);
// - the shadows of the district, from the two wide maps of shadows.js. A sunlit
//   surface shows sky light plus sunlight; in shadow only the sky light is
//   left, so the pixel is scaled by that ratio, colour by colour;
// - shade in corners and under things, close and wide;
// - the light of the lamps, traffic lights and headlights listed by lights.js,
//   added the same way: the pixel holds its colour under the ambient light, so
//   each lamp scales it by its own light over that ambient light;
// - the halo and the sun shafts prepared by glow.js, haze towards the sun;
// - exposure and a film-like curve from the bright scene to the screen.
export const optics = {
  uniforms: {
    tDiffuse: { value: null },
    depthMap: { value: null },
    lens: { value: new T.Vector2() },
    clips: { value: new T.Vector2() },
    up: { value: new T.Vector3() },
    horizon: { value: new T.Color() },
    dark: { value: 0 },
    amount: { value: 0 },
    shade: { value: 0.2 },
    bloomMap: { value: null },
    raysMap: { value: null },
    rays: { value: 0 },
    // The wide shadow maps and their matrices are supplied by shadows.js.
    farNear: { value: null },
    farWide: { value: null },
    toNear: { value: new T.Matrix4() },
    toWide: { value: new T.Matrix4() },
    farTexel: { value: new T.Vector2(0.15, 0.5) },
    farGrid: { value: new T.Vector2(1 / 2048, 1 / 1700) },
    toSun: { value: new T.Matrix4() },
    shadows: { value: 0 },
    sunView: { value: new T.Vector3(0, 1, 0) },
    sunLight: { value: new T.Color() },
    skyLight: { value: new T.Color() },
    groundLight: { value: new T.Color() },
    haze: { value: 0.001 },
    exposure: { value: 1 },
    // The nearest lights of the city, supplied by lights.js.
    lightAt: { value: [] },
    lightHue: { value: [] },
    lightAim: { value: [] },
    lightCount: { value: 0 }
  },
  vertexShader: `
    varying vec2 vUv;
    void main() {
      vUv = uv;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
    }`,
  fragmentShader: `
    #include <packing>
    uniform sampler2D tDiffuse, depthMap, bloomMap, raysMap, farNear, farWide;
    uniform mat4 toNear, toWide, toSun;
    uniform vec2 clips, lens, farTexel, farGrid;
    uniform vec3 up, horizon, sunView, sunLight, skyLight, groundLight;
    uniform float amount, shade, dark, rays, shadows, haze, exposure;
    uniform vec4 lightAt[40], lightHue[40];
    uniform vec3 lightAim[40];
    uniform int lightCount;
    varying vec2 vUv;

    float depthAt(vec2 uv) {
      float d = textureLod(depthMap, uv, 0.).r;
      return clips.x * clips.y / mix(clips.y, clips.x, d);
    }

    vec3 viewAt(vec2 uv) {
      return vec3((2. * uv - 1.) / lens, -1.) * depthAt(uv);
    }

    // The surface under a pixel, from its neighbours in depth. Of each pair
    // the closer one in depth is on the same face.
    vec3 normalAt(vec3 p) {
      vec2 px = 1. / vec2(textureSize(depthMap, 0));
      vec3 r = viewAt(vUv + vec2(px.x, 0.)) - p, l = p - viewAt(vUv - vec2(px.x, 0.));
      vec3 u = viewAt(vUv + vec2(0., px.y)) - p, d = p - viewAt(vUv - vec2(0., px.y));
      return normalize(cross(abs(r.z) < abs(l.z) ? r : l, abs(u.z) < abs(d.z) ? u : d));
    }

    float spin() {
      return fract(52.982 * fract(dot(gl_FragCoord.xy, vec2(.06711, .005837))));
    }

    // Opposite samples cancel on a sloping plane. Ignore far-away silhouettes.
    // A close ring finds the seams and the wheels on the road; a wide one the
    // foot of walls, the space under trees and between parked cars.
    float contact(float z) {
      if (z > 170.) return 1.;
      float start = spin() * 3.14;
      vec2 axis = vec2(cos(start), sin(start));
      float close = 0., wide = 0.;
      for (int i = 0; i < 12; i++) {
        bool far = i > 6;
        float radius = far ? .7 + .62 * float(i - 7) : .045 + .017 * float(i * i);
        vec2 delta = axis * lens * .5 * radius / z;
        float a = (z - depthAt(vUv + delta)) / radius;
        float b = (z - depthAt(vUv - delta)) / radius;
        float valley = clamp(atan(a) + atan(b) - .08, 0., 1.) * (1. - smoothstep(2., 6., max(abs(a), abs(b))));
        if (far) wide += valley;
        else close += valley;
        axis = mat2(.362, .932, -.932, .362) * axis;
      }
      return (1. - close * .094 * (1. - smoothstep(35., 90., z))) * (1. - wide * .1 * (1. - smoothstep(70., 170., z)));
    }

    // Share of the sun that reaches a point, read in one wide map: five taps
    // around it, turned from pixel to pixel. 'inside' fades out at the rim of the map.
    float sunlit(sampler2D map, mat4 into, vec3 p, vec3 n, float texel, float facing, out float inside) {
      // Step off the surface before looking, further when the light grazes it.
      vec3 s = (into * vec4(p + n * texel * (1.3 + 2.4 * (1. - facing)), 1.)).xyz;
      float rim = min(min(s.x, 1. - s.x), min(s.y, 1. - s.y));
      inside = smoothstep(0., .05, rim) * step(s.z, 1.);
      if (inside <= 0.) return 1.;
      float limit = s.z - (texel * 1.4 + .1) * farGrid.y;
      float angle = spin() * 6.283;
      vec2 turn = vec2(cos(angle), sin(angle)) * 1.25 * farGrid.x;
      float light = step(limit, unpackRGBAToDepth(texture2D(map, s.xy)));
      light += step(limit, unpackRGBAToDepth(texture2D(map, s.xy + turn)));
      light += step(limit, unpackRGBAToDepth(texture2D(map, s.xy - turn)));
      light += step(limit, unpackRGBAToDepth(texture2D(map, s.xy + turn.yx * vec2(-1., 1.))));
      light += step(limit, unpackRGBAToDepth(texture2D(map, s.xy - turn.yx * vec2(-1., 1.))));
      return light / 5.;
    }

    // Light arriving from the lamps around, each fading to nothing at its
    // reach and, for a beam, outside its cone.
    vec3 lamplight(vec3 p, vec3 n) {
      vec3 sum = vec3(0.);
      for (int i = 0; i < 40; i++) {
        if (i >= lightCount) break;
        vec3 to = lightAt[i].xyz - p;
        float d2 = dot(to, to), reach = lightAt[i].w;
        if (d2 > reach * reach) continue;
        vec3 l = to * inversesqrt(max(d2, .0001));
        float window = 1. - d2 / (reach * reach);
        float cone = lightHue[i].a < -.5 ? 1. : smoothstep(lightHue[i].a, lightHue[i].a + .28, dot(-l, lightAim[i]));
        // Half of the light wraps round: a wall beside a lamp is not left black,
        // and paving that is not quite flat does not break into facets.
        sum += lightHue[i].rgb * window * window / (1. + d2 * .016) * cone * max(dot(n, l) * .55 + .45, 0.);
      }
      return sum;
    }

    // Light caught by the air under a lamp or in front of a headlight, on its
    // way to the eye: what makes the cone of a street lamp visible. It stops
    // at the first surface, so a wall or a tree cuts it. The glow of a lamp
    // falls with the square of the distance, which has an exact sum along a
    // line of sight; the beam's cone is applied over eight stretches of that
    // line, the shortest where it passes closest to the bulb, so the cone is
    // brightest at the bulb and opens from it.
    vec3 airlight(vec3 dir, float far) {
      vec3 sum = vec3(0.);
      for (int i = 0; i < 40; i++) {
        if (i >= lightCount) break;
        float spread = lightHue[i].a;
        // Beams and lanterns show in the air; tail lights and the like do not.
        bool lantern = spread < -1.5;
        if (spread < -.5 && !lantern) continue;
        vec3 o = lightAt[i].xyz;
        float reach = lightAt[i].w * (lantern ? .24 : spread > .5 ? .5 : .42);
        float mid = dot(o, dir);
        vec3 off = dir * mid - o;
        float h2 = dot(off, off);
        if (h2 > reach * reach) continue;
        float span = sqrt(reach * reach - h2);
        float lo = max(mid - span, 0.), hi = min(mid + span, far);
        if (hi <= lo) continue;
        // The bright heart of the beam is narrower than the light it throws on the ground.
        float inner = spread > .5 ? .9 : .6;
        float root = sqrt(h2 + .3), part = 0., a = lo;
        for (int j = 1; j <= 8; j++) {
          float w = float(j) * .25 - 1.;
          float b = clamp(mid + span * w * abs(w), lo, hi);
          if (b > a) {
            vec3 s = dir * (.5 * (a + b)) - o;
            float d2 = dot(s, s);
            float cone = lantern ? .5 : smoothstep(inner, inner + .22, dot(s * inversesqrt(d2 + .0001), lightAim[i]));
            float window = max(1. - d2 / (reach * reach), 0.);
            part += cone * window * window * (atan((b - mid) / root) - atan((a - mid) / root)) / root;
            a = b;
          }
        }
        sum += lightHue[i].rgb * part;
      }
      return sum;
    }

    // What is left of the pixel when the sun does not reach it.
    vec3 shadowed(vec3 p, vec3 n, float z) {
      float facing = max(dot(n, sunView), 0.);
      if (facing <= 0.) return vec3(1.);
      float inNear, inWide;
      float light = sunlit(farNear, toNear, p, n, farTexel.x, facing, inNear);
      if (inNear < 1.) light = mix(mix(1., sunlit(farWide, toWide, p, n, farTexel.y, facing, inWide), inWide), light, inNear);
      // Around the car the scene's own shadow map has already done the work.
      vec3 own = (toSun * vec4(p, 1.)).xyz;
      float covered = smoothstep(0., .035, min(min(own.x, 1. - own.x), min(own.y, 1. - own.y))) * step(own.z, 1.);
      // Fog hides distant shadows as it hides everything else.
      float shadow = (1. - light) * (1. - covered) * shadows * exp(-haze * haze * z * z);
      vec3 ambient = mix(groundLight, skyLight, .5 + .5 * dot(n, up));
      return mix(vec3(1.), ambient / max(ambient + sunLight * facing, vec3(.0001)), shadow);
    }

    vec3 reflection(vec3 p, float distortion, bool river) {
      vec3 ray = reflect(normalize(p), up);
      vec3 sky = horizon * (river ? .48 : .22);
      float stepSize = max(.13, -p.z * .035);
      float travel = stepSize;
      for (int i = 0; i < 20; i++) {
        vec3 q = p + travel * ray;
        vec2 uv = .5 - .5 * lens * q.xy / q.z;
        uv.y += distortion * min(1., travel * .12);
        if (uv.y > 1. || uv.x < 0. || uv.x > 1.) break;
        float gap = -q.z - depthAt(uv);
        if (gap > 0. && gap < 1.4 * stepSize + .22) {
          vec4 hit = textureLod(tDiffuse, uv, 0.);
          if (hit.a > .91) {
            // Refine the first crossing to avoid bands on long wet roads.
            float lower = travel - stepSize;
            float upper = travel;
            for (int j = 0; j < 4; j++) {
              float mid = (lower + upper) * .5;
              vec3 point = p + mid * ray;
              vec2 testUv = .5 - .5 * lens * point.xy / point.z;
              testUv.y += distortion * min(1., mid * .12);
              if (-point.z > depthAt(testUv)) {
                upper = mid;
                uv = testUv;
              } else {
                lower = mid;
              }
            }
            hit = textureLod(tDiffuse, uv, 0.);
            vec3 soft = textureLod(tDiffuse, uv, river ? 2. : 1.85).rgb;
            float edge = smoothstep(0., .09, min(min(uv.x, 1. - uv.x), 1. - uv.y));
            return mix(sky, mix(soft, hit.rgb, .16), edge);
          }
        }
        stepSize *= 1.22;
        travel += stepSize;
      }
      return sky;
    }

    // Fitted film response (after Narkowicz): a toe that keeps the shadows
    // deep, a long shoulder that keeps colour in what is very bright.
    vec3 film(vec3 x) {
      return clamp(x * (2.51 * x + .03) / (x * (2.43 * x + .59) + .14), 0., 1.);
    }

    void main() {
      vec2 d = vUv - .5;
      float r = length(d);
      vec4 source = textureLod(tDiffuse, vUv, 0.);
      float z = depthAt(vUv);
      vec3 c = source.rgb;
      bool solid = z < clips.y * .97;
      vec3 place = vec3(2. * d / lens, -1.) * z;
      if (solid && (shadows > 0. || lightCount > 0)) {
        vec3 n = normalAt(place);
        if (shadows > 0.) c *= shadowed(place, n, z);
        if (lightCount > 0) {
          vec3 base = mix(groundLight, skyLight, .5 + .5 * dot(n, up)) + sunLight * max(dot(n, sunView), 0.);
          // Many lamps close together add up; the sum is eased so that pale paving does not burn out.
          vec3 gain = lamplight(place, n) / max(base, vec3(.04));
          c *= 1. + gain / (1. + .09 * gain);
        }
      }
      if (source.a < .76 && z < 210.) {
        bool river = source.a < .25;
        vec3 position = vec3(2. * d / lens, -1.) * z;
        float facing = abs(dot(normalize(position), up));
        float textureNoise = fract(sin(dot(floor(gl_FragCoord.xy * vec2(.32, 1.)), vec2(15.7, 37.1))) * 1337.);
        float distortion = (textureNoise - .5) * (river ? .024 : .0065);
        float gloss = (river ? .32 : .85 - source.a) * (1. - .83 * facing);
        c = mix(c, reflection(position, distortion, river), gloss * (1. - smoothstep(100., 210., z)));
      }
      if (amount > .005) {
        // Stretch the verges around the road ahead. Keep the centre,
        // the player's car and distant traffic legible at full speed.
        vec2 flow = vUv - vec2(.5, .56);
        float edge = length(flow * vec2(1., .52));
        float pull = amount * smoothstep(.18, .62, edge) * .105;
        vec2 stepUv = flow * pull / 7.;
        float pixels = length(stepUv * vec2(textureSize(tDiffuse, 0)));
        float lod = clamp(log2(max(1., pixels)), 0., 2.);
        vec3 blur = vec3(0.);
        for (int i = 1; i < 8; i++) {
          blur += textureLod(tDiffuse, vUv - stepUv * float(i), lod).rgb;
        }
        c = mix(c, blur / 7., min(.84, pull * 50.));
      }
      c *= contact(z);
      if (solid) {
        // Air between the eye and the scene: cooler with distance, glowing towards the sun.
        float air = 1. - exp(-z * .0019);
        float toward = max(dot(normalize(place), sunView), 0.);
        c = mix(c, c * vec3(.93, .97, 1.05), air * .5);
        c += sunLight * (.006 + .04 * toward * toward * toward) * air * rays;
      }
      if (lightCount > 0) c += airlight(normalize(place), solid ? length(place) : 320.) * haze * 14.;
      // The halo is kept faint: it only softens what is truly brighter than the screen.
      c += texture2D(bloomMap, vUv).rgb * (.045 + .11 * dark);
      c += texture2D(raysMap, vUv).rgb * rays * .3;
      c *= 1. - shade * smoothstep(.32, .91, r);
      c = film(max(c, vec3(0.)) * exposure);
      // A little more colour, and the split of a sunny day: warm lights, cool shadows.
      float grey = dot(c, vec3(.2126, .7152, .0722));
      c = mix(vec3(grey), c, 1.06);
      c *= mix(vec3(.965, .99, 1.045), vec3(1.035, 1.005, .96), smoothstep(.08, .75, grey));
      gl_FragColor = vec4(max(c, vec3(0.)), 1.);
    }`
}
