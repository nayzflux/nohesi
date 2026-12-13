import * as T from 'three'
import { terrain } from './terrain.js'
import { size } from './lyon.js'
import { clamp } from './physics.js'

// Test the actual shoreline rings in decimetres, including islands. Match
// the interpolated plane used by bank() in terrain.js, not the DEM beneath.
export function waterHeight(x,z) {
  const tile=terrain(x,z)
  if(!tile)return
  tile.rivers??=tile.areas.filter(area=>area[0]==='water')
  const X=x*10,Z=z*10
  for(const [,rings,start,end=start] of tile.rivers){
    let wet=false
    for(const r of rings)for(let i=0,j=r.length-2;i<r.length;j=i,i+=2){
      const a=r[i+1],b=r[j+1]
      if((a>Z)!==(b>Z) && X<r[i]+(Z-a)*(r[j]-r[i])/(b-a))wet=!wet
    }
    if(wet)return (start+(end-start)*(z-tile.z0)/size)/10
  }
}

export const immersionTime=2.6

// Entry data stays immutable: flashback may still hold a reference to it.
export function plunge(game,y) {
  const {car}=game
  const c=Math.cos(car.yaw),s=Math.sin(car.yaw)
  const vx=s*car.speed+c*car.lateral, vz=-c*car.speed+s*car.lateral
  const energy=clamp(.19+Math.hypot(vx,vz)/80-Math.min(0,car.vy)/18,.2,1)
  game.splash={x:car.x,y,z:car.z,vx,vz,energy,yaw:car.yaw,time:game.elapsed,
    bodyY:car.y,vy:car.vy,grade:car.grade??0,bank:car.bank??0,
    roll:car.roll??0,pitch:car.pitch??0,spin:clamp(car.yawRate,-1,1)}
  game.impact=null
  game.horn=false
  game.lastPass=null
  game.score.flash=immersionTime
  game.score.message='À l’eau !'
  Object.assign(car,{air:false,grounded:0,contact:0,braking:false,brakePressure:0,throttle:0,rumble:0,ax:0,ay:0})
  for(const w of car.wheels)w.load=w.scrub=0
}

export function sink(game,dt) {
  const {car,splash:p}=game
  const age=game.elapsed-p.time
  if(age>=immersionTime)return true
  game.score.flash=immersionTime-age
  // Integrate the loss of forward speed over the tick. A narrow basin can
  // stop the drift before drag alone would have stopped the car.
  const drag=4.8+p.energy*1.7
  const decay=Math.exp(-drag*age)
  const travel=(1-decay)/drag
  const x=p.x+p.vx*travel,z=p.z+p.vz*travel
  const afloat=waterHeight(x,z)!==undefined
  if(afloat){car.x=x;car.z=z}
  const c=Math.cos(car.yaw),s=Math.sin(car.yaw)
  car.speed=afloat?(s*p.vx-c*p.vz)*decay:0
  car.lateral=afloat?(c*p.vx+s*p.vz)*decay:0
  car.yawRate=p.spin*decay
  car.yaw=p.yaw+p.spin*travel
  // Initial dip, a damped rebound, then the nose slowly disappears.
  const dip=(.28+.18*p.energy)*(1-Math.exp(-4.2*age)*Math.cos(8*age))
  const surface=p.y+.04-dip-.39*age-.19*age*age
  // The first tyre to touch can be well below the chassis. Enter with the
  // actual vertical speed, blending into buoyancy faster for harder impacts.
  const t=clamp(1-age/(.1-.055*p.energy),0,1)
  const y=surface+(p.bodyY+p.vy*age-surface)*t*t*(3-2*t)
  car.vy=(y-car.y)/dt
  car.y=y
  const pitch=-.19*(1-decay)+.09*Math.sin(8*age)*Math.exp(-2*age)
  const roll=.12*Math.sin(4*age)*Math.exp(-age)
  car.grade=p.grade*decay+pitch
  car.bank=p.bank*decay+roll
  car.pitch=p.pitch*decay+pitch
  car.roll=p.roll*decay+roll
  car.rpm*=Math.exp(-dt*5)
  for(const w of car.wheels){
    w.omega*=Math.exp(-dt*8)
    w.angle+=w.omega*dt
  }
  return false
}

// Two sheets of spray break into drops. Each particle has a deterministic
// launch time and follows a ballistic arc, including when rewinding.
export function spray(scene) {
  const group=new T.Group()
  group.visible=false
  scene.add(group)
  const count=390
  const drops=new T.InstancedMesh(new T.IcosahedronGeometry(1,0),
    new T.MeshLambertMaterial({transparent:true,opacity:.74,depthWrite:false}),count)
  drops.frustumCulled=false
  group.add(drops)
  const dummy=new T.Object3D(), tint=new T.Color()
  const seeds=Array.from({length:count},(_,i)=>{
    const a=2.399963*i
    const angle=Math.sin(a)
    const side=i%2?-1:1
    const height=.55+.45*Math.sin(i*37.1)
    return {side,angle,height,delay:.13*(1+Math.cos(i*17)),width:.43+.31*Math.cos(a*3),
      size:.012+.053*Math.pow(.5+.5*Math.sin(i*123),3)}
  })
  // Faceted curved sheets rise on both sides of the hull. A pale ragged
  // lip catches the sun, then collapses while the fine droplets continue.
  const divisions=36, levels=4
  const vertices=new T.BufferAttribute(new Float32Array(2*(divisions+1)*levels*3),3)
  const colors=[],index=[]
  for(let side=0;side<2;side++)for(let j=0;j<=divisions;j++)for(let k=0;k<levels;k++){
    const n=(side*(divisions+1)+j)*levels+k
    const c=tint.setHex([0x559cac,0x82c4d2,0xb4e3ed,0xf7ffff][k])
    colors.push(c.r,c.g,c.b)
    if(j&&k)index.push(n-levels-1,n-1,n,n,n-levels,n-levels-1)
  }
  const geometry=new T.BufferGeometry()
  geometry.setAttribute('position',vertices)
  geometry.setAttribute('color',new T.Float32BufferAttribute(colors,3))
  geometry.setIndex(index)
  const sheets=new T.Mesh(geometry,new T.MeshLambertMaterial({
    side:T.DoubleSide,flatShading:true,transparent:true,depthWrite:false,vertexColors:true
  }))
  sheets.frustumCulled=false
  group.add(sheets)
  const foam=new T.InstancedMesh(new T.IcosahedronGeometry(1,0),
    new T.MeshBasicMaterial({color:0xc2ecf6,transparent:true,opacity:.45,depthWrite:false}),108)
  foam.frustumCulled=false
  group.add(foam)
  const waves=Array.from({length:3},()=>{
    const ring=new T.Mesh(new T.RingGeometry(.976,1,112),
      new T.MeshBasicMaterial({transparent:true,depthWrite:false,color:0xe1fcff,side:T.DoubleSide}))
    const pos=ring.geometry.attributes.position
    for(let i=0;i<pos.count;i++){
      const theta=Math.atan2(pos.getY(i),pos.getX(i))
      const r=1+.016*Math.sin(7*theta)+.01*Math.cos(21*theta)+.008*Math.sin(42*theta)
      pos.setXY(i,pos.getX(i)*r,pos.getY(i)*r)
    }
    ring.rotation.x=-Math.PI/2
    group.add(ring)
    return ring
  })
  let latest
  return (game,light)=>{
    const p=game.splash
    group.visible=!!p
    if(!p)return
    const age=game.elapsed-p.time
    const speed=Math.hypot(p.vx,p.vz)
    group.rotation.y=speed>1?Math.atan2(-p.vx,-p.vz):-p.yaw
    group.position.set(p.x,p.y+.03,p.z)
    const size=.6+p.energy*.55
    const daylight=.35+.65*light.day
    sheets.visible=age<.89
    if(sheets.visible){
      sheets.material.opacity=.85*(1-age/.89)
      let n=0
      for(const side of [-1,1])for(let i=0;i<=divisions;i++){
        const f=i/divisions
        const wave=clamp((age-.12*f)/.76,0,1)
        const peak=Math.sin(Math.PI*wave)*Math.pow(Math.sin(Math.PI*f),.55)
        const crest=peak*size*(1.9+.36*Math.sin(39*f)+.32*Math.sin(i*19+side))
        const along=4*f-1.6-speed*(1-Math.exp(-4*age))*.13
        for(let k=0;k<levels;k++){
          const u=[0,.58,.88,1][k]
          const x=.64+size*(.84*wave+u*u*1.25*peak)+.1*Math.sin(i*3)*u
          vertices.setXYZ(n++,side*x,.012+crest*u,along+u*(f-.5))
        }
      }
      vertices.needsUpdate=true
    }
    for(let i=0;i<waves.length;i++){
      const t=age-i*.21
      const ring=waves[i]
      ring.visible=t>=0
      if(!ring.visible)continue
      const radius=.8+size*(3.25*t-.43*t*t)
      ring.scale.set(radius,radius*1.2+.65,1)
      ring.position.z=-speed*(.05+.03*i)*(1-Math.exp(-5*t))
      ring.material.opacity=daylight*(1-age/immersionTime)*(.33-.04*i)
    }
    if(latest!==p){
      latest=p
      for(let i=0;i<count;i++)drops.setColorAt(i,tint.setHex([0xe5faff,0xb4dee7,0xb6dde5,0xf6ffff,0xc3ebee][i%5]))
      drops.instanceColor.needsUpdate=true
    }
    let n=0
    for(const a of seeds){
      const t=age-a.delay
      if(t<0)continue
      const vy=(1.8+a.height*5.7)*size
      const y=.08+vy*t-4.905*t*t
      if(y<=0)continue
      const vx=a.side*(1.1+a.width*4)*size
      const vz=(a.angle*2.7-speed*.13)*size
      const z=1.6*a.angle-speed*(1-Math.exp(-5*a.delay))*.16+vz*t
      dummy.position.set(a.side*(.68+a.width*.28)+vx*t,y,z)
      dummy.rotation.set(Math.atan2(vz,Math.hypot(vy-9.81*t,vx)),0,-Math.atan2(vx,vy-9.81*t),'ZXY')
      const r=a.size*size*Math.min(1,y*9)*Math.max(.27,1.28-t)
      dummy.scale.set(r,r*(1.2+Math.abs(vy-9.81*t)*.38),r)
      dummy.updateMatrix()
      drops.setMatrixAt(n++,dummy.matrix)
    }
    drops.count=n
    drops.visible=n>0
    if(n)drops.instanceMatrix.needsUpdate=true
    // Bubbles and disturbed foam where the roof vanishes.
    const wake=Math.hypot(game.car.x-p.x,game.car.z-p.z)
    foam.material.opacity=daylight*Math.min(.55,age*3,(immersionTime-age)*.7)
    for(let i=0;i<foam.count;i++){
      const theta=2.4*i,r=(age*.57+i%12/12)*size
      const d=(.065+.055*Math.sin(i*1.6-age*6))*size
      dummy.position.set(Math.sin(theta)*r,.015,Math.cos(theta)*r*1.5-wake)
      dummy.rotation.set(0,theta+age,0)
      dummy.scale.set(d,.01,d*1.9)
      dummy.updateMatrix()
      foam.setMatrixAt(i,dummy.matrix)
    }
    foam.instanceMatrix.needsUpdate=true
  }
}
