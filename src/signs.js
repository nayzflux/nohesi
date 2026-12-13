import * as T from 'three'
import { texture } from './graphics.js'

// Every French sign face, pictogram and poster of the street furniture shares
// one sheet and one material: a sign is two quads cut out by alpha, whatever
// its outline. Cells are packed on a grid of 128 px units.
const sheet = 2048
const unit = 128
const margin = 0.03

const red = '#c4171d'
const blue = '#124a9b'
const white = '#f5f4ee'
const ink = '#17181c'
const steel = '#8d969a'
const amber = '#f2b61c'

const definitions = []
function define(name, columns, rows, width, height, back, draw) {
  definitions.push({ name, columns, rows, width, height, back, draw })
}

function disc(c, x, y, r, fill) {
  c.beginPath()
  c.arc(x, y, r, 0, 7)
  c.fillStyle = fill
  c.fill()
}

function shape(c, points, fill, radius = 0) {
  c.beginPath()
  const n = points.length
  for (let i = 0; i < n; i++) {
    const [x, y] = points[i]
    const [u, v] = points[(i + 1) % n]
    if (!radius) c[i ? 'lineTo' : 'moveTo'](x, y)
    else {
      if (!i) c.moveTo((points[n - 1][0] + x) / 2, (points[n - 1][1] + y) / 2)
      c.arcTo(x, y, (x + u) / 2, (y + v) / 2, radius)
    }
  }
  c.closePath()
  c.fillStyle = fill
  c.fill()
}

function panel(c, x, y, w, h, r, fill) {
  shape(c, [[x, y], [x + w, y], [x + w, y + h], [x, y + h]], fill, r)
}

// Arial capitals and digits are 0.716 em tall: centre them on y.
function write(c, text, x, y, size, fill, width, weight = 'bold') {
  c.font = weight + ' ' + size + 'px Arial, Helvetica, sans-serif'
  c.textAlign = 'center'
  c.textBaseline = 'alphabetic'
  c.fillStyle = fill
  c.fillText(text, x, y + size * 0.358, width)
}

function stroke(c, points, width, colour) {
  c.beginPath()
  points.forEach(([x, y], i) => c[i ? 'lineTo' : 'moveTo'](x, y))
  c.lineWidth = width
  c.lineCap = c.lineJoin = 'round'
  c.strokeStyle = colour
  c.stroke()
}

// A straight arrow from the tail to the tip.
function arrow(c, x0, y0, x1, y1, width, colour, head = 2.6) {
  const length = Math.hypot(x1 - x0, y1 - y0)
  const dx = (x1 - x0) / length, dz = (y1 - y0) / length
  const neck = length - width * head * 0.62
  const at = (along, across) => [x0 + dx * along - dz * across, y0 + dz * along + dx * across]
  shape(c, [at(0, -width / 2), at(neck, -width / 2), at(neck, -width * head / 2), at(length, 0),
    at(neck, width * head / 2), at(neck, width / 2), at(0, width / 2)], colour)
}

// Pictograms. x, y is the middle of the feet or of the wheels on the ground.
function walker(c, x, y, h, colour) {
  disc(c, x + 0.05 * h, y - 0.9 * h, 0.09 * h, colour)
  stroke(c, [[x + 0.03 * h, y - 0.74 * h], [x - 0.02 * h, y - 0.44 * h]], 0.15 * h, colour)
  stroke(c, [[x - 0.02 * h, y - 0.44 * h], [x + 0.11 * h, y - 0.22 * h], [x + 0.2 * h, y - 0.03 * h]], 0.09 * h, colour)
  stroke(c, [[x - 0.02 * h, y - 0.44 * h], [x - 0.1 * h, y - 0.2 * h], [x - 0.25 * h, y - 0.03 * h]], 0.09 * h, colour)
  stroke(c, [[x + 0.04 * h, y - 0.72 * h], [x + 0.16 * h, y - 0.57 * h], [x + 0.26 * h, y - 0.52 * h]], 0.07 * h, colour)
  stroke(c, [[x + 0.02 * h, y - 0.72 * h], [x - 0.12 * h, y - 0.6 * h], [x - 0.2 * h, y - 0.46 * h]], 0.07 * h, colour)
}

function bicycle(c, x, y, w, colour) {
  const r = 0.23 * w
  const rear = [x - 0.3 * w, y - r], front = [x + 0.3 * w, y - r]
  const crank = [x - 0.03 * w, y - r], seat = [x - 0.14 * w, y - r - 0.34 * w], head = [x + 0.2 * w, y - r - 0.36 * w]
  for (const [u, v] of [rear, front]) {
    c.beginPath()
    c.arc(u, v, r - 0.025 * w, 0, 7)
    c.lineWidth = 0.05 * w
    c.strokeStyle = colour
    c.stroke()
  }
  stroke(c, [rear, seat, crank, rear], 0.045 * w, colour)
  stroke(c, [seat, head, crank], 0.045 * w, colour)
  stroke(c, [front, head, [x + 0.17 * w, y - r - 0.47 * w], [x + 0.28 * w, y - r - 0.5 * w]], 0.045 * w, colour)
  stroke(c, [[x - 0.23 * w, y - r - 0.41 * w], [x - 0.07 * w, y - r - 0.41 * w]], 0.06 * w, colour)
}

function car(c, x, y, w, colour, ground) {
  panel(c, x - 0.5 * w, y - 0.3 * w, w, 0.21 * w, 0.06 * w, colour)
  shape(c, [[x - 0.3 * w, y - 0.26 * w], [x - 0.2 * w, y - 0.44 * w], [x + 0.14 * w, y - 0.44 * w],
    [x + 0.3 * w, y - 0.26 * w]], colour, 0.04 * w)
  for (const side of [-1, 1]) {
    disc(c, x + side * 0.29 * w, y - 0.1 * w, 0.12 * w, ground)
    disc(c, x + side * 0.29 * w, y - 0.1 * w, 0.09 * w, colour)
  }
}

function coach(c, x, y, w, colour, ground) {
  panel(c, x - 0.5 * w, y - 0.52 * w, w, 0.45 * w, 0.07 * w, colour)
  for (let i = 0; i < 4; i++) panel(c, x - 0.44 * w + i * 0.225 * w, y - 0.46 * w, 0.19 * w, 0.17 * w, 0.02 * w, ground)
  for (const side of [-1, 1]) {
    disc(c, x + side * 0.28 * w, y - 0.08 * w, 0.11 * w, ground)
    disc(c, x + side * 0.28 * w, y - 0.08 * w, 0.075 * w, colour)
  }
}

function lorry(c, x, y, w, colour, ground) {
  panel(c, x - 0.22 * w, y - 0.56 * w, 0.72 * w, 0.44 * w, 0.02 * w, colour)
  shape(c, [[x - 0.5 * w, y - 0.12 * w], [x - 0.5 * w, y - 0.3 * w], [x - 0.42 * w, y - 0.44 * w],
    [x - 0.26 * w, y - 0.44 * w], [x - 0.26 * w, y - 0.12 * w]], colour, 0.02 * w)
  panel(c, x - 0.5 * w, y - 0.16 * w, w, 0.06 * w, 0, colour)
  for (const u of [-0.36, 0.14, 0.36]) {
    disc(c, x + u * w, y - 0.08 * w, 0.1 * w, ground)
    disc(c, x + u * w, y - 0.08 * w, 0.075 * w, colour)
  }
}

// Outlines. A roundel is 240 across; triangles are 240 wide and 208 tall.
const octagon = inset => {
  const cut = 70.3 + inset * 0.414, far = 240 - inset
  return [[cut, inset], [240 - cut, inset], [far, cut], [far, 240 - cut], [240 - cut, far], [cut, far],
    [inset, 240 - cut], [inset, cut]]
}
const triangle = (inset, down) => {
  const k = 1 - inset / 69.3
  return [[120, 0], [240, 208], [0, 208]].map(([x, y]) => {
    const u = 120 + (x - 120) * k, v = 138.7 + (y - 138.7) * k
    return [u, down ? 208 - v : v]
  })
}

function ban(c, inner = white) {
  disc(c, 120, 120, 120, white)
  disc(c, 120, 120, 115, red)
  disc(c, 120, 120, 87, inner)
}
function order(c) {
  disc(c, 120, 120, 120, white)
  disc(c, 120, 120, 114, blue)
}
function square(c) {
  panel(c, 0, 0, 240, 240, 22, white)
  panel(c, 6, 6, 228, 228, 17, blue)
}
function danger(c) {
  shape(c, triangle(0), white, 16)
  shape(c, triangle(3.5), red, 13)
  shape(c, triangle(23), white, 5)
}
function zone(c, W, H, ground = white) {
  panel(c, 0, 0, W, H, 14, ink)
  panel(c, 3, 3, W - 6, H - 6, 11, ground)
}
function slash(c, x0, y0, x1, y1, width, colour) {
  stroke(c, [[x0, y0], [x1, y1]], width, colour)
}
function plaque(c, W, H) {
  panel(c, 0, 0, W, H, 9, ink)
  panel(c, 3, 3, W - 6, H - 6, 6, white)
}

const roundel = (name, draw) => define(name, 2, 2, 0.75, 0.75, 'disc', draw)
const speed = value => roundel('b14-' + value, c => {
  ban(c)
  write(c, value, 120, 121, 122, ink, 150)
})

define('stop', 2, 2, 0.8, 0.8, 'oct', c => {
  shape(c, octagon(0), white)
  shape(c, octagon(6), red)
  write(c, 'STOP', 120, 121, 112, white, 196)
})
define('cedez', 2, 2, 0.9, 0.78, 'down', c => {
  shape(c, triangle(0, true), white, 16)
  shape(c, triangle(3.5, true), red, 13)
  shape(c, triangle(30, true), white, 4)
})
roundel('b1', c => {
  disc(c, 120, 120, 120, white)
  disc(c, 120, 120, 115, red)
  panel(c, 36, 100, 168, 40, 2, white)
})
speed('30')
speed('50')
speed('70')
roundel('b0', c => ban(c))
roundel('b6a1', c => {
  ban(c, blue)
  c.save()
  c.beginPath()
  c.arc(120, 120, 100, 0, 7)
  c.clip()
  slash(c, 40, 40, 200, 200, 26, red)
  c.restore()
})
roundel('b6d', c => {
  ban(c, blue)
  c.save()
  c.beginPath()
  c.arc(120, 120, 100, 0, 7)
  c.clip()
  slash(c, 40, 40, 200, 200, 26, red)
  slash(c, 200, 40, 40, 200, 26, red)
  c.restore()
})
roundel('b15', c => {
  ban(c)
  arrow(c, 92, 62, 92, 182, 21, ink)
  arrow(c, 148, 182, 148, 62, 21, red)
})
roundel('b13', c => {
  ban(c)
  write(c, '3,5t', 120, 121, 78, ink, 150)
})
roundel('b8', c => {
  ban(c)
  lorry(c, 120, 164, 136, ink, white)
})
roundel('b2a', c => {
  ban(c)
  stroke(c, [[140, 176], [140, 108], [96, 108]], 20, ink)
  shape(c, [[104, 76], [64, 108], [104, 140]], ink)
  c.save()
  c.beginPath()
  c.arc(120, 120, 100, 0, 7)
  c.clip()
  slash(c, 54, 54, 186, 186, 19, red)
  c.restore()
})
roundel('b21', c => {
  order(c)
  stroke(c, [[92, 190], [92, 104], [150, 104]], 24, white)
  shape(c, [[142, 62], [196, 104], [142, 146]], white)
})
roundel('b21a', c => {
  order(c)
  arrow(c, 66, 66, 180, 180, 26, white, 2.5)
})
roundel('b21b', c => {
  order(c)
  arrow(c, 120, 196, 120, 42, 26, white, 2.5)
})
roundel('b22a', c => {
  order(c)
  bicycle(c, 120, 172, 156, white)
})
roundel('b27a', c => {
  order(c)
  coach(c, 120, 170, 150, white, blue)
})

const info = (name, draw) => define(name, 2, 2, 0.6, 0.6, 'rect', c => {
  square(c)
  draw(c)
})
info('c12', c => arrow(c, 120, 204, 120, 36, 34, white, 2.5))
info('c13a', c => {
  panel(c, 100, 70, 40, 134, 0, white)
  panel(c, 62, 40, 116, 36, 0, red)
})
info('c1a', c => write(c, 'P', 124, 124, 208, white))
info('c18', c => {
  arrow(c, 150, 204, 150, 36, 30, white, 2.4)
  arrow(c, 82, 70, 82, 196, 17, red, 2.4)
})
info('c20a', c => {
  shape(c, [[120, 34], [212, 196], [28, 196]], white, 6)
  for (let i = 0; i < 5; i++) panel(c, 70 + i * 22, 168, 12, 22, 0, ink)
  walker(c, 122, 168, 96, ink)
})
info('c113', c => bicycle(c, 120, 174, 168, white))
info('c115', c => {
  walker(c, 74, 150, 104, white)
  bicycle(c, 154, 206, 124, white)
})

const area = (name, draw, ground) => define(name, 2, 2, 0.62, 0.84, 'rect', (c, W, H) => {
  zone(c, W, H, ground)
  draw(c, W, H)
})
const over = (c, W, H) => {
  c.save()
  c.beginPath()
  c.rect(6, 6, W - 12, H - 12)
  c.clip()
  slash(c, W + 8, 0, -8, H, 20, ink)
  c.restore()
}
const thirty = (c, shade) => {
  write(c, 'ZONE', 88.5, 36, 44, ink, 150)
  disc(c, 88.5, 150, 74, shade ? '#8c8c8c' : red)
  disc(c, 88.5, 150, 55, white)
  write(c, '30', 88.5, 151, 76, shade ? '#6c6c6c' : ink)
}
area('b30', c => thirty(c))
area('b51', (c, W, H) => {
  thirty(c, true)
  over(c, W, H)
})
const shared = c => {
  walker(c, 52, 206, 118, white)
  bicycle(c, 124, 222, 70, white)
  car(c, 124, 168, 76, white, blue)
  disc(c, 124, 58, 43, white)
  disc(c, 124, 58, 40, red)
  disc(c, 124, 58, 30, white)
  write(c, '20', 124, 59, 38, ink)
}
area('b52', shared, blue)
area('b53', (c, W, H) => {
  shared(c)
  c.globalCompositeOperation = 'saturation'
  panel(c, 4, 4, W - 8, H - 8, 9, '#808080')
  c.globalCompositeOperation = 'source-over'
  over(c, W, H)
}, blue)
const strolling = c => {
  write(c, 'AIRE', 88.5, 24, 30, ink)
  write(c, 'PIÉTONNE', 88.5, 54, 30, ink, 150)
  disc(c, 88.5, 152, 76, blue)
  walker(c, 74, 208, 112, white)
  walker(c, 116, 208, 74, white)
}
area('b54', strolling)
area('b55', (c, W, H) => {
  strolling(c)
  c.globalCompositeOperation = 'saturation'
  panel(c, 4, 4, W - 8, H - 8, 9, '#808080')
  c.globalCompositeOperation = 'source-over'
  over(c, W, H)
})

const warning = (name, draw) => define(name, 2, 2, 0.85, 0.736, 'up', c => {
  danger(c)
  draw(c)
})
warning('a14', c => {
  panel(c, 110, 78, 20, 70, 8, ink)
  disc(c, 120, 168, 11, ink)
})
warning('a17', c => {
  panel(c, 100, 72, 40, 108, 10, ink)
  disc(c, 120, 92, 11, '#e2231a')
  disc(c, 120, 126, 11, amber)
  disc(c, 120, 160, 11, '#1f9d4d')
})
warning('a16', c => {
  shape(c, [[56, 184], [184, 184], [56, 128]], ink)
  write(c, '10%', 132, 112, 34, ink)
})
warning('a13a', c => {
  walker(c, 96, 184, 92, ink)
  walker(c, 144, 184, 68, ink)
})
warning('a13b', c => {
  for (let i = 0; i < 5; i++) panel(c, 72 + i * 21, 166, 12, 18, 0, ink)
  walker(c, 122, 166, 84, ink)
})
warning('a21', c => bicycle(c, 120, 186, 112, ink))
warning('a2b', c => {
  c.beginPath()
  c.moveTo(50, 178)
  c.bezierCurveTo(96, 178, 92, 132, 120, 132)
  c.bezierCurveTo(148, 132, 144, 178, 190, 178)
  c.closePath()
  c.fillStyle = ink
  c.fill()
})
warning('a18', c => {
  arrow(c, 98, 92, 98, 184, 17, ink)
  arrow(c, 142, 184, 142, 92, 17, ink)
})

// Panels fitted under a sign.
define('m9v2', 2, 1, 0.52, 0.2, 'rect', (c, W, H) => {
  plaque(c, W, H)
  write(c, 'SAUF', 78, H / 2 + 1, 50, ink, 120)
  bicycle(c, 190, H - 12, 86, ink)
})
const notice = (name, lines, width = 0.56, height = 0.24) => define(name, 2, 1, width, height, 'rect', (c, W, H) => {
  plaque(c, W, H)
  const size = (H - 14) / lines.length
  lines.forEach((line, i) => write(c, line, W / 2, 9 + size * (i + 0.5), size * 0.92, ink, W - 22))
})
notice('livraisons', ['SAUF', 'LIVRAISONS'])
notice('riverains', ['SAUF', 'RIVERAINS'])
notice('rappel', ['RAPPEL'], 0.5, 0.16)
notice('payant', ['PAYANT'], 0.5, 0.16)

// Cyclists may pass the red light to turn right: a Lyon staple on signal poles.
define('m12', 1, 1, 0.32, 0.28, 'down', c => {
  shape(c, triangle(0, true), white, 16)
  shape(c, triangle(3.5, true), red, 13)
  shape(c, triangle(22, true), white, 4)
  bicycle(c, 104, 92, 92, amber)
  arrow(c, 112, 150, 176, 108, 15, amber, 2.4)
})

// Public transport, shelters and signal accessories.
const badge = (name, colour, letters, size) => define(name, 2, 2, 0.5, 0.5, null, c => {
  panel(c, 0, 0, 240, 240, 34, colour)
  write(c, letters, 120, 122, size, white, 196)
})
badge('tcl', '#d9131f', 'TCL', 118)
badge('metro', '#d9131f', 'M', 196)
badge('tram', '#7b2c8c', 'T', 196)
define('bus', 2, 2, 0.5, 0.5, null, c => {
  panel(c, 0, 0, 240, 240, 34, white)
  panel(c, 5, 5, 230, 230, 30, '#d9131f')
  coach(c, 120, 150, 168, white, '#d9131f')
  write(c, 'BUS', 120, 196, 56, white)
})
define('timetable', 1, 2, 0.42, 0.62, null, (c, W, H) => {
  panel(c, 0, 0, W, H, 4, '#2b2f33')
  panel(c, 6, 6, W - 12, H - 12, 0, '#f7f6f1')
  panel(c, 6, 6, W - 12, 26, 0, '#d9131f')
  write(c, 'TCL', 34, 19, 17, white)
  for (let column = 0; column < 2; column++) {
    for (let row = 0; row < 15; row++) {
      const x = 16 + column * 70, y = 46 + row * 11.5
      panel(c, x, y, 16, 5, 0, row % 5 ? '#6f757a' : '#d9131f')
      panel(c, x + 22, y, 36, 5, 0, '#a9aeb1')
    }
  }
})
define('plan', 2, 2, 0.8, 0.8, null, c => {
  panel(c, 0, 0, 240, 240, 4, '#2b2f33')
  panel(c, 7, 7, 226, 226, 0, '#f3f1ea')
  c.beginPath()
  c.rect(7, 7, 226, 226)
  c.clip()
  // The two rivers, then the metro and tram lines of the network map.
  stroke(c, [[150, 7], [138, 80], [112, 150], [96, 233]], 13, '#a9cfe6')
  stroke(c, [[52, 7], [84, 70], [84, 140], [96, 190]], 9, '#a9cfe6')
  stroke(c, [[30, 150], [100, 120], [170, 96], [226, 60]], 5, '#e4322b')
  stroke(c, [[110, 20], [106, 110], [140, 200], [170, 226]], 5, '#1d8fd1')
  stroke(c, [[26, 80], [100, 120], [180, 170], [226, 176]], 5, '#f29a1f')
  stroke(c, [[20, 200], [80, 150], [150, 60], [200, 20]], 5, '#3ca24a')
  stroke(c, [[30, 40], [120, 70], [210, 130]], 3, '#7b2c8c')
  stroke(c, [[40, 220], [130, 170], [220, 110]], 3, '#7b2c8c')
  for (const [x, y] of [[100, 120], [106, 110], [140, 200], [170, 96], [80, 150]]) {
    disc(c, x, y, 6, ink)
    disc(c, x, y, 3.5, white)
  }
  panel(c, 7, 7, 226, 20, 0, '#d9131f')
  write(c, 'PLAN DU RÉSEAU', 120, 18, 15, white)
})
const poster = (name, draw) => define(name, 2, 2, 1.16, 1.72, null, (c, W, H) => {
  panel(c, 0, 0, W, H, 3, '#1f2226')
  c.save()
  c.beginPath()
  c.rect(5, 5, W - 10, H - 10)
  c.clip()
  draw(c, W, H)
  c.restore()
})
poster('poster-lumieres', (c, W, H) => {
  const night = c.createLinearGradient(0, 0, 0, H)
  night.addColorStop(0, '#0d1240')
  night.addColorStop(0.62, '#3a1f6b')
  night.addColorStop(1, '#d2572f')
  c.fillStyle = night
  c.fillRect(0, 0, W, H)
  // Fourvière above the lit quays.
  shape(c, [[0, 168], [40, 150], [70, 156], [76, 120], [84, 120], [86, 150], [104, 150], [106, 126],
    [114, 126], [116, 160], [W, 176], [W, H], [0, H]], '#12102c')
  for (let i = 0; i < 46; i++) {
    const x = (i * 61.8) % W, y = 178 + (i * 37.3) % 54
    disc(c, x, y, 1.6 + (i % 3), ['#ffd36b', '#ff8f5a', '#fff2c4', '#8fd8ff'][i % 4])
  }
  write(c, 'FÊTE DES', W / 2, 40, 22, '#ffe9a8', W - 24)
  write(c, 'LUMIÈRES', W / 2, 68, 30, white, W - 20)
  write(c, 'LYON · 8 DÉCEMBRE', W / 2, 100, 11, '#ffd36b', W - 24)
})
poster('poster-guignol', (c, W, H) => {
  c.fillStyle = '#f1e4c6'
  c.fillRect(0, 0, W, H)
  panel(c, 16, 60, W - 32, 122, 0, '#9d1c22')
  for (let i = 0; i < 7; i++) {
    shape(c, [[16 + i * 19, 60], [16 + (i + 1) * 19, 60], [16 + (i + 0.5) * 19, 78]], i % 2 ? '#c9a34a' : '#7a1218')
  }
  panel(c, 44, 96, W - 88, 86, 0, '#2a1c1c')
  disc(c, W / 2, 132, 20, '#f0c8a4')
  panel(c, W / 2 - 22, 104, 44, 12, 4, '#1c1c1c')
  stroke(c, [[W / 2 + 16, 112], [W / 2 + 34, 126]], 4, '#1c1c1c')
  panel(c, W / 2 - 24, 150, 48, 32, 6, '#5a3b22')
  write(c, 'GUIGNOL', W / 2, 32, 26, '#9d1c22', W - 24)
  write(c, 'THÉÂTRE DE LYON', W / 2, 206, 12, '#2a1c1c', W - 24)
  write(c, 'tous les mercredis', W / 2, 226, 10, '#6b5a48', W - 24, 'normal')
})
poster('poster-rhone', (c, W, H) => {
  const sky = c.createLinearGradient(0, 0, 0, H)
  sky.addColorStop(0, '#f4b860')
  sky.addColorStop(0.55, '#f7e3b0')
  sky.addColorStop(0.56, '#3d7fa8')
  sky.addColorStop(1, '#1f4f78')
  c.fillStyle = sky
  c.fillRect(0, 0, W, H)
  disc(c, W * 0.7, 96, 22, '#fff3d0')
  for (let i = 0; i < 4; i++) {
    c.beginPath()
    c.arc(22 + i * 40, 136, 20, Math.PI, 0)
    c.lineWidth = 5
    c.strokeStyle = '#7a5a3c'
    c.stroke()
  }
  panel(c, 0, 132, W, 6, 0, '#7a5a3c')
  write(c, 'LES BERGES', W / 2, 34, 20, '#7a2d1c', W - 24)
  write(c, 'DU RHÔNE', W / 2, 58, 24, '#7a2d1c', W - 24)
  write(c, 'à pied · à vélo', W / 2, 214, 12, white, W - 24)
})
define('ped', 1, 2, 0.2, 0.44, null, (c, W, H) => {
  panel(c, 0, 0, W, H, 10, '#101114')
  disc(c, W / 2, H * 0.27, 42, '#2a0e0e')
  disc(c, W / 2, H * 0.73, 42, '#0c2414')
  // Standing red figure above, walking green figure below.
  disc(c, W / 2, H * 0.27 - 24, 8, '#c8372c')
  stroke(c, [[W / 2, H * 0.27 - 10], [W / 2, H * 0.27 + 8]], 14, '#c8372c')
  stroke(c, [[W / 2 - 4, H * 0.27 + 8], [W / 2 - 4, H * 0.27 + 30]], 7, '#c8372c')
  stroke(c, [[W / 2 + 4, H * 0.27 + 8], [W / 2 + 4, H * 0.27 + 30]], 7, '#c8372c')
  walker(c, W / 2 - 2, H * 0.73 + 32, 66, '#2f9c56')
})
define('contrast', 1, 2, 0.56, 1.26, 'rect', (c, W, H) => {
  panel(c, 0, 0, W, H, 9, white)
  panel(c, 5, 5, W - 10, H - 10, 5, '#111215')
})

// A parked bicycle seen from the side; the white frame takes the tint of the face.
define('bike', 2, 2, 1.75, 1.05, null, (c, W, H) => {
  const at = (u, v) => [120 + u * 137, H - v * 137]
  for (const u of [-0.5, 0.5]) {
    const [x, y] = at(u, 0.345)
    for (let i = 0; i < 14; i++) {
      const a = i * Math.PI / 7 + u
      stroke(c, [[x, y], [x + Math.cos(a) * 40, y + Math.sin(a) * 40]], 0.8, '#c3c8cb')
    }
    for (const [radius, width, colour] of [[43.5, 6.5, '#1d1e21'], [39, 2, '#b4babd']]) {
      c.beginPath()
      c.arc(x, y, radius, 0, 7)
      c.lineWidth = width
      c.strokeStyle = colour
      c.stroke()
    }
    disc(c, x, y, 3, '#5d6367')
  }
  const rear = at(-0.5, 0.345), front = at(0.5, 0.345), crank = at(-0.05, 0.3), seat = at(-0.22, 0.86), head = at(0.33, 0.9)
  stroke(c, [seat, at(-0.24, 0.94)], 3, '#9aa0a3')
  stroke(c, [head, at(0.34, 0.99)], 3, '#9aa0a3')
  stroke(c, [rear, seat, crank, rear], 5.4, white)
  stroke(c, [seat, head, crank], 6, white)
  stroke(c, [head, front], 4.6, white)
  disc(c, ...crank, 7, '#3a3d40')
  stroke(c, [crank, at(0.02, 0.18)], 2.4, '#3a3d40')
  stroke(c, [at(-0.32, 0.95), at(-0.15, 0.95)], 6, '#1d1e21')
  stroke(c, [at(0.3, 0.99), at(0.38, 0.99)], 4, '#1d1e21')
})

// Galvanised reverse of each outline, with its folded rim and clamp rails.
const reverse = (name, outline, rails) => define('back-' + name, 1, 1, 1, name === 'up' || name === 'down' ? 0.866 : 1, null, (c, W, H) => {
  outline(c, 0, '#6f787c')
  outline(c, 7, steel)
  for (const y of rails) panel(c, W * 0.5 - 62, H * y - 7, 124, 14, 0, '#727b7f')
  panel(c, W * 0.5 - 13, H * rails[0] - 12, 26, H * (rails.at(-1) - rails[0]) + 24, 0, '#5d6569')
})
reverse('disc', (c, inset, fill) => disc(c, 120, 120, 120 - inset, fill), [0.34, 0.66])
reverse('oct', (c, inset, fill) => shape(c, octagon(inset), fill), [0.34, 0.66])
reverse('down', (c, inset, fill) => shape(c, triangle(inset * 1.4, true), fill, 14), [0.2, 0.46])
reverse('up', (c, inset, fill) => shape(c, triangle(inset * 1.4), fill, 14), [0.54, 0.8])
reverse('rect', (c, inset, fill) => panel(c, inset, inset, 240 - 2 * inset, 240 - 2 * inset, 16, fill), [0.3, 0.7])

// Shelf packing, tallest cells first. The layout only depends on the list
// above, so the headless audit gets the same coordinates without a canvas.
const cells = new Map()
const shelves = []
let floor = 0
for (const cell of [...definitions].sort((a, b) => b.rows - a.rows)) {
  let shelf = shelves.find(s => s.rows === cell.rows && s.used + cell.columns <= sheet / unit)
  if (!shelf) {
    shelf = { y: floor, rows: cell.rows, used: 0 }
    shelves.push(shelf)
    floor += cell.rows
    if (floor > sheet / unit) throw new Error('Sign sheet is full')
  }
  const x = shelf.used * unit, y = shelf.y * unit
  const w = cell.columns * unit, h = cell.rows * unit
  shelf.used += cell.columns
  cells.set(cell.name, {
    ...cell, x, y, w, h,
    // The quad covers the whole cell: the sign itself plus a clear margin.
    quad: [cell.width / (1 - 2 * margin), cell.height / (1 - 2 * margin)],
    uv: [x / sheet, 1 - (y + h) / sheet, (x + w) / sheet, 1 - y / sheet]
  })
}

export const cell = name => cells.get(name)
export const cellNames = () => [...cells.keys()]

function paint(c) {
  for (const { x, y, w, h, width, height, draw } of cells.values()) {
    // Logical units: 240 for the longest side of the sign.
    const W = 240 * width / Math.max(width, height), H = 240 * height / Math.max(width, height)
    c.save()
    c.beginPath()
    c.rect(x, y, w, h)
    c.clip()
    c.translate(x + w * margin, y + h * margin)
    c.scale(w * (1 - 2 * margin) / W, h * (1 - 2 * margin) / H)
    draw(c, W, H)
    c.restore()
  }
}

let material
export function signMaterial() {
  if (material) return material
  const map = texture(sheet, sheet, paint)
  // Retro-reflective film: the faces keep a little light of their own at night.
  material = new T.MeshLambertMaterial({
    map, emissiveMap: map, emissive: 0xffffff, emissiveIntensity: 0.1,
    vertexColors: true, alphaTest: 0.5, alphaToCoverage: true
  })
  // map-mesh.js lets the meshes of this flag cast shadows: plates shade the pavement.
  material.userData.wall = true
  return material
}

let pane
export function glazing() {
  pane ??= new T.MeshLambertMaterial({
    color: 0xa9c9d2, vertexColors: true, transparent: true, opacity: 0.3, depthWrite: false, side: T.DoubleSide
  })
  return pane
}

export function lightSigns(night) {
  if (material) material.emissiveIntensity = 0.1 + 0.3 * night
}

// OSM traffic_sign values: "FR:B1,M9v2", "fr:B30;B13(3.5t),M6f(sauf riverains)".
// Signs on one support are separated by semicolons, their panels by commas.
function tokens(text, separator) {
  const parts = []
  let depth = 0, start = 0
  for (let i = 0; i <= text.length; i++) {
    const ch = text[i]
    if (ch === '(' || ch === '[') depth++
    else if (ch === ')' || ch === ']') depth = Math.max(0, depth - 1)
    else if (i === text.length || (ch === separator && !depth)) {
      parts.push(text.slice(start, i))
      start = i + 1
    }
  }
  return parts
}

const faces = {
  ab4: 'stop', stop: 'stop', ab3a: 'cedez', ab3b: 'cedez', b1: 'b1', no_entry: 'b1', b0: 'b0',
  b30: 'b30', b51: 'b51', b52: 'b52', living_street: 'b52', b53: 'b53', b54: 'b54', b55: 'b55',
  b6a1: 'b6a1', b6b1: 'b6a1', b6d: 'b6d', b15: 'b15', c18: 'c18', b13: 'b13', maxweight: 'b13',
  maxweightrating: 'b13', b8: 'b8', b2a: 'b2a', b2b: 'b2a<', 'b21-1': 'b21', b21c1: 'b21', 'b21-2': 'b21<',
  b21c2: 'b21<', b21a1: 'b21a', b21a2: 'b21a<', b21b: 'b21b', b22a: 'b22a', b27a: 'b27a', b27b: 'b27a',
  c12: 'c12', c13a: 'c13a', c13d: 'c13a', dead_end: 'c13a', c1a: 'c1a', c1b: 'c1a', c1c: 'c1a', c50: 'c1a',
  c20a: 'c20a', c113: 'c113', c114: 'c113', c115: 'c115', c116: 'c115', a13a: 'a13a', a13b: 'a13b',
  a14: 'a14', a16: 'a16', a17: 'a17', a18: 'a18', a21: 'a21', a2b: 'a2b'
}

// Returns the faces of one support, top first: {face, mirror, panel}, or
// {plate: name} for a street-name plate and {town: name, leaving} for a
// built-up area boundary.
export function signage(value, limit = 30) {
  const support = []
  for (const group of tokens(String(value ?? ''), ';')) {
    let main
    for (const token of tokens(group, ',')) {
      const found = /^\s*(?:f+r\s*:+\s*)?([a-z_]+[0-9a-z_-]*)\s*[([]?(.*?)[)\]]?\s*$/i.exec(token)
      if (!found) continue
      const code = found[1].toLowerCase().replace(/_$/, ''), detail = found[2]
      if (/^m\d/.test(code) || code === 'mc6') {
        if (!main || main.panel) continue
        const text = detail.toLowerCase()
        if (code === 'm9v2') main.panel = 'm9v2'
        else if (/rappel/.test(text)) main.panel = 'rappel'
        else if (/livraison/.test(text) || main.face?.startsWith('b6')) main.panel = 'livraisons'
        else if (/riverain|desserte|résident|service/.test(text)) main.panel = 'riverains'
        else if (code === 'm6c') main.panel = 'payant'
        continue
      }
      if (main) continue
      if (code === 'e60') main = detail ? { plate: detail } : null
      else if (code === 'eb10' || code === 'city_limit') main = { town: detail }
      else if (code === 'eb20') main = { town: detail, leaving: true }
      else if (code === 'maxspeed' || code === 'b14') {
        const stated = parseInt(detail)
        main = { face: 'b14-' + ([30, 50, 70].includes(stated) ? stated : limit) }
      } else {
        const face = faces[code] ?? (/^b\d/.test(code) ? 'b0' : /^a\d/.test(code) ? 'a14' : null)
        if (face) main = { face: face.replace('<', ''), mirror: face.endsWith('<') }
      }
      if (main) support.push(main)
    }
  }
  return support.slice(0, 2)
}
