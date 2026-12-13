import { network, roadTiles, road, width } from '../src/road.js'
import { terrain, surface, evict } from '../src/terrain.js'
import assert from 'node:assert/strict'

// Sample the actual triangles, including lateral positions and tile boundaries.
const tiles=new Map()
function read(x,z) {
  const tile=terrain(x,z)
  if(!tile)return -Infinity
  if(!tiles.has(tile.key)) {
    surface(tile,{face(){},relief(x,z,stride,n,h,land,color,openings){tiles.set(tile.key,{x,z,stride,n,h,openings})}})
  }
  const {x:x0,z:z0,stride,n,h,openings}=tiles.get(tile.key)
  const u=(x-x0)/stride,v=(z-z0)/stride
  const i=Math.floor(u),j=Math.floor(v),a=u-i,b=v-j,k=i+j*(n+1)
  if(openings?.has(k))return openings.get(k)
  return h[k]*(1-Math.max(a,b))+h[k+n+2]*Math.min(a,b)+(a>b?h[k+1]:h[k+n+1])*Math.abs(b-a)
}
let checks=0,covered=0,clipped=0,streets=0
for(const [key,segments] of [...roadTiles].sort(([a],[b])=>a-b)){
  const {a}=segments[0]
  evict(a.x,a.z)
  for(const seg of segments) {
    for(let d=Math.min(.35,seg.len/2);d<seg.len;d+=3)for(const fraction of [-0.98, -0.5, 0, 0.5, 0.98]){
      const {x,z,y}=road(seg.s + d, width(seg.s + d) * fraction)
      const dh=read(x,z)-y
      if(seg.tunnel && dh>5.85) {covered++;continue}
      checks++
      if(dh>-.015){
        if(!seg.tunnel)streets++
        if(clipped<8) console.log(seg.id,seg.name,x.toFixed(2),z.toFixed(2),y.toFixed(2),dh.toFixed(3),seg.grade)
        clipped++
      }
    }
  }
}
console.log({tiles:tiles.size,checks,covered,clipped,streets,axes:network.length})
assert.equal(clipped,0)
