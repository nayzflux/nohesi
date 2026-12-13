import { shopLocations, storefront } from './storefronts.js'
import * as T from 'three'
import { road, roadTiles, width, nearest } from './road.js'
import { placement, inBuilding } from './placement.js'
import { reserve, volume, obstructs } from './clearance.js'
import { texture } from './graphics.js'
import { signage, lightSigns } from './signs.js'
import { kit, signPost, townSign, streetPlate, trafficLight, streetLamp, gantry, stopPost, shelter, metroTotem,
  bench, bin, bollard, fountain, bikeRack } from './fixtures.js'

// The glass sits between the opaque backing and the mullions. Reuse the
// display texture across shops, with a different slice per frontage.
function shopWindow() {
  const map = texture(768, 256, ctx => {
    const interior = ctx.createLinearGradient(0, 0, 0, 256)
    interior.addColorStop(0, '#1b2935')
    interior.addColorStop(0.26, '#84694b')
    interior.addColorStop(1, '#18232c')
    ctx.fillStyle = interior
    ctx.fillRect(0, 0, 768, 256)
    for (let i = 0; i < 6; i++) {
      const centre = 64 + i * 128
      const light = ctx.createRadialGradient(centre, 39, 3, centre, 60, 113)
      light.addColorStop(0, '#ffeabcaa')
      light.addColorStop(1, '#ffb35700')
      ctx.fillStyle = light
      ctx.fillRect(centre - 116, 0, 232, 182)
      ctx.fillStyle = '#fff4d2'
      ctx.fillRect(centre - 21, 21, 42, 4)
    }
    const goods = ['#694138', '#bd986a', '#a76240', '#394044', '#6a6b55']
    for (let shelf = 1; shelf <= 3; shelf++) {
      const y = 62 + shelf * 48
      for (let x = 7; x < 756; x += 16) {
        const height = 11 + (x * shelf * 7) % 29
        ctx.fillStyle = goods[(x + shelf) % goods.length]
        ctx.fillRect(x, y - height, 13, height)
        ctx.fillStyle = '#fff3d765'
        ctx.fillRect(x, y - height, 12, 3)
      }
      ctx.fillStyle = '#271e1e'
      ctx.fillRect(0, y, 768, 6)
    }
    ctx.fillStyle = '#1526358a'
    ctx.fillRect(0, 36, 768, 220)
    ctx.fillStyle = '#bcd6e632'
    ctx.beginPath()
    ctx.moveTo(0, 0)
    ctx.lineTo(768, 0)
    ctx.lineTo(768, 66)
    ctx.lineTo(0, 146)
    ctx.fill()
  })
  map.wrapS = T.RepeatWrapping
  return new T.MeshLambertMaterial({ map, emissiveMap: map, emissive: 0xffe6ce })
}

let display
export function lightShops(intensity) {
  if (display) display.emissiveIntensity = 0.13 + intensity * 1.65
  lightSigns(intensity)
}

function windowPane(shop, face) {
  display ??= shopWindow()
  const { x, y, z, yaw, half } = shop
  const dx = Math.cos(yaw)
  const dz = Math.sin(yaw)
  const corner = (side, height) => {
    const u = side * (half - 0.12)
    return [x + dx * u - dz * 0.32, y + height, z + dz * u + dx * 0.32]
  }
  const start = Math.abs(x + z) % 1
  const end = start + half / 3
  face(corner(-1, 0.29), corner(1, 0.29), corner(1, 2.26), corner(-1, 2.26),
    0xffffff, display, 1, 1, [start, 0, end, 0, end, 1, start, 1])
}

// Text boards (shop fascias, street plates, stop names, gantries) share one
// small canvas per tile: 256 × 64 px cells, four to a row.
const letter = (ctx, text, x, y, size, colour, width) => {
  ctx.font = 'bold ' + size + 'px Arial, Helvetica, sans-serif'
  ctx.textAlign = 'center'
  ctx.textBaseline = 'alphabetic'
  ctx.fillStyle = colour
  ctx.fillText(text, x, y + size * 0.358, width)
}
function wrap(text, limit) {
  if (text.length <= limit) return [text]
  const words = text.split(' ')
  let best = [text], balance = Infinity
  for (let i = 1; i < words.length; i++) {
    const lines = [words.slice(0, i).join(' '), words.slice(i).join(' ')]
    const longest = Math.max(lines[0].length, lines[1].length)
    if (longest < balance) [best, balance] = [lines, longest]
  }
  return best
}
const styles = {
  // "#88392e" for cream letters on a painted fascia, "#f4f1e8|#1d5b3a" to choose the ink.
  shop(ctx, W, text, colour) {
    const [ground, ink = '#fffae5'] = colour.split('|')
    ctx.fillStyle = ground
    ctx.fillRect(0, 0, W, 64)
    ctx.fillStyle = ink
    ctx.font = 'bold 32px Barlow, sans-serif'
    ctx.textAlign = 'center'
    ctx.textBaseline = 'alphabetic'
    ctx.fillText(text, W / 2, 43, W - 24)
  },
  // Enamelled street plate of Lyon: white letters and fillet on deep blue.
  '@plate'(ctx, W, text) {
    ctx.fillStyle = '#f3f1ea'
    ctx.fillRect(0, 0, W, 64)
    ctx.fillStyle = '#16388a'
    ctx.fillRect(2.5, 2.5, W - 5, 59)
    ctx.strokeStyle = '#f3f1ea'
    ctx.lineWidth = 1.2
    ctx.strokeRect(5.5, 5.5, W - 11, 53)
    const lines = wrap(text.toUpperCase(), 12)
    const size = lines.length > 1 ? 17 : 21
    lines.forEach((line, i) => letter(ctx, line, W / 2, 32 + (i - (lines.length - 1) / 2) * 21, size, '#f7f6f0', W - 18))
  },
  '@town'(ctx, W, text, style) {
    ctx.fillStyle = '#c4171d'
    ctx.fillRect(0, 0, W, 64)
    ctx.fillStyle = '#f5f4ee'
    ctx.fillRect(5, 5, W - 10, 54)
    letter(ctx, text.toUpperCase(), W / 2, 32, 30, '#17181c', W - 26)
    if (style !== '@leave') return
    ctx.beginPath()
    ctx.moveTo(4, 57)
    ctx.lineTo(W - 4, 7)
    ctx.lineWidth = 7
    ctx.strokeStyle = '#c4171d'
    ctx.stroke()
  },
  '@stop'(ctx, W, text) {
    ctx.fillStyle = '#24282c'
    ctx.fillRect(0, 0, W, 64)
    letter(ctx, text, W / 2, 32, 38, '#f5f4ee', W - 18)
  },
  '@gantry'(ctx, W, text) {
    ctx.fillStyle = '#f5f4ee'
    ctx.fillRect(0, 0, W, 64)
    ctx.fillStyle = '#1455a8'
    ctx.fillRect(2, 2, W - 4, 60)
    letter(ctx, text.toUpperCase(), W / 2, 21, 23, '#f5f4ee', W - 20)
    for (const x of [W / 2 - 46, W / 2 + 46]) {
      ctx.beginPath()
      for (const [u, v] of [[-3.5, 36], [3.5, 36], [3.5, 47], [9, 47], [0, 58], [-9, 47], [-3.5, 47]]) ctx.lineTo(x + u, v)
      ctx.fillStyle = '#f5f4ee'
      ctx.fill()
    }
  }
}
styles['@leave'] = styles['@town']
// Local direction panel: "<Bellecour", "^Part-Dieu" or ">A7 Marseille".
styles['@way'] = (ctx, W, text) => {
  const motorway = /^.A\d/.test(text), turn = text[0]
  ctx.fillStyle = motorway ? '#f5f4ee' : '#17181c'
  ctx.fillRect(0, 0, W, 64)
  ctx.fillStyle = motorway ? '#1455a8' : '#f5f4ee'
  ctx.fillRect(3, 3, W - 6, 58)
  const colour = motorway ? '#f5f4ee' : '#17181c'
  const x = turn === '>' ? W - 34 : 34
  ctx.save()
  ctx.translate(x, 32)
  ctx.rotate(turn === '<' ? -Math.PI / 2 : turn === '>' ? Math.PI / 2 : 0)
  ctx.beginPath()
  for (const [u, v] of [[0, -21], [17, -1], [6.5, -1], [6.5, 21], [-6.5, 21], [-6.5, -1], [-17, -1]]) ctx.lineTo(u, v)
  ctx.fillStyle = colour
  ctx.fill()
  ctx.restore()
  letter(ctx, text.slice(1), turn === '>' ? (W - 60) / 2 + 4 : (W + 60) / 2 - 4, 32, 34, colour, W - 80)
}

function lettering(labels) {
  let height = 64
  while (height < Math.ceil(labels.length / 4) * 64) height *= 2
  const map = texture(1024, height, ctx => {
    labels.forEach(([text, style, aspect], i) => {
      // A board is rarely as wide as its 4:1 cell. Draw in units of its own
      // proportions so that the letters keep their shape on the model.
      const W = 64 * aspect
      ctx.save()
      ctx.beginPath()
      ctx.rect((i % 4) * 256, Math.floor(i / 4) * 64, 256, 64)
      ctx.clip()
      ctx.translate((i % 4) * 256, Math.floor(i / 4) * 64)
      ctx.scale(256 / W, 1)
      ;(styles[style] ?? styles.shop)(ctx, W, text, style)
      ctx.restore()
    })
  })
  const material = new T.MeshBasicMaterial({ map, side: T.FrontSide, vertexColors: true })
  material.userData.local = true
  material.userData.rows = height / 64
  return material
}

// Up to 64 shop fascias per tile, as before, and as many boards of the street
// furniture: the canvas is only as tall as the rows in use.
function signwriter(prop, face) {
  const labels = [], boards = [], cells = new Map()
  let fascias = 0
  // color is a CSS colour for a shop fascia, or one of the @ styles above.
  function board(text, color, x, y, z, yaw, w, h, depth = 0.075) {
    const aspect = Math.round(w / h * 4) / 4
    const key = color + '\n' + text + '\n' + aspect
    if (!cells.has(key)) {
      if (labels.length >= 128) return
      if (color[0] !== '@') fascias++
      cells.set(key, labels.length)
      labels.push([text, color, aspect])
    }
    boards.push([x, y, z, yaw, w, h, cells.get(key), depth, color[0] === '@' ? 0x8d969a : 0x445462])
  }
  function finish() {
    if (!boards.length) return
    const material = lettering(labels)
    const step = 1 / material.userData.rows
    for (const [x, y, z, yaw, w, h, i, depth, tint] of boards) {
      const p = (s, t) => [x + w * s * Math.cos(yaw) / 2, y + h * t / 2, z + w * s * Math.sin(yaw) / 2]
      // Opaque metal back, so reverse traffic never sees mirrored lettering.
      const back = depth / 2 + 0.0075
      prop(x + back * Math.sin(yaw), y, z - back * Math.cos(yaw), w, h, depth, tint, yaw)
      const u = i % 4 / 4, v = 1 - (Math.floor(i / 4) + 1) * step
      face(p(-1, -1), p(1, -1), p(1, 1), p(-1, 1), 0xf2eee3, material, 1, 1, [u, v, u + 0.25, v, u + 0.25, v + step, u, v + step])
    }
  }
  return { board, finish, full: () => fascias >= 64 || labels.length >= 128 }
}

// Rough centres of the districts and towns around Lyon, to name the built-up
// area that a boundary sign opens onto when the map does not say.
const towns = [
  ['Lyon', 0, 0], ['Lyon', 1357, -391], ['Lyon', -325, -2260], ['Lyon', 3030, 1420], ['Lyon', -150, 3420],
  ['Lyon', -2100, -1910], ['Lyon', -3030, 90], ['Lyon', 2560, 2540], ['Lyon', 4350, 650], ['Lyon', -2720, -3250],
  ['Lyon', 1400, -1360], ['Lyon', 4110, 3090], ['Villeurbanne', 3720, -990], ['Villeurbanne', 5280, -880],
  ['Villeurbanne', 4035, -2580], ['Villeurbanne', 2950, -2690], ['Caluire-et-Cuire', 1160, -4140],
  ['Caluire-et-Cuire', 80, -3020], ['Bron', 6290, 2090], ['Vénissieux', 4190, 6760], ['Saint-Fons', 1630, 5430],
  ['Oullins', -1940, 4870], ['La Mulatière', -1470, 3200], ['Sainte-Foy-lès-Lyon', -2480, 2650],
  ['Tassin-la-Demi-Lune', -4040, -580], ['Écully', -4270, -1910], ["Champagne-au-Mont-d'Or", -3490, -4140],
  ['Francheville', -5350, 2310], ['Vaulx-en-Velin', 6830, -2135]
]
function townAhead(x, z, yaw) {
  const u = x + Math.sin(yaw) * 300, v = z - Math.cos(yaw) * 300
  let best, range = Infinity
  for (const [name, a, b] of towns) {
    const d = (a - u) ** 2 + (b - v) ** 2
    if (d < range) [best, range] = [name, d]
  }
  return best
}

// "Rue Joliot Curie Savant atomiste 1900-1958": keep the name, not the tribute.
function plateName(text) {
  const words = text.split(/\s+\d{3,4}\b|[(,]/)[0].trim().split(/\s+/)
  let name = words.shift()
  for (const word of words) {
    if ((name + ' ' + word).length > 26) break
    name += ' ' + word
  }
  return name
}

const speedLimit = q => !q ? 30 : q.fast ? 70 : q.major || q.lanes >= 3 ? 50 : 30

// The Presqu'île, Vieux Lyon and the slopes of the Croix-Rousse keep their lanterns.
const quarters = [[-500, 940, -100, 0], [-100, 0, 140, -1140], [140, -1140, -325, -2260],
  [-600, 300, -514, -174], [-514, -174, -560, -800]]
function historic(x, z) {
  return quarters.some(([ax, az, bx, bz]) => {
    const dx = bx - ax, dz = bz - az
    const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz)))
    return (x - ax - t * dx) ** 2 + (z - az - t * dz) ** 2 < 420 ** 2
  })
}

// Destinations of the local direction panels, in the map frame.
const landmarks = [
  ['Part-Dieu', 1357, -391], ['Bellecour', -100, 0], ['Perrache', -560, 960], ['Vieux Lyon', -514, -174],
  ['Croix-Rousse', -325, -2260], ['Terreaux', 140, -1140], ['Confluence', -1239, 2627], ['Gerland', -150, 3420],
  ['Villeurbanne', 3720, -990], ['Fourvière', -921, -542], ['Vaise', -2100, -1910], ['Brotteaux', 1400, -1360],
  ['Monplaisir', 3030, 1420], ['A6 Paris', -1600, 12], ['A7 Marseille', -309, 1170], ['Vénissieux', 4190, 6760],
  ['Bron', 6290, 2090], ['Caluire', 1160, -4140]
]
function toward(x, z, dx, dz) {
  let best, score = 0.9
  for (const [name, a, b] of landmarks) {
    const distance = Math.hypot(a - x, b - z)
    if (distance < 450 || distance > 5200) continue
    const aligned = ((a - x) * dx + (b - z) * dz) / distance - distance / 60000
    if (aligned > score) [best, score] = [name, aligned]
  }
  return best
}
// Panels for a signal on an arterial road: what lies ahead, and where the
// crossing street leads in each direction that it may be entered.
function wayfinding(hit, yaw, y) {
  const fx = Math.sin(yaw), fz = -Math.cos(yaw)
  const from = road(hit.s)
  let cross, x, z
  for (let d = 6; d <= 30 && !cross; d += 6) {
    x = from.x + fx * d
    z = from.z + fz * d
    cross = nearest(x, z, hit.segment.id, 12, -1, y, q => !q.tunnel && !q.private && !q.fast)
  }
  if (!cross) return []
  const ways = []
  const ahead = toward(x, z, fx, fz)
  if (ahead) ways.push('^' + ahead)
  const q = cross.segment
  for (const way of q.one ? [1] : [-1, 1]) {
    const lateral = (q.dx * Math.cos(yaw) + q.dz * Math.sin(yaw)) * way
    if (Math.abs(lateral) < 0.5) continue
    const name = toward(x, z, q.dx * way, q.dz * way)
    if (name && !ways.some(text => text.slice(1) === name)) ways.push((lateral > 0 ? '>' : '<') + name)
  }
  return ways.sort((a, b) => '^<>'.indexOf(a[0]) - '^<>'.indexOf(b[0])).slice(0, 3)
}

// One mapped point, already placed: anchor is {x, y, z, yaw, side, compact}.
// street is the nearest carriageway, when there is one.
function fixture(out, kind, anchor, extra, seed, street, room, apart = 0, ways) {
  const { x, y, z, yaw, side } = anchor
  const k = kit(out, x, y, z, yaw)
  // Seats, shelters and racks are designed with the carriageway on their -u side.
  const facing = kit(out, x, y, z, side > 0 ? yaw : yaw + Math.PI)
  if (kind === 'street_lamp') {
    const narrow = street && !street.major && street.lanes <= 2
    if (!street || street.private || apart > 4.5 || (narrow && historic(x, z))) streetLamp(k, side, 'lantern')
    else streetLamp(k, side, 'mast', street.major || street.lanes >= 3 ? 8 : 6.6)
  } else if (kind === 'bench') bench(facing)
  else if (kind === 'waste_basket') bin(facing)
  else if (kind === 'bollard') bollard(k)
  else if (kind === 'drinking_water') fountain(facing)
  else if (kind === 'bicycle_parking') bikeRack(facing, seed, (u, w) => room(...facing.at(u, 0, w)))
  else if (kind === 'subway_entrance') metroTotem(facing, extra)
  else if (kind === 'bus_stop' || kind === 'tram_stop') {
    const mode = kind === 'tram_stop' ? 'tram' : 'bus'
    if (anchor.compact) stopPost(facing, mode, extra)
    else shelter(facing, mode, extra, seed)
  } else if (kind === 'traffic_signals') {
    trafficLight(k, side, !!street && (street.major || street.lanes >= 3), seed % 3 === 0, ways)
    return true
  } else if (kind === 'stop') {
    // A named stop is a halt on a railway line, not a road sign.
    if (!extra) signPost(k, [{ face: 'stop' }])
  } else if (kind === 'give_way') signPost(k, [{ face: 'cedez' }])
  else if (kind === 'sign') {
    const support = signage(extra, speedLimit(street))
    const faces = support.filter(item => item.face)
    if (faces.length) signPost(k, faces)
    else if (support[0]?.plate) streetPlate(k, plateName(support[0].plate))
    else if (support[0]) townSign(k, support[0].town || townAhead(x, z, yaw), support[0].leaving)
  }
}

// Enamel plates on the walls at street corners, as everywhere in Lyon: each
// names the street that its wall faces.
function wallPlates(tile, board, shops) {
  const placed = []
  for (const wall of tile.fronts ?? []) {
    const { start, end, dx, dz, plane, y, side, street } = wall
    if (end - start < 3.2) continue
    for (const [edge, inward] of [[start, 1], [end, -1]]) {
      if (placed.length >= 14) return
      const ex = edge * dx - plane * dz, ez = edge * dz + plane * dx
      if (!nearest(ex, ez, street, 13, -1, y, q => !q.tunnel && !q.private)) continue
      const name = nearest(ex, ez, -1, 30, street)?.segment.name
      if (!name || /^(Bretelle|Rond-point|[A-Z]\d+$)/.test(name)) continue
      const u = edge + inward * 0.8
      if (shops.some(shop => shop.wall === wall && Math.abs(shop.x * dx + shop.z * dz - u) < shop.half + 0.6)) continue
      const x = u * dx - (plane + 0.03 * side) * dz, z = u * dz + (plane + 0.03 * side) * dx
      if (placed.some(p => p.name === name && (p.x - x) ** 2 + (p.z - z) ** 2 < 28 ** 2)) continue
      placed.push({ name, x, z })
      board(name, '@plate', x, y + 3.05, z, Math.atan2(dz * side, dx * side), 0.76, 0.38, 0.012)
    }
  }
}

export function furniture(tile,batch) {
  const {prop,face}=reserve(batch,{margin:.055,bottom:-.13,top:3.7})
  const {place,claimed}=placement(tile)
  tile.claimed=claimed
  const writer=signwriter(prop,face)
  const out={prop,face,board:writer.board,
    lamp:(x,y,z)=>(batch.lamps??=[]).push(x,y,z),
    signal:(x,y,z)=>(batch.signals??=[]).push(x,y,z)}
  for(const q of roadTiles.get(tile.key)||[]) {
    if(!q.fast||q.tunnel)continue
    for(let s=Math.ceil(q.s/44)*44;s<q.s+q.len;s+=44){
      const reach=width(s)+.54
      const p=road(s,reach)
      const blocked=(x,y,z)=>obstructs(volume(x,y+3,z,.36,6,.36,q.yaw),.15,-.15,4.2)||inBuilding(x,z,y,.3,7)
      if(blocked(p.x,p.y,p.z))continue
      const k=kit(out,p.x,p.y,p.z,q.yaw)
      streetLamp(k,1,'crosse',10)
      if(s%440===0){
        const far=road(s,-reach)
        const name=q.name.replace('Boulevard ','').replace(/ (Intérieur|Extérieur)$/,'').slice(0,22)
        gantry(k,2*reach,name,!blocked(far.x,far.y,far.z))
      }
    }
  }
  for(const point of tile.points) {
    const [kind,X,Z,extra,d]=point
    if (kind === 'shop' || kind === 'crossing') continue
    const anchor=place(point)
    if(!anchor)continue
    const {x,z,y,yaw}=anchor
    if(kind==='tree'||kind==='wood'){
      const add=(o,h,l,w,v,depth,c,shape='box')=>prop(x+Math.cos(yaw)*o+Math.sin(yaw)*l,y+h,z+Math.sin(yaw)*o-Math.cos(yaw)*l,w,v,depth,c,yaw,shape)
      const h=Math.max(2.4,Number(extra)||6+(Math.abs(X)%50)/10)
      const diameter=Math.min(h*.78,Math.max(d||h*.56,2))
      const seed=Math.abs(X+Z)
      const tint = [0x94a84e, 0x668747, 0x83984e, 0xa2af57, 0x608555][seed % 5]
      const angle = seed * 2.4
      const bark = 0x645343
      add(0, h * 0.27 - 0.35, 0, 0.14 + h * 0.023, h * 0.55 + 0.85, 0.15 + h * 0.024, bark, 'drum')
      batch.prop(x, y + h * 0.73, z, diameter, h * 0.63, diameter, tint, angle, 'foliage')
      for (const side of [-1, 1]) {
        const dx = Math.cos(angle) * diameter * side
        const dz = Math.sin(angle) * diameter * side
        prop(x + dx * 0.11, y + h * 0.47, z + dz * 0.11, 0.12 + h * 0.008,
          h * 0.29, 0.16, bark, angle, 'drum', 0, -side * 0.54)
        batch.prop(x + dx * 0.25, y + h * (side > 0 ? 0.59 : 0.68), z + dz * 0.25,
          diameter * 0.73, h * 0.45, diameter * 0.75, tint, angle + side, 'foliage')
      }
      continue
    }
    const hit=(kind==='street_lamp'||kind==='traffic_signals'||kind==='sign')&&nearest(x,z,-1,18,-1,y,q=>!q.tunnel)||undefined
    const street=hit?.segment
    const apart=hit?hit.distance-width(hit.s):Infinity
    // One arterial signal in two also carries the local direction panels.
    const ways=kind==='traffic_signals'&&street&&(street.major||street.lanes>=3)&&(X+Z)%2===0?wayfinding(hit,yaw,y):[]
    // A parked bicycle is longer than its rack: keep both wheels out of walls and traffic.
    const room=(px,py,pz)=>!inBuilding(px,pz,py,.3,1.1)&&!obstructs(volume(px,py+.5,pz,.7,1,.7,yaw),.12,-.3,3)
    if(fixture(out,kind,anchor,extra,Math.abs(X*7+Z*13),street,room,apart,ways))(batch.signalKeys??=[]).push(X+','+Z)
  }
  // A blue square announces the crossings that no signal or priority sign
  // already protects, on streets with more than one lane.
  const controls=tile.points.filter(([kind])=>kind==='traffic_signals'||kind==='stop'||kind==='give_way')
  for(const [kind,X,Z] of tile.points) {
    if(kind!=='crossing'||(X+Z)%2)continue
    if(controls.some(([,A,B])=>(A-X)**2+(B-Z)**2<240**2))continue
    const q=nearest(X/10,Z/10,-1,9,-1,undefined,q=>!q.tunnel)?.segment
    if(!q||q.fast||q.private||q.lanes<2)continue
    const anchor=place(['sign',X,Z,'C20a'])
    if(anchor)signPost(kit(out,anchor.x,anchor.y,anchor.z,anchor.yaw),[{face:'c20a'}])
  }
  const shops=shopLocations(tile)
  wallPlates(tile,writer.board,shops)
  for (const shop of shops) {
    if (writer.full()) break
    storefront(shop, prop, writer.board, face)
    windowPane(shop, face)
  }
  writer.finish()
}

// Every model on a strip of pavement, away from any map tile. Returns the
// extent of the row and its height, for the camera of scripts/model-review.mjs.
export function showcase(batch, name = 'signs') {
  const writer = signwriter(batch.prop, batch.face)
  const out = { prop: batch.prop, face: batch.face, board: writer.board, lamp() {}, signal() {} }
  const room = () => true
  let x = 0, tall = 4.4
  const stand = (kind, gap, extra = '', options = {}) => {
    const anchor = { x, y: 0, z: 0, yaw: options.facing ? -Math.PI / 2 : 0, side: options.side ?? 1, compact: options.compact }
    fixture(out, kind, anchor, extra, options.seed ?? 0, options.street, room)
    x += gap
  }
  const rows = {
    signs: () => ['', 'AB3a', 'B1', 'B1,M9v2', 'maxspeed', 'B14[50]', 'B30', 'B6a1,M6f(sauf livraisons)', 'B6d',
      'B15', 'C18', 'C20a', 'C12', 'A17', 'A13b;B14[30]', 'city_limit', 'E60(Rue de la République)']
      .forEach(code => stand(code ? 'sign' : 'stop', 1.25, code)),
    signs2: () => ['B0', 'B13(3.5t),M6f(sauf riverains)', 'B8', 'B2a', 'B2b', 'B21-1', 'B21a1', 'B21b', 'B22a', 'B27a', 'C13a', 'C1a',
      'C113', 'C115', 'B52', 'B53', 'B54', 'B55', 'B51', 'A14', 'A16', 'A13a', 'A21', 'A2b', 'A18', 'EB20(Villeurbanne)']
      .forEach(code => stand('sign', 1.2, code)),
    lights: () => {
      tall = 11
      fixture(out, 'traffic_signals', { x, y: 0, z: 0, yaw: 0, side: 1 }, '', 3, { major: true }, room, 0, ['^Part-Dieu', '<Bellecour', '>A7 Marseille'])
      x += 2.2
      stand('traffic_signals', 2.4, '', { street: { lanes: 2 }, seed: 1 })
      x += 1.6
      stand('street_lamp', 2.6, '', { street: { lanes: 1 } })
      stand('street_lamp', 3.4, '', { street: { lanes: 2 } })
      stand('street_lamp', 3.6, '', { street: { lanes: 4, major: true } })
      x += 2.4
      streetLamp(kit(out, x, 0, 0, 0), 1, 'crosse', 10)
    },
    gantry: () => {
      tall = 9
      x = 12
      gantry(kit(out, x, 0, 0, 0), 12, 'Laurent Bonnevay', true)
    },
    transit: () => {
      x = 2
      stand('bus_stop', 4.6, 'Bellecour', { facing: true, seed: 0 })
      stand('tram_stop', 3.6, 'Perrache', { facing: true, seed: 1 })
      stand('bus_stop', 1.6, 'Cordeliers', { facing: true, compact: true })
      stand('subway_entrance', 1, 'Hôtel de Ville', { facing: true })
    },
    small: () => {
      tall = 2.6
      stand('bench', 2.4, '', { facing: true })
      stand('waste_basket', 1.1, '', { facing: true })
      stand('bollard', 0.8)
      stand('bollard', 1.2)
      stand('drinking_water', 1.6, '', { facing: true })
      stand('bicycle_parking', 2.6, '', { facing: true, seed: 3 })
      stand('bicycle_parking', 2.6, '', { facing: true, seed: 2 })
      stand('bicycle_parking', 1, '', { facing: true, seed: 5 })
    }
  }
  rows[name]()
  writer.finish()
  return [0, x, tall]
}
