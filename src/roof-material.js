import * as T from 'three'

// One shader shared by all near roofs. Courses are in metres measured on
// the sloping surface, so adjoining triangles share the same tile grid.
// The colour, material family and local contrast come from the ortho survey.
const finish = /* glsl */`
flat varying vec2 roofStyle;
float roofHash(vec2 p) {
  vec3 v = fract(p.xyx * vec3(0.1031, 0.1030, 0.0973));
  v += dot(v, v.yzx + 33.33);
  return fract((v.x + v.y) * v.z);
}
float roofCover(vec2 p) {
  float family = roofStyle.x;
  if (family < 0.0) return 1.0;
  float grain = roofStyle.y;
  vec2 px = max(fwidth(p), vec2(0.0001));
  float contrast = 0.65 + 0.75 * grain;
  float broad = (roofHash(floor(p * vec2(0.61,0.84))) - 0.5) * 0.081 * grain;
  broad *= 1.0 - smoothstep(0.28, 0.65, max(px.x,px.y));
  if (family < 0.5) {
    // Mineral terrace: large slabs and fine aggregate.
    vec2 joint = abs(fract(p / 1.2 + 0.5) - 0.5) * 1.2;
    vec2 fade = (1.0 - smoothstep(vec2(0.0), vec2(0.02) + px, joint))
              * (1.0 - smoothstep(vec2(0.02), vec2(0.09), px));
    float stone = (roofHash(floor(p * 18.0)) - 0.5)
                * (1.0 - smoothstep(0.012, 0.042, max(px.x, px.y)));
    return 1.0 + broad + contrast * (0.20 * stone - 0.13 * max(fade.x, fade.y));
  }
  if (family > 2.5) {
    // Standing seams: narrow fold catching the light next to a dark lip.
    float fold = fract(p.x / 0.59 + 0.5) - 0.5;
    float seam = 1.0 - smoothstep(0.0, 0.044 + px.x * 1.1, abs(fold));
    float sheet = roofHash(vec2(floor(p.x / 0.59), floor(p.y / 3.4))) - 0.5;
    return 1.0 + (sheet * 0.098 * contrast + seam * sign(fold) * 0.29
          * (1.0 - smoothstep(0.02, 0.10, px.x))) * (1.0 - smoothstep(0.14, 0.28, px.x));
  }
  bool clay = family < 1.5;
  vec2 pitch = clay ? vec2(0.235, 0.35) : vec2(0.24, 0.215);
  vec2 q = p / pitch;
  if (!clay) q.x += 0.5 * mod(floor(q.y), 2.0);
  vec2 cell = fract(q);
  vec2 fade = 1.0 - smoothstep(vec2(0.15), vec2(0.58), px / pitch);
  float tile = roofHash(floor(q)) - 0.5;
  float overlap = 1.0 - smoothstep(0.015, 0.13 + px.y, 1.0 - cell.y);
  float joint = abs(cell.x - 0.5) * 2.0;
  // Faceted round clay rolls or staggered thin slates.
  float rib = clay ? (0.20 - 0.35 * joint - 0.19 * smoothstep(0.70, 1.0, joint))
                   : (-0.20 * smoothstep(0.82, 1.0, joint) + 0.018);
  return 1.0 + broad + contrast * (0.30 * tile * fade.x * fade.y
       + rib * fade.x + (0.034 - 0.33 * overlap) * fade.y);
}
`

// A tiny neutral map enables the standard metric UV path in the mesh batch.
// The shader itself samples no texture and keeps the normal Lambert lighting.
const white = new T.DataTexture(new Uint8Array([255,255,255,255]), 1, 1)
white.needsUpdate = true
const material = new T.MeshLambertMaterial({
  map:white, flatShading:true, vertexColors:true, side:T.DoubleSide
})
material.userData.wall = true
material.onBeforeCompile = shader => {
  shader.vertexShader = 'attribute vec2 photoUV;\nflat varying vec2 roofStyle;\n' +
    shader.vertexShader.replace('#include <uv_vertex>', '#include <uv_vertex>\nroofStyle = photoUV;')
  shader.fragmentShader = finish + shader.fragmentShader
    .replace('#include <map_fragment>', 'diffuseColor.rgb *= roofCover(vMapUv);')
}

// Keep the cast shadows of tall roof fittings in this same draw call. A
// negative family passes the untextured vertex colour straight through.
const plain = [-1,0,-1,0,-1,0,-1,0]
export function fitting(batch,a,b,c,d,colour) {
  // Rings advance clockwise in X/Z. Face outward for the sun's normal
  // bias, including on the horizontal coping and sloping roof lights.
  batch.face(b,a,d,c,colour,material,1,1,undefined,plain)
}

export function pan(tint, style, angle, slope) {
  const x = Math.cos(angle), z = Math.sin(angle), scale = Math.hypot(1, slope)
  const kind = style & 3, rough = (style >> 2) / 7
  const finish = [kind,rough,kind,rough,kind,rough]
  function u(a) { return a[0]*x + a[2]*z }
  function v(a) { return (a[2]*x - a[0]*z)*scale }
  return (batch,a,b,c) => {
    if ((b[0]-a[0])*(c[2]-a[2])>(b[2]-a[2])*(c[0]-a[0])) [b,c]=[c,b]
    batch.face(a,b,c,null,tint,material,1,1,[u(a),v(a),u(b),v(b),u(c),v(c)],finish)
  }
}
