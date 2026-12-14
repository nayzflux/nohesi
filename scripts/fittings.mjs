// Offline placement on the drivable city. Run after scripts/geo/fittings.py.
import { readFileSync,writeFileSync } from 'node:fs'
import { deflateSync,gzipSync } from 'node:zlib'
import { fittingPoint, fittingPanel } from '../src/fittings.js'
import { terrain,ground,walkHeight,inWater,evict } from '../src/terrain.js'
import { tileId,size,unpack } from '../src/lyon.js'
import { nearest,width } from '../src/road.js'
import { volume,obstructs } from '../src/clearance.js'
import { inBuilding } from '../src/placement.js'
import { stationTracks,crossesTrack } from '../src/stations.js'
import { decodeSurveyWalls } from '../src/survey-walls.js'
import { gardenPanels,isGardenMasonry } from '../src/gardens.js'
import { squareOccupied } from '../src/squares.js'
import squareData from '../src/map/squares.js'
import walls from '../src/map/enclosures.js'
import city from '../src/map/tiles.js'
import { isLugdunumFence } from '../src/lugdunum.js'
import { isRhonePoolFence } from '../src/rhone-pool.js'

const folder=process.env.LYON_FITTINGS||'F:/lyon-work/fittings'
const entries=JSON.parse(readFileSync(folder+'/candidates.json'))
const stats={},tiles=new Map(),output={points:{},panels:{}}
const bump=k=>stats[k]=(stats[k]||0)+1
function add(key,kind,entry) {
  if(!tiles.has(key))tiles.set(key,{points:[],panels:[]})
  tiles.get(key)[kind].push(entry)
}
// The OSM pass chooses a tile BEFORE rounding a stop ID to the nearest
// decimetre. At exactly 240 m the original owner may be west or north.
function owner([code,x,z,,,,,,name]) {
  const key=tileId(x/10,z/10)
  if(code>2||name||x%(size*10)&&z%(size*10))return key
  for(const k of [key,key-1,key-1000,key-1001])if(city[k]&&
    unpack(city[k])[5].some(([kind,a,b])=>kind==='bus_stop'&&a===x&&b===z))return k
  throw Error('Stop missing from source tiles: '+x+','+z)
}
for(const row of entries.points)add(owner(row),'points',row)
for(const row of entries.panels)add(tileId((row[1]+row[3])/20,(row[2]+row[4])/20),'panels',row)

function overlap(p,q) {
  // Separating axes on the footprint. Prevent duplicate linear objects
  // both inside a tile and against all neighbouring source edges.
  for(const a of [p,q]) {
    const b=a===p?q:p
    const x=b.x-a.x,z=b.z-a.z
    const u=Math.abs(a.dx*b.dx+a.dz*b.dz),v=Math.abs(a.dx*b.dz-a.dz*b.dx)
    if(Math.abs(x*a.dx+z*a.dz)>a.len/2+b.len*u/2+b.r*v)return false
    if(Math.abs(z*a.dx-x*a.dz)>a.r+b.r*u+b.len*v/2)return false
  }
  return true
}

function span(x,z,u,v,r) {
  const len=Math.hypot(u-x,v-z)
  return {x:(x+u)/2,z:(z+v)/2,dx:(u-x)/len,dz:(v-z)/len,len,r}
}

const grid=new Map()
const cell=12
function insert(q) {
  if(q.len<=0)return
  const key=Math.floor(q.x/cell)*1e5+Math.floor(q.z/cell)
  if(!grid.has(key))grid.set(key,[])
  grid.get(key).push(q)
}
function conflict(q,ignore) {
  for(let i=Math.floor((q.x-18)/cell);i<=Math.floor((q.x+18)/cell);i++)
    for(let j=Math.floor((q.z-18)/cell);j<=Math.floor((q.z+18)/cell);j++)
      for(const b of grid.get(i*1e5+j)??[]) {
        if(Math.hypot(q.x-b.x,q.z-b.z)>q.len/2+b.len/2+q.r+b.r)continue
        if(ignore?.(b))continue
        if(overlap(q,b))return true
      }
  return false
}

function source(u,v) {
  const key=u*1000+v
  const x0=u*size,z0=v*size
  if(walls[key])for(const [style,,X,Z,...row] of unpack(walls[key])){
    let x=x0+X/10,z=z0+Z/10
    for(let j=0;j<row.length;j+=2){
      const a=x+row[j]/10,b=z+row[j+1]/10
      insert(span(x,z,a,b,style===7?.64:.43))
      x=a;z=b
    }
  }
  for(const w of [...decodeSurveyWalls(key),...(terrain(x0,z0)?gardenPanels(terrain(x0,z0)):[])]){
    insert(span(w.p[0],w.p[2],w.r[0],w.r[2],w.radius+.37))
  }
}

const loaded=new Set()
function nearby(u,v){
  for(let i=u-1;i<=u+1;i++)for(let j=v-1;j<=v+1;j++){
    const key=i*1000+j
    if(!loaded.has(key)){
      loaded.add(key)
      source(i,j)
    }
  }
}

function surface(x,z,y,h,r) {
  return Math.abs(walkHeight(x,z,undefined,false)-y)<.28&&!inWater(x,z)&&
    !inBuilding(x,z,y,r,h)&&!squareOccupied(x,z,r)
}

function safePanel(row,tile,tracks) {
  const w=fittingPanel(row,walkHeight)
  const {p,r,len,radius,height,dx,dz,style}=w
  const x=(p[0]+r[0])/2,z=(p[2]+r[2])/2,y=(p[1]+r[1])/2
  if(Math.abs(y-row[6]/10)>1.05||Math.abs(p[1]-r[1])>.55)return bump('level')
  const near=nearest(x,z,-1,26,-1,y,q=>!q.bridge&&!q.tunnel)
  if(!near || near.distance>width(near.s)+16)return bump('far')
  if(isRhonePoolFence(x,z,style)||isGardenMasonry(x,z,style)||isLugdunumFence(x,z,style))return bump('site')
  const panel={x,z,len,r:radius+.18,dx,dz}
  if(conflict(panel,b=>b.new&&Math.abs(dx*b.dx+dz*b.dz)>.88&&
    Math.abs((x-b.x)*dx+(z-b.z)*dz)>(len+b.len)/2-.13))return bump('double line')
  const box=volume(x,y+height/2,z,2*radius+.14,height+1.15,len+.19,Math.atan2(dx,-dz))
  if(obstructs(box,.32,-.4,6.1)||crossesTrack(box,tracks))return bump('transport')
  for(let n=0;n<=8;n++){
    const t=n/8
    if(!surface(p[0]+dx*len*t,p[2]+dz*len*t,p[1]+(r[1]-p[1])*t,height,radius+.21))return bump('lot')
  }
  insert({...panel,new:true})
  ;(output.panels[tile.key]??=[]).push(row.slice(0,6))
  bump('kept line '+style)
}

// Keep existing stops available even on narrow verges. The game's final
// layout can still downgrade a large shelter to one compact stop pole.
function safePoint(row,tile,tracks) {
  const [code,X,Z]=row
  if(code===0||code===13||code<=2&&!row[8])return true
  const {profile:[w,h,d,x,z],axis:yaw,level}=fittingPoint(row)[7]
  const y=walkHeight(x,z,undefined,false),radius=Math.max(w,d)/2
  if(Math.abs(y-ground(x,z))>2||level&&Math.abs(y-level)>1.4)return false
  const p=nearest(x,z,-1,23,-1,y,q=>!q.bridge&&!q.tunnel)
  if(code===11){
    if(!p||p.segment.fast||p.distance<width(p.s)+.22||p.distance>width(p.s)+1.85||
      Math.abs(Math.cos(yaw-p.yaw))<.96||p.segment.private)return false
  }
  if(code===8){
    // The Terreaux plaza already draws its surveyed line of flush jets.
    const [a,b,u,v]=squareData.axis
    for(let i=0;i<15;i++)if(Math.hypot(x-a-i*u,z-b-i*v)<2.8)return false
  }
  const theta=yaw??p?.yaw??0
  const box=volume(x,y+h/2,z,w,h,d,theta)
  if(obstructs(box,.22,-.34,4.35)||crossesTrack(box,tracks)||!surface(x,z,y,h,w/2+.1))return false
  const q={x,z,len:d+.16,r:w/2+.08,dx:Math.sin(theta),dz:-Math.cos(theta)}
  if(conflict(q))return false
  if(code===11&&tile.points.some(([kind,u,v,,,,,details])=>
    !details?.fitting&&(kind==='crossing'||kind==='bicycle_parking'||kind==='velov')&&Math.hypot(x-u/10,z-v/10)<2.4))return false
  if(radius>.44)for(const [u,,v] of box.corners)if(!surface(u,v,y,h,.09))return false
  insert(q)
  return true
}

const encode=rows=>deflateSync(Buffer.from(JSON.stringify(rows)),{level:9}).toString('base64')
const keys=[...tiles.keys()].sort((a,b)=>a-b)
let done=0
for(const key of keys){
  const u=Math.round(key/1000),v=key-u*1000
  if(done%4===0)evict(u*size,v*size)
  if(done++%200===0)console.log('tiles',done,'/',keys.length)
  const tile=terrain(u*size,v*size)
  if(!tile)continue
  nearby(u,v)
  const {points,panels}=tiles.get(key)
  const tracks=stationTracks(tile)
  for(const row of panels)safePanel(row,tile,tracks)
  const seen=new Set()
  for(const row of points) {
    const id=row[0]+','+row[1]+','+row[2]
    if(seen.has(id)||!safePoint(row,tile,tracks))continue
    seen.add(id)
    ;(output.points[key]??=[]).push(row)
    bump('kept point '+row[0])
  }
}
let packed='// scripts/fittings.mjs — Métropole de Lyon (LO 2.0), OSM contributors (ODbL)\n'
for(const [name,data] of Object.entries(output)){
  const obj=Object.fromEntries(Object.entries(data).map(([k,rows])=>[k,encode(rows)]))
  packed+='export const '+name+'='+JSON.stringify(obj)+'\n'
}
console.log(stats,Buffer.byteLength(packed),'bytes',gzipSync(packed).length,'gzip')
const target='src/map/fittings.js'
if(process.argv.includes('--write'))writeFileSync(target,packed)
else if(readFileSync(target,'utf8').replaceAll('\r\n','\n')!==packed)throw Error('Stale fittings layer')
