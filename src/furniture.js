import { shopLocations, storefront } from './storefronts.js'
import * as T from 'three'
import { nearest, road, roadTiles, width } from './road.js'
import { ground } from './terrain.js'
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
  const metal=0x445462, silver=0x939fa1,white=0xf2eee3,red=0xc93530,wood=0xb47642
  const labels=[],boards=[]
  function board(text,color,x,y,z,yaw,w,h){
    if(labels.length>=64)return
    labels.push([text,color])
    boards.push([x,y,z,yaw,w,h])
  }
  function lamp(x,y,z,yaw,side,h){
    prop(x,y+h/2-.16,z,.13,h+.35,.13,metal,yaw,'drum')
    prop(x,y+.43,z,.27,.9,.27,metal,yaw,'drum')
    const dx=Math.cos(yaw)*side,dz=Math.sin(yaw)*side
    prop(x-dx*.79,y+h,z-dz*.79,1.72,.1,.12,silver,yaw)
    prop(x-1.6*dx,y+h,z-1.6*dz,.91,.2,.39,metal,yaw)
    prop(x-1.6*dx,y+h-.115,z-1.6*dz,.72,.07,.29,0xffedb0,yaw)
    ;(batch.lamps??=[]).push(x-1.6*dx,y+h-.2,z-1.6*dz)
  }
  for(const q of roadTiles.get(tile.key)||[]) {
    if(!q.fast||q.tunnel)continue
    for(let s=Math.ceil(q.s/44)*44;s<q.s+q.len;s+=44){
      const p=road(s,q.width+.54)
      lamp(p.x,p.y,p.z,q.yaw,1,9.3)
      if(s%440===0){
        const center=road(s)
        prop(p.x,p.y+3.45,p.z,.23,7,.25,metal,q.yaw)
        prop(center.x,center.y+7,center.z,q.width*2+1,.25,.25,metal,q.yaw)
        board(q.name.replace('Boulevard ','').slice(0,22)+'  ↓','#1754a2',center.x,center.y+6.26,center.z,q.yaw,5.8,1.44)
      }
    }
  }
  for(const [kind,X,Z,extra,d] of tile.points) {
    if (kind === 'shop' || kind === 'crossing') continue
    let x=X/10,z=Z/10
    const base=ground(x,z)
    const p=nearest(x,z,-1,16,-1,undefined,q=>!q.tunnel && (!q.bridge||Math.abs(q.a.y-base)<3))
    const yaw=p?.yaw||0
    const side=p?.offset<0?-1:1
    const across=side*Math.cos(yaw),along=side*Math.sin(yaw)
    const edge = p ? width(p.s) : 0
    let y=base
    if (kind==='wood' && p && p.distance<edge+2)continue
    if (p && p.distance < edge + 1.55 && Math.abs(y - p.y) < 1.8) y = p.y + 0.11
    if(p && p.distance<edge+.46) {
      if(kind==='tree'&&p.distance<edge-1.25)continue
      const b=road(p.s,side*(edge+.52))
      x=b.x;z=b.z;y=b.y+.1
      const junction = nearest(x, z, p.segment.id, 12, -1, y, undefined, 0.32)
      if (junction) continue
    }
    const add=(o,h,l,w,v,depth,c,shape='box')=>prop(x+Math.cos(yaw)*o+Math.sin(yaw)*l,y+h,z+Math.sin(yaw)*o-Math.cos(yaw)*l,w,v,depth,c,yaw,shape)
    if(kind==='tree'||kind==='wood'){
      const h=Number(extra)||6+(Math.abs(X)%50)/10
      const diameter=Math.min(h*.78,Math.max(d||h*.56,2))
      const seed=Math.abs(X+Z)
      const tint = [0x94a84e, 0x668747, 0x83984e, 0xa2af57, 0x608555][seed % 5]
      const angle = seed * 2.4
      const bark = 0x645343
      add(0, h * 0.27 - 0.35, 0, 0.14 + h * 0.023, h * 0.55 + 0.85, 0.15 + h * 0.024, bark, 'drum')
      prop(x, y + h * 0.73, z, diameter, h * 0.63, diameter, tint, angle, 'foliage')
      for (const side of [-1, 1]) {
        const dx = Math.cos(angle) * diameter * side
        const dz = Math.sin(angle) * diameter * side
        prop(x + dx * 0.11, y + h * 0.47, z + dz * 0.11, 0.12 + h * 0.008,
          h * 0.29, 0.16, bark, angle, 'drum', 0, -side * 0.54)
        prop(x + dx * 0.25, y + h * (side > 0 ? 0.59 : 0.68), z + dz * 0.25,
          diameter * 0.73, h * 0.45, diameter * 0.75, tint, angle + side, 'foliage')
      }
    } else if(kind==='street_lamp') lamp(x,y,z,yaw,side,6.6)
    else if(kind==='bench'){
      for(const s of [-.68,.68]){
        add(0,.22,s,.49,.5,.09,metal)
        add(side*.22,.68,s,.07,.58,.07,metal)
      }
      for(let i=0;i<4;i++)add(i*.14-.21,.48,0,.12,.064,1.9,wood)
      for(let i=0;i<2;i++)add(.215*side,.72+i*.16,0,.066,.12,1.9,wood)
    } else if(kind==='waste_basket'){
      add(0,.42,0,.48,.86,.48,metal,'drum')
      add(0,.86,0,.52,.06,.52,silver,'drum')
      add(0,.9,0,.36,.04,.36,0x25282b,'drum')
    } else if(kind==='bollard'||kind==='drinking_water'){
      add(0,.47,0,.15,.98,.15,metal,'drum')
      add(0,.87,0,.16,.13,.16,white,'drum')
    } else if(kind==='bicycle_parking'){
      for(const t of [-.6,0,.6]){
        for(const s of [-.34,.34])add(s,.4,t,.055,.8,.055,silver)
        add(0,.8,t,.74,.055,.055,silver)
      }
    } else if(kind==='bus_stop'||kind==='tram_stop'||kind==='subway_entrance'){
      add(0,1.35,0,.12,2.72,.12,metal)
      add(0,2.58,0,.56,.58,.15,red)
      board(kind==='subway_entrance'?'M':kind==='tram_stop'?'T':'BUS','#c62830',x, y+2.6,z+.09,yaw,.58,.42)
      if(kind!=='subway_entrance'){
        for(const t of [-1.4,1.4])add(side*.23,1.14,t,.09,2.3,.09,metal)
        add(0,2.3,0,1.35,.13,3.25,metal)
        add(side*.28,.51,0,.48,.14,2.65,silver)
        board(extra||'TCL','#ad2528',x-across*.7,y+2.22,z-along*.7,yaw+side*Math.PI/2,3.2,.36)
      }
    } else if(kind==='traffic_signals'){
      add(0,1.55,0,.105,3.3,.105,metal,'drum')
      add(0,2.87,0,.41,1.07,.3,0x202734)
      for(let i=0;i<3;i++) {
        add(0,3.22-i*.34,-.16,.245,.245,.1,[0x3b1719,0x3d2a14,0x143a22][i],'dome')
        add(0,3.37-i*.34,-.19,.33,.045,.23,metal)
        ;(batch.signals??=[]).push(x-Math.sin(yaw)*.24,y+3.22-i*.34,z+Math.cos(yaw)*.24)
      }
      ;(batch.signalKeys??=[]).push(X+','+Z)
    } else {
      add(0,1.15,0,.08,2.38,.08,silver,'drum')
      if(kind==='stop')add(0,2.25,.04,.69,.66,.08,white)
      if(kind==='stop') board('STOP','#bd2625',x-.09*Math.sin(yaw),y+2.26,z+.09*Math.cos(yaw),yaw,.65,.6)
      else if(kind==='give_way') {
        const a=t=>[x+t*Math.cos(yaw),2.6+y,z+t*Math.sin(yaw)]
        face(a(-.43),a(.43),[x,y+1.85,z],null,red)
      } else add(0,2.25,0,.71,.58,.09,0x2764a1)
    }
  }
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
