// Run node scripts/ortho-roads.mjs, python scripts/ortho.py --fetch --extract,
// then this script. Only quantised geometric evidence goes into the game.
import { readFileSync, writeFileSync } from 'node:fs'
import { deflateSync } from 'node:zlib'
import { nearest, road, width, nearbySegments } from '../src/road.js'
import { unpack, tileId, hasTile } from '../src/lyon.js'
import tiles from '../src/map/tiles.js'

function index() {
  const cells = new Map()
  const at = (x,z) => Math.floor(x/16)*10000+Math.floor(z/16)
  return {
    add(p) {
      const key = at(p.x,p.z)
      if(!cells.has(key)) cells.set(key,[])
      cells.get(key).push(p)
    },
    near(p,range) {
      const rows = [], key = at(p.x,p.z)
      for(let i=-1;i<=1;i++) for(let j=-1;j<=1;j++){
        for(const q of cells.get(key+i*10000+j)??[])
          if(Math.hypot(p.x-q.x,p.z-q.z)<range) rows.push(q)
      }
      return rows
    }
  }
}

const crosses = index(), signs = []
for(const data of Object.values(tiles)){
  const points=unpack(data)[5]
  for(const [type,x,z,extra] of points){
    if(type==='crossing') crosses.add({x:x/10,z:z/10})
    if(type==='stop'&&!extra) signs.push({x:x/10,z:z/10})
  }
}
const data = readFileSync('.geo/ortho-bands.bin')
const bands = new Float32Array(data.buffer,data.byteOffset,data.byteLength/4)
const stripes = [], nearby = index()
for(let i=0;i<bands.length;i+=6){
  const [x,z,u,v,w,fill] = bands.subarray(i,i+6)
  const len=Math.hypot(u,v)
  const b={x,z,len,w,fill,dx:u/len,dz:v/len}
  stripes.push(b)
  nearby.add(b)
}

// One painted stripe is a compact rectangle, also a common shape on cars,
// roofs and arrows. Require a periodic train across the road, uniform
// direction, aligned centres and similar lengths before considering it.
function group(seed) {
  const {x,z,dx,dz,len} = seed
  const hits=[]
  for(const b of nearby.near(seed,9)) {
    if(Math.abs(b.dx*dz-b.dz*dx)>.12 || Math.abs(b.len-len)>.66) continue
    const t=(b.z-z)*dx-(b.x-x)*dz, d=(b.x-x)*dx+(b.z-z)*dz
    if(Math.abs(d)>.34+Math.abs(t)*.12) continue
    hits.push({t,b})
  }
  hits.sort((a,b)=>a.t-b.t)
  const k=hits.findIndex(h=>h.b===seed)
  const valid=d=>d>.76&&d<1.35
  let i=k, j=k
  while(i>0&&valid(hits[i].t-hits[i-1].t)) i--
  while(j+1<hits.length&&valid(hits[j+1].t-hits[j].t)) j++
  if(j-i<2) return
  const chain=hits.slice(i,j+1).map(h=>h.b)
  const a=chain[0], b=chain.at(-1), n=chain.length
  const pitch=Math.hypot(b.x-a.x,b.z-a.z)/(n-1)
  if(pitch<.85||pitch>1.30) return
  for(let k=i+1;k<=j;k++) if(Math.abs(hits[k].t-hits[k-1].t-pitch)>.16) return
  const p={x:(a.x+b.x)/2,z:(a.z+b.z)/2}
  const angle=Math.atan2(a.x-b.x,b.z-a.z)
  const mean=f=>chain.reduce((s,h)=>s+f(h),0)/n
  if(Math.abs(Math.cos(angle)*dz-Math.sin(angle)*dx)>.14) return
  const lenMean=mean(h=>h.len), w=mean(h=>h.w)
  if(w<.38 || w>.68 || lenMean<2.45 || lenMean>5.9 || mean(h=>h.fill)<.636) return
  const axis=nearest(p.x,p.z,-1,7,-1,undefined,
    q=>!q.fast&&!q.tunnel&&!q.private&&Math.abs(q.dx*Math.sin(angle)-q.dz*Math.cos(angle))<.21)
  if(!axis||axis.distance>width(axis.s)*.53) return
  const known=crosses.near(p,4).length>0
  if(!known&&(n<4||mean(h=>h.fill)<.705)) return
  if((n-1)*pitch+w<width(axis.s)*1.05) return
  return { ...p, n, pitch, angle, axis, len:lenMean, w, known, chain }
}

// Reject underpasses and ambiguous levels even when a lower road has
// the right bearing. All four corners must be inside the moving lanes.
function inside(mark) {
  const {axis,x,z,angle,n,pitch,len,w}=mark
  const dx=Math.cos(angle),dz=Math.sin(angle)
  const half=((n-1)*pitch+w)/2
  for(const l of [-len/2,0,len/2]) for(const o of [-half,0,half]){
    const px=x+l*dx-o*dz, pz=z+l*dz+o*dx
    const v=nearest(px,pz,-1,14,axis.segment.id,axis.y,q=>!q.tunnel&&!q.fast,-.08)
    if(!v || Math.cos(v.yaw-axis.yaw)<.955) return false
    const owner=v.segment
    const d=(px-owner.a.x)*owner.dx+(pz-owner.a.z)*owner.dz
    if((d<-.05&&owner.a.terminal)||(d>owner.len+.05&&owner.b.terminal))return false
    for(const q of nearbySegments(px,pz,14)){
      if(q.tunnel||q.id===axis.segment.id) continue
      const t=Math.max(0,Math.min(q.len,(px-q.a.x)*q.dx+(pz-q.a.z)*q.dz))
      if(Math.hypot(px-q.a.x-t*q.dx,pz-q.a.z-t*q.dz)>width(q.s+t)+.35) continue
      if(q.a.y+t*q.grade>v.y+1.4) return false
    }
  }
  return hasTile(tileId(x,z))
}

const accepted=[], used=index(), occupied=new Set()
const candidates=stripes.map(group).filter(Boolean).sort((a,b)=>b.n-a.n)
function insert(mark) {
  used.add(mark)
  accepted.push(mark)
  for(const band of mark.chain) occupied.add(band)
}
for(const mark of candidates){
  if(mark.chain.some(b=>occupied.has(b))) continue

  while(mark.n>=3 && (mark.n>=4 || mark.known)){
    if((mark.n-1)*mark.pitch+mark.w<width(mark.axis.s)*1.01) break
    if(used.near(mark,4).some(v=>Math.abs(v.axis.y-mark.axis.y)<1.5)) break
    if(inside(mark)){ insert(mark); break }
    const side=Math.cos(mark.axis.yaw-Math.PI/2-mark.angle)
    const sign=mark.axis.offset*side>0?1:-1
    mark.x+=sign*mark.pitch*Math.sin(mark.angle)/2
    mark.z-=sign*mark.pitch*Math.cos(mark.angle)/2
    mark.axis={...mark.axis,offset:mark.axis.offset-sign*mark.pitch/2*side}
    mark.n--
  }
}
const zebras=accepted.length
for(const sign of signs) {
  const p=nearest(sign.x,sign.z,-1,9,-1,undefined,q=>!q.fast&&!q.tunnel&&!q.bridge)
  if(!p||p.distance>width(p.s)+2.5) continue
  const centre=road(p.s)
  const dir=p.segment.one||p.offset>=0?1:-1
  const options=[]
  for(const b of nearby.near(centre,5)){
    if(occupied.has(b)||b.fill<.68||b.w<.38||b.w>.68) continue
    const q=p.segment
    if(Math.abs(q.dx*b.dx+q.dz*b.dz)>.18) continue
    const axis=nearest(b.x,b.z,-1,7,q.id,p.y)
    if(!axis || Math.abs(axis.s-p.s)>3.5) continue
    const span=width(axis.s)*(q.one?2:1)
    if(b.len<span*.57||b.len>span*1.12) continue
    if(Math.abs(axis.offset-(q.one?0:dir*span/2))>span*.2) continue
    if(used.near(b,2.4).length) continue
    const mark={...b,n:1,axis,angle:Math.atan2(b.dz,b.dx),pitch:0,chain:[b],dir,source:p.s}
    const half=width(axis.s)-.17
    const limit=2*(half-Math.abs(axis.offset))
    mark.len=Math.min(mark.len,limit)
    if(mark.len>=span*.57 && inside(mark)) options.push(mark)
  }
  if(options.length===1) insert(options[0])
}

const out={}
for(const m of accepted){
  const round=Math.round
  const row=[round(m.x*100),round(m.z*100),round(m.angle*1000),round(m.len*100),
    round(m.w*100),m.n,round(m.pitch*100),round(m.axis.y*10)]
  if(m.n===1) row.push(m.dir,round(m.source*10))
  ;(out[tileId(m.x,m.z)]??=[]).push(row)
}
const packed=deflateSync(JSON.stringify(out),{level:9}).toString('base64')
console.log({bands:stripes.length,groups:candidates.length,zebras,
  newLocations:accepted.slice(0,zebras).filter(m=>!m.known).length,
  signs:signs.length,stopLines:accepted.length-zebras,bytes:packed.length})
writeFileSync('src/map/ortho.js','// Métropole de Lyon / CRAIG, Orthophotographie 2023, Licence Ouverte 2.0. See scripts/ortho.py\nexport default '+JSON.stringify(packed)+'\n')
