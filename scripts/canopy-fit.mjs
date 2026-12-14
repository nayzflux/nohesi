// Resolve the ODbL 2018 / CRAIG 2023 candidate layers against the
// actual game scene, including streamed tile seams. No street rebake.
import { readFileSync, writeFileSync, existsSync } from 'node:fs'
import { gzipSync } from 'node:zlib'
import { unpackStreets } from '../src/street-pack.js'
import { terrain, landHeight, inWater, evict } from '../src/terrain.js'
import { fixtures, inBuilding } from '../src/placement.js'
import { blockedByFence } from '../src/enclosures.js'
import { treeDimensions } from '../src/tree.js'
import { coverRadius } from '../src/tree-understory.js'
import { clearOfDecks } from '../src/tree-clearance.js'
import { nearbySegments, walkWidth } from '../src/road.js'
import { onPlatform } from '../src/stations.js'
import { sample } from '../src/surface.js'
import { pathProfiles } from '../src/path-profiles.js'
import { observedWalk } from '../src/paths.js'
import garden from '../src/map/squares-garden.js'
import { streetCache,streetVersion } from './street-version.mjs'

const cache=process.env.LYON_CANOPY??(process.platform==='win32'?'F:/lyon-work/canopy':'.geo/canopy')
const version=process.argv[2]??streetVersion()
const streets=streetCache(version)
const input=readFileSync(cache+'/strata.i32')
const rows=new Map(),output={},totals={sources:input.length/32,kept:[0,0,0,0],shaded:0,aligned:0}
const reject=reason=>{totals[reason]=(totals[reason]??0)+1}
if(!input.length||input.length%32)throw Error('Missing strata data')
for(let i=0;i<input.length;i+=32){
  const [X,Z,kind,H,axis,shade,priority,base]=new Int32Array(input.buffer,input.byteOffset+i,8)
  const key=Math.floor(X/2400)*1000+Math.floor(Z/2400)
  const x=X/10,z=Z/10,h=H/10
  if(!rows.has(key))rows.set(key,[])
  rows.get(key).push({X,Z,x,z,h,H,kind,axis,shade,priority,base:base/10,r:coverRadius(kind,h)})
}

function preload(i,j){
  const list=[]
  for(let di=-1;di<=1;di++)for(let dj=-1;dj<=1;dj++){
    const tile=terrain((i+di)*240+120,(j+dj)*240+120)
    if(!tile)continue
    if(!tile.borders){
      const file=streets+'/'+tile.key+'.bin'
      if(!existsSync(file))throw Error('Missing cached street geometry '+file)
      const {borders,tin}=unpackStreets(readFileSync(file),tile.key)
      tile.borders=borders
      tile.tin=tin
    }
    list.push(tile)
  }
  return list
}

// Keep paths and stairs open, including measured replacements with a
// slightly different alignment from the OSM trail excluded in Python.
function pathsAround(tile,near){
  const links=[]
  for(const other of near)for(const path of pathProfiles(other)){
    const [kind,w,bridge,p]=path
    if(bridge)continue
    const measured=observedWalk(other,path)
    const half=(measured?.width||w/10||({rail:3.2,tram:3.2,pedestrian:4,steps:2.45,cycleway:2.7}[kind]??1.75))/2
    let a
    const count=measured?measured.line.length:p.length/2
    for(let i=0;i<count;i++){
      const b=measured?measured.line[i]:{x:p[2*i]/10,z:p[2*i+1]/10}
      const edge=3+Math.max(a?.half??half,b.half??half)
      if(a&&Math.min(a.x,b.x)<tile.x0+240+edge&&Math.max(a.x,b.x)>tile.x0-edge&&
        Math.min(a.z,b.z)<tile.z0+240+edge&&Math.max(a.z,b.z)>tile.z0-edge){
        const dx=b.x-a.x,dz=b.z-a.z
        links.push({x:a.x,z:a.z,dx,dz,l2:Math.max(.00001,dx*dx+dz*dz),r:edge-2.78})
      }
      a=b
    }
  }
  return links
}
function crossing(p,paths) {
  for(const q of paths){
    const x=p.x-q.x,z=p.z-q.z
    const t=Math.max(0,Math.min(1,(x*q.dx+z*q.dz)/q.l2))
    if((x-q.dx*t)**2+(z-q.dz*t)**2<(p.r+q.r)**2)return true
  }
  return false
}

function blocked(p,placed){
  for(const a of placed){
    if(a.platform){
      if(onPlatform(a,p.x,p.z,p.r+.23))return true
      continue
    }
    const d=(p.x-a.x)**2+(p.z-a.z)**2
    if(d>144)continue
    const tree=a.kind==='tree'||a.kind==='wood'
    const radius=tree?Math.max(.74,treeDimensions(a.point).diameter*(p.kind===1?.1:.24)):
      Math.max(.61,a.radius??0)
    if(d<(radius+p.r+.16)**2)return true
  }
  return false
}
function site(p,tile,near,paths){
  const {x,z,r,h}=p
  const y=landHeight(x,z)
  if(!Number.isFinite(y)||Math.abs(y-p.base)>1.65||inWater(x,z))return 'level'
  if(!clearOfDecks(tile,x,y,z,r,h))return 'deck'
  for(const q of nearbySegments(x,z,20)){
    const s=sample(q,x,z)
    if(Math.abs(y-s.y)>(q.tunnel?6.2:3.4))continue
    const gap=Math.abs(s.c)-s.half
    if(s.inside&&gap<r+.29+walkWidth(q,Math.sign(s.c),s.t))return 'kerb'
  }
  if(crossing(p,paths))return 'path'
  if(inBuilding(x,z,y,r+.23,h+.18))return 'building'
  for(const [a,b] of [[r,0],[-r,0],[0,r],[0,-r]]){
    const u=x+a*.7,v=z+b*.7
    if(Math.abs(y-landHeight(u,v))>.09+h*.19||inWater(u,v))return 'slope'
  }
  if(blockedByFence(x,z,y,0,2*r,2*r,h))return 'wall'
  for(const t of near){
    if(x<t.x0-38||x>t.x0+278||z<t.z0-38||z>t.z0+278)continue
    if(blocked(p,fixtures(t)))return 'fixture'
  }
  // The garden's individual flowerbeds are decorative and consequently
  // absent from the collidable fixture list.
  for(const [u,v] of garden.beds)if((x-u)**2+(z-v)**2<=(r+1.1)**2)return 'fixture'
}

const accepted=new Map()
function separated(p) {
  const i=Math.floor(p.x/6),j=Math.floor(p.z/6)
  for(let a=i-1;a<=i+1;a++)for(let b=j-1;b<=j+1;b++){
    const points=accepted.get(a*10000+b)
    if(points?.some(q=>(q.x-p.x)**2+(q.z-p.z)**2<(q.r+p.r+1.4)**2))return false
  }
  const k=i*10000+j
  if(!accepted.has(k))accepted.set(k,[])
  accepted.get(k).push(p)
  return true
}

let count=0
for(const key of [...rows.keys()].sort((a,b)=>a-b)){
  const i=Math.round(key/1000),j=key-i*1000
  evict(i*240+120,j*240+120)
  const tile=terrain(i*240+120,j*240+120)
  if(!tile)continue
  const near=preload(i,j)
  const paths=pathsAround(tile,near)
  const data=[]
  // Interleave layer budgets so dense shrub patches do not erase herbs.
  const byKind=[0,0,0,0]
  for(const p of rows.get(key).sort((a,b)=>b.priority-a.priority)){
    if(byKind[p.kind]>=[0,13,16,30][p.kind]){reject('budget');continue}
    const reason=site(p,tile,near,paths)
    if(reason){reject(reason);continue}
    if(!separated(p)){reject('duplicate');continue}
    const xy=(p.X-i*2400)|((p.Z-j*2400)<<12)
    const flags=p.H|(p.kind<<5)|(p.axis<<7)|(p.shade<<11)
    data.push(xy&255,(xy>>8)&255,xy>>16,flags&255,flags>>8)
    totals.kept[p.kind]++
    totals.shaded+=p.shade
    if(p.axis)totals.aligned++
    byKind[p.kind]++
  }
  if(data.length)output[key]=Buffer.from(data).toString('base64')
  if(++count%250===0)console.log(count,'/',rows.size,totals.kept)
}
const text='// Métropole de Lyon · Bellec & Boutreux 2021 · ODbL · scripts/canopy-fit.mjs\nexport default '+
  JSON.stringify(output).replaceAll('","','",\n"')+'\n'
const report={...totals,version,bytes:Buffer.byteLength(text),gzip:gzipSync(text).length,tiles:Object.keys(output).length}
console.log(report)
if(report.tiles<500||report.gzip>800000)throw Error('Unexpected vegetation coverage')
writeFileSync(cache+'/fit-report.json',JSON.stringify(report,null,2))
writeFileSync('src/map/canopy-ground.js',text)
