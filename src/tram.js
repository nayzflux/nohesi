import { unpack } from './lyon.js'
import rails from './map/tram.js'
import { ground } from './terrain.js'
import { batch } from './map-mesh.js'
import { nearest,road,laneOffset,laneCount } from './road.js'

export let liveVehicles=[]
let stamp=-Infinity
async function poll() {
  const status=document.getElementById('liveTransit')
  status.hidden=false
  status.textContent='TCL · connexion'
  try {
    const response=await fetch('/tcl.json',{headers:{'X-Rhone':'1'}})
    if(!response.ok)throw Error()
    const {vehicles}=await response.json()
    const old=new Map(liveVehicles.map(v=>[v.id,v]))
    liveVehicles=vehicles.map(v=>{
      const prev=old.get(v.id)
      const smooth=prev && Math.hypot(prev.x-v.x,prev.z-v.z)<220
      return {...v,fromX:smooth?prev.x:v.x,fromZ:smooth?prev.z:v.z}
    })
    stamp=performance.now()
    status.textContent='TCL · direct · '+vehicles.length+' véhicules'
  } catch {
    liveVehicles=[]
    status.textContent='TCL indisponible · simulation'
  } finally {
    setTimeout(poll,16000)
  }
}

// Long continuous OSM tram sections. Timings are illustrative, independent
// of TCL schedules, with no simulation outside the local street scene.
const sections=unpack(rails).map((flat,i)=>{
  const points=[]
  let length=0
  for(let j=0;j<flat.length;j+=2){
    const x=flat[j]/10,z=flat[j+1]/10
    if(j)length+=Math.hypot(x-points.at(-1).x,z-points.at(-1).z)
    points.push({x,z,s:length})
  }
  return {points,length,phase:i*117.3}
})
function sample(track,s){
  const i=track.points.findIndex(p=>p.s>=s)
  const a=track.points[i-1],b=track.points[i]
  const t=(s-a.s)/(b.s-a.s)
  return {x:a.x+(b.x-a.x)*t,z:a.z+(b.z-a.z)*t}
}
function unit(){
  const {prop,finish}=batch()
  prop(0,1.52,0,2.38,2.78,8.6,0xe9e9de)
  prop(0,1.96,0,2.41,1.42,8.64,0x263645)
  prop(0,1.13,0,2.42,.19,8.66,0xe33833)
  prop(0,3.01,0,2.05,.26,7.8,0x758594)
  for(const s of [-1,1]){
    for(const z of [-3.6,-1.2,1.2,3.6])prop(s*1.22,1.98,z,.05,1.56,.14,0x596573)
    prop(s*1.22,1.45,0,.045,2.48,1.8,0x364452)
    prop(s*1.25,1.45,0,.04,2.48,.06,0xb7c1c2)
    prop(s*.83,.81,-4.33,.4,.18,.09,0xffedb5)
  }
  prop(0,1.51,4.52,2.19,2.6,.6,0x535761)
  return finish()
}
function bus() {
  const {prop,finish}=batch()
  prop(0,1.52,0,2.4,2.56,11.3,0xf2eee6)
  prop(0,1.96,0,2.43,1.4,11.36,0x263645)
  prop(0,.82,0,2.44,.45,11.4,0xc82f3d)
  prop(0,2.96,0,2.24,.39,6.6,0xc0c6c7)
  for(const s of [-1,1]){
    for(let i=-4;i<=4;i+=2)prop(s*1.22,1.94,i,.08,1.48,.08,0x48515b)
    for(const z of [-3.35,3.35])prop(s*1.15,.45,z,.26,.92,.92,0x20232b,0,'drum',0,Math.PI/2)
    prop(s*.91,.72,-5.72,.4,.18,.1,0xffe6a3)
  }
  return finish()
}
export function trams(scene){
  const cars=[]
  const buses=[]
  if(location.origin==='http://127.0.0.1:4178' && new URLSearchParams(location.search).has('tcl'))poll()
  return (camera,time)=>{
    let index=0
    let b=0
    const t=Math.min(1,(performance.now()-stamp)/15000)
    for(const v of liveVehicles){
      const x=v.fromX+(v.x-v.fromX)*t,z=v.fromZ+(v.z-v.fromZ)*t
      if(Math.hypot(camera.position.x-x,camera.position.z-z)>350)continue
      const yaw=v.bearing*Math.PI/180
      const q=nearest(x,z,-1,16,-1,undefined,s=>!s.tunnel && Math.abs(Math.cos(s.yaw-yaw))>.78)
      const direction=q && Math.cos(q.yaw-yaw)<0?-1:1
      const pose=q&&!v.tram?road(q.s,laneOffset(q.s,laneCount(q.s)-1,direction)):null
      const h=pose?.y??ground(x,z)
      const angle=pose?pose.yaw+(direction<0?Math.PI:0):yaw
      for(let j=0;j<(v.tram?3:1);j++){
        const group=v.tram?cars:buses
        const i=v.tram?index++:b++
        if(!group[i]){
          group[i]=v.tram?unit():bus()
          scene.add(group[i])
        }
        const obj=group[i]
        obj.visible=true
        obj.position.set((pose?.x??x)-Math.sin(angle)*j*9.16,h+.06,(pose?.z??z)+Math.cos(angle)*j*9.16)
        obj.rotation.set(Math.atan((pose?.grade??0)*direction),-angle,0,'YXZ')
      }
    }
    for(;b<buses.length;b++)buses[b].visible=false
    for(const line of liveVehicles.length?[]:sections){
      const distance=(time*8+line.phase)%(line.length+150)
      if(distance<29||distance>line.length-4) continue
      const center=sample(line,distance)
      if(Math.hypot(camera.position.x-center.x,camera.position.z-center.z)>330)continue
      for(let j=0;j<3;j++){
        const s=distance-9.16*j
        const a=sample(line,s-3),b=sample(line,s+3)
        if(!cars[index]){
          cars[index]=unit()
          scene.add(cars[index])
        }
        const obj=cars[index++]
        obj.visible=true
        const h=ground(a.x,a.z),k=ground(b.x,b.z)
        obj.position.set((a.x+b.x)/2,(h+k)/2+.12,(a.z+b.z)/2)
        obj.rotation.set(Math.atan((k-h)/6),-Math.atan2(b.x-a.x,a.z-b.z),0,'YXZ')
      }
    }
    for(;index<cars.length;index++)cars[index].visible=false
  }
}
