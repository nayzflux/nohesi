// Join anonymous sight lines to the road network. Run after signposts_osm.py
// and signposts.py. Always start with original point IDs, never a previous
// signpost overlay. No online services are involved in this stage.
import {readFileSync,writeFileSync} from 'node:fs'
import tiles from '../src/map/tiles.js'
import {tileId,unpack} from '../src/lyon.js'
import {equipmentPoints} from '../src/equipment.js'
import {nearest,nearbySegments,width,road,axis,delta} from '../src/road.js'
import {ground,inWater,evict} from '../src/terrain.js'
import {inBuilding} from '../src/placement.js'
import {volume,obstructs} from '../src/clearance.js'
import {controlApproaches} from '../src/signals.js'

const root=process.env.LYON_SIGNPOSTS||'F:/lyon-work/signposts'
const load=name=>JSON.parse(readFileSync(root+'/'+name+'.json','utf8'))
const directions=load('directions'), rays=load('triangulated')
const stats={},tilesOut={},report={stats}
const inc=(key,type)=>{
  const c=stats[key]??={}
  c[type]=(c[type]??0)+1
}
const tags={stop:'AB4',give_way:'AB3a',traffic_signals:'signal'}
const index=new Map(),cells=new Map()
const dist=(a,b)=>Math.hypot(a.x-b.x,a.z-b.z)
const key=(x,z)=>Math.floor(x/20)*10000+Math.floor(z/20)
function indexPoint(p){
  const id=key(p.x,p.z)
  if(!cells.has(id))cells.set(id,[])
  cells.get(id).push(p)
}
function close(p,r){
  const out=[]
  for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++){
    for(const a of cells.get(key(p.x,p.z)+10000*i+j)??[])
      if(dist(p,a)<=r)out.push(a)
  }
  return out
}
const encode=a=>Math.round(Math.atan2(Math.sin(a),Math.cos(a))*1000)
function emit(p,heading,dir=0){
  if(p.applied)return
  const record=[p.kind,p.X,p.Z,p.extra,encode(heading),dir]
  ;(tilesOut[p.tile]??=[]).push(record)
  p.applied=record
}
const tokens={stop:'AB4',give_way:'AB3a',no_entry:'B1'}
for(const [id,bytes] of Object.entries(tiles)){
  const tile=Number(id)
  const source=equipmentPoints(tile,unpack(bytes)[5])
  for(const [kind,X,Z,extra,,,pole] of source){
    if(kind!=='sign'&&!tags[kind]&&kind!=='crossing')continue
    if(kind==='stop'&&extra)continue
    const raw=(extra||'').replace(/^FR:/i,'').split(/[,;]/)[0]
    const code=tags[kind]??tokens[raw]??raw
    const p={kind,X,Z,x:X/10,z:Z/10,tile,extra:extra||'',code,pole}
    const name=kind+','+X+','+Z
    index.set(name,index.has(name)?null:p)
    indexPoint(p)
  }
}

// A direction belongs to the original way. Preserve it only on an
// unambiguous motor road, matching the runtime projection in signals.js.
const allowed=q=>!q.tunnel&&!q.private
const eligible=q=>allowed(q)&&!q.fast&&!q.bridge
const ambiguity=(p,hit)=>nearbySegments(p.x,p.z,hit.distance+.8).some(q=>{
  if(q.id===hit.segment.id||q.private)return false
  const s=Math.max(0,Math.min(q.len,(p.x-q.a.x)*q.dx+(p.z-q.a.z)*q.dz))
  return Math.abs(q.a.y+s*q.grade-hit.y)>1.65||Math.abs(Math.cos(q.yaw-hit.yaw))<.94
})
for(const [kind,X,Z,yaw] of directions){
  const p=index.get(kind+','+X+','+Z)
  if(!p)continue
  const hit=nearest(p.x,p.z,-1,16,-1,undefined,allowed)
  if(!hit||!eligible(hit.segment)||hit.distance>width(hit.s)+.65||
    Math.abs(Math.cos(hit.yaw-yaw))<.955||ambiguity(p,hit))continue
  const dir=Math.cos(hit.yaw-yaw)>0?1:-1
  if(hit.segment.one && dir!==(p.code==='B1'?-1:1))continue
  if(kind==='sign'&&p.code!=='B1'&&!['AB4','AB3a'].includes(p.code)&&!p.extra.match(/^FR:/i))continue
  const rule=kind!=='sign'?kind:p.code==='AB4'?'stop':p.code==='AB3a'?'give_way':null
  if(rule&&!controlApproaches(rule,hit,p.x,p.z).some(a=>a.dir===dir)){
    inc('noMatchingApproach',kind)
    continue
  }
  const heading=hit.yaw+(dir<0?Math.PI:0)
  emit(p,heading,dir)
  inc('explicit',kind)
  if(dir<0)inc('reverse',kind)
  if(p.pole)inc('pcrsAnchor',kind)
}

const normal=s=>s.split(',')[0].toLowerCase()
const seen=[]
const visual=new Set(['B1','B6a1','B6d','A13a','B30','B52','C20a','C13a','C1a',
  'B14[30]','B14[50]','B14[70]','B27a','C113','C115','A13b'])
function fit([tag,x,z,view,count,rms,certainty,year]){
  const code=tag.split(',')[0], p={x,z}
  const neighbours=close(p,18)
  const same=neighbours.filter(o=>normal(o.code)===normal(code))
    .sort((a,b)=>dist(p,a)-dist(p,b))
  const found=same[0]
  inc('triangulated',code)
  if(found&&found.kind!=='add'&&dist(found,p)<=7)inc('matched7m',code)
  if(found&&found.kind!=='add'&&dist(found,p)<=4)inc('matched4m',code)
  if(code==='signal'){
    const pole=neighbours.find(o=>o.kind==='traffic_signals'&&o.pole&&
      Math.hypot(o.pole[0]-x,o.pole[1]-z)<4)
    if(pole)inc('poleMatch',code)
    return
  }
  if(count<3||rms>.45||certainty<.97||year<2023)return
  if(found&&dist(found,p)<=7){
    // The classified approach can orient an existing sign but cannot
    // override OSM tags, change the controlled direction or invent a rule.
    if(found.kind==='add'||found.applied||same.length>1&&dist(same[1],p)<9||
        rms>.32||count<4)return
    const t=nearest(found.x,found.z,-1,16,-1,undefined,allowed)
    if(!t||!eligible(t.segment)||ambiguity(found,t)||Math.abs(Math.cos(t.yaw-view))<.86)return
    const dir=Math.cos(t.yaw-view)>0?1:-1
    if(t.segment.one&&(code==='B1'?dir>0:dir<0))return
    const heading=t.yaw+(dir<0?Math.PI:0)
    emit(found,heading)
    inc('photoHeading',code)
    return
  }
  if(!visual.has(code)||same.length||neighbours.some(o=>o.kind!=='crossing'&&dist(p,o)<6))return
  if(tag==='C20a'){
    const walks=neighbours.filter(o=>o.kind==='crossing'&&dist(p,o)<10)
    if(!walks.length||walks.some(o=>(o.X+o.Z)%2===0))return
  }
  // A triple is useful only at a tighter surveyed kerb, with much less
  // residual error and at least 99% median classification confidence.
  const triple=count===3
  if(rms>(triple?.16:.32)||certainty<(triple?.99:.98)||year<2024)return
  // Only surface roads can acquire a pole from a 2D sight line. Multiple
  // road levels or credible competing directions imply no change.
  let best
  for(const q of nearbySegments(x,z,13)){
    if(!eligible(q))return
    const along=Math.max(0,Math.min(q.len,(x-q.a.x)*q.dx+(z-q.a.z)*q.dz))
    const s=q.s+along
    const cosine=Math.cos(q.yaw-view)
    if(Math.abs(cosine)<(triple?.91:.80))continue
    const dir=cosine>0?1:-1
    if(code==='B1'){
      if(!q.one||dir!==-1)continue
      const r=axis(s)
      if(!r.nodes.some(n=>Math.abs(delta(n.s,s))<15)&&Math.abs(s-r.end)>14)continue
    }else if(q.one&&dir<0)continue
    const offset=(z-q.a.z)*q.dx-(x-q.a.x)*q.dz
    const side=offset<0?-1:1
    if(Math.abs(offset)<.8||!q.one&&side!==dir)continue
    const target=road(s,side*(width(s)+.8))
    const gap=dist(p,target)
    if(gap>(triple?1.6:2.65))continue
    const score=gap+4*(1-Math.abs(cosine))
    if(!best||score<best.score)best={score,heading:q.yaw+(dir<0?Math.PI:0),target,q}
  }
  if(!best)return
  const {target,heading,q}=best
  const X=Math.round(target.x*10),Z=Math.round(target.z*10)
  const post={kind:'add',code,tile:tileId(X/10,Z/10),X,Z,x:X/10,z:Z/10,extra:tag}
  if(!tiles[post.tile]||inWater(post.x,post.z)||Math.abs(ground(post.x,post.z)-target.y)>1.1)return
  const hit=nearest(post.x,post.z,-1,18,-1,undefined,allowed)
  if(hit?.segment.id!==q.id||ambiguity(post,hit))return
  if(close(post,12).some(o=>normal(o.code)===normal(code)||o.kind!=='crossing'&&dist(post,o)<4.5))return
  if(inBuilding(post.x,post.z,target.y,.48,2.85)||
     obstructs(volume(post.x,target.y+1.4,post.z,.8,2.8,.26,heading),.2,-.32,4.2))return
  emit(post,heading)
  indexPoint(post)
  inc('added',tag)
  seen.push([tag,post.X,post.Z,count,rms,certainty,year,Math.round(dist(post,p)*100)])
}
let region
for(const record of rays){
  const [,x,z]=record
  const key=Math.floor(x/1200)*100+Math.floor(z/1200)
  if(region!==key){evict(x,z);region=key}
  fit(record)
}
report.additions=seen
report.records=Object.values(tilesOut).reduce((n,r)=>n+r.length,0)
const js='// Generated by scripts/signposts.mjs. OSM contributors (ODbL), Panoramax IGN & OSM France (LO 2.0).\nexport default '+JSON.stringify(tilesOut)+'\n'
console.log(JSON.stringify({...report,additions:seen.length,bytes:js.length},null,2))
if(process.argv.includes('--write')){
  writeFileSync(root+'/audit.json',JSON.stringify(report))
  writeFileSync('src/map/signposts.js',js)
}
