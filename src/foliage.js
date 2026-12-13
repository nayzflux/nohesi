import * as T from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'

// One cutout shared by every canopy. Draw the branches first so gaps between
// the leaf clusters let sunlight through, including in the shadow map.
function leaves() {
  let seed = 1753
  function random() {
    seed = seed * 16807 % 2147483647
    return seed / 2147483647
  }
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 512
  const ctx = canvas.getContext('2d')
  const clusters = []
  for (let i = 0; i < 98; i++) {
    const angle = i * 2.4
    const radius = Math.sqrt(random()) * 202
    const x = 256 + Math.sin(angle) * radius
    const y = 256 + Math.cos(angle) * radius
    ctx.strokeStyle = '#493d32'
    ctx.lineWidth = 1.8
    ctx.beginPath()
    ctx.moveTo(256, 361)
    ctx.quadraticCurveTo(256, 326, x, y)
    ctx.stroke()
    clusters.push({ x, y })
  }
  for (const { x, y } of clusters) {
    const brightness = 0.43 + random() * 0.3 + (420 - y) / 1100
    const radius = 19 + random() * 38
    for (let i = 0; i < 115; i++) {
      const angle = random() * Math.PI * 2
      const spread = Math.sqrt(random()) * radius
      const dy = Math.cos(angle) * spread
      const value = Math.floor(224 * brightness + random() * 70 - dy * 1.3)
      ctx.fillStyle = 'rgb(' + value + ',' + value + ',' + (value - 10) + ')'
      ctx.beginPath()
      ctx.ellipse(x + Math.sin(angle) * spread, y + dy, 3 + random() * 5, 2 + random() * 2, angle, 0, Math.PI * 2)
      ctx.fill()
    }
  }
  const texture = new T.CanvasTexture(canvas)
  texture.colorSpace = T.SRGBColorSpace
  return texture
}

export function canopy() {
  const sheets = []
  // Three interior sheets close the centre. Smaller sprays around the
  // outside keep any single plane from cutting across the entire silhouette.
  const count = 15
  for (let i = -3; i < count; i++) {
    const core = i < 0
    const latitude = core ? 0 : Math.asin((i + 0.5) * 2 / count - 1)
    const longitude = i * 2.4
    const size = core ? 0.86 : 0.48 + 0.09 * Math.cos(i * 3.7)
    const sheet = new T.PlaneGeometry(size, size)
    sheet.translate(0, 0, core ? 0 : 0.347)
    sheet.rotateZ(i * 0.62)
    sheet.rotateX(-latitude)
    sheet.rotateY(longitude)
    const { position, normal } = sheet.attributes
    for (let j = 0; j < position.count; j++) {
      const n = new T.Vector3().fromBufferAttribute(position, j)
      n.y += 0.38
      n.x *= 0.55
      n.z *= 0.55
      n.normalize()
      normal.setXYZ(j, n.x, n.y, n.z)
    }
    sheets.push(sheet)
  }
  const material = new T.MeshLambertMaterial({
    map: leaves(),
    side: T.DoubleSide,
    alphaTest: 0.47,
    emissive: 0x020301
  })
  material.onBeforeCompile = shader => {
    shader.fragmentShader = shader.fragmentShader.replace('#include <alphatest_fragment>', `
      vec3 plane = normalize(cross(dFdx(vViewPosition), dFdy(vViewPosition)));
      float angle = abs(dot(plane, normalize(vViewPosition)));
      diffuseColor.a *= smoothstep(.055, .38, angle);
      #include <alphatest_fragment>
    `).replace(
      '#include <normal_fragment_begin>',
      '#include <normal_fragment_begin>\nnormal *= faceDirection;'
    )
  }
  return { geometry: mergeGeometries(sheets), material }
}
