// Independent verification of the street packs over the entire game extent.
// A change in the renderer must not change the surface under the tyres.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { streetCache, streetVersion } from './street-version.mjs'
import { terrain, streetBorders, evict } from '../src/terrain.js'
import { unpackStreets } from '../src/street-pack.js'
import { vergeHeight } from '../src/verge.js'
import records from '../src/map/breaklines.js'

const raw=process.argv.includes('--source')
const version=streetVersion()
const dir=process.argv.includes('--publish')?'dist/streets/'+version:streetCache(version)
const stats={version,tiles:0,vertices:0,cells:0,faces:0,above:0,below:0,mean:0,peak:0}
const n=121
for(const key of Object.keys(records).map(Number).sort((a,b)=>a-b)){
  const i=Math.round(key/1000),j=key-1000*i
  const x=i*240,z=j*240
  if(raw)evict(x,z)
  const t=raw?terrain(x,z):unpackStreets(readFileSync(dir+'/'+key+'.bin'),key)
  const cuts=raw?streetBorders(t):t.borders
  const {h,openings}=t.tin
  if(!cuts.creases)continue
  const {edges,cells}=cuts.creases
  stats.tiles++
  stats.cells+=cells.size
  for(const k of cells){
    const tris=cuts.get(k)
    const X=x+(k%n)*2,Z=z+Math.floor(k/n)*2
    let area=0
    for(let b=0;b<tris.length;b+=3){
      const a=tris[b],p=tris[b+1],q=tris[b+2]
      const tri=(q[0]-a[0])*(p[2]-a[2])-(p[0]-a[0])*(q[2]-a[2])
      if(!(tri>0))throw Error('Folded ground '+key+'/'+k)
      if(!(a[0]>=X&&a[0]<=X+2&&a[2]>=Z&&a[2]<=Z+2&&Number.isFinite(a[1])))throw Error('Bad XYZ')
      area+=tri*.5
      stats.faces++
    }
    if(Math.abs(area-4)>.00001||openings?.has(k))throw Error('Terrain coverage '+key+'/'+k)
  }
  for(let b=0;b<edges.length;b+=2){
    const id=edges[b],v=edges[b+1],k=Math.floor(id/3),axis=id%3
    const f=Math.round((v&255)*2000/255)/1000
    const X=x+(k%n)*2+(axis===0?0:f), Z=z+Math.floor(k/n)*2+(axis===1?0:f)
    const y=(v>>>8)/1000,base=h[k]+(h[k+(axis===0?n:axis===1?1:n+1)]-h[k])*f/2
    for(const c of [k,k-(axis===0?1:axis===1?n:0)]){
      const hit=vergeHeight(cuts.get(c),X,Z)
      if(!(Math.abs(hit-y)<.00001))throw Error('Shared edge mismatch '+key+'/'+id)
    }
    stats.vertices++
    stats[y>base?'above':'below']++
    stats.mean+=Math.abs(y-base)
    stats.peak=Math.max(stats.peak,Math.abs(y-base))
  }
}
if(!stats.vertices)throw Error('No measured terrain')
stats.mean/=stats.vertices
console.log(stats)
mkdirSync('.geo',{recursive:true})
writeFileSync('.geo/terrain-breaks-audit.json',JSON.stringify(stats,null,2))
