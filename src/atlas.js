import { rivers } from './lyon.js'
import { network, axis, road, destinations, chunksNear, section, PX, PZ } from './road.js'

const lime = '#d3ff39'
// Line width in metres and colour for each class of street.
const widths = [30, 26, 20, 16, 13, 9, 8]
const tints = ['#f2b962', '#f2b962', '#e9d6a8', '#c9d2de', '#a9b5c6', '#8492a6', '#8492a6']
const paths = new Map()

function pathOf(route) {
  let path = paths.get(route.id)
  if (!path) {
    path = new Path2D()
    const last = route.first + route.count - 1
    for (let g = route.first; g < last; g += 3) path.lineTo(PX[g], PZ[g])
    path.lineTo(PX[last], PZ[last])
    paths.set(route.id, path)
  }
  return path
}

const rank = route => section(route.first + (route.count >> 1)).kind
const waterways = rivers.map(river => {
  const path = new Path2D()
  for (const [x, z] of river.points) path.lineTo(x, z)
  return { path, width: river.width }
})

function water(ctx) {
  ctx.lineJoin = 'round'
  ctx.lineCap = 'round'
  ctx.strokeStyle = '#255170'
  for (const river of waterways) {
    ctx.lineWidth = river.width
    ctx.stroke(river.path)
  }
}

// Streets around the car for the rotating mini-map, the current one highlighted.
export function drawStreets(ctx, selected, car) {
  water(ctx)
  const nearby = new Set()
  for (const chunk of chunksNear(car.x, car.z, 300)) nearby.add(axis(chunk.start))
  const routes = [...nearby].sort((a, b) => rank(b) - rank(a))
  for (const route of routes) {
    const k = rank(route)
    ctx.strokeStyle = tints[k]
    ctx.lineWidth = widths[k]
    ctx.stroke(pathOf(route))
  }
  ctx.strokeStyle = lime
  ctx.lineWidth = 6
  ctx.stroke(pathOf(axis(selected)))
}

const canvas = document.getElementById('overview')
const ctx = canvas.getContext('2d')
const scale = 0.0721
const origin = [74 + 4608 * scale, 6144 * scale]
const pins = destinations.map(({ s }) => project(road(s)))
const buttons = []
let plan

function project({ x, z }) {
  return [origin[0] + x * scale, origin[1] + z * scale]
}

// The whole network is drawn once; later openings only add the pins.
function background() {
  if (plan) return plan
  plan = document.createElement('canvas')
  plan.width = plan.height = 960
  const c = plan.getContext('2d')
  c.fillStyle = '#101621'
  c.fillRect(0, 0, 960, 960)
  c.save()
  c.translate(origin[0], origin[1])
  c.scale(scale, scale)
  water(c)
  c.fillStyle = '#131a27'
  for (let k = 6; k >= 0; k--) {
    c.strokeStyle = tints[k]
    c.lineWidth = [44, 40, 30, 22, 17, 11, 11][k]
    for (const route of network) if (rank(route) === k) c.stroke(pathOf(route))
  }
  c.restore()
  return plan
}

function label(text, x, y, color, size) {
  ctx.lineWidth = 5
  ctx.strokeStyle = '#101621'
  ctx.fillStyle = color
  ctx.font = 'bold ' + size + 'px Barlow, sans-serif'
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.strokeText(text, x, y)
  ctx.fillText(text, x, y)
}

export function overview(game, focus = -1) {
  ctx.drawImage(background(), 0, 0)
  for (const [name, x, z, size] of [
    ['VILLEURBANNE', 3600, -1750, 21], ['LYON', -300, 420, 30], ['GERLAND', 250, 3900, 19],
    ['CROIX-ROUSSE', -350, -2350, 17], ['VAISE', -2500, -2500, 17], ['BRON', 5700, 2500, 19],
    ['CALUIRE', 500, -3900, 17], ['OULLINS', -2100, 5200, 17]
  ]) label(name, ...project({ x, z }), '#93a6c0', size)
  label('N ↑', 905, 46, '#fff', 27)
  label('1 km', 106, 912, '#abbcd2', 21)
  ctx.fillStyle = '#abbcd2'
  ctx.fillRect(70, 932, 72, 4)
  const [x, y] = project(game.car)
  ctx.beginPath()
  ctx.arc(x, y, 24, 0, Math.PI * 2)
  ctx.lineWidth = 6
  ctx.strokeStyle = lime
  ctx.stroke()
  pins.forEach(([px, py], index) => {
    const active = index === focus
    ctx.beginPath()
    ctx.arc(px, py, active ? 21 : 15, 0, Math.PI * 2)
    ctx.fillStyle = active ? lime : '#f6f7fa'
    ctx.fill()
    ctx.fillStyle = '#101621'
    ctx.font = 'bold 18px Barlow, sans-serif'
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText(index + 1, px, py + 1)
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
    return pins.findIndex(([x, y]) => Math.hypot(event.offsetX * factor - x, event.offsetY * factor - y) < 19)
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
