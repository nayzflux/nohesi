import { network, roadTiles } from '../src/road.js'
import { frame, surfaceY } from '../src/surface.js'
import { terrain, streetBorders, evict, stride } from '../src/terrain.js'
import { size } from '../src/lyon.js'
import { vergeHeight } from '../src/verge.js'
import { readFileSync, existsSync } from 'node:fs'
import { unpackStreets } from '../src/street-pack.js'
import { streetVersion, streetCache } from './street-version.mjs'
const cache = streetCache(streetVersion()) + '/'
import assert from 'node:assert/strict'

// Sample the actual triangles, including lateral positions and tile boundaries.
const tiles=new Set()
let removed=0, edge=0
function read(x,z) {
  const tile=terrain(x,z)
  if(!tile)return -Infinity
  if(!tile.borders) {
    const file=cache+tile.key+'.bin'
    if(existsSync(file)){
      const {borders,tin}=unpackStreets(readFileSync(file),tile.key)
      tile.borders=borders
      tile.tin=tin
    } else streetBorders(tile)
    tiles.add(tile.key)
  }
  const {x0,z0,tin:{h,openings}}=tile,n=size/stride
  const u=(x-x0)/stride,v=(z-z0)/stride
  const i=Math.floor(u),j=Math.floor(v),a=u-i,b=v-j,k=i+j*(n+1)
  if(openings?.has(k))return openings.get(k)
  const tris=tile.borders.get(k)
  if(tris){
    const y=vergeHeight(tris,x,z)
    if(y===undefined){removed++;return -Infinity}
    edge++
    return y
  }
  return h[k]*(1-Math.max(a,b))+h[k+n+2]*Math.min(a,b)+(a>b?h[k+1]:h[k+n+1])*Math.abs(b-a)
}
const focus=process.argv.includes('--structures')
let checks=0,covered=0,clipped=0,streets=0,bridges=0
for(const [key,segments] of [...roadTiles].sort(([a],[b])=>a-b)){
  const {a}=segments[0]
  evict(a.x,a.z)
  for(const seg of segments) {
    if(focus && !seg.tunnel && !seg.bridge)continue
    for(let d=Math.min(.35,seg.len/2);d<seg.len;d+=3)for(const fraction of [-0.98, -0.5, 0, 0.5, 0.98]){
      // Sample between the actual mitered cross sections. Perpendicular
      // offsets from the old axis can fall on a footway in a tight bend.
      const {a,b}=seg, f=frame(seg), t=d/seg.len
      const x=(a.x+f.nax*f.wa*fraction)*(1-t)+(b.x+f.nbx*f.wb*fraction)*t
      const z=(a.z+f.naz*f.wa*fraction)*(1-t)+(b.z+f.nbz*f.wb*fraction)*t
      const terrainY=read(x,z)
      const y=terrainY===-Infinity ? a.y+seg.grade*d : surfaceY(seg,x,z)
      const dh=terrainY-y
      if(seg.tunnel && dh>5.85) {covered++;continue}
      checks++
      if(dh>-.015){
        if(!seg.tunnel)streets++
        if(seg.bridge)bridges++
        if(focus||clipped<12) console.log(seg.s,seg.name,x.toFixed(2),z.toFixed(2),y.toFixed(2),dh.toFixed(3),seg.tunnel,seg.bridge)
        clipped++
      }
    }
  }
}
console.log({tiles:tiles.size,checks,removed,edge,covered,clipped,streets,bridges,axes:network.length})
assert.equal(clipped,0)
