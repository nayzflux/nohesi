// Offline map-wide spotter. Run from the repository root with
// node scripts/inventory-audit.mjs after changing the streets or terrain.
import { terrain, streetBorders, evict } from '../src/terrain.js'
import { size } from '../src/lyon.js'
import { fixtures } from '../src/placement.js'
import { inventoryProfile } from '../src/inventory.js'
import { volume, obstructs } from '../src/clearance.js'
import data from '../src/map/inventory.js'
import stations from '../src/map/inventory-velov.js'

const totals={},ids=new Set(), roles=[0,0,0]
let matches=0, measured=0, duplicates=0, roads=0, tiles=0, nearRack=0
const source=process.argv.includes('--velov')?stations:{...data,...stations}
for(const key of Object.keys(source).map(Number).sort((a,b)=>a-b)) {
  const u=Math.round(key/1000), v=key-u*1000
  const x=(u+.5)*size, z=(v+.5)*size
  if(tiles%4===0)evict(x,z)
  const tile=terrain(x,z)
  if(!tile)continue
  streetBorders(tile)
  for(const point of tile.points) {
    const profile=inventoryProfile(point)
    if(!profile)continue
    const stats=totals[point[0]]??={raw:0,placed:0,atAnchor:0,surveyed:0}
    stats.raw++
    if(profile.length===5 && !point[7].station)measured++
  }
  const placed=fixtures(tile)
  const racks=placed.filter(a=>a.kind==='bicycle_parking')
  for(const {point,id,x,y,z,yaw} of placed) {
    const profile=inventoryProfile(point)
    if(!profile)continue
    const [w,h,d,X=point[1]/10,Z=point[2]/10]=profile
    if(ids.has(id))duplicates++
    ids.add(id)
    const stats=totals[point[0]]
    stats.placed++
    if(Math.hypot(X-x,Z-z)<.1)stats.atAnchor++
    if(profile.length===5 && !point[7].station){stats.surveyed++;matches++}
    if(point[7].station) {
      roles[point[7].role]++
      if(racks.some(a=>Math.hypot(a.x-x,a.z-z)<1.27+Math.max(w,d)/2))nearRack++
    }
    if(obstructs(volume(x,y+h/2,z,w,h,d,yaw),.15,-.31,4.19))roads++
  }
  if(++tiles%250===0)console.log(tiles,'tiles,',ids.size,'objects')
}
console.table(totals)
console.log({tiles,measured,matches,duplicates,roads,objects:ids.size,
  velov:{terminals:roles[0],docks:roles[1]+roles[2],bikes:roles[2],nearRack}})
if(roads || duplicates || nearRack)process.exitCode=1
