// Run while npm run live is serving the game. Keep reports in memory.
// Replay the same interpolation as the renderer and the collision solver.
import assert from 'node:assert/strict'
import { liveVehicles, transitNear, updateTransit } from '../src/transit.js'

const stats=()=>({reports:0,matched:0,movements:0,samples:0,backwards:0,sideways:0,sharp:0,stuck:0})
const counts={bus:stats(),tram:stats(),boat:stats()}
const frames=Number(process.argv[2]??6)
let previous=new Map()
for(let i=0;i<frames;i++){
  if(i)await new Promise(resolve=>setTimeout(resolve,16100))
  const res=await fetch('http://127.0.0.1:4178/tcl.json',{headers:{'X-Rhone':'1'}})
  assert.ok(res.ok,'Local TCL service unavailable')
  const {vehicles}=await res.json()
  const next=new Map(vehicles.map(v=>[v.id,v]))
  assert.equal(next.size,vehicles.length,'Duplicate vehicle')
  for(const v of vehicles){
    const row=counts[v.line==='7601'?'boat':v.tram?'tram':'bus']
    row.reports++
    if(v.trace)row.matched++
    const a=previous.get(v.id)
    if(!a||v.recorded<=a.recorded||a.line!==v.line)continue
    const d=Math.hypot(a.x-v.x,a.z-v.z)
    if(d<5||d>=(v.tram?1250:800))continue
    row.movements++
    updateTransit([])
    updateTransit([a],0)
    transitNear(a,0,50,0)
    updateTransit([v],36000)
    const {duration}=liveVehicles[0]
    const pose=t=>transitNear(v,0,1200,36000+t*duration)[0]
    let p=pose(0)
    if(!p?.speed)row.stuck++
    const n=Math.ceil(duration/100)
    for(let j=1;j<=n;j++){
      const q=pose(j/n)
      if(!p||!q){p=q;continue}
      assert.ok([q.x,q.y,q.z,q.yaw,q.pitch].every(Number.isFinite))
      if(Math.hypot(q.x-p.x,q.z-p.z)>.05){
        const alignment=Math.cos(q.yaw-Math.atan2(q.x-p.x,p.z-q.z))
        row.samples++
        if(alignment<0)row.backwards++
        if(alignment<.8)row.sideways++
        if(Math.cos(p.yaw-q.yaw)<.85)row.sharp++
      }
      p=q
    }
  }
  previous=next
  console.log('Relevé',i+1,'/',frames)
}
console.table(counts)
assert.ok(counts.bus.samples+counts.tram.samples>0,'No moving vehicles in sample')
assert.equal(counts.bus.backwards+counts.tram.backwards+counts.boat.backwards,0)
