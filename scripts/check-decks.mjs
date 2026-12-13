import { network, nearbySegments, junctionTable } from '../src/road.js'
import { mkdirSync, writeFileSync } from 'node:fs'

const survey=process.argv.includes('--survey')
const output=survey?'.geo':process.argv[2]||'.tests/city'
const crossings=[]
let offset=0
if(survey) {
  const count=network.reduce((n,r)=>n+r.segments.length,0)
  const data=new Float64Array(16*count)
  let serial=0
  for(const route of network) {
    for (const [i,q] of route.segments.entries()) {
      q.index=offset
      const flags=(q.fast?1:0)|(q.private?2:0)|(q.major?4:0)
      const limit=junctionTable(route,i)?.008:q.fast?.08:.17
      data.set([q.a.x,q.a.z,q.a.y,q.b.x,q.b.z,q.b.y,q.s,q.len,q.width,q.id,q.order,
        flags,serial+i,limit,q.a.layer??0,q.b.layer??0],offset*16)
      offset++
    }
    serial+=route.samples.length
  }
  writeFileSync(output+'/sections.f64',data)
  await import('./road-section.mjs')
}
const points=[]
let total=0, separated=0, atGrade=0
for(const {segments} of network)for(const a of segments) {
  const x=(a.a.x+a.b.x)/2,z=(a.a.z+a.b.z)/2
  for(const b of nearbySegments(x,z,a.len/2+.1)) {
    if(b.s<=a.s || (b.id===a.id && b.s-a.s<a.len+.01))continue
    const cross=a.dx*b.dz-a.dz*b.dx
    if(Math.abs(cross)<.005)continue
    const dx=b.a.x-a.a.x,dz=b.a.z-a.a.z
    const u=(dx*b.dz-dz*b.dx)/cross,v=(dx*a.dz-dz*a.dx)/cross
    if (u<-.00001||v<-.00001||u>=a.len-.00001||v>=b.len-.00001)continue
    const y=a.a.y+u*a.grade,Y=b.a.y+v*b.grade
    const gap=Math.abs(y-Y)
    if(u<.001&&v<.001&&gap<.05&&(a.a.layer??0)===(b.a.layer??0))continue
    total++
    if(survey)crossings.push([a.index,b.index,u,v])
    if(gap>=4.2){separated++;continue}
    const structure=a.tunnel!==b.tunnel||a.bridge!==b.bridge
    if(gap<.15&&!structure){atGrade++;continue}
    const info=(q,y,d)=>[q.id,q.name,+y.toFixed(2),q.bridge?'bridge':q.tunnel?'tunnel':'surface',+(q.s+d).toFixed(3)]
    points.push({x:+(a.a.x+u*a.dx).toFixed(1),z:+(a.a.z+u*a.dz).toFixed(1),
      gap:+gap.toFixed(2),a:info(a,y,u),b:info(b,Y,v)})
  }
}
mkdirSync(output,{recursive:true})
if(survey)writeFileSync(output+'/crossings.json',JSON.stringify(crossings))
points.sort((a,b)=>a.gap-b.gap)
writeFileSync(output+'/decks.json',JSON.stringify(points,null,2))
console.log({total,separated,atGrade,inspect:points.length})
