import { mkdirSync,writeFileSync,readFileSync,existsSync } from 'node:fs'
import assert from 'node:assert/strict'
import { terrain,evict,walkHeight } from '../src/terrain.js'
import { placement,inBuilding } from '../src/placement.js'
import { nearest } from '../src/road.js'
import { size } from '../src/lyon.js'
import { volume,obstructs } from '../src/clearance.js'
import { crossesTrack,stationTracks } from '../src/stations.js'
import { byStop,traces } from '../src/map/platforms.js'

const output=process.argv[2]??'.tests/city'
const missing=[], summary={}, platforms=new Map()
const source='.geo/tcl-arrets.json'
// Optional Grand Lyon snapshot. A stop_position (OSM) and a boarding
// point (SYTRAL) need not be identical. Report distance, never relocate.
const records=existsSync(source)?JSON.parse(readFileSync(source)).features.map(f=>{
  const [lon,lat]=f.geometry.coordinates
  const {id,nom,desserte}=f.properties
  return {id,nom,desserte,x:(lon-4.83365)*77800,z:(45.7578-lat)*111140}
}):[]

function explain(t,kind,x,z,name) {
  const y=walkHeight(x,z)
  const p=nearest(x,z)
  const box=volume(x,y+1.505,z,.26,3.01,.81,p?.yaw)
  const reasons=[]
  const sources=(byStop[Math.round(x*10)+','+Math.round(z*10)]??[]).map(i=>traces[i])
  if(sources.length && sources.every(([,tunnel])=>tunnel))reasons.push('covered platform')
  if(inBuilding(x,z,y,.14,3.01))reasons.push('building')
  if(obstructs(box,.16,-.32,4.2))reasons.push('carriageway')
  if(crossesTrack(box,stationTracks(t)))reasons.push('rail')
  const nearby=records.filter(r=>r.nom.startsWith(name)&&Math.hypot(x-r.x,z-r.z)<15)
    .map(r=>({id:r.id,services:r.desserte,distance:Math.round(Math.hypot(x-r.x,z-r.z)*10)/10}))
    .sort((a,b)=>a.distance-b.distance)
  return {kind,x,z,name,s:p?.s,reasons,osm:sources.map(([id])=>id),nearby}
}

function checkPlatform(tile,anchor) {
  const {x,y,z,yaw,platform:{length,width,ramp,tips,ends,island,source}}=anchor
  const box=volume(x,y+1.25,z,width,4,length,yaw)
  assert.ok(!obstructs(box,.16,-.32,4.2),anchor.id+' overlaps road')
  assert.ok(!crossesTrack(box,stationTracks(tile)),anchor.id+' overlaps rails')
  for(const [i,dir] of [-1,1].entries())for(const [u,h] of [[-width/2,ends[i][0]],[0,tips[i]],[width/2,ends[i][1]]]){
    const w=dir*length/2
    const level=walkHeight(x+u*Math.cos(yaw)+w*Math.sin(yaw),z+u*Math.sin(yaw)-w*Math.cos(yaw))
    assert.ok(Math.abs(y+h-level)<1e-5,anchor.id+' has unsupported ramp')
    assert.ok(h<0&&-h/ramp<=.080001,anchor.id+' has steep ramp')
  }
  platforms.set(anchor.id,{source,island,length,width,positions:[anchor.id,...(anchor.shared??[])]})
}
for(let i=-24; i<30; i++)for(let j=-24;j<32;j++){
  const t=terrain(i*size,j*size)
  if(!t)continue
  const stop=([kind])=>['bus_stop','tram_stop','subway_entrance'].includes(kind)
  if(!t.points.some(stop))continue
  evict(t.x0,t.z0)
  const scheme=placement(t)
  for(const point of scheme.ordered??t.points) {
    if(!stop(point))continue
    const site=scheme.place(point)
    const [kind,X,Z,name]=point
    const row=(summary[kind]??={total:0,placed:0,compact:0,moved:0,missing:0})
    row.total++
    const x=X/10,z=Z/10
    if(site) {
      if(site.platform&&!platforms.has(site.id))checkPlatform(t,site)
      row.placed++
      if(site.compact)row.compact++
      if(Math.hypot(site.x-x,site.z-z)>.15)row.moved++
    } else {
      row.missing++
      missing.push(explain(t,kind,x,z,name))
    }
  }
}
mkdirSync(output,{recursive:true})
const decks=[...platforms.values()]
console.log(summary,{platforms:decks.length,islands:decks.filter(p=>p.island).length,
  shared:decks.filter(p=>p.positions.length>1).length})
writeFileSync(output+'/stops.json',JSON.stringify({summary,missing,platforms:decks},null,2))
