import * as T from 'three'

// The opaque scene keeps a surface tag in alpha. Only water and wet asphalt
// launch reflection rays. Both sample the same resolved frame as the driver.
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
    shade: { value: 0.2 }
  },
  vertexShader: `
    varying vec2 vUv;
    void main() {
      vUv = uv;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
    }`,
  fragmentShader: `
    uniform sampler2D tDiffuse, depthMap;
    uniform vec2 clips, lens;
    uniform vec3 up, horizon;
    uniform float amount, shade, dark;
    varying vec2 vUv;

    float depthAt(vec2 uv) {
      float d = textureLod(depthMap, uv, 0.).r;
      return clips.x * clips.y / mix(clips.y, clips.x, d);
    }

    // Opposite samples cancel on a sloping plane. Ignore far-away silhouettes.
    float contact(float z) {
      if (z > 90.) return 1.;
      float start = fract(52.982 * fract(dot(gl_FragCoord.xy, vec2(.06711, .005837)))) * 3.14;
      vec2 axis = vec2(cos(start), sin(start));
      float occlusion = 0.;
      for (int i = 0; i < 7; i++) {
        float radius = .045 + .017 * float(i * i);
        vec2 delta = axis * lens * .5 * radius / z;
        float a = (z - depthAt(vUv + delta)) / radius;
        float b = (z - depthAt(vUv - delta)) / radius;
        float valley = clamp(atan(a) + atan(b) - .08, 0., 1.);
        occlusion += valley * (1. - smoothstep(2., 6., max(abs(a), abs(b))));
        axis = mat2(.362, .932, -.932, .362) * axis;
      }
      return 1. - occlusion * .094 * (1. - smoothstep(35., 90., z));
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

    vec3 glow(float level) {
      vec3 color = textureLod(tDiffuse, vUv, level).rgb;
      return max(color - vec3(.105, .094, .092), 0.);
    }

    void main() {
      vec2 d = vUv - .5;
      float r = length(d);
      vec4 source = textureLod(tDiffuse, vUv, 0.);
      float z = depthAt(vUv);
      vec3 c = source.rgb;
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
      c += (glow(2.5) * .22 + glow(4.) * .16) * (.13 + dark);
      c *= 1. - shade * smoothstep(.32, .91, r);
      c = pow(max(c, vec3(0.)), vec3(1.055)) * 1.105;
      // Roll highlights off gently to retain colour in sunlit walls and LEDs.
      vec3 peak = max(c - .72, 0.);
      c = min(c, .72) + peak / (1. + 3.1 * peak);
      gl_FragColor = vec4(c, 1.);
    }`
}
