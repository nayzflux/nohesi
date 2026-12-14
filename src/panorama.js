import * as T from 'three'
import { unzlibSync } from 'fflate'
import baked from './map/panorama.js'
import { farGlow } from './far-look.js'

const manifest = typeof __PANORAMA__ === 'undefined' ? null : __PANORAMA__
const embedded = typeof __STREET_VERSION__ === 'undefined' || !__STREET_VERSION__ ? baked : null
const material = new T.MeshLambertMaterial({vertexColors:true, flatShading:true, side:T.DoubleSide})
// The furthest districts keep their windows lit at night.
farGlow(material)
const colors = new Map()
const color = value => {
  if (!colors.has(value)) colors.set(value,new T.Color(value))
  return colors.get(value)
}
const grid = 13, step = 20, size = 240, span = size*4, radius = Math.SQRT1_2*span
const signed = id => [Math.round(id/1000),id-Math.round(id/1000)*1000]
const sectors = Object.keys(embedded ?? manifest.index).map(k=>{
  const [col,row]=signed(+k)
  return {key:+k,x:(col+.5)*span,z:(row+.5)*span}
})

function source(bytes,key) {
  if(embedded){
    const text=atob(embedded[key]),buf=new Uint8Array(text.length)
    for(let i=0;i<buf.length;i++)buf[i]=text.charCodeAt(i)
    return buf
  }
  const [offset,length]=manifest.index[key]
  return bytes.subarray(offset,offset+length)
}

// P1. The district is one draw call. Contiguous index spans belong to
// individual 240 m cells and disappear as the nearer meshes take over.
export function panoramaMesh(key,packed=source(null,key)){
  const [col,row]=signed(key)
  const data=unzlibSync(packed),view=new DataView(data.buffer,data.byteOffset,data.byteLength)
  let at=0
  const u8=()=>view.getUint8(at++)
  const u16=()=>{at+=2;return view.getUint16(at-2,true)}
  const i16=()=>{at+=2;return view.getInt16(at-2,true)}
  if(u8()!==80 || u8()!==1)throw Error('Unknown panorama version')
  const pos=[],rgb=[],indices=[],ranges=[]
  function v(x,y,z,ink,gain=1){
    const c=color(ink), k=255*gain
    rgb.push(Math.round(k*c.r),Math.round(k*c.g),Math.round(k*c.b))
    return pos.push(x,y,z)/3-1
  }
  function quad(a,b,c,d){indices.push(a,b,c,a,c,d)}
  const n=u8()
  if(!n||n>16)throw Error('Invalid district size')
  for(let i=0;i<n;i++){
    const slot=u8(),u=col*4+(slot>>2),w=row*4+(slot&3)
    const x0=u*size,z0=w*size,first=indices.length
    const base=pos.length/3
    for(let j=0;j<grid;j++)for(let k=0;k<grid;k++){
      const point=u16(),x=x0+k*step,z=z0+j*step,y=(point&32767)/10-1.6
      const a=v(x,y,z,point&32768?0x829453:0xb6a68d)
      if(j&&k)quad(a-grid-1,a-1,a,a-grid)
    }
    // Return down at a border shared with the 15 m relief. No vertical
    // crack even on a steep hill while adjacent cells switch LODs.
    function hem(start,stride){
      let prev
      for(let j=0;j<grid;j++){
        const a=start+stride*j
        const b=v(pos[a*3],pos[a*3+1]-14,pos[a*3+2],0x95816e)
        if(j)quad(a-stride,a,b,prev)
        prev=b
      }
    }
    hem(base,1);hem(base+grid*(grid-1),1)
    hem(base,grid);hem(base+grid-1,grid)
    const river=()=>{const x=x0+i16(),z=z0+i16();return v(x,u16()/10,z,0x45768b)}
    for(let j=u16();j>0;j--)indices.push(river(),river(),river())
    for(let j=u16();j>0;j--){
      const flags=u8(),m=flags&127,bottom=u16(),y=u16()/10,rgb565=u16()
      const origin=pos.length/3, read=bottom&32768?i16:u8
      const roof=(rgb565>>11)*8*65536+((rgb565>>5)&63)*4*256+(rgb565&31)*8
      const tint=flags&128?0x9b9183:y-(bottom&32767)/10>32?0xb7bdbe:0xd9bfaa
      const floor=(bottom&32767)/10-(flags&128?0:8)
      const outline=[]
      for(let k=0;k<m;k++){
        const x=x0+(read()-64)*2,z=z0+(read()-64)*2
        outline.push(new T.Vector2(x,z))
        v(x,floor,z,tint,.43)
        v(x,y,z,tint,.85)
        v(x,y,z,roof)
      }
      for(let k=0;k<m;k++){
        const a=origin+3*k,b=origin+3*((k+1)%m)
        quad(a,b,b+1,a+1)
      }
      for(const [a,b,c] of T.ShapeUtils.triangulateShape(outline,[])){
        indices.push(origin+3*a+2,origin+3*c+2,origin+3*b+2)
      }
    }
    for(let j=u16();j>0;j--){
      const dx=u8(),dz=u8(),h=u8(),count=u8(),x=x0+dx,z=z0+dz
      const ground=pos[3*(base+Math.round(dz/step)*grid+Math.round(dx/step))+1]
      const r=Math.min(11,h*.31+count*1.35),y=ground+h*.52
      const ink=(dx+dz)&1?0x809856:0x71915a
      const a=v(x,ground+h+1,z,ink)
      v(x-r,y,z,ink,.68);v(x,y,z+r,ink,.76)
      v(x+r,y,z,ink,.81);v(x,y,z-r,ink,.63)
      const b=v(x,ground-1,z,ink,.3)
      for(let t=0;t<4;t++)indices.push(a,a+1+t,a+1+(t+1)%4,b,a+1+(t+1)%4,a+1+t)
    }
    ranges.push({key:u*1000+w,x:x0+120,z:z0+120,first,end:indices.length})
  }
  if(at!==data.length)throw Error('Unexpected panorama length')
  const geo=new T.BufferGeometry()
  geo.setAttribute('position',new T.Float32BufferAttribute(pos,3))
  geo.setAttribute('color',new T.Uint8BufferAttribute(rgb,3,true))
  geo.setIndex(indices)
  geo.computeBoundingSphere()
  const mesh=new T.Mesh(geo,material)
  mesh.name='panorama-'+key
  const original=geo.index.array.slice()
  let previous=-1
  function select(mask){
    if(previous===mask)return
    previous=mask
    mesh.visible=!!mask
    let n=0
    for(let i=0;i<ranges.length;i++){
      if(!(mask&(1<<i)))continue
      const {first,end}=ranges[i]
      geo.index.array.set(original.subarray(first,end),n)
      n+=end-first
    }
    if(n)geo.index.needsUpdate=true
    geo.setDrawRange(0,n)
  }
  return {mesh,ranges,select}
}

export function distantLandscape(scene,ring,near,limits){
  let loaded=!!embedded,failed=false,request,bytes,lastX=Infinity,lastZ=Infinity
  const active=new Map(),queue=[]
  function visible(chunk,x,z) {
    let mask=0
    for(let i=0;i<chunk.ranges.length;i++){
      const r=chunk.ranges[i]
      const d2=(x-r.x)**2+(z-r.z)**2
      if(d2>limits.panorama**2 || d2<limits.horizon**2*.35)continue
      if(ring.get(r.key)?.d<=limits.horizon || near.get(r.key)?.visible)continue
      mask|=1<<i
    }
    chunk.select(mask)
  }
  return (camera,budget,changed)=>{
    if(failed)return false
    if(!loaded){
      // Never hold the playable street or the start menu for the skyline.
      if(!request && budget>0)request=fetch('./'+manifest.fileName,{signal:AbortSignal.timeout(15000)})
        .then(async r=>{
          if(!r.ok)throw Error('HTTP '+r.status)
          bytes=new Uint8Array(await r.arrayBuffer())
          if(bytes.length!==manifest.size)throw Error('Incomplete file')
          loaded=true
        }).catch(e=>{failed=true;console.warn('Panorama unavailable',e)})
      return true
    }
    const {x,z}=camera.position
    if(Math.hypot(x-lastX,z-lastZ)>24){
      lastX=x;lastZ=z
      changed=true
      queue.length=0
      const ahead=camera.getWorldDirection(new T.Vector3())
      for(const group of sectors){
        const {key}=group,dx=group.x-x,dz=group.z-z,d=Math.hypot(dx,dz)
        const chunk=active.get(key)
        if(chunk){
          if(d-radius>limits.panorama+size || d+radius<limits.horizon-size){
            scene.remove(chunk.mesh)
            chunk.mesh.geometry.dispose()
            active.delete(key)
          }
        }else if(d-radius<limits.panorama && d+radius>=limits.horizon){
          queue.push({key,priority:d-.68*(dx*ahead.x+dz*ahead.z)})
        }
      }
      queue.sort((a,b)=>b.priority-a.priority)
    }
    if(changed)for(const chunk of active.values())visible(chunk,x,z)
    const until=performance.now()+budget
    while(queue.length && performance.now()<until){
      const {key}=queue.pop()
      try{
        const chunk=panoramaMesh(key,source(bytes,key))
        visible(chunk,x,z)
        active.set(key,chunk)
        scene.add(chunk.mesh)
      }catch(e){console.warn('Skipped invalid panorama sector '+key,e)}
    }
    return !!queue.length
  }
}
