import * as T from 'three'

const tint = new T.Color()
const shades = new Map()

function shade(hex) {
  let value = shades.get(hex)
  if (!value) {
    tint.setHex(hex)
    value = [tint.r, tint.g, tint.b]
    shades.set(hex, value)
  }
  return value
}

// Accumulates flat quads and triangles of one material into a single mesh.
export class Batch {
  constructor(uvScale = 0) {
    this.position = []
    this.color = []
    this.uv = uvScale ? [] : null
    this.index = []
    this.uvScale = uvScale
    this.count = 0
  }

  point(p, rgb) {
    this.position.push(p[0], p[1], p[2])
    if (this.uv) this.uv.push(p[0] * this.uvScale, p[2] * this.uvScale)
    else this.color.push(rgb[0], rgb[1], rgb[2])
    return this.count++
  }

  quad(a, b, c, d, hex = 0xffffff) {
    const rgb = this.uv ? null : shade(hex)
    const i = this.point(a, rgb)
    this.point(b, rgb)
    this.point(c, rgb)
    this.point(d, rgb)
    this.index.push(i, i + 1, i + 2, i, i + 2, i + 3)
  }

  triangle(a, b, c, hex = 0xffffff) {
    const rgb = this.uv ? null : shade(hex)
    const i = this.point(a, rgb)
    this.point(b, rgb)
    this.point(c, rgb)
    this.index.push(i, i + 1, i + 2)
  }

  // Upright box between two heights around a centre, turned by its unit direction.
  box(x, z, y0, y1, dx, dz, length, width, hex) {
    const hl = length / 2, hw = width / 2
    const corner = (l, w, y) => [x + dx * l - dz * w, y, z + dz * l + dx * w]
    const sides = [[-hl, -hw], [hl, -hw], [hl, hw], [-hl, hw]]
    for (let i = 0; i < 4; i++) {
      const [l0, w0] = sides[i], [l1, w1] = sides[(i + 1) % 4]
      this.quad(corner(l0, w0, y0), corner(l1, w1, y0), corner(l1, w1, y1), corner(l0, w0, y1), hex)
    }
    this.quad(corner(-hl, -hw, y1), corner(hl, -hw, y1), corner(hl, hw, y1), corner(-hl, hw, y1), hex)
  }

  mesh(material) {
    if (!this.count) return null
    const geometry = new T.BufferGeometry()
    geometry.setAttribute('position', new T.Float32BufferAttribute(this.position, 3))
    if (this.uv) geometry.setAttribute('uv', new T.Float32BufferAttribute(this.uv, 2))
    else geometry.setAttribute('color', new T.Float32BufferAttribute(this.color, 3))
    geometry.setIndex(this.count > 65535 ? new T.Uint32BufferAttribute(this.index, 1) : new T.Uint16BufferAttribute(this.index, 1))
    if (this.uv) geometry.computeVertexNormals()
    return new T.Mesh(geometry, material)
  }
}
