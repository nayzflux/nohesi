import { unpack, tileId, size } from './lyon.js'
import water from './map/water.js'
import { liveVehicles } from './tram.js'
import { network, axis, road, destinations } from './road.js'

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
export function drawStreets(ctx, selected) {
  const overview = selected === undefined
  ctx.lineCap = 'round'
  ctx.fillStyle = '#255170'
  ctx.fill(waterPath,'evenodd')
  const visible = []
  if (overview) visible.push(...mapTiles.values())
  else {
    const p = road(selected)
    for (let x=-2;x<=2;x++) for (let z=-2;z<=2;z++) {
      const tile = mapTiles.get(tileId(p.x+x*size,p.z+z*size))
      if (tile) visible.push(tile)
    }
  }
  for (let i=0;i<3;i++) {
    ctx.strokeStyle = ['#49566a','#a9b5c6','#f2b962'][i]
    ctx.lineWidth = (overview ? [7,20,40] : [5,10,12])[i]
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

const canvas = document.getElementById('overview')
const ctx = canvas.getContext('2d')
const scale = 0.068
const pins = destinations.map(({ s }) => project(road(s)))
const buttons = []

function project({ x, z }) {
  return [430 + x * scale, 411 + z * scale]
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
  ctx.translate(430, 411)
  ctx.scale(scale, scale)
  drawStreets(ctx)
  for (const v of liveVehicles) {
    ctx.fillStyle=v.tram?'#ff5977':'#4de3d5'
    ctx.fillRect(v.x-45,v.z-45,90,90)
    label(v.line,v.x,v.z-60,'white',155)
  }
  ctx.restore()
  label('VILLEURBANNE', 701, 195, '#8294ad', 23)
  label('LYON', 215, 390, '#8294ad', 33)
  label('GERLAND', 497, 585, '#8294ad', 22)
  label('N ↑', 891, 59, '#fff', 29)
  label('1 km', 104, 882, '#abbcd2', 23)
  ctx.fillStyle = '#abbcd2'
  ctx.fillRect(65, 909, 68, 4)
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
