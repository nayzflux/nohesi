import { rivers } from './lyon.js'
import { network, axis, road, destinations } from './road.js'

const lime = '#d3ff39'
const streets = network.map(route => {
  const path = new Path2D()
  route.samples.forEach((point, index) => {
    if (index % 5 === 0 || index === route.samples.length - 1) path.lineTo(point.x, point.z)
  })
  return path
})

const waterways = rivers.map(river => {
  const path = new Path2D()
  for (const [x, z] of river.points) path.lineTo(x, z)
  return { path, width: river.width }
})

export function drawStreets(ctx, selected) {
  const overview = selected === undefined
  ctx.lineJoin = 'round'
  ctx.lineCap = 'round'
  ctx.strokeStyle = '#255170'
  for (const water of waterways) {
    ctx.lineWidth = water.width
    ctx.stroke(water.path)
  }
  for (const route of network) {
    const major = route.loop || route.id >= 18 || route.id === 11
    ctx.strokeStyle = major ? '#f2b962' : '#a9b5c6'
    ctx.lineWidth = overview ? major ? 58 : 32 : major ? 24 : 17
    ctx.stroke(streets[route.id])
  }
  if (!overview) {
    ctx.strokeStyle = lime
    ctx.lineWidth = 6
    ctx.stroke(streets[axis(selected).id])
  }
}

const canvas = document.getElementById('overview')
const ctx = canvas.getContext('2d')
const scale = 0.079
const pins = destinations.map(({ s }) => project(road(s)))
const buttons = []

function project({ x, z }) {
  return [391 + x * scale, 355 + z * scale]
}

function label(text, x, y, color, size) {
  ctx.fillStyle = color
  ctx.font = 'bold ' + size + 'px Barlow, sans-serif'
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillText(text, x, y)
}

export function overview(game, focus = -1) {
  ctx.fillStyle = '#101621'
  ctx.fillRect(0, 0, 960, 960)
  ctx.fillStyle = '#1a2230'
  for (let i = 0; i < 960; i += 79) {
    ctx.fillRect(i, 0, 1, 960)
    ctx.fillRect(0, i, 960, 1)
  }
  ctx.save()
  ctx.translate(391, 355)
  ctx.scale(scale, scale)
  drawStreets(ctx)
  ctx.restore()
  label('VILLEURBANNE', 701, 195, '#8294ad', 23)
  label('LYON', 272, 365, '#8294ad', 33)
  label('GERLAND', 497, 585, '#8294ad', 22)
  label('N ↑', 891, 59, '#fff', 29)
  label('1 km', 104, 882, '#abbcd2', 23)
  ctx.fillStyle = '#abbcd2'
  ctx.fillRect(65, 909, 79, 4)
  const [x, y] = project(game.car)
  ctx.beginPath()
  ctx.arc(x, y, 29, 0, Math.PI * 2)
  ctx.lineWidth = 7
  ctx.strokeStyle = lime
  ctx.stroke()
  pins.forEach(([px, py], index) => {
    const active = index === focus
    ctx.beginPath()
    ctx.arc(px, py, active ? 25 : 19, 0, Math.PI * 2)
    ctx.fillStyle = active ? lime : '#f6f7fa'
    ctx.fill()
    label(index + 1, px, py, '#101621', 23)
  })
  buttons.forEach((button, index) => button.classList.toggle('selected', focus === index))
}

export function bindMap(currentGame, start) {
  destinations.forEach(({ label, s }, index) => {
    const button = document.createElement('button')
    button.textContent = label
    button.dataset.number = index + 1
    button.onfocus = button.onmouseenter = () => overview(currentGame(), index)
    button.onclick = () => start(s)
    buttons.push(button)
    document.getElementById('departures').append(button)
  })
  function findPin(event) {
    const factor = canvas.width / canvas.clientWidth
    return pins.findIndex(([x, y]) => Math.hypot(event.offsetX * factor - x, event.offsetY * factor - y) < 23)
  }
  canvas.onmousemove = event => {
    const index = findPin(event)
    canvas.style.cursor = index < 0 ? 'default' : 'pointer'
    overview(currentGame(), index)
  }
  canvas.onclick = event => {
    const index = findPin(event)
    if (index >= 0) start(destinations[index].s)
  }
}
