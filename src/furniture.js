import { drawFitting } from './fittings.js'
import { understory } from './tree-understory.js'
import { shopLocations, storefront } from './storefronts.js'
import { treeProfile } from './tree.js'
import { drawTree } from './tree-model.js'
import { drawInventory, inventoryStrip } from './inventory.js'
import { drawVelov, stationPart } from './inventory-velov.js'
import { drawHydrant, drawCovers } from './equipment.js'
import * as T from 'three'
import { road, roadTiles, width, nearest } from './road.js'
import { fixtures, inBuilding } from './placement.js'
import { fixtureSteps } from './placement.js'
import { reserve, volume, obstructs } from './clearance.js'
import { texture } from './graphics.js'
import { signage, lightSigns } from './signs.js'
import { kit, signPost, townSign, streetPlate, trafficLight, streetLamp, gantry, stopPost, shelter, tramStation, tramTotem, metroTotem,
  bench, bin, bollard, fountain, bikeRack } from './fixtures.js'

// One material for all shops. Trade displays alternate with an actual
// clear entrance in the centre of each storefront, using the last row.
const rows=17
function shopWindow() {
  const map = texture(576, rows * 160, ctx => {
    ctx.scale(576/768,160/256)
    const rect = (ink, x, y, w, h) => {
      ctx.fillStyle = ink
      ctx.fillRect(x, y, w, h)
    }
    const oval = (ink, x, y, w, h, angle=0) => {
      ctx.fillStyle = ink
      ctx.beginPath()
      ctx.ellipse(x,y,w,h,angle,0,Math.PI*2)
      ctx.fill()
    }
    const backgrounds=['#84694b','#9c643d','#aa7851','#bbe2dc','#a29085','#776c3e','#87a8b8','#958d7e',
      '#a7b9b8','#86644c','#785441','#7ca4ae','#b68272','#7f6a58','#879aa5','#748467','#4c5051']
    for (let row=0; row<rows; row++) {
      ctx.save()
      ctx.translate(0,row*256)
      ctx.beginPath()
      ctx.rect(0,0,768,256)
      ctx.clip()
      const interior = ctx.createLinearGradient(0, 0, 0, 256)
      interior.addColorStop(0, '#1b2935')
      interior.addColorStop(0.26, backgrounds[row])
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
      const goods = row===3 ? ['#d3e2dd','#75b4b1','#e8f4eb','#96bbce','#87bda9'] :
        ['#694138','#bd986a','#a76240','#394044','#6a6b55']
      if(row===0||row===2||row===3||row===5)for (let shelf = 1; shelf <= 3; shelf++) {
        const y = 62 + shelf * 48
        for (let x = 7; x < 756; x += 16) {
          const height = 11 + (x * shelf * 7) % 29
          if(row===2){
            if(x%32===7)oval('#e4aa59',x+11,y-13,17,7,-.52)
            else oval('#ffde9e',x+8,y-7,8,6)
          }else if(row===5){
            rect('#714630',x,y-13,16,13)
            for(let j=0;j<4;j++)oval(['#7a9c46','#bc492b','#b66932','#6c9352'][Math.floor(x/96+shelf)%4],
              x+3+j*3,y-14-(x+j*shelf)%9,5,6)
          }else{
            rect(goods[(x+shelf)%goods.length],x,y-height,13,height)
            rect('#fff3d765',x,y-height,12,3)
            if(row===3)rect('#37a78a',x,y-height+6,13,4)
          }
        }
        ctx.fillStyle = '#271e1e'
        ctx.fillRect(0, y, 768, 6)
      }
      for(let i=0;i<6;i++){
        const x=64+i*128
        if(row===1){
          // Pendant lights and the bentwood chairs of a bouchon.
          rect('#31261e',x-1,0,2,63)
          oval('#ffda89',x,65,21,10)
          rect('#55372b',x-47,154,94,10)
          rect('#271613',x-4,164,8,87)
          for(const s of [-1,1]){
            rect('#34231d',x+54*s-3,131,6,121)
            rect('#34231d',x+38*s-17,184,34,8)
            oval('#ffe6ae',x+s*18,148,5,7)
          }
        }else if(row===4){
          // Dress forms on plinths.
          rect('#aa9989',x-35,219,70,10)
          rect('#cfad91',x-4,62,8,157)
          oval('#dec4ad',x,65,12,17)
          const ink=['#696077','#bd6e47','#eee3cd','#a79265','#374556','#923d37'][i]
          oval(ink,x,108,25,26)
          rect(ink,x-19,110,38,53)
          for(const s of [-1,1]) oval(ink,x+24*s,115,8,29,.27*s)
        }else if(row===6){
          rect('#d0d5c1',x-47,72,94,103)
          rect('#467697',x-43,76,86,54)
          for(let j=0;j<3;j++)rect('#52667b',x-39,138+j*10,74,4)
        }else if(row===7){
          oval('#c9a276',x,100,44,59)
          oval('#75909a',x,100,40,55)
          rect('#372b29',x-39,146,78,57)
          rect('#a09a97',x-5,203,10,39)
          oval('#777679',x,242,30,4)
        }else if(row===8){
          // Pairs of spectacles on clear suspended shelves.
          for(let j=0;j<4;j++){
            const v=75+j*40
            for(const u of [x-30,x+30]){
              rect('#303336',u-9,v-3,18,3)
              for(const s of [-1,1]){
                oval('#22262d',u+11*s,v,11,8)
                oval('#a2c6cb',u+11*s,v,8.5,6)
              }
            }
            rect('#bfdbe2',x-62,v+9,124,3)
          }
        }else if(row===9){
          // Varied spine widths and face-out covers on the bottom shelf.
          for(let j=0;j<3;j++){
            const v=105+55*j, w=j===2?32:10
            for(let u=x-62;u<x+60;u+=w){
              const h=32+(u*5+j*7)%14
              rect(['#c96948','#fcdfac','#4d7b79','#673e34','#596285'][(u+j)%5],u,v-h,w-1,h)
              rect('#f6e2b9',u+1,v-h+5,w-4,2)
            }
            rect('#362621',x-64,v,128,6)
          }
        }else if(row===10){
          for(let j=0;j<2;j++){
            const v=135+j*80
            for(let u=x-50;u<x+55;u+=25){
              rect('#243626',u-9,v-40,18,39)
              oval('#243626',u,v-40,9,7)
              rect('#253523',u-4,v-62,8,21)
              rect(['#a43737','#cfb88f','#863045'][(u+j)%3],u-4,v-65,8,10)
              rect('#ebd7b0',u-8,v-29,16,19)
            }
            rect('#573a29',x-64,v,128,7)
          }
        }else if(row===11){
          for(const v of [60,141]){
            rect('#a6b0ae',x-58,v,116,79)
            rect('#e5e8e4',x-56,v+2,112,16)
            rect('#27688a',x+19,v+5,28,8)
            for(const [w,ink] of [[30,'#535e61'],[27,'#ebf2ed'],[23,'#284651']])oval(ink,x,v+46,w,w)
            oval('#7daaba',x-9,v+41,9,5,-.87)
          }
        }else if(row===12){
          for(const v of [125,190]){
            rect('#be9c7d',x-64,v,128,5)
            oval('#ece0c5',x,v-4,47,5)
            rect('#714535',x-34,v-30,68,25)
            rect('#e9c198',x-34,v-20,68,6)
            oval('#f0d7b6',x,v-30,35,6)
            for(let j=-2;j<3;j++)oval('#ba4033',x+11*j,v-35,5,6)
          }
        }else if(row===13){
          rect('#392927',x-52,188,104,28)
          oval('#eee1c8',x,123,36,65)
          oval('#eadbc4',x,85,55,20)
          for(let j=-10;j<=10;j++)oval('#bc9457',x+j*4,136-j*j*.51,2.4,3)
          oval('#fffaec',x,144,6,9)
        }else if(row===14){
          for(const v of [105,166])for(const u of [x-40,x,x+40]){
            rect('#242832',u-13,v-25,26,50)
            rect(['#60a8bc','#c87d64','#889f55'][(i+u+v)%3],u-11,v-22,22,44)
            rect('#e1e6e1',u-19,v+25,38,5)
          }
        }else if(row===15){
          for(const v of [134,208]){
            for(let j=-1;j<2;j++){
              const u=x+j*39
              rect('#b87551',u-14,v-29,28,30)
              for(let k=-2;k<3;k++){
                oval('#658556',u+k*8,v-44,7,23,k*.26)
                oval(['#ffcf73','#f4e3cc','#df6972'][(i+j+1)%3],u+k*7,v-58-Math.cos(k)*11,7,7)
              }
            }
            rect('#594231',x-64,v,128,6)
          }
        }else if(row===16){
          rect('#21343e',x-63,38,126,218)
          rect('#637273',x-53,60,106,151)
          rect('#3c4647',x-38,60,76,151)
          rect('#d5cead',x-42,117,30,37)
          for(let j=0;j<4;j++)rect('#606264',x-39,124+j*7,23,2)
          rect('#9eafb5',x-62,173,124,3)
        }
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
      ctx.restore()
    }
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
  const corner = (u, h) => [x+dx*u-dz*.32, y+h, z+dz*u+dx*.32]
  const pane = (l,r,row,start,end) => {
    const bottom = (rows-1-row+.018)/rows, top=bottom+.964/rows
    face(corner(l,.29),corner(r,.29),corner(r,2.26),corner(l,2.26),
      0xffffff,display,1,1,[start,bottom,end,bottom,end,top,start,top])
  }
  const row=shop.trade?.row??0
  const count=Math.max(1,Math.round(half-.58))
  const first=Math.abs(Math.round(x*3+z))%6
  pane(.12-half,-.46,row,first/6,(first+count)/6)
  pane(-.46,.46,16,0,1/6)
  pane(.46,half-.12,row,(first+count)/6,(first+count*2)/6)
}

// Text boards (shop fascias, street plates, stop names, gantries) share one
// small canvas per tile, four cells per row.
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
  // Shared kiosk screen. The screen does not imply live availability.
  '@velov'(ctx,W,text) {
    ctx.fillStyle='#d5e0dc'
    ctx.fillRect(0,0,W,64)
    ctx.fillStyle='#cb1635'
    ctx.fillRect(0,0,W,17)
    letter(ctx,text,W/2,8,12,'#fff',W-4)
    for(let i=0;i<6;i++) {
      ctx.fillStyle=i===3?'#8dc7d7':'#f6f7ee'
      ctx.fillRect(W*i/5-3,17,i===3?8:3,31)
    }
    for(let y=21;y<=45;y+=10)ctx.fillRect(0,y,W,3)
    ctx.fillStyle='#af1932'
    ctx.beginPath()
    ctx.arc(.44*W,33,5,0,Math.PI*2)
    ctx.fill()
    ctx.fillStyle='#334957'
    ctx.fillRect(0,48,W,16)
    letter(ctx,'LOUER',W/2,56,9,'white',W-8)
  },
  // "#88392e" for cream letters on a painted fascia, "#f4f1e8|#1d5b3a" to choose the ink.
  shop(ctx, W, text, colour) {
    const [ground, ink = '#fffae5', style, sub, number] = colour.split('|')
    ctx.fillStyle = ground
    ctx.fillRect(0, 0, W, 64)
    if(style==='heritage'){
      ctx.strokeStyle=ink
      ctx.lineWidth=1.6
      ctx.strokeRect(4,4,W-8,56)
      ctx.fillStyle=ink
      for(const x of [12,W-12])ctx.fillRect(x-2,30,4,4)
    }
    const plate=number && W>360 ? 49 : 0
    if(plate){
      ctx.fillStyle='#efece1'
      ctx.fillRect(16,11,45,42)
      ctx.fillStyle='#193b84'
      ctx.fillRect(18,13,41,38)
      letter(ctx,number,38,32,24,'#f4f3e7',37)
    }
    const title = style==='heritage' || style==='modern' ? text.toUpperCase() : text
    const lines=wrap(title,Math.max(14,Math.floor((W-plate)/15)))
    const label = sub && W>315 && !title.toLowerCase().includes(sub.toLowerCase()) && lines.length===1
    ctx.fillStyle = ink
    const size = lines.length===2 ? 23 : label ? 29 : 35
    ctx.font = style==='heritage' ? 'bold '+size+'px Georgia, serif' :
      style==='bistro' ? 'italic bold '+size+'px Georgia, serif' :
      'bold '+size+'px Barlow, sans-serif'
    ctx.textAlign = 'center'
    ctx.textBaseline = 'alphabetic'
    lines.forEach((line,i)=>ctx.fillText(line,(W+plate)/2,lines.length===2 ? 28+i*23 : label ? 33 : 43,W-plate-36))
    if(label)letter(ctx,sub.toUpperCase(),(W+plate)/2,47,15,ink,W-plate-52)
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
  // Dense blocks on the Presqu'île have up to 175 shops before placement.
  // Keep the entire street visible under the same 2-megapixel atlas budget.
  const rows = Math.ceil(labels.length/4)
  const cell = rows<=32 ? 64 : Math.floor(Math.sqrt(2097152/(16*rows)))
  const map = texture(16*cell,rows*cell,ctx=>{
    ctx.scale(cell/64,cell/64)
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
  material.userData.rows = rows
  return material
}

// Street signs and shop fascias share the same batch and texture.
function signwriter(prop, face) {
  const labels = [], boards = [], cells = new Map()
  // color is a CSS colour for a shop fascia, or one of the @ styles above.
  function board(text, color, x, y, z, yaw, w, h, depth = 0.075) {
    const aspect = Math.round(w / h * 4) / 4
    const key = color + '\n' + text + '\n' + aspect
    if (!cells.has(key)) {
      if (labels.length >= 256) return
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
  return { board, finish, full: () => labels.length >= 256 }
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
export function fixture(out, kind, anchor, extra, seed, street, room, apart = 0, ways) {
  const { x, y, z, yaw, side } = anchor
  const k = kit(out, x, y, z, yaw)
  // Seats, shelters and racks are designed with the carriageway on their -u side.
  const facing = kit(out, x, y, z, side > 0 ? yaw : yaw + Math.PI)
  if (drawFitting(facing,anchor,extra,seed)) return
  if (drawInventory(facing,anchor.point)) return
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
  else if (kind === 'tram_stop') {
    if (anchor.platform) tramStation(facing, extra, anchor.platform)
    else tramTotem(facing, extra)
  } else if (kind === 'bus_stop') {
    if (anchor.compact) stopPost(facing, 'bus', extra)
    else shelter(facing, 'bus', extra, seed)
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

// In small steps, so the furniture of a tile can be drawn over several frames.
export function* furnitureSteps(tile,batch,broken) {
  const {prop,face}=reserve(batch,{margin:.055,bottom:-.13,top:3.7})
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
  const anchors=yield* fixtureSteps(tile)
  yield* understory(tile,batch)
  let drawn=0
  for(const anchor of anchors) {
    if(++drawn%6===0)yield
    const damage=broken?.get(anchor.id)
    if(damage){
      if(damage.tree){
        const {thick}=damage.tree
        prop(anchor.x,anchor.y+.06,anchor.z,thick,.24,thick,0x645343,0,'drum')
        prop(anchor.x,anchor.y+.182,anchor.z,thick*.85,.014,thick*.85,0xd3a66e,0,'drum')
      }
      continue
    }
    const [kind,X,Z,extra,d]=anchor.point
    const {x,z,y,yaw}=anchor
    if(kind==='velov'){
      // Entire bicycle/terminal footprints were checked by placement,
      // so no per-spoke road clipping or extra texture atlas is needed.
      drawVelov(kit({prop:batch.prop,face:batch.face,board:writer.board},x,y,z,yaw),anchor.point[7])
      continue
    }
    if(kind==='fire_hydrant'){
      drawHydrant(out,x,y,z,yaw)
      continue
    }
    if(kind==='tree'||kind==='wood'){
      // Height and spread come from the survey; tree-model.js builds the tree from them.
      drawTree(anchor,kind,prop,batch.prop)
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
  yield
  drawCovers(tile,batch)
  const shops=shopLocations(tile)
  wallPlates(tile,writer.board,shops)
  for (const shop of shops) {
    if (writer.full()) break
    storefront(shop, prop, writer.board, face)
    windowPane(shop, face)
  }
  writer.finish()
}

export function furniture(tile,batch,broken) {
  for(const step of furnitureSteps(tile,batch,broken));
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
      stand('bus_stop', 12, 'Bellecour', { facing: true, seed: 0 })
      tramStation(kit(out, x, .34, 0, -Math.PI / 2), 'Quai Claude Bernard',
        { width: 2.7, length: 17, ramp: 4.25, tips: [-.34, -.34] })
      x += 9.5
      stand('tram_stop', 1.6, 'Perrache', { facing: true, compact: true })
      stand('bus_stop', 1.6, 'Cordeliers', { facing: true, compact: true })
      stand('subway_entrance', 1, 'Hôtel de Ville', { facing: true })
    },
    velov: () => {
      tall=2.24
      x=7
      for(let slot=-4;slot<=4;slot++){
        const entry=stationPart([2009,26,350,0,-1571],slot,[-4,-3,1,3].includes(slot))[7]
        drawVelov(kit(out,entry.profile[3],0,entry.profile[4],entry.axis),entry)
      }
    },
    inventory: () => {
      tall = 2.65
      x = inventoryStrip(at => kit(out,at,0,0,-Math.PI/2))
      drawHydrant(out,x,0,0,0)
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
