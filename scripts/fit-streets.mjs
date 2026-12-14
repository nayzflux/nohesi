// Rebuild lateral constraints from the unmodified road axes. A changed
// alignment or a refreshed CityGML extract requires a new run.
import { writeFileSync } from 'node:fs'
import { unpack } from '../src/lyon.js'
import models from '../src/map/models.js'
import overrides from '../src/map/clearances.js'
import kerbs from '../src/map/kerbs.js'
kerbs.data=''
for (const k of Object.keys(overrides)) delete overrides[k]
const { network,nearbySegments }=await import('../src/road.js')
const limits=new Map()
let walls=0, matched=0
function measure(ax,az,bx,bz,bottom,top) {
  const dx=bx-ax,dz=bz-az,len=Math.hypot(dx,dz)
  if(len<1.6 || top-bottom<1.3)return
  walls++
  for(const q of nearbySegments((ax+bx)/2,(az+bz)/2,len/2+6)) {
    if(q.fast||q.tunnel||q.bridge||q.major||q.lanes>2||q.id===0)continue
    const along=dx*q.dx+dz*q.dz
    if(Math.abs(along)<len*.94)continue
    const u=ax-q.a.x,v=az-q.a.z
    const a=u*q.dx+v*q.dz,b=a+along
    const from=Math.max(0,Math.min(a,b)),to=Math.min(q.len,Math.max(a,b))
    if(to-from<Math.min(.85,q.len*.55))continue
    const y=q.a.y+q.grade*(from+to)/2
    if(bottom>y+1.6 || top<y+.8)continue
    const start=v*q.dx-u*q.dz,rate=(dz*q.dx-dx*q.dz)/along
    const at=t=>start+(t-a)*rate
    const l=at(from),r=at(to)
    if(l*r<0)continue
    const d=Math.min(Math.abs(l),Math.abs(r))
    if(d<.32||d>=Math.max(q.width,q.a.half??0,q.b.half??0)+.34)continue
    const floor=q.lanes===1?1.32:2.18
    const limit=Math.max(floor,d-.34)
    if(limit>=Math.max(q.width,q.a.half??0,q.b.half??0)-.025)continue
    matched++
    for(const node of [q.a,q.b])limits.set(node,Math.min(limits.get(node)??Infinity,limit))
  }
}

for(const tile of Object.values(models))for(const [bridge,xyz,idx] of unpack(tile)){
  if(bridge)continue
  for(let i=0;i<idx.length;i+=3) {
    const a=3*idx[i],b=3*idx[i+1],c=3*idx[i+2]
    const u=xyz[b]-xyz[a],h=xyz[b+1]-xyz[a+1],v=xyz[b+2]-xyz[a+2]
    const x=xyz[c]-xyz[a],y=xyz[c+1]-xyz[a+1],z=xyz[c+2]-xyz[a+2]
    if((u*z-v*x)**2>.018*((h*z-v*y)**2+(u*y-h*x)**2))continue
    const ab=u*u+v*v,ac=x*x+z*z,bc=(u-x)**2+(v-z)**2
    const j=bc>ab&&bc>ac?b:a,k=ab>=bc&&ab>=ac?b:c
    measure(xyz[j]/10,xyz[j+2]/10,xyz[k]/10,xyz[k+2]/10,
      Math.min(xyz[a+1],xyz[b+1],xyz[c+1])/10,Math.max(xyz[a+1],xyz[b+1],xyz[c+1])/10)
  }
}
const data={},report=[]
let nodes=0
for(const {id,segments,samples,loop} of network){
  if(loop||!samples.some(n=>limits.has(n)))continue
  const original=samples.map((p,i)=>p.half??segments[i-1].width)
  const half=samples.map((p,i)=>Math.min(original[i],limits.get(p)??Infinity))
  // Approach constrictions progressively without ever widening a street.
  for(let i=1;i<half.length;i++)half[i]=Math.min(half[i],half[i-1]+segments[i-1].len*.14)
  for(let i=half.length-1;i>0;i--)half[i-1]=Math.min(half[i-1],half[i]+segments[i-1].len*.14)
  const changes=[]
  for(let i=0;i<half.length;i++){
    if(half[i]>=original[i]-.02)continue
    changes.push(i,Math.round(100*half[i]))
    nodes++
  }
  if(!changes.length)continue
  data[id]=[samples.length,...changes]
  if([5083,5139,5168,5173,6119,6123,6154,6155,6187].includes(id)){
    report.push({id,name:segments[0].name,nodes:changes.length/2,was:Math.min(...original)*2,now:+(Math.min(...half)*2).toFixed(2)})
  }
}
console.table(report)
console.log({walls,matched,nodes,routes:Object.keys(data).length})
if(process.argv.includes('--write'))writeFileSync('src/map/clearances.js','// scripts/fit-streets.mjs --write\nexport default '+JSON.stringify(data)+'\n')
