import * as T from 'three'
import { groundAt } from './ground.js'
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
  guard:[[.17,1.9,.09,zinc,.88],[.19,1.4,.08,0x75818c,.72],[.14,.91,.16,dark,.49],leg],
  bench:[slat,slat,slat,[.12,.71,.05,wood,.7],leg,leg],
  waste_basket:[[.36,.51,.28,0x44633a,.31],[.41,.4,.06,dark,.89],leg],
  bicycle_parking:[leg,leg,leg,leg,[.08,1.28,.08,dark,.65]],
  street_lamp:[[.19,3.8,.19,dark,2],[.13,1.9,.13,zinc,4.7],[.45,.85,.21,dark,5.5]],
  traffic_signals:[post,[.34,.83,.26,dark,2.65],[.13,.14,.08,0xb72620,2.94],leg],
  bollard:[[.13,.89,.13,dark,.49],[.14,.11,.14,0xf5ebca,.9]],
  subway_entrance:[post,[.56,.56,.56,0xbe1c23,2.8]],
  stop:[post,[.69,.69,.055,0xb81720,2.6]],
  give_way:[post,board],sign:[post,board]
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
  let trunks, crowns
  function fall(hit,age,index) {
    if(!trunks){
      const {geometry,material}=sharedCanopy()
      trunks=new T.InstancedMesh(new T.CylinderGeometry(.31,.5,1,9),new T.MeshLambertMaterial({color:0x645343}),16)
      crowns=new T.InstancedMesh(geometry,material,48)
      for(const m of [trunks,crowns]){
        m.frustumCulled=false
        m.castShadow=true
        scene.add(m)
      }
    }
    const {h,diameter,thick,tint:leaves}=hit.tree
    const yaw=Math.atan2(hit.vx,hit.vz), dx=Math.sin(yaw), dz=Math.cos(yaw)
    const t=Math.min(1,age/(.56+Math.sqrt(h)*.135))
    const end=h*.73
    const ground=groundAt(hit.x+dx*end,hit.z+dz*end,hit.y,1.8,2).y
    const stop=Math.acos(Math.min(.75,Math.max(-.17,(ground-hit.y+diameter*.27)/end)))
    const tilt=stop*(.16*t+.84*t*t)
    const fade=Math.min(1,7-age)
    function piece(mesh,k,length,offset,w,height,d){
      const along=Math.sin(tilt)*length
      part.position.set(hit.x+dx*along+dz*offset,hit.y+.18+Math.cos(tilt)*length,hit.z+dz*along-dx*offset)
      part.rotation.set(tilt,yaw,0,'YXZ')
      part.scale.set(w*fade,height*fade,d*fade)
      part.updateMatrix()
      mesh.setMatrixAt(k,part.matrix)
    }
    piece(trunks,index,h*.325,0,thick,h*.65,thick)
    for(let i=-1;i<=1;i++){
      const k=index*3+1+i, size=diameter*(i?.58:.79)
      piece(crowns,k,h*(i?.59:.75),i*diameter*.22,size,h*(i?.36:.5),size)
      crowns.setColorAt(k,tint.setHex(leaves))
    }
  }
  let latest, hits=[]
  return (broken,time)=>{
    if(broken!==latest) {
      latest=broken
      hits=broken ? [...broken.values()].slice(-16) : []
    }
    let n=0, trees=0
    for (const hit of hits) {
      const age=time-hit.time
      if(age<0 || age>7)continue
      if(hit.tree)fall(hit,age,trees++)
      const speed=Math.hypot(hit.vx,hit.vz)||1
      const energy=Math.min(1,speed/24)
      const parts=fragments[hit.kind]??fragments.sign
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
    if(trunks){
      trunks.count=trees
      crowns.count=trees*3
      trunks.visible=crowns.visible=trees>0
      if(trees){
        trunks.instanceMatrix.needsUpdate=crowns.instanceMatrix.needsUpdate=true
        crowns.instanceColor.needsUpdate=true
      }
    }
    mesh.visible=n>0
    mesh.count=n
    if(n) {
      mesh.instanceMatrix.needsUpdate=true
      mesh.instanceColor.needsUpdate=true
    }
  }
}
