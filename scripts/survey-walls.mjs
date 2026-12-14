// Author the final panels once, after road levels, kerbs and cut banks.
// Input is scratch data from lyon_walls.py, never distributed in the game.
import { readFileSync, writeFileSync, existsSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { deflateSync } from 'node:zlib'
import { fileURLToPath } from 'node:url'
import { nearbySegments, walkWidth } from '../src/road.js'
import { sample } from '../src/surface.js'
import { terrain, landHeight, evict, streetBorders } from '../src/terrain.js'
import { retainingWalls } from '../src/retaining.js'
import { inBuilding } from '../src/placement.js'
import { prism } from '../src/clearance.js'
import { wallRadius } from '../src/survey-walls.js'
import { unpackStreets } from '../src/street-pack.js'
import { streetCache, streetVersion } from './street-version.mjs'
import { resolve } from 'node:path'

const clamp=(v,lo,hi)=>Math.max(lo,Math.min(hi,v))
const mix=(a,b,t)=>a.map((v,i)=>v+(b[i]-v)*t)
const cache=streetCache(streetVersion())

function level(x,z) {
  const tile=terrain(x,z)
  if(tile && !tile.borders){
    const path=cache+'/'+tile.key+'.bin'
    if(existsSync(path)){
      const {borders,tin}=unpackStreets(readFileSync(path),tile.key)
      tile.borders=borders
      tile.tin=tin
    }else streetBorders(tile)
  }
  return landHeight(x,z)
}

// Return every open interval, including both halves around a driveway.
// An overhead deck only masks the part of the panel at the deck's level.
export function openings(a,b,radius,roads,measured=false) {
  const face=[[a[0],a[2],a[1],0],[b[0],b[2],b[1],1],
    [b[0],b[3],b[1],1],[a[0],a[3],a[1],0]]
  const dx=b[0]-a[0],dz=b[1]-a[1],length=Math.hypot(dx,dz)
  const blocks=[]
  for(const q of roads){
    const x=(a[0]+b[0])*.5-q.a.x,z=(a[1]+b[1])*.5-q.a.z
    const t=clamp((x*q.dx+z*q.dz)/q.len,0,1)
    const side=z*q.dx-x*q.dz
    // A survey along a street measures the actual outer edge of the
    // pavement. A theoretical footway width must not erase the wall.
    // Preserve full access across any street, entrance or mapped path.
    const parallel=Math.abs(dx*q.dx+dz*q.dz)>.92*length
    const walk=q.tunnel?.4:q.bridge?1.4:Math.min(parallel?.24:1.18,walkWidth(q,side,t))
    const verified=measured&&parallel&&!q.tunnel&&!q.bridge&&!q.fast
    const cut=prism(face,q,q.divider?0:radius+(verified?.18:.26+walk),q.bridge?-1.35:-.24,q.tunnel?6.2:4.5)
    if(!cut)continue
    const fractions=cut.map(p=>p[3])
    blocks.push([Math.min(...fractions),Math.max(...fractions)])
  }
  const spans=[]
  let start=0
  for(const [lo,hi] of blocks.sort((a,b)=>a[0]-b[0])){
    if(lo>start)spans.push([start,lo])
    start=Math.max(start,hi)
  }
  if(start<1)spans.push([start,1])
  return spans
}

function doubleBank(a,b,len,banks,measured){
  const dx=(b[0]-a[0])/len,dz=(b[1]-a[1])/len
  for(const w of banks){
    if(Math.abs(w.dx*dx+w.dz*dz)<.83)continue
    const u=(a[0]+b[0])*.5-w.a.x,v=(a[1]+b[1])*.5-w.a.z
    const t=clamp(u*w.dx+v*w.dz,0,w.len)
    if(Math.hypot(u-w.dx*t,v-w.dz*t)>1.05)continue
    const r=t/w.len,crest=w.a.cap+(w.b.cap-w.a.cap)*r
    // A cut bank only accounts for the change in terrain. A surveyed
    // solid wall may continue several metres above this lower shelf.
    if(measured && (a[3]+b[3])*.5>crest+.8)continue
    if((a[3]+b[3])*.5>w.a.y+(w.b.y-w.a.y)*r &&
       (a[2]+b[2])*.5<crest)return true
  }
  return false
}

export function compress(panels,i,j) {
  const words=Buffer.alloc(panels.length*17)
  let pos=0
  for(const [code,a,b] of panels){
    words[pos++]=code
    const x=Math.round(a[0]*50),z=Math.round(a[1]*50)
    for(const n of [x-i*12000,z-j*12000,Math.round(b[0]*50)-x,Math.round(b[1]*50)-z,
      a[3]*20,b[3]*20,(a[3]-a[2])*20,(b[3]-b[2])*20]){
      if(!Number.isFinite(n))throw Error('Missing elevation')
      words.writeInt16LE(Math.round(n),pos)
      pos+=2
    }
  }
  return deflateSync(words,{level:9}).toString('base64')
}

// A railing inferred from relief only belongs on the exposed upper side
// of a retaining wall, where a road or footway runs along the crest.
export function exposed(a,b,roads,rail=0) {
  const dx=b[0]-a[0],dz=b[1]-a[1],len=Math.hypot(dx,dz)
  if(!rail && Math.min(a[3]-a[2],b[3]-b[2])<1.04)return false
  for(const q of roads){
    if(q.bridge||q.tunnel||q.fast||Math.abs(dx*q.dx+dz*q.dz)<.87*len)continue
    const x=(a[0]+b[0])*.5-q.a.x,z=(a[1]+b[1])*.5-q.a.z
    const along=x*q.dx+z*q.dz
    if(along<-.8||along>q.len+.8)continue
    const t=clamp(along/q.len,0,1),side=z*q.dx-x*q.dz
    const edge=(q.a.half??q.width)*(1-t)+(q.b.half??q.width)*t
    const gap=Math.abs(side)-edge
    const rise=(a[3]+b[3])*.5-q.a.y-along*q.grade-rail
    if(gap>.3 && gap<walkWidth(q,side,t)+1.2 && rise>-.32 && rise<.58)return true
  }
  return false
}

// On divided hillside roads the two road surveys can disagree with the
// surveyed median by a metre. Resolve the common free strip between the
// two left kerbs. Never invent length, span an entrance, or move a fence
// to another street, floor, or the far side of the carriageway.
export function medianRail(a,b,roads) {
  const dx=b[0]-a[0],dz=b[1]-a[1],length=Math.hypot(dx,dz)
  const candidates=roads.filter(q=>q.major&&q.one&&!q.bridge&&!q.tunnel&&!q.fast&&q.name&&
    Math.abs(dx*q.dx+dz*q.dz)>.93*length)
  if(candidates.length<2)return false
  function station([x,z,y]){
    const sides=[]
    for(const q of candidates){
      const {inside,c,half,y:level}=sample(q,x,z)
      const gap=-c-half
      if(!inside||c>-.8||gap< -1.65||gap>4.5||Math.abs(level-y)>1.45)continue
      sides.push({q,gap,level})
    }
    if(sides.length!==2)return
    const [{q:p,gap:l,level:h},{q:r,gap:m,level:k}]=sides
    if(p.id===r.id||p.name!==r.name||p.dx*r.dx+p.dz*r.dz>-.95||
      Math.abs(h-k)>1.8||l+m<1.28||l+m>4.8)return
    const shift=(m-l)*.5
    if(Math.abs(shift)>1.95)return
    return {x:x+p.dz*shift,z:z-p.dx*shift,level:Math.max(h,k),ids:[p.id,r.id].sort().join('/')}
  }
  const u=station(a),v=station(b)
  if(!u||!v||u.ids!==v.ids||Math.hypot(u.x-v.x,u.z-v.z)>Math.min(8,length*1.14))return false
  for(const [p,s] of [[a,u],[b,v]]){
    p[0]=s.x
    p[1]=s.z
    p[3]=s.level+.13+(p[3]-p[2])
    p[2]=Math.min(p[2],s.level)
  }
  return true
}

function processTile(key,rows,stats,heights,startRow) {
  const i=Math.round(key/1000),j=key-1000*i
  evict(i*240+120,j*240+120)
  const banks=[],out=[],medians=[]
  for(let di=-1;di<=1;di++)for(let dj=-1;dj<=1;dj++)banks.push(...retainingWalls(key+1000*di+dj))
  for(let k=0;k<rows.length;k+=11){
    const flags=rows[k+1],park=!!(flags&16),crest=!!(flags&32),lowLip=!!(flags&64)
    const bank=rows[k+2]===1||crest
    const a=Array.from(rows.subarray(k+3,k+7)), b=Array.from(rows.subarray(k+7,k+11))
    let length=Math.hypot(a[0]-b[0],a[1]-b[1])
    // A verified, dense coping supersedes an inferred railing, never
    // an explicit PCRS 04 fence or a mapped OSM steel guard. The higher
    // face must go through every level, driveway and structure test.
    const cap=heights[startRow+k/11]
    const measured=cap && Math.abs(cap[1]-cap[0])/20<=length*.58+.45 &&
      [a,b].every((p,index)=>cap[index]/20>p[2]+.45&&cap[index]/20<p[2]+11.5)
    const type=measured&&crest?2:flags&7
    let code=lowLip?3:type+(bank?8:0)+(measured?32:0)
    const radius=wallRadius(code)
    if(measured){
      a[3]=cap[0]/20
      b[3]=cap[1]/20
    }
    const x=(a[0]+b[0])/2,z=(a[1]+b[1])/2
    const roads=nearbySegments(x,z,length/2+20)
    const median=(type===4||type===5)&&medianRail(a,b,roads)
    if(median){
      length=Math.hypot(a[0]-b[0],a[1]-b[1])
      if(length<.47)continue
    }
    if(!roads.length&&!park&&!bank&&type!==2&&type!==6&&type!==7){stats.distant++;continue}
    // Existing motorway and bridge guards have their own destructible
    // panels. Don't plant an unbreakable second rail just behind them.
    if(type===7 && roads.some(q=>{
      if(!(q.fast||q.bridge)||q.tunnel)return false
      const u=x-q.a.x,v=z-q.a.z,t=clamp(u*q.dx+v*q.dz,0,q.len)
      return Math.hypot(u-t*q.dx,v-t*q.dz)<q.width+3 &&
        Math.abs(q.a.y+t*q.grade-(a[2]+b[2])*.5)<1.9
    })){stats.duplicate++;continue}
    if(crest&&!park&&!measured&&!exposed(a,b,roads,1.12)){
      stats.distant++;continue
    }
    if(!measured&&bank&&type!==7&&exposed(a,b,roads)){
      code|=16
      a[3]+=.98
      b[3]+=.98
    }
    const dx=(b[0]-a[0])/length,dz=(b[1]-a[1])/length
    // Ground under a panel includes slope cuts at either face, not just
    // the centreline. Retain the surveyed cap on two-level pieces.
    let drop=0,shift=0
    const n=Math.ceil(length/1.15)
    for(let s=0;s<=n;s++){
      const p=mix(a,b,s/n)
      let ground=level(p[0],p[1])
      const low=Math.min(ground,level(p[0]-dz*radius,p[1]+dx*radius),level(p[0]+dz*radius,p[1]-dx*radius))
      drop=Math.max(drop,p[2]-low)
      shift=Math.max(shift,ground-p[3]+(type===4?1.29:type===7||code&16?1.02:.16))
    }
    // A portal cut or another storey may be metres away from the mapped
    // support. Omit the uncertain panel instead of erecting a giant skirt.
    if(drop>(bank?3.2:1.55)||shift>1.3){stats.level++;continue}
    for(const p of [a,b]){p[2]-=drop+.26;p[3]+=shift}
    if(Math.abs(a[3]-b[3])>length*.58+.45){stats.slope++;continue}
    const cuts=median?roads.concat(medians):roads
    for(const [start,end] of openings(a,b,radius,cuts,measured)){
      const len=(end-start)*length
      if(len<.48)continue
      const u=mix(a,b,start),v=mix(a,b,end),p=mix(u,v,.5)
      if(doubleBank(u,v,len,banks,measured)){stats.duplicate++;continue}
      if(inBuilding(p[0],p[1],p[2]+.3,radius,p[3]-p[2])){stats.building++;continue}
      out.push([code,u,v])
      if(measured)stats.masonry++
      if(median){
        const point=p=>({x:p[0],z:p[1],y:p[2],leftWalk:0,rightWalk:0})
        medians.push({a:point(u),b:point(v),len,width:2*radius+.05,dx,dz,divider:true,grade:(v[2]-u[2])/len})
        stats.medians++
      }
      stats.types[type]=(stats.types[type]??0)+1
      stats.length+=len
      if(bank)stats.banks++
    }
  }
  if(!out.length)return
  stats.panels+=out.length
  return compress(out,i,j)
}

function compile() {
  const file=readFileSync('.geo/survey-walls.f32')
  if(!file.length||file.length%44)throw Error('Run python scripts/lyon_walls.py')
  const rows=new Float32Array(file.buffer,file.byteOffset,file.byteLength/4)
  const heights=JSON.parse(readFileSync('.geo/wall-heights.json','utf8'))
  const hash=input=>createHash('sha256').update(input).digest('hex')
  if(heights.source!==hash(file)||heights.osmSource!==hash(readFileSync('src/map/enclosures.js','utf8').replaceAll('\r\n','\n')))
    throw Error('Stale source indices. Run python scripts/wall_heights.py before compiling.')
  const stats={panels:0,length:0,banks:0,types:{},level:0,slope:0,building:0,duplicate:0,distant:0,medians:0,masonry:0}
  const out={}
  let n=0
  for(let k=0;k<rows.length;){
    const key=rows[k]
    let end=k+11
    while(end<rows.length&&rows[end]===key)end+=11
    const block=processTile(key,rows.subarray(k,end),stats,heights.panels,k/11)
    if(block)out[key]=block
    k=end
    if(++n%250===0)console.log(n,stats.panels)
  }
  const js='// Métropole de Lyon · scripts/survey-walls.mjs\nexport default '+JSON.stringify(out).replaceAll('","','",\n"')+'\n'
  writeFileSync('src/map/survey-walls.js',js)
  writeFileSync('src/map/wall-heights.js','// Métropole de Lyon · OpenStreetMap contributors · wall_heights.py\nexport default '+JSON.stringify(heights.osm).replaceAll('},"','},\n"')+'\n')
  const report={...stats,tiles:Object.keys(out).length,bytes:Buffer.byteLength(js)}
  writeFileSync('.geo/survey-panels.json',JSON.stringify(report,null,2))
  console.log(report)
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url))compile()
