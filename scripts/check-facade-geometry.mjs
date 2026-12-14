// Validate the real wall builder, including joined surfaces, door recesses,
// clipping at the kerb and the projected extents the renderer consumes.
// node scripts/check-facade-geometry.mjs [tile numbers] [--map=.geo/preview.js]
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { gzipSync } from 'node:zlib'
import { architecture } from '../src/architecture.js'
import { entranceFaces } from '../src/opening-relief.js'
import { probe } from '../src/facades.js'
import { readings } from '../src/apertures.js'
import { evict, terrain } from '../src/terrain.js'
import { prism, roadCandidates } from '../src/clearance.js'
import openings from '../src/map/apertures.js'
import recesses from '../src/map/recess.js'
import tiles from '../src/map/tiles.js'

const args=process.argv.slice(2)
const variant=args.find(s=>s.startsWith('--map='))?.slice(6)
const coverage=args.find(s=>s.startsWith('--coverage='))?.slice(11)
const sample=args.filter(s=>/^-?\d+$/.test(s)).map(Number)
if(variant) {
  const match=readFileSync(variant,'utf8').match(/^export default (\{[\s\S]*\})\s*$/m)
  if(!match)throw Error('Expecting a compilation from facade_compile.py')
  Object.assign(openings,JSON.parse(match[1]))
}
const ids=sample.length ? sample : Object.keys(tiles).map(Number)
  .filter(id=>coverage||openings[id]||recesses[id]).sort((a,b)=>a-b)
if(coverage)mkdirSync(coverage,{recursive:true})
const stats={tiles:0,measurements:0,models:0,footprints:0,rawWalls:0,shared:0,
  mounted:0,with2023:0,previous:0,plain:0,recessed:0,windows:0,shops:0,doors:0,
  slabProfiles:0,continuations:0,entryCuts:0,archedCuts:0,triangles:0,ornaments:0,close:0,
  splitFaces:0,gap:0,intrusions:0,errors:0}
const slow=[],failures=[]
const mat={userData:{}}
const materials={stone:Array(4).fill(mat),quays:mat,hall:mat,church:mat,canut:mat,business:mat,renaissance:mat}
let current
function fail(why,key) {
  stats.errors++
  if(failures.length<50)failures.push({why,tile:current,key})
}
const finite=p=>p.length===3&&p.every(Number.isFinite)
function face(a,b,c,d,colour,material,u,v,uv,attrs) {
  stats.triangles+=d?2:1
  if(!finite(a)||!finite(b)||!finite(c)||(d&&!finite(d)))fail('non-finite vertex')
  if(!material?.userData.survey)return
  if(!attrs||!uv||attrs.length!==(d?8:6)||uv.length!==attrs.length||
    !attrs.every(Number.isFinite)||!uv.every(Number.isFinite))fail('invalid survey attributes')
  const pts=d?[a,b,c,d]:[a,b,c]
  for(const q of roadCandidates(pts,.258,-.36,6.03)){
    if(prism(pts,q,.258,-.36,q.tunnel?6.03:4.13)) {
      stats.intrusions++
      fail('wall in carriageway',{name:q.name,xyz:a})
      break
    }
  }
}
function prop(x,y,z,w,h,d,c,yaw=0,shape,pitch=0,roll=0) {
  stats.ornaments++
  if(!Number.isFinite(x+y+z+w+h+d+yaw+pitch+roll))fail('non-finite ornamental mesh')
  if(shape==='joinery')stats.close++
}
const batch={face,prop,decoration:prop,relief(){}}
function auditCuts(wall,address){
  const {left,right,base,top,plane,dx,dz,entrances}=wall
  const p=(u,y)=>[dx*u-dz*plane,y,dz*u+dx*plane]
  const faces=wall.triangles??[[p(left,base),p(right,base),p(right,top),p(left,top)]]
  const u=p=>p[0]*dx+p[2]*dz
  const area=poly=>{
    let s=0
    const a=poly[0]
    for(let i=2;i<poly.length;i++) {
      const b=poly[i-1],c=poly[i]
      s+=Math.abs((u(b)-u(a))*(c[1]-a[1])-(u(c)-u(a))*(b[1]-a[1]))
    }
    return s*.5
  }
  stats.entryCuts+=entrances.length
  stats.archedCuts+=entrances.filter(p=>p.edges.length>4).length
  for(const poly of faces){
    const original=area(poly)
    let sum=0
    entranceFaces(wall,poly,points=>{sum+=area(points)},(a,b,c,d)=>{
      if(![a,b,c,d].every(finite))fail('invalid reveal',address)
    })
    stats.gap=Math.max(stats.gap,Math.abs(sum-original))
    if(Math.abs(sum-original)>1e-5)fail('lost or duplicated area in doorway',{address,original,sum})
    stats.splitFaces++
  }
}
const start=performance.now()
for (const id of ids) {
  current=id
  const x=Math.round(id/1000),z=id-x*1000
  evict(x*240,z*240)
  const tile=terrain(x*240,z*240)
  if(!tile)throw Error('Unknown tile '+id)
  const survey=readings(tile)
  if(survey)for(const {slots} of survey.lookup.values())stats.measurements+=slots.size
  const entries=[],groups=new Set(),surfaces=new Set()
  probe.wall=(_,group,i,slot,g)=>{
    const address=group+'/'+i
    entries.push([address+'/'+slot,g])
    if(!groups.has(address)){
      groups.add(address)
      stats[group]++
    }
  }
  const old=stats.triangles,oldProps=stats.ornaments
  architecture(tile,batch,materials)
  const surveyRows=[]
  for(const [address,g] of entries) {
    stats.rawWalls++
    const wall=g.surface??g
    if(coverage){
      const {dx,dz,plane,left,right,base,top}=wall
      const u=(left+right)*.5
      // Archive rejected and merged slots as well, so future measurements
      // cannot silently change the denominator when walls become readable.
      const vintage=wall.bands?(wall.record.scan.recent?23:18):0
      const [type,owner,slot]=address.split('/')
      surveyRows.push([type==='models'?0:1,+owner,+slot,
        Math.round((dx*u-dz*plane)*10),Math.round((dz*u+dx*plane)*10),
        Math.round((right-left)*10),Math.round((top-base)*10),
        vintage,+surfaces.has(wall),wall.bands?.reduce((s,r)=>s+r.length,0)??0])
    }
    if(surfaces.has(wall)){stats.shared++;continue}
    surfaces.add(wall)
    if(wall.recess)stats.recessed++
    if(!wall.bands) {
      if(wall.record)stats.previous++
      else stats.plain++
      continue
    }
    stats.mounted++
    if(wall.record.scan.recent)stats.with2023++
    stats.slabProfiles+=wall.record.scan.slabs?.length??0
    for(const row of wall.bands) for(const q of row){
      if(!(q.w>0 && q.h>0 && q.x-q.w*.5>=-.02 && q.x+q.w*.5<wall.right-wall.left+.08 &&
          q.y>=-.02&&q.y+q.h<=wall.top-wall.base+.02))fail('unsupported aperture',{address,q})
      stats[['windows','doors','shops'][q.code&3]]++
      if(q.code&128)stats.continuations++
    }
    if(wall.entrances?.length)auditCuts(wall,address)
  }
  // A custom landmark may replace every ordinary facade in a tile.
  // An empty frame records that it was inspected and clears older rows.
  if(coverage)
    writeFileSync(coverage+'/'+id+'.json.gz',gzipSync(JSON.stringify(surveyRows),{level:3}))
  stats.tiles++
  slow.push({id,triangles:stats.triangles-old,ornaments:stats.ornaments-oldProps})
  if(stats.tiles%100===0)console.log(stats.tiles,'/',ids.length,'tiles,',stats.mounted,'mounted,',
    stats.entryCuts,'physical doorways,',stats.errors,'errors,',Math.round((performance.now()-start)/1000)+' s')
}
delete probe.wall
const heaviest=slow.sort((a,b)=>b.ornaments-a.ornaments).slice(0,20)
mkdirSync('.geo',{recursive:true})
const report='.geo/facade-geometry'+(sample.length?'-sample':'')+'.json'
writeFileSync(report,JSON.stringify({stats,failures,heaviest},null,2))
console.log(stats,heaviest[0])
if(failures.length)throw Error('See '+report+' for the first '+failures.length+' errors')
