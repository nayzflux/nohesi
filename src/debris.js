import * as T from 'three'
import { groundAt } from './ground.js'
import { wreckage, wreckageLimit } from './wreckage.js'
import { inventoryVariant } from './inventory.js'
import { sharedCanopy } from './map-mesh.js'

// Width, depth, thickness when at rest, colour and release height.
const zinc=0x9ba3a5, dark=0x343b40, wood=0x99683c
const post=[.086,1.9,.086,zinc,1.1]
const board=[.58,.65,.055,0xe6e5df,2.4]
const slat=[.12,1.55,.05,wood,.52]
const leg=[.06,.53,.06,dark,.31]
const bark=[.055,.46,.046,0x96673b,.6]
const chips=[bark,bark,bark,[.18,.25,.07,0x6d913d,1.9],[.16,.33,.06,0x91aa52,2.1]]
const fragments={
  tree:chips,wood:chips,
  fire_hydrant:[[.22,.58,.22,0xb32c27,.4],[.26,.24,.1,0xd04131,.86],[.16,.11,.14,dark,.51],[.16,.11,.14,dark,.51]],
  guard:[[.14,.39,.09,zinc,.88],[.16,.52,.08,0x75818c,.72],[.14,.61,.16,dark,.49],leg],
  bench:[slat,slat,slat,[.12,.71,.05,wood,.7],leg,leg],
  waste_basket:[[.36,.51,.28,0x44633a,.31],[.41,.4,.06,dark,.89],leg],
  bicycle_parking:[leg,leg,leg,leg,[.08,1.28,.08,dark,.65]],
  street_lamp:[[.19,.25,.13,dark,.25],[.13,.37,.09,zinc,.42],[.25,.31,.06,0xc0c9cd,5.5]],
  traffic_signals:[[.12,.34,.08,zinc,.25],[.14,.22,.11,dark,2.65],[.13,.14,.08,0xb72620,2.94],leg],
  bollard:[[.13,.89,.13,dark,.49],[.14,.11,.14,0xf5ebca,.9]],
  subway_entrance:[post,[.56,.56,.56,0xbe1c23,2.8]],
  stop:[post,[.69,.69,.055,0xb81720,2.6]],
  give_way:[post,board],sign:[post,board]
}

// Keep the material on the event, not the current tile: a flashback can
// revisit a bench after it has left the streaming window.
const eventParts=new WeakMap()
function shards(hit) {
  if(eventParts.has(hit))return eventParts.get(hit)
  const code=inventoryVariant(hit)
  let parts=fragments[hit.kind]??fragments.sign
  if(code && code<20) {
    const material=code%10
    const stone=material===2 || material===4
    const tint=stone?(material===4?0xc1ac8e:0xa7a49a):material===3?0x566367:wood
    if(stone)parts=[[.4,.62,.12,tint,.4],[.38,.49,.13,tint,.4],[.39,.45,.11,tint,.4],[.32,.39,.14,tint,.2]]
    else parts=parts.map(([w,d,h,color,y])=>[w,d,h,color===wood?tint:color,y])
    if(code>=11)parts=parts.filter(p=>p[4]<.7)
  } else if(code>=21) {
    const tint=code===21||code===23?0x88aa80:0x494e51
    parts=[[.36,.51,.28,tint,.53],[.41,.4,.06,dark,.89],leg]
    if(code===23||code===24)parts=parts.concat(parts)
  }
  eventParts.set(hit,parts)
  return parts
}

// Bounded, shared instance pool. Position, bounce and spin are pure functions
// of the collision and the game clock so rewinding also reverses the debris.
export function debris(scene) {
  const capacity=96
  const mesh=new T.InstancedMesh(new T.BoxGeometry(),new T.MeshLambertMaterial(),capacity)
  mesh.frustumCulled=false
  mesh.visible=false
  mesh.castShadow=true
  scene.add(mesh)
  const part=new T.Object3D(), tint=new T.Color()
  let trunks, crowns, metal, spray
  let trees, steel
  function pool(geometry,material,count) {
    const m=new T.InstancedMesh(geometry,material,count)
    // Bounds are recomputed when a new part settles, not each frame on
    // the opposite bank of the river.
    m.castShadow=true
    scene.add(m)
    return m
  }
  function update(m,n) {
    if(!m)return
    m.visible=n>0
    m.count=n
    if(!n)return
    m.instanceMatrix.needsUpdate=true
    if(m.instanceColor)m.instanceColor.needsUpdate=true
    m.computeBoundingSphere()
  }

  // Finite water pulse. Ballistic particles are reconstructed from the
  // shared clock, with no simulation state, timers or extra network events.
  const drops=24
  function burst(hit,age,count) {
    if(!spray) {
      spray=pool(new T.IcosahedronGeometry(.5),new T.MeshBasicMaterial({
        color:0xbfe9fc,transparent:true,opacity:.76,depthWrite:false
      }),16*drops)
      spray.castShadow=false
    }
    for(let i=0;i<drops;i++) {
      const period=1.18+.16*Math.cos(i)
      const phase=i*period/drops
      if(age<phase)continue
      const t=(age-phase)%period
      const pressure=Math.min(1,(6-age+t)*.62)
      if(pressure<=0)continue
      const a=i*2.399+hit.yaw
      const u=(.34+.67*(i%4)/3)*pressure
      const vy=4.905*period*pressure
      const height=t*(vy-4.905*t)
      if(height<.015)continue
      const width=.084+.04*Math.cos(i)*pressure
      part.position.set(hit.x+u*t*Math.sin(a),hit.y+.025+height,hit.z+u*t*Math.cos(a))
      part.rotation.set(Math.atan2(u,vy-9.81*t),a,0,'YXZ')
      part.scale.set(width,.12+.033*Math.abs(vy-9.81*t),width)
      part.updateMatrix()
      spray.setMatrixAt(count++,part.matrix)
    }
    return count
  }

  // Local Y runs along the shaft. Once the fall ends, the renderer and
  // both collision tests use exactly the same inclined centreline.
  function fall(p,age) {
    const {hit,length}=p
    const t=Math.min(1,age/p.duration)
    let {ax,ay,az,dx,dz}=p, tilt=p.tilt*(.16*t+.84*t*t)
    if(hit.kind==='guard') {
      const u=(1-t)**2
      dx=dx*(1-u)+Math.sin(hit.yaw)*u
      dz=dz*(1-u)-Math.cos(hit.yaw)*u
      const norm=Math.hypot(dx,dz)
      dx/=norm
      dz/=norm
      ax+=(hit.x-Math.sin(hit.yaw)*length*.5-ax)*u
      az+=(hit.z+Math.cos(hit.yaw)*length*.5-az)*u
      ay+=(hit.y+.68-ay)*u + .52*4*t*(1-t)
      tilt=p.tilt*(1-u)+Math.PI*.5*u
    }
    const yaw=Math.atan2(dx,dz), sin=Math.sin(tilt), cos=Math.cos(tilt)
    function piece(m,k,along,side,w,h,d,offset=0) {
      const reach=sin*along+cos*offset
      part.position.set(ax+dx*reach+dz*side,ay+cos*along-sin*offset,az+dz*reach-dx*side)
      part.rotation.set(tilt,yaw,0,'YXZ')
      part.scale.set(w,h,d)
      part.updateMatrix()
      m.setMatrixAt(k,part.matrix)
    }
    if(hit.tree) {
      if(!trunks) {
        const {geometry,material}=sharedCanopy()
        trunks=pool(new T.CylinderGeometry(.31,.5,1,9),new T.MeshLambertMaterial({color:0x645343}),wreckageLimit)
        crowns=pool(geometry,material,wreckageLimit*3)
      }
      const {h,diameter,thick,tint:leaves}=hit.tree
      piece(trunks,trees,length/2,0,thick,length,thick)
      for(let i=-1;i<=1;i++) {
        const k=trees*3+1+i, size=diameter*(i?.58:.79)
        piece(crowns,k,h*(i?.59:.75),i*diameter*.22,size,h*(i?.36:.5),size)
        crowns.setColorAt(k,tint.setHex(leaves))
      }
      trees++
      return
    }
    metal??=pool(mesh.geometry,mesh.material,wreckageLimit*6)
    function box(along,side,w,h,d,color,offset=0) {
      piece(metal,steel,along,side,w,h,d,offset)
      metal.setColorAt(steel++,tint.setHex(color))
    }
    if(hit.kind==='guard') {
      box(length/2,0,.32,length,.12,0x7d888e)
      for(const side of [-.115,.115])box(length/2,side,.084,length,.1,0xb9c3c6,-.085)
      if(length>.48)box(length/2,0,.71,.13,.12,0x756f68,.096)
    } else {
      box(length/2,0,.145,length,.145,0x57616a)
      box(.29,0,.22,.58,.22,dark)
      if(hit.kind==='street_lamp') {
        box(length-.11,.47,1.05,.10,.12,zinc)
        box(length-.11,1.09,.84,.38,.20,dark)
        box(length-.11,1.09,.70,.26,.04,0xaab4ae,-.11)
      } else {
        box(length-.49,0,.38,1.04,.32,0x1e2529)
        for(let i=0;i<3;i++)box(length-.17-i*.32,0,.2,.2,.06,[0x441d1c,0x42351f,0x1c342d][i],-.18)
      }
    }
  }

  let latest, hits=[], parts=[], resting=false, settled=false, lastTime=0
  return (broken,time)=>{
    if(broken!==latest) {
      latest=broken
      hits=broken ? [...broken.values()].slice(-16) : []
      parts=wreckage(broken)
      resting=settled=false
    }
    if(resting && time>=lastTime)return
    if(!settled || time<lastTime) {
      settled=true
      trees=steel=0
      for(const p of parts) {
        const age=time-p.hit.time
        if(age<p.duration)settled=false
        if(age>=0)fall(p,age)
      }
      update(trunks,trees)
      update(crowns,trees*3)
      update(metal,steel)
    }
    resting=settled
    lastTime=time
    let n=0,droplets=0
    for (const hit of hits) {
      const age=time-hit.time
      if(age>=7)continue
      resting=false
      if(age<0)continue
      const speed=Math.hypot(hit.vx,hit.vz)||1
      const energy=Math.min(1,speed/24)
      if(hit.kind==='fire_hydrant')droplets=burst(hit,age,droplets)
      const parts=shards(hit)
      for(let i=0;i<parts.length;i++){
        const [w,d,h,color,y]=parts[i]
        const angle=i*2.4+hit.yaw
        const range=(1+energy*4)*(.66+.26*Math.cos(i))
        const travel=range*(1-Math.exp(-age*2.6))
        const x=hit.x+travel*(hit.vx/speed+.48*Math.cos(angle))
        const z=hit.z+travel*(hit.vz/speed+.48*Math.sin(angle))
        const level=groundAt(x,z,hit.y,.72,1.3).y
        const base=Math.max(hit.y-2,Math.min(hit.y+1,level))
        const up=.55+energy*(1.9+Math.sin(angle))
        const fall=(up+Math.sqrt(up*up+19.62*y))/9.81
        const t=Math.max(0,age-fall)
        const height=age<fall ? y+up*age-4.905*age*age : Math.max(0,t*(1.8-4.905*t))
        const spin=Math.min(1,age/fall)
        const fade=Math.min(1,7-age)
        part.position.set(x,base+h*.5+height,z)
        part.rotation.set((1-spin)*(Math.PI/2+i*Math.PI),angle+.7*spin,0,'YXZ')
        part.scale.set(w*fade,h*fade,d*fade)
        part.updateMatrix()
        mesh.setMatrixAt(n,part.matrix)
        mesh.setColorAt(n++,tint.setHex(color))
      }
    }
    update(spray,droplets)
    mesh.visible=n>0
    mesh.count=n
    if(n) {
      mesh.instanceMatrix.needsUpdate=true
      mesh.instanceColor.needsUpdate=true
    }
  }
}
