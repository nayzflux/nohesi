import { streetObjects } from './street-objects.js'
import { shopLocations, storefront } from './storefronts.js'
import * as T from 'three'
import { texture } from './graphics.js'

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

function lettering(labels) {
  const map=texture(1024,1024,ctx=>{
    for(let i=0;i<labels.length;i++){
      const [text,color]=labels[i],x=(i%4)*256,y=Math.floor(i/4)*64
      ctx.fillStyle=color
      ctx.fillRect(x,y,256,64)
      ctx.fillStyle='#fffae5'
      ctx.font='bold 32px Barlow, sans-serif'
      ctx.textAlign='center'
      ctx.fillText(text,x+128,y+43,232)
    }
  })
  return new T.MeshBasicMaterial({map,side:T.FrontSide,vertexColors:true})
}

export function furniture(tile,batch) {
  const {prop,face}=batch
  const metal = 0x445462, white = 0xf2eee3
  const labels=[],boards=[]
  function board(text,color,x,y,z,yaw,w,h){
    if(labels.length>=64)return
    labels.push([text,color])
    boards.push([x,y,z,yaw,w,h])
  }
  streetObjects(tile, batch, board)
  for (const shop of shopLocations(tile)) {
    if (labels.length >= 64) break
    storefront(shop, prop, board)
    windowPane(shop, face)
  }
  if(boards.length){
    const material=lettering(labels)
    material.userData.local=true
    boards.forEach(([x,y,z,yaw,w,h],i)=>{
      const p=(s,t)=>[x+w*s*Math.cos(yaw)/2,y+h*t/2,z+w*s*Math.sin(yaw)/2]
      // Opaque metal back, so reverse traffic never sees mirrored lettering.
      prop(x+.045*Math.sin(yaw),y,z-.045*Math.cos(yaw),w,h,.075,metal,yaw)
      const u=i%4/4,v=1-(Math.floor(i/4)+1)/16
      face(p(-1,-1),p(1,-1),p(1,1),p(-1,1),white,material,1,1,[u,v,u+.25,v,u+.25,v+.0625,u,v+.0625])
    })
  }
}
