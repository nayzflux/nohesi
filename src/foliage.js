import * as T from 'three'
import { texture } from './graphics.js'

// One leaf: a pointed oval with a lighter half, as a leaf catches the light
// on one side of its midrib.
function leaf(ctx, x, y, length, turn, value) {
  ctx.save()
  ctx.translate(x, y)
  ctx.rotate(turn)
  for (const [side, light] of [[1, 1], [-1, 0.86]]) {
    const v = Math.max(0, Math.min(255, Math.round(value * light)))
    ctx.fillStyle = 'rgb(' + v + ',' + Math.min(255, v + 6) + ',' + Math.max(0, v - 14) + ')'
    ctx.beginPath()
    ctx.moveTo(-length, 0)
    ctx.quadraticCurveTo(-length * 0.2, side * length * 0.62, length, 0)
    ctx.closePath()
    ctx.fill()
  }
  ctx.restore()
}

// Two halves of a single atlas. Left: the inside of a crown, leaves laid in
// three depths, the deepest darkest. Right: a pad of leaves with a ragged
// outline and gaps, on a clear ground; a crown is mostly made of these.
function leaves() {
  let seed = 1753
  const random = () => (seed = seed * 16807 % 2147483647) / 2147483647
  return texture(1024, 512, ctx => {
    ctx.fillStyle = '#5d6e62'
    ctx.fillRect(0, 0, 512, 512)
    ctx.save()
    ctx.beginPath()
    ctx.rect(0, 0, 512, 512)
    ctx.clip()
    for (const [count, low, high, size] of [[460, 112, 150, 17], [560, 158, 204, 15], [380, 208, 250, 13]]) {
      for (let i = 0; i < count; i++) leaf(ctx, random() * 512, random() * 512, size * (0.7 + 0.6 * random()), random() * Math.PI * 2, low + (high - low) * random())
    }
    ctx.restore()
    // The pad: denser at the heart, thinning to single leaves at the rim.
    for (const [count, low, high, reach] of [[70, 120, 160, 150], [120, 165, 210, 200], [90, 212, 252, 215]]) {
      for (let i = 0; i < count; i++) {
        const bearing = random() * Math.PI * 2
        const r = reach * Math.pow(random(), 0.62)
        // A few lobes in the outline, so no two pads look like the same disc.
        const rim = 1 - 0.3 * Math.max(0, Math.sin(bearing * 3 + 1.3)) - 0.18 * Math.max(0, Math.sin(bearing * 5 + 4))
        const x = 768 + Math.cos(bearing) * r * rim, y = 256 + Math.sin(bearing) * r * rim * 0.94
        leaf(ctx, x, y, 14 + 9 * random(), bearing + (random() - 0.5) * 2.2, low + (high - low) * random())
      }
    }
  })
}

// A repeatable number from three coordinates, for the irregularities of a crown.
function lump(x, y, z) {
  const v = Math.sin(x * 12.9898 + y * 78.233 + z * 37.719) * 43758.5453
  return v - Math.floor(v)
}

// One tuft of a crown: a small dark heart, so the tuft is not hollow, and
// twenty pads of leaves set round it at every angle, most of them above.
// Their ragged outlines and the gaps between them let the sky through.
// 60 triangles, instanced together for the entire neighbourhood.
export function canopy() {
  const pos = [], normals = [], uv = [], rgb = []
  const corner = (p, u, v, dim) => {
    pos.push(p.x, p.y, p.z)
    // Round normals shade the tuft as one volume, a little towards the sky.
    const n = new T.Vector3(p.x, p.y * 0.86 + 0.1, p.z).normalize()
    normals.push(n.x, n.y, n.z)
    uv.push(u, v)
    // Light from above: bright tips, a cool dim underside.
    const light = (0.94 + p.y * 0.95) * dim
    rgb.push(light * (1 + p.y * 0.18), light, light * (1 - p.y * 0.36))
  }
  const heart = new T.IcosahedronGeometry(0.2, 0).toNonIndexed().attributes.position
  const a = new T.Vector3()
  for (let i = 0; i < heart.count; i++) {
    a.fromBufferAttribute(heart, i)
    a.y *= 0.8
    const face = Math.floor(i / 3)
    corner(a, 0.14 + 0.22 * lump(face, 3, 1) + a.x * 0.35, 0.3 + 0.4 * lump(face, 7, 2) + a.y * 0.7, 0.72)
  }
  const pads = 20
  for (let i = 0; i < pads; i++) {
    // More pads above than underneath.
    const height = 0.96 - 1.5 * (i + 0.5) / pads
    const ring = Math.sqrt(1 - height * height)
    const bearing = i * 2.39996
    const out = new T.Vector3(Math.cos(bearing) * ring, height, Math.sin(bearing) * ring)
    const centre = out.clone().multiplyScalar(0.19 + 0.2 * lump(i, 5, 9))
    centre.y *= 0.82
    // The pad faces outwards, but never squarely: each is tipped its own way.
    const facing = out.clone().add(new T.Vector3(lump(i, 1, 2) - 0.5, lump(i, 2, 3) - 0.3, lump(i, 3, 4) - 0.5).multiplyScalar(1.1)).normalize()
    const side = new T.Vector3(-facing.z, 0, facing.x)
    if (side.lengthSq() < 0.01) side.set(1, 0, 0)
    side.normalize().applyAxisAngle(facing, lump(i, 4, 5) * 6.28)
    const up = new T.Vector3().crossVectors(facing, side)
    const size = 0.25 + 0.1 * lump(i, 11, 5)
    const corners = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([u, v]) => ({
      p: centre.clone().addScaledVector(side, u * size).addScaledVector(up, v * size), u, v
    }))
    for (const k of [0, 1, 2, 0, 2, 3]) corner(corners[k].p, 0.75 + corners[k].u * 0.235, 0.5 + corners[k].v * 0.47, 1)
  }
  const geometry = new T.BufferGeometry()
  geometry.setAttribute('position', new T.Float32BufferAttribute(pos, 3))
  geometry.setAttribute('normal', new T.Float32BufferAttribute(normals, 3))
  geometry.setAttribute('uv', new T.Float32BufferAttribute(uv, 2))
  geometry.setAttribute('color', new T.Float32BufferAttribute(rgb, 3))
  const map = leaves()
  map.wrapS = map.wrapT = T.ClampToEdgeWrapping
  const material = new T.MeshLambertMaterial({
    map, side: T.DoubleSide, vertexColors: true, alphaTest: .39, emissive: 0x010201
  })
  // A crown is a volume of leaves, not a painted shell: the leaves hide one
  // another from the sky, the light bends round the mass instead of stopping
  // at a hard edge, and some of it comes through from behind, yellower.
  material.onBeforeCompile = shader => {
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <normal_fragment_begin>',
      '#include <normal_fragment_begin>\nnormal *= faceDirection;'
    ).replace('#include <color_fragment>', `
      #include <color_fragment>
      // Leaves reflect little light, and less red and blue than green.
      diffuseColor.rgb *= vec3(.9, 1.02, .78);
    `).replace('#include <aomap_fragment>', `
      #include <aomap_fragment>
      reflectedLight.indirectDiffuse *= .78;
      #if NUM_DIR_LIGHTS > 0
        float toSun = dot(normal, directionalLights[0].direction);
        float round = max(toSun * .7 + .3, 0.) - max(toSun, 0.);
        float through = max(-toSun, 0.);
        reflectedLight.directDiffuse += directionalLights[0].color * diffuseColor.rgb * RECIPROCAL_PI
          * (round * .55 + through * .3 * vec3(1.08, 1., .5));
      #endif
    `)
  }
  return { geometry, material }
}
