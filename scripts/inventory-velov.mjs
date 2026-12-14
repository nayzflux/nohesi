// Offline layout and safety pass over real game surfaces, including other
// furniture near tile boundaries. Rerun after inventory-velov.py.
import { readFileSync,writeFileSync } from 'node:fs'
import { fixtures,inBuilding } from '../src/placement.js'
import { terrain,ground,walkHeight,inWater,streetBorders,evict } from '../src/terrain.js'
import { nearest,width } from '../src/road.js'
import { tileId,size } from '../src/lyon.js'
import { inventoryFits } from '../src/inventory.js'
import { stationPart,stationSlots } from '../src/inventory-velov.js'
import { blockedByFence } from '../src/enclosures.js'
import { volume,obstructs } from '../src/clearance.js'
import { crossesTrack,stationTracks,onPlatform } from '../src/stations.js'

const stations=JSON.parse(readFileSync('.geo/inventory/velov-input.json'))
const output={}, stats={kiosks:0,docks:0,bikes:0,measured:0,atSource:0}
const seen=[]
const key=s=>tileId(s.x,s.z)

function plan(station) {
  const {x,z,id,capacity,row,terminal}=station
  const tile=terrain(x,z)
  if(!tile)return
  const near=seen.slice(), tracks=stationTracks(tile)
  for(let i=Math.floor((x-13)/size);i<=Math.floor((x+13)/size);i++)
    for(let j=Math.floor((z-13)/size);j<=Math.floor((z+13)/size);j++) {
      const other=terrain(i*size,j*size)
      if(!other)continue
      streetBorders(other)
      for(const a of fixtures(other)) {
        if(a.kind==='velov')continue // allow a repeat build
        if(a.platform || Math.hypot(a.x-x,a.z-z)<14)near.push(a)
      }
    }
  const anchor=terminal??[x,z]
  const base=ground(x,z)
  const p=nearest(x,z,-1,22,-1,undefined,q=>!q.tunnel&&Math.abs(q.a.y-base)<2.7)
  const path=p?.yaw??0, side=p?.offset<0?-1:1
  const bearing=path+(side<0?Math.PI:0)
  const axis=row?.[2]??terminal?.[2]
  const preferred=axis===undefined?bearing:axis+(Math.cos(axis-bearing)<0?Math.PI:0)
  const neighbors=near.filter(a=>a.platform || Math.hypot(a.x-x,a.z-z)<14)

  function safe(point) {
    const {profile,axis}=point[7]
    const [w,h,d,a,b]=profile
    const y=walkHeight(a,b,base)
    if(!Number.isFinite(y)||Math.abs(y-base)>2.35||inWater(a,b))return false
    const radius=Math.max(w,d)/2
    for(const f of neighbors){
      if(f.platform) {
        if(onPlatform(f,a,b,radius+.12))return false
        continue
      }
      const reach=radius+(f.kind==='bicycle_parking'?1.27:f.radius)+.12
      if((a-f.x)**2+(b-f.z)**2<reach**2)return false
    }
    const box=volume(a,y+h/2,b,w,h,d,axis)
    return !obstructs(box,.18,-.34,4.2) && !crossesTrack(box,tracks)
      && !inBuilding(a,b,y,w*.52,h) && !blockedByFence(a,b,y,axis,w,d,h)
      && inventoryFits(point,a,y,b,axis,walkHeight,inBuilding)
  }

  let best,score=-Infinity
  const proposals=[anchor,[x,z]]
  if(p){
    const normal=side*Math.cos(path),south=side*Math.sin(path)
    const delta=width(p.s)-p.distance
    for(const extra of [1.73,.75,2.45]) {
      const shift=extra+delta
      if(Math.abs(shift)<3.3)proposals.push([x+normal*shift,z+south*shift])
    }
  }
  for(const t of [.86,-.86,1.65,-1.65])proposals.push([x+t*Math.sin(path),z-t*Math.cos(path)])
  const tested=new Set()
  for(const [a,b] of proposals)for(const yaw of [preferred,preferred+Math.PI,bearing,bearing+Math.PI]){
    const offset=Math.hypot(a-x,b-z)
    const record=[id,capacity,Math.round(a*100),Math.round(b*100),Math.round(yaw*1000),row?2:terminal?1:0,0,0]
    const check=record.slice(2,5).join()
    if(tested.has(check))continue
    tested.add(check)
    if(!safe(stationPart(record)))continue
    const cap=Math.min(capacity,stationSlots.length), bikes=Math.min(4,Math.ceil(cap/3))
    let count=0,parked=0
    for(let i=0;i<cap;i++) {
      const slot=stationSlots[i]
      if(!safe(stationPart(record,slot)))continue
      record[6]|=1<<i
      count++
      // Deterministic occupation, biased towards leaving some docks empty.
      if(parked<bikes && ((id+i*7)%5<3 || i>=cap-4) && safe(stationPart(record,slot,true))){
        record[7]|=1<<i
        parked++
      }
    }
    const rating=count*.45+parked*1.6-offset*1.35+(a===anchor[0]&&b===anchor[1]?2:0)+
      (Math.abs(Math.cos(yaw-preferred))>.995?1.7:0)
    if(rating>score){best={record,count,parked,offset};score=rating}
    if(count===cap && parked===bikes && offset<.3)return best
  }
  return best
}

let n=0
for(const s of stations.sort((a,b)=>key(a)-key(b)||a.id-b.id)){
  if(n%5===0)evict(s.x,s.z)
  if(++n%100===0)console.log(n,stats)
  const result=plan(s)
  if(!result)continue
  const {record,count,parked,offset}=result
  ;(output[key(s)]??=[]).push(record)
  stats.kiosks++
  stats.docks+=count
  stats.bikes+=parked
  if(record[5])stats.measured++
  if(offset<.3)stats.atSource++
  for(let i=-1;i<stationSlots.length;i++){
    if(i>=0 && !(record[6]&(1<<i)))continue
    const point=i<0?stationPart(record):stationPart(record,stationSlots[i],!!(record[7]&(1<<i)))
    const [w,,d,x,z]=point[7].profile
    seen.push({x,z,radius:Math.max(w,d)/2})
  }
}
console.log(stats)
writeFileSync('src/map/inventory-velov.js','// scripts/inventory-velov.mjs — Métropole de Lyon, Licence Ouverte 2.0\nexport default '+JSON.stringify(output)+'\n')
