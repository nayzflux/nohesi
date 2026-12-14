// Align native 5 cm survey evidence with the playable upper carriageway.
import { readFileSync, writeFileSync, existsSync } from 'node:fs'
import { deflateSync } from 'node:zlib'
import { network, segmentAt, road, width, nearbySegments } from '../src/road.js'
import { sample } from '../src/surface.js'
import { tileId, hasTile, raw } from '../src/lyon.js'
import { crosswalks } from '../src/pavement.js'
import { surveyMarks } from '../src/ortho.js'
import { paintShape, axisFor, upperSurface, clearOfCrossings, publicLane, routeStamp } from '../src/roadpaint-core.js'

const root=process.env.LYON_ROADPAINT || 'F:/lyon-work/roadpaint'
const {rows,scale,detections}=JSON.parse(readFileSync(root+'/candidates-20.json'))
if(!rows.length||scale!==20)throw Error('Missing native 5 cm observations')
const tiles={}, accepted=[], cache=new Map(),skip={}
const fail=key=>skip[key]=(skip[key]??0)+1
function neighbourhood(key){
  if(cache.has(key))return cache.get(key)
  const crossings=[], signs=[], signals=[]
  for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++){
    const id=key+i*1000+j
    if(!hasTile(id))continue
    const points=raw(id)[5]
    crossings.push(...crosswalks({key:id,points}))
    for(const [kind,x,z] of points){
      if(kind==='give_way') signs.push([x/10,z/10])
      if(kind==='stop') signals.push([x/10,z/10])
    }
    for(const m of surveyMarks(id))if(m.survey.count===1)crossings.push(m)
  }
  const value={crossings,signs,signals}
  cache.set(key,value)
  return value
}
for(const [kind,x,z,alpha,k,pitch,size,confidence] of detections.sort((a,b)=>b[7]-a[7])){
  const row=[kind,Math.round(x*100),Math.round(z*100),Math.round(alpha*1000),
    kind?Math.round(k*100):k,Math.round(pitch*100),Math.round(size*100),Math.round(confidence*100)]
  const m=paintShape(row)
  const key=tileId(m.x,m.z)
  const p=axisFor(m)
  if(!p||!hasTile(key)){fail('direction');continue}
  if(!upperSurface(m,p)){fail('fit');continue}
  const {crossings,signs,signals}=neighbourhood(key)
  if(!clearOfCrossings(m,p.y,crossings)){fail('crossing');continue}
  const near=([u,v])=>Math.hypot(u-m.x,v-m.z)<5.5
  if(!kind && !(signs.some(near)||k>=4&&confidence>.855)){fail('unsigned');continue}
  if(signals.some(near)){fail('stop');continue}
  if(accepted.some(a=>Math.abs(p.y-a.y)<1.5&&Math.hypot(a.x-m.x,a.z-m.z)<(kind&&a.kind?2.36:3.3))){
    fail('occupied');continue
  }
  row.push(p.segment.id,Math.round(p.y*10))
  ;(tiles[key]??=[]).push(row)
  accepted.push({...m,y:p.y,road:p.segment.name,key,row})
}
const encode=v=>deflateSync(JSON.stringify(v),{level:9}).toString('base64')
const packed=encode(tiles)
const lines={}
const traces=existsSync(root+'/traces.json')?JSON.parse(readFileSync(root+'/traces.json')):[]
const decals=new Map()
for(const m of accepted){
  if(!decals.has(m.row[8]))decals.set(m.row[8],[])
  decals.get(m.row[8]).push(m)
}
let dashed=0,solid=0,metres=0
for(const [id,count,index,A,B,D,W,confidence,period] of traces){
  const route=network[id]
  if(!route||A<0||B>A+60000||B>route.size*100+.5||B<=A||W<8||W>23||Math.abs(D)>87)continue
  let ok=true
  const n=Math.ceil((B-A)/78)
  for(let i=0;i<=n&&ok;i++){
    const s=route.start+(A+(B-A)*i/n)/100
    const q=segmentAt(s)
    if(q.id!==id||q.lanes!==count||!publicLane(q)){ok=false;break}
    const off=width(s)*(2*index/count-1)+D/100
    if(Math.abs(off)+W/200>width(s)-.23){ok=false;break}
    const p=road(s,off)
    for(const d of nearbySegments(p.x,p.z,13)){
      if(d.tunnel||Math.max(d.a.y,d.b.y)<p.y+.6)continue
      const hit=sample(d,p.x,p.z)
      if(hit.inside&&Math.abs(hit.c)<hit.half+.5&&hit.y>p.y+.85){ok=false;break}
    }
    for(const m of decals.get(id)??[]){
      if(Math.hypot(m.x-p.x,m.z-p.z)>3)continue
      if(!m.kind||m.polys.some(poly=>poly.some(([x,z])=>Math.hypot(x-p.x,z-p.z)<.62))){
        ok=false;break
      }
    }
  }
  if(!ok)continue
  const data=lines[id]??=[routeStamp(route),{}]
  const lane=data[1][count*10+index]??=[]
  if(lane.length&&A<=lane.at(-1)[1])continue
  lane.push([A,B,D,W,confidence,period])
  metres+=(B-A)/100
  if(period)dashed++
  else solid++
}
const strokes=encode(lines)
const summary={dashed,solid,metres:Math.round(metres),rows:rows.length,arrows:accepted.filter(m=>m.kind).length,yields:accepted.filter(m=>!m.kind).length,
  tiles:Object.keys(tiles).length,lineRoutes:Object.keys(lines).length,bytes:packed.length+strokes.length,skip}
console.log(summary)
if(!summary.arrows||!summary.yields)throw Error('No matching survey')
const source='// Métropole de Lyon / CRAIG, orthophotographie 2023, Licence Ouverte 2.0. Read scripts/geo/roadpaint.md\n'
  +'export default '+JSON.stringify(packed)+'\nexport const strokes='+JSON.stringify(strokes)+'\n'
if(process.argv.includes('--check')){
  if(readFileSync('src/map/roadpaint.js','utf8').replaceAll('\r\n','\n')!==source)throw Error('Stale road paint')
}else writeFileSync('src/map/roadpaint.js',source)
if(process.argv.includes('--report'))writeFileSync(root+'/accepted.json',JSON.stringify({summary,rows,accepted}))
