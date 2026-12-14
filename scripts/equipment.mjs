// PCRS Affleurant Point + Affleurant Enveloppe. See scripts/equipment.py.
// Never ingest the patched game array here: matches refer to the unmodified
// point order inside the original compressed source tiles.
import { readFileSync, writeFileSync } from 'node:fs'
import { gzipSync } from 'node:zlib'
import { unpack, tileId } from '../src/lyon.js'
import tiles from '../src/map/tiles.js'
import { ground, inWater, evict } from '../src/terrain.js'
import { nearest, width } from '../src/road.js'
import { volume, obstructs } from '../src/clearance.js'
import { roadAt, sample } from '../src/surface.js'
import { inBuilding } from '../src/placement.js'

const dir='.geo/equipment/'
const cm=v=>Math.round(v*100)
const category=['lamp','signal','hydrant','grate','manhole','plate']
const counts={}
const increment=(name,type)=>{
  const stat=counts[name]??={}
  const key=category[type]
  stat[key]=(stat[key]??0)+1
}
const output=new Map()
function tile(key) {
  if(!output.has(key)) output.set(key,{points:[],covers:[],grates:0})
  return output.get(key)
}

// Distances in this index are global, including across tile boundaries.
function index(){
  const cells=new Map()
  function insert(p){
    const key=Math.floor(p.x/12)*10000+Math.floor(p.z/12)
    if(!cells.has(key))cells.set(key,[])
    cells.get(key).push(p)
  }
  function nearby(x,z,range){
    const near=[]
    for(let i=Math.floor((x-range)/12); i<=Math.floor((x+range)/12);i++){
      for(let j=Math.floor((z-range)/12);j<=Math.floor((z+range)/12);j++){
        const entries=cells.get(i*10000+j)
        if(entries) for(const p of entries) if((x-p.x)**2+(z-p.z)**2<=range*range) near.push(p)
      }
    }
    return near
  }
  return {insert,nearby}
}

function rows(name,n) {
  const bytes=readFileSync(dir+name+'.f64')
  if(bytes.length%(8*n))throw Error('Incomplete file: '+name)
  const data=new Float64Array(bytes.buffer,bytes.byteOffset,bytes.length/8)
  const out=[]
  for(let i=0;i<data.length;i+=n) {
    const [type,X,Z,y,...attrs]=data.subarray(i,i+n)
    const x=cm(X)/100, z=cm(Z)/100
    const key=tileId(x,z)
    const block=Math.floor(x/1200)*100+Math.floor(z/1200)
    if(!tiles[key])continue
    out.push({type,x,z,y,attrs,key,block})
    increment('survey',type)
    if(y>140 && y<550)increment('measuredZ',type)
  }
  return out.sort((a,b)=>a.block-b.block || a.key-b.key)
}

const sources=index()
const anchors=[]
for(const [id,bytes] of Object.entries(tiles)){
  const key=Number(id)
  const entries=unpack(bytes)[5]
  for(const [i,[kind,X,Z]] of entries.entries()){
    if(kind!=='street_lamp' && kind!=='traffic_signals')continue
    const type=kind==='street_lamp'?0:1
    const p={key,type,i,x:X/10,z:Z/10}
    anchors.push(p)
    sources.insert(p)
    increment('osm',type)
  }
}
console.log('OSM',counts.osm)
const poles=index(), candidates=[], additions=[]
let block
for(const p of rows('point',4)) {
  const {type,y}=p
  let {x,z}=p
  if(block!==p.block){evict(x,z);block=p.block}
  const known=y>140 && y<550
  const base=ground(x,z)
  if(known&&Math.abs(y-base)>1.9 || inWater(x,z)) {increment('heightOrWater',type);continue}
  const street=nearest(x,z,-1,18,-1,base,q=>!q.tunnel&&!q.private)
  if(!street || street.distance-width(street.s)>7) {increment('notRoadside',type);continue}
  const h=[6.8,3.6,.95][type],w=[.36,.54,.48][type],d=type===1?.64:w
  const conflicts=()=>obstructs(volume(x,street.y+h/2,z,w,h,d,street.yaw),.16,-.32,4.2)
  // If an inferred curb overlaps a signal base, only move it outwards
  // along the measured side, by at most 1.2 m. Never move a lamp across
  // the carriageway or invent an approach where the survey lacks one.
  if(type===1 && conflicts()) {
    const shift=width(street.s)+.65-Math.abs(street.offset)
    if(shift>0 && shift<=1.2) {
      p.x=x=cm(x+shift*Math.sign(street.offset)*Math.cos(street.yaw))/100
      p.z=z=cm(z+shift*Math.sign(street.offset)*Math.sin(street.yaw))/100
      p.shift=shift
    }
  }
  if(conflicts() || inBuilding(x,z,street.y,w*.51,h)) {increment('blocked',type);continue}
  if(poles.nearby(x,z,.65).some(o=>o.type===type)) {increment('duplicate',type);continue}
  poles.insert(p)
  if(type!==1 && !street.segment.fast)additions.push(p)
  if(type===2)continue
  for(const original of sources.nearby(x,z,type===1?10:4.5)) {
    if(original.type!==type)continue
    const dx=x-original.x, dz=z-original.z
    let side=0,score=dx*dx+dz*dz
    if(type===1) {
      // Keep the controlled approach. A surveyed pole may be physically
      // closer to the crossing street than to the street it controls.
      const q=original.road??=nearest(original.x,original.z,-1,16,-1,undefined,s=>!s.tunnel&&!s.private)
      if(!q||Math.abs(q.y-street.y)>1.35 || q.distance>q.segment.width+3.5)continue
      const lateral=q.offset+dx*Math.cos(q.yaw)+dz*Math.sin(q.yaw)
      side=lateral<0?-1:1
      if(Math.abs(q.offset)>.85&&q.offset*side<0)continue
      const edge=Math.abs(lateral)-width(q.s)
      const ahead=(dx*Math.sin(q.yaw)-dz*Math.cos(q.yaw))*(q.segment.one?1:side)
      if(edge<-.35||edge>3.5||ahead>3.8)continue
      score+=3*(edge-.75)**2+Math.max(0,ahead)*2+(p.shift?5:0)
    }
    candidates.push({original,p,side,score})
  }
}
const occupied=index()
for(const {original,p,side} of candidates.sort((a,b)=>a.score-b.score)){
  if(p.matched || original.matched || occupied.nearby(p.x,p.z,.8).length)continue
  occupied.insert(p)
  p.matched=original.matched=true
  tile(original.key).points.push([p.type,cm(p.x),cm(p.z),original.i,side])
  increment('matched',p.type)
  if(p.shift)increment('adjustedToCurb',p.type)
}
for(const p of anchors) if(!p.matched) occupied.insert(p)
for(const p of additions){
  if(p.matched)continue
  const {type,x,z,key}=p
  if(occupied.nearby(x,z,type===0?5:1.2).some(o=>o.type===type || (x-o.x)**2+(z-o.z)**2<1.6)) {
    increment('nearExisting',type)
    continue
  }
  occupied.insert(p)
  tile(key).points.push([type,cm(x),cm(z)])
  increment('added',type)
}
console.log('Points',counts)

// Fit the real road mesh locally. Reject covers that would straddle a curb,
// different decks or a grade discontinuity rather than leaving floating edges.
function top(x,z,level) {
  const result=roadAt(x,z,level,1.5,1.5)
  if(!result || result.q.tunnel)return
  if(result.walk) {
    const q=result.q,p=sample(q,x,z)
    const w=q.frame.walk[p.c<0?0:1]
    result.y-=.022*Math.min(1,Math.max(0,Math.abs(p.c)-p.half)/Math.max(.2,w[0]+(w[1]-w[0])*p.t))
  }
  return result
}
function cover(p) {
  const {x,z,type,attrs}=p
  const base=ground(x,z)
  const centre=top(x,z,base)
  if(!centre || p.y>140&&p.y<550&&Math.abs(p.y-centre.y)>1.4)return
  // Fit the quantised outline used by the game. A few millimetres can
  // otherwise tip a grate onto the other side of a raised kerb.
  const w=cm(attrs[0])/100, d=cm(attrs[1])/100, yaw=Math.round(attrs[2]*1000)/1000
  const c=Math.cos(yaw),s=Math.sin(yaw)
  const h=[]
  for(const [u,v] of [[-w,-d],[w,-d],[w,d],[-w,d]]){
    const corner=top(x+(u*c+v*s)*.5,z+(u*s-v*c)*.5,centre.y)
    if(!corner || corner.walk!==centre.walk)return
    h.push(corner.y)
  }
  const [a,b,r,t]=h
  const du=(b+r-a-t)/(2*w),dv=(r+t-a-b)/(2*d)
  if(Math.abs(a+r-b-t)>.014 || Math.abs((a+b+r+t)/4-centre.y)>.003 || Math.hypot(du,dv)>.2)return
  return [type,cm(x),cm(z),Math.round(centre.y*1000),cm(w),cm(d),Math.round(yaw*1000),Math.round(du*1000),Math.round(dv*1000)]
}
const lids=index()
for(const p of rows('enveloppe',7)) {
  if(block!==p.block){evict(p.x,p.z);block=p.block}
  const row=cover(p)
  if(!row || lids.nearby(p.x,p.z,.25).length)continue
  lids.insert(p)
  const group=tile(p.key)
  group.covers.push(row)
  if(p.type===3)group.grates++
  increment('covers',p.type)
}
// One byte for kind/flags and four for XY (cm relative to the tile).
// Leave a 12 m halo for poles attached to the neighbouring source tile.
function encode(key,rows,covers) {
  if(!rows.length)return 0
  const i=Math.round(key/1000),j=key-i*1000
  const bytes=Buffer.alloc(rows.length*(covers?14:7))
  let at=0
  for(const [type,x,z,a,b,d,angle,du,dv] of rows){
    bytes[at++]=type | (covers || a===undefined ? 0 : 4) | (b===1 ? 8 : b===-1 ? 16 : 0)
    at=bytes.writeUInt16LE(x-i*24000+1200,at)
    at=bytes.writeUInt16LE(z-j*24000+1200,at)
    if(covers){
      at=bytes.writeUIntLE(a,at,3)
      at=bytes.writeUInt8(b,at)
      at=bytes.writeUInt8(d,at)
      at=bytes.writeUInt16LE(angle,at)
      at=bytes.writeInt8(Math.round(du/2),at)
      at=bytes.writeInt8(Math.round(dv/2),at)
    }else if(a!==undefined)at=bytes.writeUInt16LE(a,at)
  }
  return bytes.subarray(0,at).toString('base64')
}
const records={}
for(const [key,{points,covers,grates}] of output) {
  records[key]=[encode(key,points,false),encode(key,covers,true),grates]
}
const js='// Generated by scripts/equipment.mjs from Métropole de Lyon PCRS, Licence Ouverte 2.0.\nexport default '+JSON.stringify(records)+'\n'
const report={counts,bytes:Buffer.byteLength(js),gzip:gzipSync(js).length,tiles:output.size}
writeFileSync(dir+'report.json',JSON.stringify(report,null,2))
console.log(report)
if(process.argv.includes('--write'))writeFileSync('src/map/equipment.js',js)
