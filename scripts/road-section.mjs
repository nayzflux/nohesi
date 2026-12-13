// Raw, unrounded cross sections shared by the weld builder and its audit.
// Each row identifies the tile & its local segment. No runtime network IDs
// are inferred by matching street names or rounding a pair of GPS points.
import { writeFileSync } from 'node:fs'
import kerbs from '../src/map/kerbs.js'

const measuring=process.argv.includes('--kerbs')
if(measuring)kerbs.data=''
const {roadTiles, walkWidth, network}=await import('../src/road.js')

const count=network.reduce((n,r)=>n+r.segments.length,0)
const data=new Float64Array(count*26)
let i=0
for(const [tile,street] of roadTiles) {
  for(const [index,q] of street.entries()) {
    const {a,b,dx,dz,width,id,bridge,tunnel,fast,one,major}=q
    const flags=Number(bridge)|(Number(tunnel)<<1)|(Number(fast)<<2)|
      (Number(!!a.cap)<<3)|(Number(!!b.cap)<<4)|(Number(!!a.previous)<<5)|
      (Number(q.private)<<6)|(Number(one)<<7)|(Number(major)<<8)
    data.set([a.x,a.z,a.y,b.x,b.z,b.y,a.half??width,b.half??width,
      a.nx??-dz,a.nz??dx,b.nx??-dz,b.nz??dx,id,flags,q.s,q.len,
      a.previous?.dx??dx,a.previous?.dz??dz,walkWidth(q,-1,0),walkWidth(q,1,0),
      walkWidth(q,-1,1),walkWidth(q,1,1),tile,index,q.order,q.lanes],i)
    i+=26
  }
}
writeFileSync(measuring?'.geo/pcrs-roads.f64':process.argv.includes('--survey')?'.geo/controls.f64':'.geo/road-section.f64',data)
console.log(count,'cross sections')
