// Road mask for the orthophoto detector. Local x/z in metres, radius includes a shoulder.
import { network } from '../src/road.js'
import { writeFileSync } from 'node:fs'

const mask = []
for(const route of network) for(const q of route.segments){
  if(q.fast || q.tunnel || q.private) continue
  mask.push(q.a.x, q.a.z, q.b.x, q.b.z, Math.max(q.a.half??q.width,q.b.half??q.width)+1)
}
writeFileSync('.geo/ortho-roads.bin',new Float32Array(mask))
console.log(mask.length / 5,'segments')
