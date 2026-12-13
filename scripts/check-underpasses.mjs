// Inspect actual side faces, including walls from the tile on the other
// side of a portal. A test of centreline elevations alone misses these.
import assert from 'node:assert/strict'
import { roadTiles, nearbySegments } from '../src/road.js'
import { terrain, streets, evict } from '../src/terrain.js'
import { prism } from '../src/clearance.js'

const asphalt={}, slabs={}, hits=new Map()
let owner, nearby, walls=0, sections=0, tubes=0, tiles=0
const builder={
  slabs,prop(){},
  inspectSegment(q){
    owner=q
    sections++
    if(q.tunnel)tubes++
    nearby=nearbySegments((q.a.x+q.b.x)/2,(q.a.z+q.b.z)/2,q.len/2+30)
      .filter(j=>j!==q&&(j.tunnel || Math.max(q.a.y,q.b.y)>Math.min(j.a.y,j.b.y)+.5))
  },
  face(a,b,c,d,ink,material){
    if (!owner || !nearby.length || material===asphalt)return
    if(![0x9b9186,0x797470,0x9e958a,0x8a8379,0x55565a,0xaaa18f,0xa39a8b,0xc9c1b5,0xe1d8c6].includes(ink))return
    const points=d?[a,b,c,d]:[a,b,c]
    walls++
    for(const q of nearby){
      const part=prism(points,q,-.35,.32,3.8)
      if(!part)continue
      const depth=Math.max(...part.map(([x,,z])=>q.width-Math.abs((z-q.a.z)*q.dx-(x-q.a.x)*q.dz)))
      const prev=hits.get(q.s)
      if(!prev || depth>prev.depth)hits.set(q.s,{s:q.s,name:q.name,owner:owner.s,ink:ink.toString(16),depth,tunnel:q.tunnel})
    }
  }
}
const focus=process.argv.includes('--portals')
const keys=new Set()
for(const [k,list] of roadTiles)if(!focus || list.some(q=>q.tunnel))
  for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++)keys.add(k+i*1000+j)
for(const key of [...keys].sort((a,b)=>a-b)){
  const q=roadTiles.get(key)?.[0]
  if(!q)continue
  const x=(q.a.x+q.b.x)/2,z=(q.a.z+q.b.z)/2
  if(!terrain(x,z))continue
  evict(x,z)
  owner=null
  streets(terrain(x,z),builder,asphalt)
  tiles++
}
console.log({tiles,sections,tubes,walls,obstructions:hits.size,inTunnels:[...hits.values()].filter(h=>h.tunnel).length})
if(hits.size)console.table([...hits.values()].sort((a,b)=>b.depth-a.depth).slice(0,12))
assert.ok(tubes>100)
assert.equal(hits.size,0)
