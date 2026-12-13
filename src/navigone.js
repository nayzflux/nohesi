import * as T from 'three'
import { batch } from './map-mesh.js'
import { texture } from './graphics.js'

const white = 0xfffcf2, blue = 0x135884, teal = 0x1ba9bc, dark = 0x192b3b
const glass = 0x2d5366, silver = 0xc3ced2, wood = 0xbd8359

function sign() {
  const map = texture(768, 112, c => {
    c.fillStyle = '#fdfbf4'
    c.fillRect(0, 0, 768, 112)
    c.fillStyle = '#ce192a'
    c.fillRect(7, 9, 217, 94)
    c.fillStyle = '#fff'
    c.font = 'italic 900 88px Arial'
    c.fillText('TCL', 28, 87)
    c.fillStyle = '#123d58'
    c.font = 'bold 88px Arial'
    c.fillText('Navigône', 255, 82)
    c.strokeStyle = '#13a6b0'
    c.lineWidth = 9
    for (let y = 44; y < 90; y += 22) {
      c.beginPath()
      c.moveTo(668, y)
      c.bezierCurveTo(697, y - 32, 725, y + 32, 756, y)
      c.stroke()
    }
  })
  return new T.MeshLambertMaterial({ map, side: T.DoubleSide })
}

// Original river and sunrise motif, most visible from the bridges.
function roof() {
  const map = texture(1024, 384, c => {
    c.fillStyle = '#fde3ac'
    c.fillRect(0, 0, 1024, 384)
    c.fillStyle = '#fc684c'
    c.beginPath()
    c.arc(705, 139, 102, 0, Math.PI * 2)
    c.fill()
    for (const [i, color] of ['#fb9c6a', '#f05652', '#11778e', '#53d0c7', '#ffe8c7', '#167ea0', '#154568'].entries()) {
      c.fillStyle = color
      c.beginPath()
      for (let x = 0; x <= 1024; x += 8)
        c.lineTo(x, 100 + 47 * i + 71 * Math.sin(x / 127 + i / 3) + 35 * Math.sin(x / 64 - i / 5))
      c.lineTo(1024, 384)
      c.lineTo(0, 384)
      c.fill()
    }
  })
  return new T.MeshLambertMaterial({ map, side: T.DoubleSide })
}

// Origin on the waterline, bow towards -Z. Twin tapered hulls, 24 m x 6 m.
export function navigone() {
  const { prop, face, finish } = batch()
  const name = sign()
  for (const side of [-1, 1]) {
    const stations = [[-12, .07], [-10.65, .48], [-8.7, .77], [8, .77], [11.64, .69]]
    const point = ([z, h], d, y) => [side * (2.17 + h * d), y, z]
    for (let i = 1; i < stations.length; i++) {
      const a = stations[i - 1], b = stations[i]
      for (const d of [-1, 1]) {
        const band = (y, h, k, l, tint) =>
          face(point(a, d * k, y), point(b, d * k, y), point(b, d * l, h), point(a, d * l, h), tint)
        band(-.65, .17, .56, .96, blue)
        band(.17, .67, .96, 1, white)
        band(.67, .86, 1, 1, dark)
        band(.86, .98, 1, 1, white)
        if (d === 1 && (i === 1 || i === stations.length - 1)) {
          const p = i === 1 ? a : b
          face(point(p, -.96, -.4), point(p, .96, -.4), point(p, 1, .98), point(p, -1, .98), white)
        }
      }
      face(point(a, -1, .98), point(a, 1, .98), point(b, 1, .98), point(b, -1, .98), white)
    }
    // Salon windows and the sloped forward windscreen.
    const sidePoint = (z, y) => [side * 2.682, y, z]
    for (let i = 0; i < 9; i++) {
      const z = -7.35 + 1.52 * i
      const pane = (x, y) => sidePoint(z + x, y)
      face(pane(0, 1.79), pane(1.43, 1.79), pane(1.43, 3.04), pane(0, 3.04), glass)
      face(pane(.09, 1.8), pane(.38, 1.8), pane(1.16, 3.04), pane(.87, 3.04), 0x42697c)
    }
    face(sidePoint(-7.49, 1.77), sidePoint(-8.86, 1.77), sidePoint(-7.96, 3.09), sidePoint(-7.49, 3.09), glass)
    face([0, 1.77, -8.86], [side * 2.68, 1.77, -8.86], [side * 2.68, 3.09, -7.96], [0, 3.09, -7.96], glass)
    prop(side * 1.35, 2.43, -8.412, .07, 1.65, .068, dark, 0, 'box', .597)
    prop(side * 2.68, 2.43, -8.412, .09, 1.65, .09, white, 0, 'box', .597)
    prop(side * 2.69, 1.091, -.5, .046, .175, 16, teal)
    const logo = (d, y) => [side * 2.691, y, .35 + d * side]
    face(logo(1.78, 1.2), logo(-1.78, 1.2), logo(-1.78, 1.72), logo(1.78, 1.72), 0xffffff, name)
    // Rear sun deck, slatted benches, boarding gate and guardrails.
    for (const z of [8.14, 9.54, 10.94]) {
      prop(side * 1.27, 1.43, z, 1.62, .13, .57, wood)
      prop(side * 1.27, 1.69, z + .265, 1.62, .45, .087, wood)
      prop(side * 1.27, 1.205, z, 1.38, .36, .12, silver)
    }
    for (const z of [-10.41, -9.14, 7.72, 8.98, 10.24, 11.5])
      prop(side * 2.64, 1.49, z, .065, .99, .065, silver)
    for (const y of [1.36, 1.91]) {
      prop(side * 2.64, y, 9.64, .064, .06, 3.79, silver)
      prop(side * 2.64, y, -9.65, .064, .06, 1.56, silver)
      prop(side * 1.32, y, -10.41, 2.64, .06, .06, silver)
      prop(side * 1.32, y, 11.5, 2.64, .06, .06, silver)
    }
    for (const z of [-8.4, -4.2, 4.2, 8.4]) prop(side * 2.89, .758, z, .205, .6, .205, dark, 0, 'drum')
    prop(side * 2.71, 3.32, -7.4, .18, .16, .37, side > 0 ? 0x42c779 : 0xe82030)
  }
  prop(0, .809, .62, 5.34, .395, 22.76, white)
  prop(0, 1.383, -.98, 5.36, .77, 15.8, white)
  prop(0, 2.43, -.35, 5.35, 1.34, 14.33, dark)
  prop(0, 2.45, 6.84, 4.98, 1.18, .09, glass)
  prop(0, 2.04, 6.91, 1.3, 2.04, .09, dark)
  for (const x of [-.305, .305]) prop(x, 2.31, 6.96, .54, 1.26, .04, glass)
  prop(0, 3.135, -.44, 5.61, .127, 15.43, blue)
  prop(0, 3.247, -.44, 5.67, .132, 15.45, white)
  face([2.62, 3.328, 7.05], [2.62, 3.328, -7.91], [-2.62, 3.328, -7.91], [-2.62, 3.328, 7.05], 0xffffff, roof())
  prop(0, 3.46, -6.68, 1.25, .31, .87, white)
  prop(0, 3.858, -6.68, .07, .65, .07, silver)
  prop(0, 3.93, -6.68, 1.34, .074, .1, silver)
  prop(0, 4.2, -6.68, .16, .12, .16, white, 0, 'drum')
  const boat = finish()
  for (const m of boat.children) m.castShadow = true
  const foam = new T.MeshBasicMaterial({ color: 0xc3eeec, transparent: true, opacity: .44,
    depthWrite: false, side: T.DoubleSide })
  const wake = batch()
  for (const s of [-1, 1]) for (let i = 0; i < 4; i++) {
    const x = s * (1.55 + i * .38)
    wake.face([x, .038, 0], [x + s * .36, .038, 0],
      [x + s * i * 1.15, .038, 7 + i % 2 * 3], null, 0xffffff, foam)
  }
  const trail = wake.finish()
  trail.name = 'wake'
  trail.position.z = 11.6
  boat.add(trail)
  return boat
}
