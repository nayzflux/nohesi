import * as T from 'three'
import { porsche } from './cars.js'
import { texture } from './graphics.js'
import { clamp, vehicleScale, playerHalfLength, playerHalfWidth } from './physics.js'
import { axis, road, segmentAt, wrap } from './road.js'
import { frame, surfaceY } from './surface.js'

const lemon=0xd3ff39
const palette=[0x54ddff,0xfb73ac,0x88f8b9,0xc0a1ff,0xffac5b,0x79aaff]
const finite=p=>p&&[p.x,p.y,p.z,p.yaw].every(Number.isFinite)
const fade=t=>clamp(t,0,1)

// Share the player's meshes, decals and tyre assemblies across the room.
// The static silhouette doubles as a single-draw ghost and distant trim.
function carTemplate(){
  const {root,wheels,brake}=porsche()
  root.scale.setScalar(vehicleScale)
  root.updateMatrixWorld(true)
  const pos=[],norm=[],skin=[],colors=[],trim=[]
  let paint
  root.traverse(part=>{
    if(!part.isMesh || part.material.map)return
    const geo=part.geometry.index?part.geometry.toNonIndexed():part.geometry.clone()
    geo.applyMatrix4(part.matrixWorld)
    const c=part.material.color
    if(c.getHex()===0xffb400)paint=part
    const panel=part===paint?1:part.material.isMeshBasicMaterial?2:
      .08+Math.min(.5,(c.r+c.g+c.b)*.6)
    const {position,normal}=geo.attributes
    for(let i=0;i<position.count;i++){
      pos.push(position.getX(i),position.getY(i),position.getZ(i))
      norm.push(normal.getX(i),normal.getY(i),normal.getZ(i))
      if(part!==paint)trim.push(skin.length)
      colors.push(c.r,c.g,c.b)
      skin.push(panel)
    }
    geo.dispose()
  })
  const body=new T.BufferGeometry()
  body.setAttribute('position',new T.Float32BufferAttribute(pos,3))
  body.setAttribute('normal',new T.Float32BufferAttribute(norm,3))
  body.setAttribute('skin',new T.Float32BufferAttribute(skin,1))
  const far=new T.BufferGeometry()
  far.setAttribute('position',body.attributes.position)
  far.setAttribute('normal',body.attributes.normal)
  far.setAttribute('color',new T.Float32BufferAttribute(colors,3))
  far.setIndex(trim)
  const details=new T.Mesh(far,new T.MeshStandardMaterial({vertexColors:true,metalness:.25,roughness:.43}))
  return {root,body,paint,details,brake,axles:wheels.map(w=>root.children.indexOf(w))}
}

function solidCar(template,color,number){
  const close=template.root.clone()
  const paint=template.paint.material.clone()
  paint.color.setHex(color)
  paint.emissive.copy(paint.color).multiplyScalar(.02)
  const brake=template.brake.clone()
  let plate
  close.traverse(part=>{
    if(part.material===template.paint.material)part.material=paint
    if(part.material===template.brake)part.material=brake
    // Both plates are baked together. Preserve the F and Rhône side bands.
    const source=part.material?.map?.image
    if(source?.width===384&&source.height===80){
      plate=part.material.clone()
      plate.map=texture(384,80,ctx=>{
        ctx.drawImage(source,0,0)
        ctx.fillStyle='#f3f3ec'
        ctx.fillRect(36,0,312,80)
        ctx.fillStyle='#13141b'
        ctx.font='bold 62px Arial'
        ctx.textAlign='center'
        ctx.textBaseline='middle'
        ctx.fillText('LY-'+number+'-RS',192,44,296)
      })
      part.material=plate
    }
  })
  const far=new T.Group()
  const shell=new T.Mesh(template.paint.geometry,paint)
  shell.scale.setScalar(vehicleScale)
  far.add(template.details.clone(),shell)
  const model=new T.LOD()
  // Keep the lens free when another car gets between the boom and the player.
  model.addLevel(new T.Group(),0)
  model.addLevel(close,1.95,.08)
  model.addLevel(far,75,.12)
  return {model,paint,brake,plate,wheels:template.axles.map(i=>close.children[i])}
}

function hologram(color){
  return new T.ShaderMaterial({
    uniforms:{tint:{value:new T.Color(color)},opacity:{value:1},time:{value:0}},
    transparent:true,depthWrite:false,
    vertexShader:`
      attribute float skin;
      varying float part, elevation;
      varying vec3 eye, n;
      void main(){
        vec4 mv=modelViewMatrix*vec4(position,1.);
        eye=-mv.xyz;
        n=normalMatrix*normal;
        elevation=position.y;
        part=skin;
        gl_Position=projectionMatrix*mv;
      }`,
    fragmentShader:`
      varying float part, elevation;
      varying vec3 eye, n;
      uniform vec3 tint;
      uniform float time, opacity;
      void main(){
        vec3 N=normalize(n);
        float rim=pow(1.-clamp(abs(dot(normalize(eye),N)),0.,1.),2.);
        float light=.67+.33*dot(N,normalize(vec3(.3,1.,.4)));
        float scan=pow(.5+.5*cos(elevation*5.-time*2.7),15.);
        vec3 rgb=tint*(light*min(part,1.)+.38*rim+.16*scan);
        rgb+=vec3(.39*rim+.64*step(1.5,part));
        float nearFade=smoothstep(1.7,4.7,length(eye));
        gl_FragColor=vec4(rgb,nearFade*opacity*(.42+.32*rim+.11*scan));
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`
  })
}

function badge(name,color){
  return texture(384,90,(ctx,w,h)=>{
    const accent='#'+color.toString(16).padStart(6,'0')
    ctx.fillStyle='#101522e8'
    ctx.beginPath()
    ctx.moveTo(16,3);ctx.lineTo(w-3,3);ctx.lineTo(w-16,h-16);ctx.lineTo(3,h-16)
    ctx.fill()
    ctx.fillStyle=accent
    ctx.beginPath()
    ctx.moveTo(16,3);ctx.lineTo(30,3);ctx.lineTo(17,h-16);ctx.lineTo(3,h-16)
    ctx.fill()
    ctx.beginPath()
    ctx.moveTo(w/2-13,h-16);ctx.lineTo(w/2+13,h-16);ctx.lineTo(w/2,h-3)
    ctx.fill()
    ctx.fillStyle='#fff'
    ctx.font='italic 800 44px "Barlow Condensed",sans-serif'
    ctx.textAlign='center'
    ctx.textBaseline='middle'
    ctx.fillText(name,w/2+5,40,w-70)
  })
}

// Sample the same mitred section as the asphalt, including a taper, curve,
// slip road or a deck above other roads. Do not project onto the terrain.
function checkpoint(gate,finish){
  const positions=[],colors=[],indices=[]
  const half=clamp(gate.width||3,1.1,22)
  const dir=gate.reverse?-1:1
  const mapped=Number.isFinite(gate.s)
  const route=mapped?axis(gate.s):null
  const centre=mapped?road(gate.s):null
  const aligned=mapped&&Math.hypot(centre.x-gate.x,centre.z-gate.z)<1
  const sections=new Map()
  function section(d){
    if(sections.has(d))return sections.get(d)
    let p
    if(aligned){
      const s=wrap(gate.s+d*dir),q=segmentAt(s)
      const f=frame(q),t=clamp((s-q.s)/q.len,0,1)
      const a=road(s)
      p={x:a.x,z:a.z,q,nx:dir*(f.nax+(f.nbx-f.nax)*t),nz:dir*(f.naz+(f.nbz-f.naz)*t),
        half:Math.max(.7,Math.min(half,f.wa+(f.wb-f.wa)*t)-.12)}
    }else{
      const nx=Math.cos(gate.yaw),nz=Math.sin(gate.yaw)
      p={x:gate.x+d*nz,z:gate.z-d*nx,nx,nz,half:half-.12}
    }
    sections.set(d,p)
    return p
  }
  function at(u,d,h=.039){
    const a=section(d)
    const x=a.x+u*a.half*a.nx,z=a.z+u*a.half*a.nz
    return [x,(a.q?surfaceY(a.q,x,z):gate.y)+h,z]
  }
  const tint=new T.Color()
  function quad(a,b,c,d,ink,alpha,top=alpha){
    const n=positions.length/3
    positions.push(...a,...b,...c,...d)
    tint.setHex(ink)
    for(const k of [alpha,alpha,top,top])colors.push(tint.r,tint.g,tint.b,k)
    indices.push(n,n+1,n+2,n,n+2,n+3)
  }
  const cols=2*Math.ceil(half/.41)
  for(let i=0;i<cols;i++){
    const u=i*2/cols-1,v=(i+1)*2/cols-1
    const band=(a,b,color,alpha)=>quad(at(u,a),at(v,a),at(v,b),at(u,b),color,alpha)
    if(finish){
      for(let j=0;j<3;j++)band((j-1.5)*.4,(j-.5)*.4,(i+j)%2?0x0c1421:0xffffff,.96)
      band(-.71,-.6,lemon,1)
      band(.6,.71,lemon,1)
    }else{
      band(-.18,.18,lemon,.79)
      band(-.38,-.3,0xffffff,.86)
    }
  }
  for(const side of [-1,1]){
    const edge=(x,h,d=0)=>at(side*(1-x/half),d,h)
    // Narrow illuminated uprights with a translucent inner glow. The
    // horizontal fins remain legible as the camera passes the gate.
    for(const d of [-.08,.08]){
      quad(edge(.01,0,d),edge(.16,0,d),edge(.16,3.8,d),edge(.01,3.8,d),lemon,.94,.46)
      quad(edge(.16,0,d),edge(.44,0,d),edge(.44,3.8,d),edge(.16,3.8,d),lemon,.24,.02)
    }
    quad(edge(.01,0,-.08),edge(.01,0,.08),edge(.01,3.8,.08),edge(.01,3.8,-.08),lemon,.92,.44)
    const span=Math.min(.56,half*.22)
    for(const j of [0,1]){
      const base=.21+span*j
      for(const k of [-1,1]){
        quad(edge(base,2.4+k*.63),edge(base+.16,2.4+k*.63),
          edge(base+span+.16,2.4),edge(base+span,2.4),j?0xffffff:lemon,.88)
      }
    }
    for(const d of [-8,-5,-2]){
      if(aligned && !route.loop && (gate.s+dir*(d-1)<route.start||gate.s+dir*(d-1)>route.end))continue
      const r=side*Math.min(.57,1.28/half)
      for(let i=0;i<4;i++){
        const a=i/4,b=(i+1)/4
        quad(at(r*a,d-a),at(r*b,d-b),at(r*b,d-b+.32),at(r*a,d-a+.32),lemon,.9+d*.05)
      }
    }
  }
  const geometry=new T.BufferGeometry()
  geometry.setAttribute('position',new T.Float32BufferAttribute(positions,3))
  geometry.setAttribute('color',new T.Float32BufferAttribute(colors,4))
  geometry.setIndex(indices)
  return geometry
}

const angle=a=>Math.atan2(Math.sin(a),Math.cos(a))
const horizon=.16

// Predict the same point on the road throughout a network tick. Move by the
// predicted displacement first, then ease only the residual packet error.
// Smoothing the whole motion would put a fast car metres behind its collider.
function moveRival(r,p,dt){
  const prev=r.last
  const speed=clamp(Number(p.speed)||0,-35,105)
  const lateral=clamp(Number(p.lateral)||0,-50,50)
  const sin=Math.sin(p.yaw),cos=Math.cos(p.yaw)
  const vx=speed*sin+lateral*cos,vz=-speed*cos+lateral*sin
  const jumped=!prev||Math.hypot(p.x-prev.x,p.z-prev.z)>22||Math.abs(p.y-prev.y)>4
  const step=Math.min(dt,Math.max(0,horizon-r.age))
  r.age+=dt
  if(jumped||p.x!==prev.x||p.z!==prev.z||p.y!==prev.y||p.yaw!==prev.yaw||
      speed!==prev.speed||lateral!==prev.lateral||p.pitch!==prev.pitch||p.roll!==prev.roll){
    const age=clamp((Number(p.age)||0)*.001,0,10)
    const interval=clamp(r.age-age,.025,.5)
    if(jumped){
      r.pitch=r.turn=r.braking=r.spin=0
      r.yaw=p.yaw
    }else{
      const along=(p.x-prev.x)*sin-(p.z-prev.z)*cos
      if(Math.abs(along)>.15)r.pitch=clamp(Math.atan((p.y-prev.y)/along),-.22,.22)
      r.turn=clamp(angle(p.yaw-prev.yaw)/interval,-1.7,1.7)
      if(Math.abs(prev.speed)-Math.abs(speed)>2.6*interval)r.braking=.19
    }
    r.age=age
    r.last={x:p.x,y:p.y,z:p.z,yaw:p.yaw,speed,lateral,pitch:p.pitch,roll:p.roll}
  }
  const t=Math.min(horizon,r.age),gain=jumped?1:1-Math.exp(-dt*24)
  const pos=r.model.position,vy=clamp(p.vy??Math.tan(r.pitch)*speed,-24,24)
  pos.x+=vx*step
  pos.z+=vz*step
  pos.y+=vy*step
  pos.x+=(p.x+vx*t-pos.x)*gain
  pos.z+=(p.z+vz*t-pos.z)*gain
  pos.y+=(p.y+.018+vy*t-pos.y)*gain
  r.yaw+=r.turn*step
  r.yaw+=angle(p.yaw+r.turn*t-r.yaw)*gain
  // Cross ±π on the short arc and predict a tumbling rival between packets.
  function rotation(old,reported,rate=0) {
    const current=old+rate*step
    return current+angle(reported+rate*t-current)*gain
  }
  const pitch=rotation(r.model.rotation.x,p.pitch??r.pitch,p.pitchRate)
  const roll=rotation(r.model.rotation.z,p.roll??0,p.rollRate)
  r.model.rotation.set(pitch,-r.yaw,roll,'YXZ')
  if(r.solid){
    r.spin=(r.spin-speed*step/(.35*vehicleScale))%(2*Math.PI)
    const steer=p.steer??(Math.abs(speed)>1?clamp(Math.atan(2.73*r.turn/speed),-.53,.53):0)
    r.wheels.forEach((wheel,i)=>wheel.rotation.set(r.spin,i<2?-steer:0,0,'YXZ'))
    r.braking=p.brake ? .19 : Math.max(0,r.braking-dt)
    r.brake.color.setHex(r.braking?0xff3d21:0xee1328).multiplyScalar(r.braking?3:1)
  }
}

function removeRival(scene,r){
  scene.remove(r.model,r.label)
  r.label.material.map?.dispose()
  r.label.material.dispose()
  if(r.solid){
    r.paint.dispose()
    r.brake.dispose()
    r.plate?.map.dispose()
    r.plate?.dispose()
  }else r.model.material.dispose()
}

export function createRaceView(scene){
  const rivals=new Map()
  const gateMaterial=new T.MeshBasicMaterial({vertexColors:true,transparent:true,side:T.DoubleSide,
    depthWrite:false,fog:false,polygonOffset:true,polygonOffsetFactor:-4,polygonOffsetUnits:-8})
  let gateMesh,gateKey,template,time=0
  return (state,dt=0)=>{
    const gate=state?.gate,car=state?.car,solid=!!state?.collisions
    time+=dt
    const key=finite(gate)?[gate.s,gate.x,gate.y,gate.z,gate.yaw,gate.width,gate.reverse,state.last].join('/'):''
    if(key!==gateKey){
      if(gateMesh){
        scene.remove(gateMesh)
        gateMesh.geometry.dispose()
        gateMesh=null
      }
      gateKey=key
      if(key){
        gateMesh=new T.Mesh(checkpoint(gate,state.last),gateMaterial)
        gateMesh.renderOrder=5
        scene.add(gateMesh)
      }
    }
    if(gateMesh)gateMaterial.opacity=.94+.06*Math.sin(time*4)
    for(const r of rivals.values())r.present=false
    for(const {id,name,pose:p} of state?.players??[]){
      if(!finite(p))continue
      let r=rivals.get(id)
      if(!r||r.solid!==solid){
        if(r)removeRival(scene,r)
        template??=carTemplate()
        let hash=0
        for(const c of String(id))hash=(hash*31+c.charCodeAt(0))>>>0
        let color=r?.color??palette[hash%palette.length]
        // Avoid assigning the same livery twice when two IDs hash alike.
        const used=new Set(Array.from(rivals.values(),v=>v.color))
        if(!r&&used.has(color))color=palette.find(c=>!used.has(c))??color
        const vehicle=solid?solidCar(template,color,100+hash%892):{model:new T.Mesh(template.body,hologram(color))}
        const {model}=vehicle
        const label=new T.Sprite(new T.SpriteMaterial({transparent:true,depthWrite:false,fog:false}))
        // Keep the road paint below translucent opponents, even at the finish.
        if(!solid)model.renderOrder=6
        label.renderOrder=7
        scene.add(model,label)
        r={...vehicle,solid,color,label,age:0}
        label.onBeforeRender=(_renderer,_scene,camera)=>{
          label.material.opacity=r.nameOpacity*fade((camera.position.distanceTo(label.position)-2)/2)
        }
        rivals.set(id,r)
      }
      r.present=true
      const {model,label}=r
      const text=String(name||'Pilote').slice(0,22)
      if(text!==r.name){
        label.material.map?.dispose()
        label.material.map=badge(text,r.color)
        label.material.needsUpdate=true
        r.name=text
      }
      moveRival(r,p,dt)
      const pos=model.position
      const distance=car?Math.hypot(car.x-pos.x,car.z-pos.z,car.y-pos.y):20
      let opacity=fade((480-distance)/140)
      if(solid){
        // Hide coincident spawns, but keep a door-to-door opponent visible.
        if(car&&distance<4){
          const dx=pos.x-car.x,dz=pos.z-car.z
          const sin=Math.sin(car.yaw??p.yaw),cos=Math.cos(car.yaw??p.yaw)
          if(Math.abs(dx*cos+dz*sin)<1.55*playerHalfWidth&&
             Math.abs(dx*sin-dz*cos)<1.55*playerHalfLength&&Math.abs(pos.y-car.y)<1.2)opacity=0
        }
      }else{
        opacity*=fade((distance-3.1)/3.2)
        model.material.uniforms.opacity.value=opacity
        model.material.uniforms.time.value=time
      }
      model.visible=opacity>0
      label.visible=model.visible&&distance<125
      r.nameOpacity=opacity*fade((125-distance)/35)
      const scale=clamp(distance*.021,.43,2)
      label.scale.set(scale*4.27,scale,1)
      label.position.set(pos.x,pos.y+1.66+scale*.67,pos.z)
    }
    for(const [id,r] of rivals)if(!r.present){
      removeRival(scene,r)
      rivals.delete(id)
    }
  }
}
