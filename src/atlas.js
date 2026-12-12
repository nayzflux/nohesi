import { unpack, tileId, size } from './lyon.js'
import water from './map/water.js'
import { liveVehicles } from './tram.js'
import { network, axis, road, destinations, zone } from './road.js'
import { pick } from './gps.js'

const lime = '#d3ff39'
const mapTiles = new Map()
const waterPath = new Path2D()
for (const polygon of unpack(water)) {
  for (const ring of polygon) {
    waterPath.moveTo(ring[0]/10, ring[1]/10)
    for (let i=2;i<ring.length;i+=2) waterPath.lineTo(ring[i]/10,ring[i+1]/10)
    waterPath.closePath()
  }
}
for (const route of network) {
  for (const { a,b,major } of route.segments) {
    const key = tileId(a.x,a.z)
    if (!mapTiles.has(key)) mapTiles.set(key,[new Path2D(),new Path2D(),new Path2D()])
    const path = mapTiles.get(key)[route.loop ? 2 : major ? 1 : 0]
    path.moveTo(a.x,a.z)
    path.lineTo(b.x,b.z)
  }
}
export function drawStreets(ctx, selected, zoom = 1, window) {
  const overview = selected === undefined
  ctx.lineCap = 'round'
  ctx.fillStyle = '#255170'
  ctx.fill(waterPath,'evenodd')
  const visible = []
  if (overview) {
    // Zoomed in, only the tiles inside the window are drawn.
    for (const [key, paths] of mapTiles) {
      const x = Math.floor(key / 1000 + 0.5) * size, z = (key - Math.floor(key / 1000 + 0.5) * 1000) * size
      if (!window || (x + size > window[0] && x < window[2] && z + size > window[1] && z < window[3])) visible.push(paths)
    }
  } else {
    const p = road(selected)
    for (let x=-2;x<=2;x++) for (let z=-2;z<=2;z++) {
      const tile = mapTiles.get(tileId(p.x+x*size,p.z+z*size))
      if (tile) visible.push(tile)
    }
  }
  for (let i=0;i<3;i++) {
    ctx.strokeStyle = ['#49566a','#a9b5c6','#f2b962'][i]
    ctx.lineWidth = (overview ? [7,20,40] : [5,10,12])[i] / zoom ** 0.72
    for (const paths of visible) ctx.stroke(paths[i])
  }
  if (!overview) {
    ctx.strokeStyle = lime
    ctx.lineWidth = 5
    ctx.beginPath()
    for (const p of axis(selected).samples) ctx.lineTo(p.x,p.z)
    ctx.stroke()
  }
}

// The GPS route as a line, on the plan and on the mini-map.
export function drawRoute(ctx, route, width, from = 0) {
  if (!route) return
  ctx.strokeStyle = lime
  ctx.lineWidth = width
  ctx.lineJoin = 'round'
  ctx.beginPath()
  for (let i = from; i < route.points.length; i += 2) ctx.lineTo(route.points[i].x, route.points[i].z)
  ctx.lineTo(route.x, route.z)
  ctx.stroke()
}

let picked = null
let guided = null
export const showRoute = route => { guided = route }

const canvas = document.getElementById('overview')
const ctx = canvas.getContext('2d')
const scale = 0.068
const spots = destinations.map(({ s }) => road(s))
let pins = []
const buttons = []
// The plan can be zoomed with the wheel and dragged; this is its window on the city.
const plan = { zoom: 1, x: 735, z: 1015 }

function project({ x, z }) {
  const k = scale * plan.zoom
  return [480 + (x - plan.x) * k, 480 + (z - plan.z) * k]
}
const unproject = (px, py) => [plan.x + (px - 480) / (scale * plan.zoom), plan.z + (py - 480) / (scale * plan.zoom)]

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
  const k = scale * plan.zoom
  ctx.translate(480 - plan.x * k, 480 - plan.z * k)
  ctx.scale(k, k)
  drawStreets(ctx, undefined, plan.zoom, [...unproject(0, 0), ...unproject(960, 960)])
  drawRoute(ctx, guided, 70 / plan.zoom ** 0.72, guided?.index)
  for (const v of liveVehicles) {
    ctx.fillStyle=v.tram?'#ff5977':'#4de3d5'
    ctx.fillRect(v.x-45,v.z-45,90,90)
    label(v.line,v.x,v.z-60,'white',155)
  }
  ctx.restore()
  for (const [name, x, z, height] of [['VILLEURBANNE', 3985, -3176, 23], ['LYON', -3162, -309, 33], ['GERLAND', 985, 2559, 22],
    ['CROIX-ROUSSE', -400, -2500, 18], ['PART-DIEU', 1700, -150, 18], ['CONFLUENCE', -1900, 2700, 18]]) {
    if (height < 20 && plan.zoom < 1.8) continue
    label(name, ...project({ x, z }), '#8294ad', height)
  }
  pins = spots.map(project)
  label('N ↑', 891, 59, '#fff', 29)
  const bar = plan.zoom > 3.5 ? 100 : 1000
  label(bar === 100 ? '100 m' : '1 km', 104, 882, '#abbcd2', 23)
  ctx.fillStyle = '#abbcd2'
  ctx.fillRect(65, 909, bar * scale * plan.zoom, 4)
  const [x, y] = project(game.car)
  ctx.beginPath()
  ctx.arc(x, y, 29, 0, Math.PI * 2)
  ctx.lineWidth = 7
  ctx.strokeStyle = lime
  ctx.stroke()
  for (const [spot, color] of [[guided, lime], [picked, '#ff5977']]) {
    if (!spot) continue
    const [px, py] = project(spot)
    ctx.beginPath()
    ctx.moveTo(px, py)
    ctx.lineTo(px - 13, py - 34)
    ctx.arc(px, py - 38, 13, Math.PI, 0)
    ctx.closePath()
    ctx.fillStyle = color
    ctx.fill()
    ctx.lineWidth = 3
    ctx.strokeStyle = '#101621'
    ctx.stroke()
  }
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

export function bindMap(currentGame, start, onPick) {
  destinations.forEach(({ label, s, reverse }, index) => {
    const button = document.createElement('button')
    button.textContent = label
    button.dataset.number = index + 1
    button.onfocus = button.onmouseenter = () => overview(currentGame(), index)
    button.onclick = () => start({ s, reverse, label })
    buttons.push(button)
    document.getElementById('departures').append(button)
  })
  function findPin(event) {
    const factor = canvas.width / canvas.clientWidth
    return pins.findIndex(([x, y]) => Math.hypot(event.offsetX * factor - x, event.offsetY * factor - y) < 23)
  }
  let drag = null
  let moved = false
  canvas.onwheel = event => {
    event.preventDefault()
    const factor = canvas.width / canvas.clientWidth
    const px = event.offsetX * factor, py = event.offsetY * factor
    const [x, z] = unproject(px, py)
    plan.zoom = Math.min(14, Math.max(1, plan.zoom * Math.exp(-event.deltaY * 0.0016)))
    // Keep the point under the cursor where it is.
    plan.x = x - (px - 480) / (scale * plan.zoom)
    plan.z = z - (py - 480) / (scale * plan.zoom)
    overview(currentGame())
  }
  canvas.onpointerdown = event => {
    drag = { x: event.clientX, y: event.clientY }
    moved = false
    canvas.setPointerCapture(event.pointerId)
  }
  canvas.onpointerup = () => { drag = null }
  canvas.onmousemove = event => {
    if (drag) {
      const factor = canvas.width / canvas.clientWidth / (scale * plan.zoom)
      if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) > 4) moved = true
      if (moved) {
        plan.x -= (event.clientX - drag.x) * factor
        plan.z -= (event.clientY - drag.y) * factor
        drag = { x: event.clientX, y: event.clientY }
        overview(currentGame())
      }
      return
    }
    const index = findPin(event)
    canvas.style.cursor = index < 0 ? 'crosshair' : 'pointer'
    overview(currentGame(), index)
  }
  // A click anywhere selects the closest street; the caller offers to teleport or to be guided there.
  canvas.onclick = event => {
    if (moved) return
    const index = findPin(event)
    if (index >= 0) {
      const { s, label, reverse } = destinations[index]
      picked = { s, label, reverse, ...road(s) }
    } else {
      const factor = canvas.width / canvas.clientWidth
      const [x, z] = unproject(event.offsetX * factor, event.offsetY * factor)
      const spot = pick(x, z)
      if (!spot) return
      picked = { s: spot.s, label: zone(spot.s), ...road(spot.s) }
    }
    onPick(picked)
    overview(currentGame(), index)
  }
}
