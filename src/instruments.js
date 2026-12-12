import * as T from 'three'
import { zone } from './road.js'
import { mesh } from './graphics.js'

// The two LCD panels share a single texture. Their bezels, the instrument
// hood, and all other interior parts are separate geometry.
export function createDisplays() {
  const canvas = document.createElement('canvas')
  canvas.width = 1024
  canvas.height = 960
  const ctx = canvas.getContext('2d')
  ctx.scale(2, 2)
  const map = new T.CanvasTexture(canvas)
  map.colorSpace = T.SRGBColorSpace
  map.generateMipmaps = false
  map.minFilter = T.LinearFilter
  const material = new T.MeshBasicMaterial({ map })

  function screen(parent, width, height, navigation = false) {
    const geo = new T.PlaneGeometry(width, height)
    const uv = geo.attributes.uv
    const top = navigation ? 256 : 0
    const w = navigation ? 358 : 512
    const h = navigation ? 214 : 256
    for (let i = 0; i < uv.count; i++) {
      const row = top + (1 - uv.getY(i)) * h
      uv.setXY(i, uv.getX(i) * w / 512, 1 - row / 480)
    }
    return mesh(parent, geo, material)
  }

  const yellow = '#ffcb26'
  const white = '#f6f7fa'

  function shade(x1, y1, x2, y2, ...colors) {
    const gradient = ctx.createLinearGradient(x1, y1, x2, y2)
    colors.forEach((value, i) => gradient.addColorStop(i / (colors.length - 1), value))
    return gradient
  }

  function shape(path, fill, stroke, weight = 1) {
    const outline = new Path2D(path)
    if (fill) {
      ctx.fillStyle = fill
      ctx.fill(outline)
    }
    if (stroke) {
      ctx.lineWidth = weight
      ctx.strokeStyle = stroke
      ctx.stroke(outline)
    }
  }

  function panel(x, y, w, h, r, color) {
    ctx.beginPath()
    ctx.roundRect(x, y, w, h, r)
    ctx.fillStyle = color
    ctx.fill()
  }

  function ring(x, y, radius, color, weight = 0, start = 0, end = Math.PI * 2) {
    ctx.beginPath()
    ctx.arc(x, y, radius, start, end)
    if (weight) {
      ctx.lineWidth = weight
      ctx.strokeStyle = color
      ctx.stroke()
    } else {
      ctx.fillStyle = color
      ctx.fill()
    }
  }

  function text(value, x, y, size, color = white, font = 'Barlow') {
    ctx.fillStyle = color
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.font = 'bold ' + size + 'px ' + font + ', sans-serif'
    ctx.fillText(value, x, y, 126)
  }

  function instruments(game) {
    const { car, aids } = game
    const speed = Math.round(Math.abs(car.speed) * 3.6)
    ctx.save()
    ctx.translate(256, 132)
    for (const side of [-1, 1]) {
      const x = side * 155
      ring(x, 0, 79, '#191e28')
      ring(x, 0, 78, '#969ba1', 2)
      ring(x, 0, 70, '#080d15')
      ring(x, 0, 62, '#525765', 5, 2.67, 6.76)
      const value = side < 0 ? car.brakePressure : car.throttle
      ring(x, 0, 62, side < 0 ? '#f7533e' : '#9fea60', 6, 2.67, 2.67 + 4.09 * value)
    }
    text('GT3 RS', -149, -23, 18, yellow)
    text(aids.abs ? 'ABS' : 'ABS OFF', -147, 1, 15, car.absActive ? yellow : white)
    text(aids.tc ? 'TC' : 'TC OFF', -147, 23, 15, car.tcActive ? yellow : white)
    text('SPORT', 148, -23, 15, yellow)
    text((Math.hypot(car.ax, car.ay) / 9.81).toFixed(2) + ' G', 147, 4, 17)
    text((game.distance / 1000).toFixed(1) + ' km', 147, 27, 14, '#bac6d3')

    ring(0, 0, 108, '#090a0d')
    ring(0, 0, 104, shade(0, -104, 0, 104, '#d6d3cf', '#16161d', '#a8a8ad'), 6)
    ring(0, 0, 98, shade(0, -90, 0, 95, '#35363c', '#0b0f16', '#12141b'))
    const angle = n => Math.PI * (0.76 + 0.165 * n)
    ring(0, 0, 90, '#ff3428', 10, angle(8), angle(9))
    for (let i = 0; i <= 45; i++) {
      const a = angle(i / 5)
      ctx.save()
      ctx.rotate(a)
      panel(81, -1, i % 5 ? 7 : 12, i % 5 ? 1 : 3, 0, white)
      ctx.restore()
      if (i % 5 === 0) text(i / 5, Math.cos(a) * 69, Math.sin(a) * 69, 18)
    }
    ctx.save()
    ctx.rotate(angle(car.rpm / 1000))
    shape('M-16 -5 L92 -1 L92 1 L-16 5 Z', '#ff3824')
    ctx.restore()
    ring(0, 0, 26, '#030509')
    text(car.speed < -0.3 ? 'R' : car.gear, 0, 0, 36, yellow)
    text(speed, 0, 50, 45, white, '"Barlow Condensed"')
    text('km/h', 0, 78, 14)
    for (let i = 0; i < 9; i++) {
      const color = i < 4 ? '#82e662' : i < 7 ? yellow : '#ff4137'
      ring((i - 4) * 9, -38, 3.2, car.rpm > 5200 + i * 430 ? color : '#36383f')
    }
    ctx.restore()
  }

  function consoleDisplay(game) {
    ctx.save()
    ctx.translate(0, 256)
    panel(0, 0, 358, 214, 17, '#60616d')
    panel(3, 3, 352, 208, 16, '#05060b')
    panel(16, 16, 326, 182, 6, '#151c28')
    ctx.drawImage(document.getElementById('map'), 187, 29, 155, 155)
    text('LYON', 119, 52, 18, yellow)
    const name = zone(game.location.s).split(' ')
    const split = name.findIndex((_, i) => name.slice(0, i + 1).join(' ').length > 13)
    const lines = split > 0 ? [name.slice(0, split), name.slice(split)] : [name]
    lines.forEach((line, i) => {
      text(line.join(' '), 119, 91 + i * 23, 18)
    })
    panel(69, 142, 100, 2, 0, '#455061')
    text('NAV    •    GPS', 119, 166, 13, '#d1dce8')
    ctx.restore()
  }

  function update(game) {
    ctx.fillStyle = '#07080c'
    ctx.fillRect(0, 0, 512, 480)
    instruments(game)
    consoleDisplay(game)
    map.needsUpdate = true
  }
  return { screen, update }
}
