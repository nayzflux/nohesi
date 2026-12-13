import { mkdirSync,writeFileSync } from 'node:fs'
import { terrain,evict } from '../src/terrain.js'
import { placement } from '../src/placement.js'
import { nearest } from '../src/road.js'
import { size } from '../src/lyon.js'

const output=process.argv[2]??'.tests/city'
const missing=[], summary={}
for(let i=-24; i<30; i++)for(let j=-24;j<32;j++){
  const t=terrain(i*size,j*size)
  if(!t)continue
  const stop=([kind])=>['bus_stop','tram_stop','subway_entrance'].includes(kind)
  if(!t.points.some(stop))continue
  evict(t.x0,t.z0)
  const scheme=placement(t)
  for(const point of scheme.ordered??t.points) {
    if(point[0]==='shop'||point[0]==='crossing')continue
    const site=scheme.place(point)
    if(!stop(point))continue
    const [kind,X,Z,name]=point
    const row=(summary[kind]??={total:0,placed:0,compact:0,moved:0,missing:0})
    row.total++
    const x=X/10,z=Z/10
    if(site) {
      row.placed++
      if(site.compact)row.compact++
      if(Math.hypot(site.x-x,site.z-z)>.15)row.moved++
    } else {
      row.missing++
      missing.push({kind,x,z,name,s:nearest(x,z)?.s})
    }
  }
}
mkdirSync(output,{recursive:true})
console.log(summary,missing.slice(0,4))
writeFileSync(output+'/stops.json',JSON.stringify({summary,missing},null,2))
