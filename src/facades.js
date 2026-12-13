import * as T from 'three'
import { texture } from './graphics.js'
import { nearest, road } from './road.js'
import { section } from './storefronts.js'
import { unpack } from './lyon.js'
import { atlases, index } from './map/photos.js'

export const photographs = unpack(index)
const photos = new Map()
const loading = new Set()
let pending = 0

export function photosPending() {
  return pending > 0
}

// Oblique aerial imagery preserves the real fenestration at a distance.
// At street level the surveyed colours modulate crisp, night-lit details.
function photoMaterial(base, id) {
  if (!photos.has(id)) {
    const image = new Image()
    const texture = new T.Texture()
    texture.colorSpace = T.SRGBColorSpace
    texture.anisotropy = 4
    image.src = atlases[id]
    pending++
    const ready = { value: 0 }
    const task = image.decode().then(() => {
      texture.image = image
      texture.needsUpdate = true
      ready.value = 1
    }).finally(() => {
      pending--
      loading.delete(task)
    })
    loading.add(task)
    photos.set(id, { texture, ready, styles: new Map(), tiles: 0 })
  }
  const { texture, ready, styles } = photos.get(id)
  if (styles.has(base)) return styles.get(base)
  const material = base.clone()
  material.userData.atlas = id
  material.onBeforeCompile = shader => {
    shader.uniforms.cityPhoto = { value: texture }
    shader.uniforms.photoReady = ready
    shader.vertexShader = 'attribute vec2 photoUV; varying vec2 cityUV;\n' + shader.vertexShader.replace(
      '#include <uv_vertex>', '#include <uv_vertex>\ncityUV = photoUV;')
    shader.fragmentShader = `
      varying vec2 cityUV;
      uniform sampler2D cityPhoto;
      uniform float photoReady;
    ` + shader.fragmentShader.replace('#include <color_fragment>', `
      #include <color_fragment>
      vec3 survey = texture2D(cityPhoto, cityUV).rgb;
      float farWall = smoothstep(36.0, 98.0, length(vViewPosition));
      vec3 colour = texture2D(cityPhoto, cityUV, 2.5).rgb;
      vec3 detail = diffuseColor.rgb * (0.76 + 0.6 * colour);
      vec3 distant = mix(diffuseColor.rgb, survey * 1.18, 0.73);
      diffuseColor.rgb = mix(diffuseColor.rgb, mix(detail, distant, farWall), photoReady);
    `)
  }
  walls.push(material)
  styles.set(base, material)
  return material
}

// Release GPU textures as soon as the last tile using an atlas leaves the cache.
export function retainPhotos(group) {
  const ids = new Set()
  for (const mesh of group.children) {
    const id = mesh.material.userData.atlas
    if (id !== undefined) ids.add(id)
  }
  group.userData.atlases = ids
  for (const id of ids) photos.get(id).tiles++
}

export function releasePhotos(group) {
  for (const id of group.userData.atlases) {
    const entry = photos.get(id)
    entry.tiles--
    if (entry.tiles) continue
    for (const material of entry.styles.values()) {
      walls.splice(walls.indexOf(material), 1)
      material.dispose()
    }
    entry.texture.dispose()
    photos.delete(id)
  }
}

export function photosReady() {
  return Promise.all(loading)
}

// Each design has four different bays and four storeys. Runtime UVs fit
// integer numbers of these modules to the measured extent of each wall.
export const walls=[]
export function facade(kind,variant=0) {
  const map=texture(512,512,ctx=>{
    const rect=(color,x,y,w,h)=>{ctx.fillStyle=color;ctx.fillRect(x,y,w,h)}
    function glazing(pane, x, y, width, height, index) {
      const reflection = ctx.createLinearGradient(x, y, x + width * 0.32, y + height)
      reflection.addColorStop(0, '#18232f')
      reflection.addColorStop(0.11, '#7692a5')
      reflection.addColorStop(0.43, pane)
      reflection.addColorStop(0.46, '#37444f')
      reflection.addColorStop(1, '#202732')
      rect(reflection, x, y, width, height)
      rect('#03091880', x, y, 4, height)
      rect('#050c1f87', x, y, width, 5)
      const blind = (index * 17 + variant * 7) % 11
      if (blind < 4) {
        const extent = Math.floor(height * (blind + 1) / 6)
        rect('#c2c0acbe', x + 3, y, width - 5, extent)
        for (let j = 3; j < extent; j += 4) rect('#29334052', x + 3, y + j, width - 5, 1)
      } else {
        for (let j = 0; j < 5; j++) {
          const left = index % 2 ? x + j * 2 + 5 : x + width - 6 - j * 2
          rect('#dce2dd37', left, y + 5, 1.5, height - 6)
        }
      }
      rect('#ffffff42', x + width - 3, y, 2, height)
    }
    const loft = kind === 'canut'
    const mullion = kind === 'renaissance'
    const modern = kind === 'glass' || kind === 'quays'
    const church = kind === 'church'
    const hall = kind === 'hall'
    rect(modern?'#b5ced7':'#fff7e6',0,0,512,512)
    for(let i=0;i<16;i++){
      const y=Math.floor(i/4)*128,x=i%4*128
      const pane=['#344759','#7991a0','#536275','#354457','#617483','#455967','#97a6a1'][(i*19+variant*3)%7]
      if(modern){
        glazing(pane, x + 4, y + 3, 120, 112, i)
        rect('#d0e5fa32',x+5,y+5,118,46)
        rect('#22344599',x+5,y+95,118,19)
        rect('#c2d6dc',x+67,y+3,3,111)
        if (kind === 'quays') {
          rect('#dae1e2', x, y, 128, 12)
          rect('#252f3c', x, y + 12, 128, 5)
          rect('#677687', x, y + 100, 128, 3)
          for (let j = 0; j < 5; j++) {
            rect('#ecede6', x + 7 + j * 7, y + 15, 3, 106)
          }
        }
        if(variant%2)rect('#19293f',x+2,y+2,4,125)
        continue
      }
      rect('#a98b7566',x,y,128,6)
      rect('#fffaed',x,y+6,128,4)
      if(church||hall){
        const radius=church?16:31
        rect('#d7bda0',x+6,y,6,128)
        rect('#fffdf3',x+12,y,5,128)
        for(const center of church?[x+44,x+84]:[x+64]){
          for(const [color,r] of [['#fffef2',radius+4],['#968472',radius+1],[church?'#3c5965':pane,radius-3]]){
            ctx.beginPath()
            ctx.arc(center,y+49,r,Math.PI,0)
            ctx.lineTo(center+r,y+106)
            ctx.lineTo(center-r,y+106)
            ctx.fillStyle=color
            ctx.fill()
          }
          rect('#dcc6a6',center-1,y+50-radius,3,56+radius)
          rect('#dcc6a6',center-radius,y+54,2*radius,3)
        }
        rect('#b49e81',x+18,y+107,94,5)
        continue
      }
      if (loft || mullion) {
        const half = loft ? 34 : 37
        const left = x + 64 - half
        const top = y + (loft ? 14 : 22)
        const height = loft ? 99 : 84
        rect('#af947d', left - 7, top - 4, half * 2 + 14, height + 12)
        rect('#f1e0c6', left - 7, top - 6, half * 2 + 14, height + 10)
        glazing(pane, left, top, half * 2, height, i)
        rect('#15273660', left, top, half * 2, 8)
        rect('#b4cced34', left + 3, top + 8, half * 2 - 6, 24)
        if (loft) {
          for (const offset of [22, 45]) rect('#f0e2c8', left + offset, top, 3, height)
          for (const offset of [25, 50, 75]) rect('#eee2cb', left, top + offset, 68, 3)
          rect('#353b3b', left - 4, top + 79, 76, 4)
          for (let n = 0; n < 8; n++) rect('#353b3b', left + n * 9, top + 82, 2, 18)
        } else {
          rect('#eed4ab', x + 60, top, 8, height)
          rect('#eed4ab', left, top + 28, half * 2, 7)
          rect('#bf986c', left - 9, top + height + 4, half * 2 + 18, 4)
        }
        rect('#fff6de', left - 9, top + height, half * 2 + 18, 4)
        continue
      }
      const half=[31,26,34,29][variant],left=x+64-half
      rect('#967c6570',left-6,y+21,half*2+15,96)
      rect('#fffdf1',left-5,y+17,half*2+10,96)
      glazing(pane, left, y + 22, half * 2, 87, i)
      rect('#d7e7ef30',left+2,y+24,half*2-4,19)
      rect('#f3e7d3',x+62,y+22,5,87)
      rect('#f3e7d3',left,y+46,half*2,4)
      if(variant!==2){
        for(const side of [-1,1]){
          const xx=side>0?x+70+half:left-25
          rect(['#7b8985','#536d73','#95816e','#855c50'][variant],xx,y+19,19,91)
          for(let j=25;j<108;j+=6)rect('#38313a57',xx,y+j,19,2)
        }
      }
      rect('#442c2355', left - 6, y + 115, half * 2 + 15, 5)
      rect('#faf1d8',left-7,y+109,half*2+14,6)
      if((i+variant)%3!==1){
        rect('#292b33',left-8,y+83,half*2+16,4)
        for(let j=-5;j<half*2+8;j+=8)rect('#292b33',left+j,y+86,2.6,25)
        rect('#292b33',left-8,y+110,half*2+16,3)
      }
    }
    // Uneven mineral render, baked once into each repeating facade.
    const image = ctx.getImageData(0, 0, 512, 512)
    let seed = 113 + variant
    for (let i = 0; i < image.data.length; i += 4) {
      seed = seed * 16807 % 2147483647
      const grit = (seed / 2147483647 - 0.5) * 18
      for (let channel = 0; channel < 3; channel++) image.data[i + channel] += grit
    }
    ctx.putImageData(image, 0, 0)
  })
  map.wrapS=map.wrapT=T.RepeatWrapping
  // Same grid at night: a share of the panes is lit from inside.
  const lit=texture(512,512,ctx=>{
    ctx.fillStyle='#000'
    ctx.fillRect(0,0,512,512)
    for(let i=0;i<16;i++){
      const y=Math.floor(i/4)*128,x=i%4*128
      const on=(i*7+variant*5+(kind==='glass'?3:0))%5
      if(on>1)continue
      const lamp = ctx.createLinearGradient(0, y + 16, 0, y + 114)
      const cool = (i + variant) % 5 === 0
      lamp.addColorStop(0, cool ? '#b7ccde' : on ? '#ffb265' : '#ffe5ae')
      lamp.addColorStop(0.36, cool ? '#94a6c1' : '#ffcc8a')
      lamp.addColorStop(1, cool ? '#3d495b' : '#8b5330')
      ctx.fillStyle = lamp
      ctx.globalAlpha = 0.53 + ((i * 3 + variant) % 5) * 0.11
      if (kind === 'canut' || kind === 'renaissance') {
        const loft = kind === 'canut'
        ctx.fillRect(x + 30, y + (loft ? 14 : 22), 68, loft ? 99 : 84)
        ctx.fillStyle = '#000'
        const bars = loft ? [52, 75] : [60]
        for (const u of bars) ctx.fillRect(x + u, y + 12, loft ? 3 : 8, 102)
        const rows = loft ? [39, 64, 89] : [50]
        for (const v of rows) ctx.fillRect(x + 30, y + v, 68, loft ? 3 : 7)
        continue
      }
      if (kind === 'glass' || kind === 'quays') {
        ctx.fillRect(x + 4, y + 6, 120, 108)
        ctx.fillStyle = '#000'
        ctx.fillRect(x + 67, y + 6, 4, 108)
        ctx.fillRect(x + 4, y + 94, 120, 20)
        if (kind === 'quays') ctx.fillRect(x + 4, y + 6, 40, 108)
      }
      else if(kind==='church'||kind==='hall')ctx.fillRect(x+34,y+36,60,68)
      else{
        const half=[31,26,34,29][variant]
        const left = x + 64 - half
        ctx.fillRect(left + 3, y + 25, half * 2 - 5, 84)
        ctx.globalAlpha = 1
        ctx.fillStyle = '#000'
        ctx.fillRect(x + 62, y + 22, 5, 87)
        ctx.fillRect(left, y + 46, half * 2, 4)
        if ((i + variant) % 3 !== 1) {
          ctx.fillRect(left, y + 83, half * 2, 4)
          for (let j = 3; j < half * 2; j += 8) ctx.fillRect(left + j, y + 86, 3, 24)
        }
        ctx.fillStyle = '#00000066'
        ctx.fillRect(left, y + 22, half * 2, (i % 4) * 8)
      }
    }
  })
  lit.wrapS=lit.wrapT=T.RepeatWrapping
  const mat=new T.MeshLambertMaterial({map,vertexColors:true,side:T.DoubleSide,flatShading:true,emissive:0xffffff,emissiveMap:lit,emissiveIntensity:0})
  mat.userData.wall=true
  mat.userData.storey = kind === 'canut' ? 3.95 : undefined
  walls.push(mat)
  return mat
}

export function wallLayout(points,indices) {
  const groups=new Map(), faces=[]
  for(let i=0;i<indices.length;i+=3) {
    const a=points[indices[i]],b=points[indices[i+1]],c=points[indices[i+2]]
    const abx=b[0]-a[0],aby=b[1]-a[1],abz=b[2]-a[2]
    const acx=c[0]-a[0],acy=c[1]-a[1],acz=c[2]-a[2]
    const nx=aby*acz-abz*acy,ny=abz*acx-abx*acz,nz=abx*acy-aby*acx
    const h=Math.hypot(nx,nz)
    if(Math.abs(ny)>=h*.38)continue
    // Canonical plane equation independent of face winding.
    const sign=(Math.abs(nx)>Math.abs(nz)?nx:nz)<0?-1:1
    const dx=nz/h*sign,dz=-nx/h*sign
    const plane=a[2]*dx-a[0]*dz
    const key=Math.round(dx*200)+'/'+Math.round(dz*200)+'/'+Math.round(plane*4)
    if(!groups.has(key))groups.set(key,{dx,dz,plane,left:Infinity,right:-Infinity,base:Infinity,top:-Infinity})
    const wall=groups.get(key)
    if (Math.abs(ny) < h * 0.003) {
      wall.triangles ??= []
      wall.triangles.push([a, b, c])
    }
    for(const p of [a,b,c]){
      const u=p[0]*wall.dx+p[2]*wall.dz
      wall.left=Math.min(wall.left,u)
      wall.right=Math.max(wall.right,u)
      wall.base=Math.min(wall.base,p[1])
      wall.top=Math.max(wall.top,p[1])
    }
    faces[i/3]=wall
  }
  return {faces,groups}
}

export function clad(batch,a,b,c,wall,tint,material,modern, seed, church = false, photo) {
  const {left,right,base,top,dx,dz}=wall
  const width=right-left,height=top-base
  if(width<1.22 || height<2.1)return batch.face(a,b,c,null,tint)
  const bays=Math.max(1,Math.round(width/(church?5.4:modern?2.45:2.8+seed%5*.18)))
  const floors=Math.max(1,Math.round(height / (material.userData.storey ?? (church ? 9.8 : modern ? 3.7 : 3.26))))
  const uv=[]
  for(const p of [a,b,c]){
    uv.push(((p[0]*dx+p[2]*dz-left)/width*bays+seed%4)/4,
      ((p[1]-base)/height*floors+(seed>>2)%4)/4)
  }
  if (photo && typeof Image !== 'undefined') {
    const [atlas, ...coords] = photo
    const mapped = photoMaterial(material, atlas)
    batch.face(a, b, c, null, tint, mapped, 1, 1, uv, coords.map(v => v / 65535))
  } else {
    batch.face(a, b, c, null, tint, material, 1, 1, uv)
  }
}

// Physical cornices, balcony slabs and door surrounds on street-facing walls.
export function trim(batch, wall, seed, modern, material) {
  const {left,right,base,top,plane,dx,dz}=wall
  const width=right-left,height=top-base
  if(width<6 || width>75 || height<6 || height>44)return
  const mid=(left+right)/2
  const x=wall.origin?wall.origin[0]+mid*dx:mid*dx-plane*dz
  const z=wall.origin?wall.origin[1]+mid*dz:mid*dz+plane*dx
  const q=nearest(x,z,-1,17,-1,undefined,s=>!s.tunnel)
  if(!q||q.distance<q.segment.width+.38||Math.abs(q.y-base)>2.6)return
  const at = road(q.s)
  const side = Math.sign((at.x - x) * -dz + (at.z - z) * dx)
  const yaw=Math.atan2(dz,dx)
  function add(u,y,depth,w,h,d,c){
    batch.prop(x+dx*u-dz*depth*side,y,z+dz*u+dx*depth*side,w,h,d,c,yaw)
  }
  function supported(y) {
    if (!wall.triangles) return true
    return section(wall, y).some(([a, b]) => a <= left + 0.15 && b >= right - 0.15)
  }
  if (supported(top - 0.25)) add(0, top - 0.25, 0, width, 0.26, 0.54, modern ? 0x9caab1 : 0xddc7ac)
  const floors = Math.round(height / (material.userData.storey ?? (modern ? 3.7 : 3.26)))
  if (!modern && !material.userData.storey && floors >= 4 && seed % 3 && supported(base + 2 * height / floors)) {
    const y=base+height*2/floors
    add(0,y,.27,width-.36,.19,.86,0xe7d2b3)
    add(0,y+.87,.64,width-.4,.06,.06,0x39404a)
    for(let u=.35;u<width-.2;u+=.81)add(u-width/2,y+.46,.64,.04,.86,.04,0x39404a)
  }
  const bays=Math.max(2,Math.round(width/(modern?2.45:2.8+seed%5*.18)))
  const u=(seed%bays+.5)*width/bays-width/2
  if (!supported(q.y + 1.4)) return
  // A stone threshold and basement bridge the DEM cut along the kerb.
  add(0, q.y - 0.59, 0.025, width, 1.55, 0.095, modern ? 0x7d848a : 0xb7a285)
  add(u, q.y - 0.48, 0.27, 2.15, 1.17, 0.57, 0xc4b295)
  add(u,q.y+1.49,.045,2.14,3.04,.16,0xdac6a8)
  add(u,q.y+1.4,.15,1.77,2.81,.12,modern?0x243b4c:0x5c4439)
  add(u,q.y+2.42,.23,1.51,.49,.06,0x344653)
  add(u,q.y+1.09,.24,.055,2.18,.06,0xb38b5c)
}
