import * as T from 'three'
import { texture } from './graphics.js'
import { nearest } from './road.js'

// Each design has four different bays and four storeys. Runtime UVs fit
// integer numbers of these modules to the measured extent of each wall.
export const walls=[]
export function facade(kind,variant=0) {
  const map=texture(512,512,ctx=>{
    const rect=(color,x,y,w,h)=>{ctx.fillStyle=color;ctx.fillRect(x,y,w,h)}
    const modern=kind==='glass',church=kind==='church',hall=kind==='hall'
    rect(modern?'#b5ced7':'#fff7e6',0,0,512,512)
    for(let i=0;i<16;i++){
      const y=Math.floor(i/4)*128,x=i%4*128
      const pane=['#344759','#7991a0','#536275','#354457','#617483','#455967','#f0ba83'][(i*19+variant*3)%7]
      if(modern){
        rect(pane,x+4,y+3,120,112)
        rect('#d0e5fa32',x+5,y+5,118,46)
        rect('#22344599',x+5,y+95,118,19)
        rect('#c2d6dc',x+67,y+3,3,111)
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
      const half=[31,26,34,29][variant],left=x+64-half
      rect('#967c6570',left-6,y+21,half*2+15,96)
      rect('#fffdf1',left-5,y+17,half*2+10,96)
      rect(pane,left,y+22,half*2,87)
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
      rect('#faf1d8',left-7,y+109,half*2+14,6)
      if((i+variant)%3!==1){
        rect('#292b33',left-8,y+83,half*2+16,4)
        for(let j=-5;j<half*2+8;j+=8)rect('#292b33',left+j,y+86,2.6,25)
        rect('#292b33',left-8,y+110,half*2+16,3)
      }
    }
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
      ctx.fillStyle=kind==='glass'?(on?'#9fb6c4':'#ffe9b8'):kind==='church'||kind==='hall'?'#ffb45e':on?'#ffc978':'#ffe2a6'
      if(kind==='glass')ctx.fillRect(x+4,y+3,120,112)
      else if(kind==='church'||kind==='hall')ctx.fillRect(x+34,y+36,60,68)
      else{
        const half=[31,26,34,29][variant]
        ctx.fillRect(x+64-half,y+22,half*2,87)
      }
    }
  })
  lit.wrapS=lit.wrapT=T.RepeatWrapping
  const mat=new T.MeshLambertMaterial({map,vertexColors:true,side:T.DoubleSide,flatShading:true,emissive:0xffffff,emissiveMap:lit,emissiveIntensity:0})
  mat.userData.wall=true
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

export function clad(batch,a,b,c,wall,tint,material,modern,seed,church=false){
  const {left,right,base,top,dx,dz}=wall
  const width=right-left,height=top-base
  if(width<1.22 || height<2.1)return batch.face(a,b,c,null,tint)
  const bays=Math.max(1,Math.round(width/(church?5.4:modern?2.45:2.8+seed%5*.18)))
  const floors=Math.max(1,Math.round(height/(church?9.8:modern?3.7:3.26)))
  const uv=[]
  for(const p of [a,b,c]){
    uv.push(((p[0]*dx+p[2]*dz-left)/width*bays+seed%4)/4,
      ((p[1]-base)/height*floors+(seed>>2)%4)/4)
  }
  batch.face(a,b,c,null,tint,material,1,1,uv)
}

// Physical cornices, balcony slabs and door surrounds on street-facing walls.
export function trim(batch,wall,seed,modern){
  const {left,right,base,top,plane,dx,dz}=wall
  const width=right-left,height=top-base
  if(width<6 || width>75 || height<6 || height>44)return
  const mid=(left+right)/2
  const x=wall.origin?wall.origin[0]+mid*dx:mid*dx-plane*dz
  const z=wall.origin?wall.origin[1]+mid*dz:mid*dz+plane*dx
  const q=nearest(x,z,-1,17,-1,undefined,s=>!s.tunnel)
  if(!q||q.distance<q.segment.width+.38||Math.abs(q.y-base)>2.6)return
  const side=Math.sign((q.segment.a.x-x)*-dz+(q.segment.a.z-z)*dx)
  const yaw=Math.atan2(dz,dx)
  function add(u,y,depth,w,h,d,c){
    batch.prop(x+dx*u-dz*depth*side,y,z+dz*u+dx*depth*side,w,h,d,c,yaw)
  }
  add(0,top-.25,0,width,.26,.54,modern?0x9caab1:0xddc7ac)
  const floors=Math.round(height/(modern?3.7:3.26))
  if(!modern && floors>=4 && seed%3){
    const y=base+height*2/floors
    add(0,y,.27,width-.36,.19,.86,0xe7d2b3)
    add(0,y+.87,.64,width-.4,.06,.06,0x39404a)
    for(let u=.35;u<width-.2;u+=.81)add(u-width/2,y+.46,.64,.04,.86,.04,0x39404a)
  }
  const bays=Math.max(2,Math.round(width/(modern?2.45:2.8+seed%5*.18)))
  const u=(seed%bays+.5)*width/bays-width/2
  add(u,q.y+1.49,.045,2.14,3.04,.16,0xdac6a8)
  add(u,q.y+1.4,.15,1.77,2.81,.12,modern?0x243b4c:0x5c4439)
  add(u,q.y+2.42,.23,1.51,.49,.06,0x344653)
  add(u,q.y+1.09,.24,.055,2.18,.06,0xb38b5c)
}
