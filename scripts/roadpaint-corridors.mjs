// Local road coordinates for selecting only the public surface in the COG.
// The row order also serves as a temporary survey ID during extraction.
import { mkdirSync, writeFileSync } from 'node:fs'
import { network } from '../src/road.js'

const root=process.env.LYON_ROADPAINT || 'F:/lyon-work/roadpaint'
mkdirSync(root,{recursive:true})
const rows=[]
for (const route of network) for(const q of route.segments) {
  if(q.tunnel || q.private || q.divider || q.len<.03)continue
  rows.push(q.a.x,q.a.z,q.b.x,q.b.z,q.a.half??q.width,q.b.half??q.width,
    q.a.y,q.b.y,q.id,q.s-route.start,q.lanes,Number(q.one)+2*Number(q.fast)+4*Number(q.bridge)+8*Number(q.major))
}
writeFileSync(root+'/corridors.bin',new Float32Array(rows))
console.log(rows.length/12,'survey segments')
