import assert from 'node:assert/strict'
import { course, tracks } from '../src/tracks.js'
import { guidePath } from '../src/guide-path.js'
import { roadAt } from '../src/surface.js'
import { departureFrom, destinations, road, nearbySegments } from '../src/road.js'
import { itinerary } from '../src/gps.js'

// The fast analytic probe can miss a mitre or reject a slip lane whose
// unblended altitude falls outside the query. Verify those points against
// the actual asphalt triangles emitted by the same builder as the game.
import {streetSurface} from '../src/pavement.js'
const cache=new WeakMap()
function meshAt(x,z,y){
let heights=[]
for(const q of nearbySegments(x,z,10)){
 if(!cache.has(q)){
   const list=[],asphalt={}
   streetSurface(q,{prop(){},face(a,b,c,d,ink,m){if(m===asphalt)list.push([a,b,c])}},asphalt)
   cache.set(q,list)
 }
 for(const [a,b,c] of cache.get(q)){
   const ux=b[0]-a[0],uz=b[2]-a[2],vx=c[0]-a[0],vz=c[2]-a[2],D=ux*vz-uz*vx
   if(Math.abs(D)<1e-8)continue
   const u=((x-a[0])*vz-(z-a[2])*vx)/D, v=(ux*(z-a[2])-uz*(x-a[0]))/D
   if(u>=-1e-6&&v>=-1e-6&&u+v<=1.000001)heights.push(a[1]+u*(b[1]-a[1])+v*(c[1]-a[1]))
 }
}
return heights.sort((a,b)=>Math.abs(a-y)-Math.abs(b-y))[0]
}

function inspect(route){
  const rows=guidePath(route.points)
  const count={rows:rows.length,fold:0,off:0,buried:0,raised:0,step:0}
  let last
  for(const row of rows){
    for(const key of ['left','middle','right']){
      const [x,y,z]=row[key]
      const ground=roadAt(x,z,y,1,1)
      const level=ground&&!ground.walk?ground.y:meshAt(x,z,y)
      if(!Number.isFinite(level)||Math.abs(y-level)>1)count.off++
      else if(y-level<.001)count.buried++
      else if(y-level>.18)count.raised++
      if(last){
        if(Math.abs(y-last[key][1])>.16)count.step++
        if((x-last[key][0])*(row.middle[0]-last.middle[0])+
           (z-last[key][2])*(row.middle[2]-last.middle[2])<=0)count.fold++
      }
    }
    last=row
  }
  return count
}

const races=tracks.map(t=>({name:t.label,...inspect(course(t).route)}))
console.table(races)
const {s,reverse}=departureFrom(''),car=road(s)
const game={location:{s,yaw:car.yaw},car:{...car,yaw:car.yaw+(reverse?Math.PI:0)}}
const pins=destinations.map(p=>({name:p.label,...inspect(itinerary(game,p))}))
console.table(pins)
for(const r of [...races,...pins])assert.equal(r.fold+r.off+r.buried+r.raised+r.step,0,r.name)
