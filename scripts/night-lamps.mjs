// Sample the road illuminated by each lamp, avoiding intersections of
// vertical levels. The night photographs can see only the exposed surface.
import { existsSync, readFileSync } from 'node:fs'
import { roadTiles, nearest, width, road, segmentAt, nearbySegments } from '../src/road.js'
import { size } from '../src/lyon.js'
import { terrain, streetBorders, evict } from '../src/terrain.js'
import { fixtures, inBuilding } from '../src/placement.js'
import { fixture } from '../src/furniture.js'
import { kit, streetLamp } from '../src/fixtures.js'
import { volume, obstructs } from '../src/clearance.js'
import { unpackStreets } from '../src/street-pack.js'
import { streetCache, streetVersion } from './street-version.mjs'
import data from '../src/map/tiles.js'

const points=[]
const cache=streetCache(streetVersion())
let total=0
function lamp(x,z,p) {
  total++
  if(!p||p.distance>width(p.s)+4.5||p.segment.private) return
  const samples=[]
  const side=Math.sign(p.offset)||1
  for(const d of [-7,-4,-1,1,4,7]){
    const s=p.s+d, q=segmentAt(s)
    if(q.id!==p.segment.id||q.tunnel||s<q.s||s>q.s+q.len) continue
    for(const f of [.07,.57]){
      const at=road(s,width(s)*side*f)
      samples.push(at.x,at.z)
    }
  }
  if(samples.length<16) return
  for(const q of nearbySegments(x,z,20)){
    if(q.tunnel) continue
    const t=Math.max(0,Math.min(q.len,(x-q.a.x)*q.dx+(z-q.a.z)*q.dz))
    if(Math.hypot(x-q.a.x-q.dx*t,z-q.a.z-q.dz*t)>width(q.s+t)+8) continue
    if(Math.abs(q.a.y+q.grade*t-p.y)>3.5) return
  }
  points.push([x,z,...samples])
}
// Record the actual light head, not the pole's source ID. fixtures() resolves
// the measured coordinates, kerb fallback, buildings and competing objects.
function output(p) {
  return {prop(){},lamp(x,y,z){lamp(x,z,p)}}
}
let surveyed=0, fast=0
for(const key of Object.keys(data).map(Number).sort((a,b)=>a-b)){
  const i=Math.round(key/1000),j=key-i*1000
  const x=(i+.5)*size,z=(j+.5)*size
  evict(x,z)
  const tile=terrain(x,z)
  if(tile.points.some(p=>p[0]==='street_lamp')){
    const file=cache+'/'+key+'.bin'
    if(existsSync(file)){
      const {borders,tin}=unpackStreets(readFileSync(file),key)
      tile.borders=borders
      tile.tin=tin
    }else streetBorders(tile)
    for(const a of fixtures(tile)){
      if(a.kind!=='street_lamp')continue
      const p=nearest(a.x,a.z,-1,18,-1,a.y,q=>!q.tunnel)
      if(a.point[6])surveyed++
      fixture(output(p),a.kind,a,'',0,p?.segment,undefined,p?p.distance-width(p.s):Infinity)
    }
  }
  // Match fast-road spacing and clearance in furniture.js. The crosse arm
  // extends 2.3 m back over the road and is not part of the survey inventory.
  for(const q of roadTiles.get(key)??[]){
    if(!q.fast||q.tunnel)continue
    for(let s=Math.ceil(q.s/44)*44;s<q.s+q.len;s+=44){
      const offset=width(s)+.54, at=road(s,offset)
      if(obstructs(volume(at.x,at.y+3,at.z,.36,6,.36,q.yaw),.15,-.15,4.2)||
         inBuilding(at.x,at.z,at.y,.3,7))continue
      fast++
      const out=output({s,offset,segment:q,y:at.y,distance:offset})
      streetLamp(kit(out,at.x,at.y,at.z,q.yaw),1,'crosse',10)
    }
  }
}
console.error('Placed lamps:',total,'including',surveyed,'with PCRS reference and',fast,'fast-road heads')
process.stdout.write(JSON.stringify({total,points}))
