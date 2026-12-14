import { searchShops } from './shop-search.js'
import { searchAddresses } from './commerce-addresses.js'
import { unpack, tileId, size } from './lyon.js'
import water from './map/water.js'
import { liveVehicles } from './tram.js'
import { network, axis, road, destinations, zone } from './road.js'
import { pick, metres } from './gps.js'
import { bindTimetable } from './timetable-panel.js'

const get = id => document.getElementById(id)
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
const roads = new Map()
for (const route of network) {
  for (const q of route.segments) {
    const { a,b,major,bridge,tunnel } = q
    if (!q.private && !tunnel && q.name && !/^Route à |^Bretelle$/.test(q.name)) {
      if (!roads.has(q.name)) roads.set(q.name, [])
      roads.get(q.name).push(q)
    }
    const key = tileId(a.x,a.z)
    if (!mapTiles.has(key)) mapTiles.set(key,Array.from({length: 5}, () => new Path2D()))
    const path = mapTiles.get(key)[tunnel ? 0 : bridge ? 4 : route.loop ? 3 : major ? 2 : 1]
    path.moveTo(a.x,a.z)
    path.lineTo(b.x,b.z)
  }
}
export function drawStreets(ctx, selected, zoom = 1, window) {
  const overview = selected === undefined
  ctx.lineCap = 'round'
  ctx.fillStyle = '#1c5779'
  ctx.fill(waterPath,'evenodd')
  const visible = []
  if (overview) {
    // Zoomed in, only the tiles inside the window are drawn.
    for (const [key, paths] of mapTiles) {
      const x = Math.floor(key / 1000 + 0.5) * size, z = (key - Math.floor(key / 1000 + 0.5) * 1000) * size
      if (!window || (x+size+20 > window[0] && x-20 < window[2] && z+size+20 > window[1] && z-20 < window[3])) visible.push(paths)
    }
  } else {
    const p = road(selected)
    for (let x=-2;x<=2;x++) for (let z=-2;z<=2;z++) {
      const tile = mapTiles.get(tileId(p.x+x*size,p.z+z*size))
      if (tile) visible.push(tile)
    }
  }
  for (let i=0;i<5;i++) {
    if (i===0) ctx.setLineDash(overview ? [42/zoom,38/zoom] : [8,6])
    const thickness = (overview ? [16,9,21,34,21] : [7,5,10,12,10])[i] / zoom ** 0.72
    if (i===4) {
      ctx.strokeStyle='#131c2c'
      ctx.lineWidth=thickness*2.15
      for (const paths of visible) ctx.stroke(paths[i])
    }
    ctx.strokeStyle = ['#8695ab','#455469','#90a0b7','#efb96b','#b6c1d2'][i]
    ctx.lineWidth = thickness
    for (const paths of visible) ctx.stroke(paths[i])
    if (i===0) ctx.setLineDash([])
  }
  if (!overview) {
    ctx.strokeStyle = '#d7e3f3'
    ctx.lineWidth = 5
    ctx.beginPath()
    for (const p of axis(selected).samples) ctx.lineTo(p.x,p.z)
    ctx.stroke()
  }
}

// The GPS route as a line, on the plan and on the mini-map.
export function drawRoute(ctx, route, width, from = 0, range = Infinity) {
  if (!route) return
  ctx.lineJoin = 'round'
  ctx.beginPath()
  for (let i = from; i < route.points.length; i++) {
    const p = route.points[i]
    ctx.lineTo(p.x,p.z)
    if (p.at-route.points[from].at > range) break
  }
  ctx.strokeStyle = '#101925'
  ctx.lineWidth = width * 1.65
  ctx.stroke()
  ctx.strokeStyle = lime
  ctx.lineWidth = width
  ctx.stroke()
}

let preview = null
let picked = null
let guided = null
export function showRoute(route) {
  guided = route
  preview = picked = null
  get('fitRoute').hidden = !guided
}
export function previewRoute(route) {
  preview = route
  get('fitRoute').hidden = !(preview || guided)
}

const canvas = document.getElementById('overview')
const ctx = canvas.getContext('2d')
const scale = 0.068
const spots = destinations.map(({ s }) => road(s))
let pins = []
let transport
const buttons = []
// The plan can be zoomed with the wheel and dragged; this is its window on the city.
const initial = { zoom: 1, x: 735, z: 1015 }
const plan = {...initial}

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
  const route=preview ?? guided
  drawRoute(ctx, route, 94/plan.zoom**.87, route?.index)
  game.worksites?.paint(ctx,k)
  ctx.restore()
  const [x,y]=project(game.car)
  if(transport?.active){
    pins=[]
    transport.draw(ctx)
  }else drawLocations(x,y,focus)
  drawPosition(x,y,k,game.car.yaw)
  buttons.forEach((button,index)=>button.classList.toggle('selected',focus===index))
}

function drawLocations(x,y,focus) {
  // Keep the map legible with a full live TCL feed, at every zoom.
  const markers = new Set()
  for (const v of liveVehicles) {
    if (plan.zoom < 2 && !v.tram) continue
    const [x,y]=project(v)
    if(x<0||y<0||x>960||y>960) continue
    const key=Math.floor(x/48)*100+Math.floor(y/32)
    if(markers.has(key))continue
    markers.add(key)
    ctx.fillStyle=v.tram?'#ff5977':'#4de3d5'
    ctx.fillRect(x-4,y-4,8,8)
    if(plan.zoom>4)label(v.line,x,y-17,'white',19)
  }
  for (const [name, x, z, height] of [['VILLEURBANNE', 3985, -3176, 23], ['LYON', -3162, -309, 33], ['GERLAND', 985, 2559, 22],
    ['CROIX-ROUSSE', -400, -2500, 18], ['PART-DIEU', 1700, -150, 18], ['CONFLUENCE', -1900, 2700, 18]]) {
    if (height < 20 && plan.zoom < 1.8) continue
    label(name, ...project({ x, z }), '#8294ad', height)
  }
  const occupied=[[x,y]]
  if (picked) occupied.push(project(picked))
  if (guided) occupied.push(project(guided))
  // Use short leader lines to separate the central pins at small scales.
  pins = spots.map(spot=>{
    const [u,v]=project(spot)
    if (u<0 || u>960 || v<0 || v>960) return [u,v]
    let px=u,py=v
    for(let i=0;i<160;i++) {
      if(occupied.every(([a,b])=>(a-px)**2+(b-py)**2>46**2))break
      const step=18*Math.sqrt(i+1)
      px=u+step*Math.cos(i*2.4)
      py=v+step*Math.sin(i*2.4)
    }
    if(px!==u) {
      ctx.beginPath()
      ctx.moveTo(u,v)
      ctx.lineTo(px,py)
      ctx.lineWidth=3
      ctx.strokeStyle='#b8c6df99'
      ctx.stroke()
    }
    occupied.push([px,py])
    return [px,py]
  })
  pins.forEach(([px,py],index)=>{
    const active=index===focus || picked?.s===destinations[index].s
    ctx.beginPath()
    ctx.arc(px,py,active?23:19,0,Math.PI*2)
    ctx.lineWidth=3
    ctx.strokeStyle='#101621'
    ctx.stroke()
    ctx.fillStyle=active?lime:'#f6f7fa'
    ctx.fill()
    label(index+1,px,py,'#101621',23)
  })
  for(const [spot,color] of [[guided,lime],[picked,'#ff738b']]){
    if(!spot)continue
    const [px,py]=project(spot)
    ctx.beginPath()
    ctx.moveTo(px,py)
    ctx.lineTo(px-15,py-29)
    ctx.arc(px,py-34,16,Math.PI,0)
    ctx.closePath()
    ctx.fillStyle=color
    ctx.fill()
    ctx.lineWidth=3
    ctx.strokeStyle='#101621'
    ctx.stroke()
    ctx.beginPath()
    ctx.arc(px,py-34,6,0,Math.PI*2)
    ctx.fillStyle='#101621'
    ctx.fill()
  }
}

function drawPosition(x,y,k,yaw) {
  ctx.save()
  ctx.translate(x,y)
  ctx.rotate(yaw)
  ctx.beginPath()
  ctx.moveTo(0,-25)
  ctx.lineTo(-18,18)
  ctx.lineTo(0,11)
  ctx.lineTo(18,18)
  ctx.closePath()
  ctx.lineWidth=8
  ctx.strokeStyle='#101621'
  ctx.stroke()
  ctx.fillStyle=lime
  ctx.fill()
  ctx.restore()
  ctx.fillStyle='#101621db'
  ctx.fillRect(22,22,82,50)
  label('N ↑',63,46,'white',27)
  const bar=[2000,1000,500,200,100,50].find(d=>d*k<=145)
  ctx.fillStyle='#101621db'
  ctx.fillRect(22,858,184,80)
  label(metres(bar),114,888,'#d1e1f3',23)
  ctx.fillRect(114-bar*k/2,912,bar*k,4)
}

const normalize = text=>text.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]+/g,' ').trim()
const names = [...roads.keys()].map(label=>({label,query:normalize(label)}))

function matches(input,car) {
  const match=normalize(input)
  if(!match)return []
  const result=destinations.filter(d=>normalize(d.label).includes(match))
  for (const {label,query} of names) {
    if (!query.includes(match))continue
    let best=Infinity, s
    for(const q of roads.get(label)){
      const d=(q.a.x-car.x)**2+(q.a.z-car.z)**2
      if(d<best){best=d;s=q.s+q.len/2}
    }
    result.push({label,s,distance:Math.sqrt(best)})
  }
  return result.sort((a,b)=>(a.distance??-1)-(b.distance??-1)).slice(0,40)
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
  const refresh=()=>overview(currentGame())
  function choose(spot,centre=false){
    picked={...spot,...road(spot.s)}
    if(centre)Object.assign(plan,{x:picked.x,z:picked.z,zoom:Math.max(plan.zoom,5)})
    onPick(picked)
    refresh()
  }
  transport=bindTimetable({plan,project,currentGame,choose,refresh})
  const input=get('streetSearch')
  const results=get('streetResults')
  const departures=get('departures')
  let request=0
  async function search(){
    const id=++request
    const text=input.value.trim()
    const filtering=Boolean(text)
    const car=currentGame().car
    const found=filtering?matches(text,car):[]
    const shops=filtering?searchShops(text,car):[]
    let addresses=[]
    if(filtering&&/\d/.test(text)) {
      // Only a numbered query loads the public entrance index. Never let
      // an old response select a previous search when Enter is pressed.
      departures.hidden=true
      results.hidden=false
      results.textContent='Recherche de l’adresse…'
      addresses=await searchAddresses(text).catch(()=>[])
      if(request!==id||input.value.trim()!==text)return
    }
    if(addresses.length||shops.length){
      const entries=[], businesses=[]
      for(const {label,x,z,street,exact} of [...addresses,...shops]){
        const same=roads.get(street)
        let at, gap=Infinity
        for(const q of same??[]){
          if(q.private||q.tunnel||q.bridge)continue
          const d=Math.min(q.len,Math.max(0,(x-q.a.x)*q.dx+(z-q.a.z)*q.dz))
          const away=Math.hypot(x-q.a.x-d*q.dx,z-q.a.z-d*q.dz)
          if(away<gap){gap=away;at=q.s+d}
        }
        const shop=exact!==undefined
        const target=gap<55?{s:at}:shop?null:pick(x,z)
        if(!target||target.distance>160)continue
        const item={label,s:target.s,distance:Math.hypot(car.x-x,car.z-z),shop}
        if(!shop||exact)entries.push(item)
        else businesses.push(item)
      }
      found.unshift(...entries)
      // Keep street matches ahead of partial business names, but surface
      // some storefronts even when a neighbourhood has many similar roads.
      found.splice(Math.min(found.length,entries.length+4),0,...businesses)
      if(entries.length)found.length=Math.min(10,found.length)
    }
    departures.hidden=filtering
    results.hidden=!filtering
    results.replaceChildren()
    get('resultTitle').textContent=filtering?'DESTINATIONS':'DÉPARTS RAPIDES'
    get('resultCount').textContent=filtering?found.length:destinations.length
    if(!filtering)return
    if(!found.length)results.textContent='Aucun résultat dans la zone de jeu.'
    for(const spot of found) {
      const row=document.createElement('button')
      row.textContent=spot.label
      if(spot.shop){row.dataset.shop='true';row.title=spot.label}
      const note=document.createElement('span')
      note.textContent=spot.distance===undefined?'Repère':metres(spot.distance)
      row.append(note)
      row.onclick=()=>choose(spot,true)
      results.append(row)
    }
  }
  input.oninput=search
  input.onkeydown=e=>{
    e.stopPropagation()
    if(e.key==='Enter')results.firstElementChild?.click()
    if(e.key==='ArrowDown'){e.preventDefault();results.firstElementChild?.focus()}
    if(e.key==='Escape' && input.value){e.preventDefault();input.value='';search()}
  }
  results.onkeydown=e=>{
    if(e.key==='ArrowDown'||e.key==='ArrowUp'){
      e.preventDefault()
      ;(e.key==='ArrowDown'?e.target.nextElementSibling:e.target.previousElementSibling??input)?.focus()
    }
  }
  search()
  get('zoomIn').onclick=()=>{plan.zoom=Math.min(14,plan.zoom*1.6);refresh()}
  get('zoomOut').onclick=()=>{plan.zoom=Math.max(1,plan.zoom/1.6);refresh()}
  get('locateCar').onclick=()=>{
    const {x,z}=currentGame().car
    Object.assign(plan,{x,z,zoom:Math.max(4,plan.zoom)})
    refresh()
  }
  get('fitCity').onclick=()=>{Object.assign(plan,initial);refresh()}
  get('fitRoute').onclick=()=>{
    const route=preview??guided
    if(!route)return
    let l=Infinity,r=-Infinity,t=Infinity,b=-Infinity
    for(let i=route.index;i<route.points.length;i++){
      const {x,z}=route.points[i]
      l=Math.min(l,x);r=Math.max(r,x);t=Math.min(t,z);b=Math.max(b,z)
    }
    // Reserve room on the right for the map controls in short windows.
    const inset=Math.min(170,Math.max(95,48000/canvas.clientWidth))
    const zoom=Math.max(1,Math.min(14,(805-inset)/scale/Math.max(r-l,b-t,1)))
    Object.assign(plan,{x:(l+r)/2+inset*.42/(scale*zoom),z:(t+b)/2,zoom})
    refresh()
  }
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
  canvas.onpointercancel = () => { drag=null; moved=true }
  let hover=-1
  canvas.onpointermove = event => {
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
    if(index!==hover)overview(currentGame(), index)
    hover=index
  }
  // A click anywhere selects the closest street; the caller offers to teleport or to be guided there.
  canvas.onclick = event => {
    if (moved) return
    if (transport.active) {
      const factor=canvas.width/canvas.clientWidth
      if(transport.tap(event.offsetX*factor,event.offsetY*factor))return
    }
    const index = findPin(event)
    if (index >= 0) {
      const { s, label, reverse } = destinations[index]
      choose({s,label,reverse})
    } else {
      const factor = canvas.width / canvas.clientWidth
      const [x, z] = unproject(event.offsetX * factor, event.offsetY * factor)
      const spot = pick(x, z)
      if (!spot) return
      choose({s:spot.s,label:zone(spot.s)})
    }
  }
}
