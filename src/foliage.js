import * as T from 'three'
import { texture } from './graphics.js'

// Two halves of a single atlas: shaded foliage over a solid crown and
// isolated sprays around its outline. Both cast the same cutout shadow.
function leaves() {
  let seed = 1753
  const random = () => (seed = seed * 16807 % 2147483647) / 2147483647
  return texture(1024, 512, ctx => {
    ctx.fillStyle = '#a8b8ad'
    ctx.fillRect(0, 0, 512, 512)
    for (let i = 0; i < 215; i++) {
      const tuft = i >= 158
      const bearing = i * 2.4
      const r = Math.sqrt(random()) * 170
      const x = tuft ? 768 + Math.sin(bearing) * r : random() * 512
      const y = tuft ? 256 + Math.cos(bearing) * r : random() * 512
      const radius = 30 + random() * 41
      const shade = 182 + random() * 50 + (tuft ? 11 : 0)
      for (let j = 0; j < 46; j++) {
        const angle = random() * Math.PI * 2
        const offset = Math.sqrt(random()) * radius
        const u = x + Math.sin(angle) * offset, v = y + Math.cos(angle) * offset
        if (tuft ? u < 540 : u > 512) continue
        const value = Math.floor(shade + 40 * random() + .66 * (y - v))
        ctx.fillStyle = 'rgb(' + value + ',' + (value + 5) + ',' + (value - 13) + ')'
        const w = 5 + random() * 12
        ctx.beginPath()
        ctx.moveTo(u - w, v + w * .25)
        ctx.lineTo(u, v - w * .62)
        ctx.lineTo(u + w, v - w * .22)
        ctx.lineTo(u + w * .25, v + w * .75)
        ctx.fill()
      }
    }
  })
}

// A closed volume prevents edge-on cards, black seams and hollow crowns
// when seen from above. Its ten small sprays only break up the silhouette.
// 44 triangles per lobe, instanced together for the entire neighbourhood.
export function canopy() {
  const pos = [], normals = [], uv = [], rgb = [], indices = []
  function vertex(x, y, z, u, v, tip = false) {
    pos.push(x, y, z)
    uv.push(u, v)
    // Radial normals shade the whole lobe as a volume. The lower leaves
    // receive some sky light but stay cooler than the sunlit tips.
    const n = new T.Vector3(x, y * .86 + .21, z).normalize()
    normals.push(n.x, n.y, n.z)
    const light = .92 + y * .95 + (tip ? .11 : 0)
    rgb.push(light * (1 + y * .42), light, light * (1 - y * .65))
    return pos.length / 3 - 1
  }
  let prevLow, prevHigh
  for (let i = 0; i <= 6; i++) {
    const a = i * Math.PI / 3
    const size = .38 + .043 * Math.sin(2 * a + .2)
    const u = .015 + .47 * i / 6
    const low = vertex(Math.cos(a) * size, -.19 + .041 * Math.cos(3*a), Math.sin(a) * size, u, .35)
    const high = vertex(Math.cos(a + .49) * size, .2 + .06 * Math.sin(2*a), Math.sin(a + .49) * size, u, .7)
    if (i) {
      // Each sector has its own UV at the poles, so a tuft never gets
      // stretched diagonally across the roof of a broad avenue tree.
      const bottom = vertex(.05, -.43, 0, u - .235 / 6, .02)
      const top = vertex(-.055, .455, -.01, u - .235 / 6, .98)
      indices.push(bottom,prevLow,low, prevLow,prevHigh,low, low,prevHigh,high, high,prevHigh,top)
    }
    prevLow = low
    prevHigh = high
  }
  for (let i = 0; i < 10; i++) {
    const a = i * 2.4, c = Math.cos(a), s = Math.sin(a)
    const up = (i - 4.5) / 5
    const out = Math.sqrt(1 - up * up)
    const size = .246 + .044 * Math.sin(i * 3.8)
    const start = pos.length / 3
    for (const [u,v] of [[-1,-1],[1,-1],[1,1],[-1,1]]) {
      const across = u * size, along = v * size
      const r = .355 * out - along * up + across * .24
      vertex(r*c - across*s, .355*up + along*out, r*s + across*c, .75 + u*.237, .5 + v*.48, true)
    }
    indices.push(start,start+1,start+2, start,start+2,start+3)
  }
  const geometry = new T.BufferGeometry()
  geometry.setIndex(indices)
  geometry.setAttribute('position', new T.Float32BufferAttribute(pos,3))
  geometry.setAttribute('normal', new T.Float32BufferAttribute(normals,3))
  geometry.setAttribute('uv', new T.Float32BufferAttribute(uv,2))
  geometry.setAttribute('color', new T.Float32BufferAttribute(rgb,3))
  const material = new T.MeshLambertMaterial({
    map: leaves(), side: T.DoubleSide, vertexColors: true, alphaTest: .39, emissive: 0x010201
  })
  material.onBeforeCompile = shader => {
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <normal_fragment_begin>',
      '#include <normal_fragment_begin>\nnormal *= faceDirection;'
    )
  }
  return { geometry, material }
}
