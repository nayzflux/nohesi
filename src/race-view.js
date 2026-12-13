import * as T from 'three'
import { porsche } from './cars.js'
import { texture } from './graphics.js'
import { clamp, vehicleScale } from './physics.js'
import { axis, road, segmentAt, wrap } from './road.js'
import { frame, surfaceY } from './surface.js'

const lemon=0xd3ff39
const palette=[0x54ddff,0xfb73ac,0x88f8b9,0xc0a1ff,0xffac5b,0x79aaff]
const finite=p=>p&&[p.x,p.y,p.z,p.yaw].every(Number.isFinite)
const fade=t=>clamp(t,0,1)

// Build a paint, trim and running-light mask on the actual player model once.
// Opponents share a single geometry and each car takes just one draw call.
function ghostBody(){
  const {root}=porsche()
  root.scale.setScalar(vehicleScale)
  root.updateMatrixWorld(true)
  const pos=[],norm=[],skin=[]
  root.traverse(part=>{
    if(!part.isMesh || part.material.map)return
    const geo=part.geometry.index?part.geometry.toNonIndexed():part.geometry.clone()
    geo.applyMatrix4(part.matrixWorld)
    const c=part.material.color
    const panel=c.getHex()===0xffb400?1:part.material.isMeshBasicMaterial?2:
      .08+Math.min(.5,(c.r+c.g+c.b)*.6)
    const {position,normal}=geo.attributes
    for(let i=0;i<position.count;i++){
      pos.push(position.getX(i),position.getY(i),position.getZ(i))
      norm.push(normal.getX(i),normal.getY(i),normal.getZ(i))
      skin.push(panel)
    }
    geo.dispose()
  })
  const body=new T.BufferGeometry()
  body.setAttribute('position',new T.Float32BufferAttribute(pos,3))
  body.setAttribute('normal',new T.Float32BufferAttribute(norm,3))
  body.setAttribute('skin',new T.Float32BufferAttribute(skin,1))
  return body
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

export function createRaceView(scene){
  const rivals=new Map()
  const gateMaterial=new T.MeshBasicMaterial({vertexColors:true,transparent:true,side:T.DoubleSide,
    depthWrite:false,fog:false,polygonOffset:true,polygonOffsetFactor:-4,polygonOffsetUnits:-8})
  let gateMesh,gateKey,body,time=0
  return (state,dt=0)=>{
    const gate=state?.gate,car=state?.car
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
      if(!r){
        let hash=0
        for(const c of String(id))hash=(hash*31+c.charCodeAt(0))>>>0
        const color=palette[hash%palette.length]
        const model=new T.Mesh(body??=ghostBody(),hologram(color))
        const label=new T.Sprite(new T.SpriteMaterial({transparent:true,depthWrite:false,fog:false}))
        // Keep the road paint below translucent opponents, even at the finish.
        model.renderOrder=6
        label.renderOrder=7
        scene.add(model,label)
        r={color,model,label,age:0,yaw:p.yaw,pitch:0}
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
      const jumped=!r.last || Math.hypot(p.x-r.last.x,p.z-r.last.z)>22 || Math.abs(p.y-r.last.y)>4
      if(jumped||p.x!==r.last.x||p.z!==r.last.z||p.y!==r.last.y||p.yaw!==r.last.yaw){
        if(jumped){
          r.yaw=p.yaw
          r.pitch=0
        }else{
          const along=(p.x-r.last.x)*Math.sin(p.yaw)-(p.z-r.last.z)*Math.cos(p.yaw)
          if(Math.abs(along)>.15)r.pitch=clamp((p.y-r.last.y)/along,-.22,.22)
        }
        r.age=0
        r.last={x:p.x,y:p.y,z:p.z,yaw:p.yaw}
      }else r.age+=dt
      const gain=jumped?1:1-Math.exp(-dt*15)
      const drift=Math.min(.095,r.age)*clamp(Number(p.speed)||0,-35,105)
      const pos=model.position
      pos.x+=(p.x+drift*Math.sin(p.yaw)-pos.x)*gain
      pos.z+=(p.z-drift*Math.cos(p.yaw)-pos.z)*gain
      pos.y+=(p.y+.02-pos.y)*gain
      r.yaw+=Math.atan2(Math.sin(p.yaw-r.yaw),Math.cos(p.yaw-r.yaw))*gain
      const pitch=model.rotation.x+(r.pitch-model.rotation.x)*gain
      model.rotation.set(pitch,-r.yaw,0,'YXZ')
      const distance=car?Math.hypot(car.x-pos.x,car.z-pos.z,car.y-pos.y):20
      const opacity=fade((distance-3.1)/3.2)*fade((480-distance)/140)
      model.visible=opacity>0
      model.material.uniforms.opacity.value=opacity
      model.material.uniforms.time.value=time
      label.visible=model.visible&&distance<125
      r.nameOpacity=opacity*fade((125-distance)/35)
      const scale=clamp(distance*.021,.43,2)
      label.scale.set(scale*4.27,scale,1)
      label.position.set(pos.x,pos.y+1.66+scale*.67,pos.z)
    }
    for(const [id,r] of rivals)if(!r.present){
      scene.remove(r.model,r.label)
      r.label.material.map?.dispose()
      r.label.material.dispose()
      r.model.material.dispose()
      rivals.delete(id)
    }
  }
}
