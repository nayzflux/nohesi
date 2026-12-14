// Check live placements in the entire packed layer. --sample checks only
// one tile every twenty. --borders also builds the high-detail gutters.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {unpackStreets} from '../src/street-pack.js'
import {streetVersion} from './street-version.mjs'
import { points,panels } from '../src/map/fittings.js'
import { tileId,size,unpack } from '../src/lyon.js'
import { terrain,streetBorders,evict } from '../src/terrain.js'
import { fixtures } from '../src/placement.js'
import { enclosures } from '../src/enclosures.js'
import { volume,obstructs } from '../src/clearance.js'
import { fixtureContact } from '../src/impacts.js'

const ids=new Set(),stats={},sample=process.argv.includes('--sample'),borders=process.argv.includes('--borders')
const seams=process.argv.includes('--seams')
const baked=process.argv.includes('--baked')?'dist/streets/'+streetVersion()+'/':null
const tiles=[...new Set(Object.keys({...points,...panels}).map(Number))].sort((a,b)=>a-b)
let done=0
for(const key of tiles){
  if(seams&&(!points[key]||!unpack(points[key]).some(([code,x,z])=>
    code<=2&&(x%(size*10)===0||z%(size*10)===0))))continue
  if(sample&&done++%20!==0)continue
  if(!sample&&done++%200===0)console.log('tiles',done,'/',tiles.length)
  const u=Math.round(key/1000),v=key-u*1000
  if(sample||done%6===0)evict(u*size,v*size)
  const tile=terrain(u*size,v*size)
  assert.ok(tile)
  if(baked){
    for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++){
      const n=terrain((u+i)*size,(v+j)*size)
      if(!n||n.borders)continue
      const {borders,tin}=unpackStreets(readFileSync(baked+n.key+'.bin'),n.key)
      n.borders=borders
      n.tin=tin
    }
  }else if(borders)streetBorders(tile)
  const planned=fixtures(tile)
  const found=new Map(planned.map(a=>[a.id,a]))
  for(const p of tile.points){
    const code=p[7]?.fitting
    if(!code)continue
    const id=p[0]+':'+p[1]+','+p[2]
    assert.ok(!ids.has(id),id)
    ids.add(id)
    const s=stats[code]??={selected:0,placed:0,fallback:0,atSource:0}
    s.selected++
    const a=found.get(id)
    if(!a){
      if(code<=2)console.log('unplaced stop',key,id,p[3])
      continue
    }
    if(a.compact){
      assert.ok(code<=2&&!a.point[7]?.fitting)
      s.fallback++
      continue
    }
    const {x,z,y,yaw}=a
    const [w,h,d,x0,z0]=p[7].profile
    assert.ok(!obstructs(volume(x,y+h/2,z,w,h,d,yaw),.15,-.31,4.19),id)
    assert.equal(!!fixtureContact({x,y,z,yaw},a),code!==8,id)
    if(Math.hypot(x-x0,z-z0)<.01)s.atSource++
    else assert.ok(code<=2&&Math.hypot(x-x0,z-z0)<=3.26)
    s.placed++
  }
  for(const {p,r,height,radius,len,dx,dz,style,fitting} of enclosures(tile)){
    if(!fitting)continue
    const x=(p[0]+r[0])/2,z=(p[2]+r[2])/2,y=(p[1]+r[1])/2
    assert.equal(tileId(Math.round(20*x)/20,Math.round(20*z)/20),key)
    const box=volume(x,y+height/2,z,2*radius+.14,height+1.15,len+.19,Math.atan2(dx,-dz))
    assert.ok(!obstructs(box,.32,-.4,6.1),JSON.stringify({p,r}))
    const s=stats['line '+style]??={count:0,m:0}
    s.count++
    s.m+=len
  }
}
console.table(stats)
if(!sample&&!seams)for(const kind of [1,2]){
  const {selected,placed,fallback}=stats[kind]
  assert.equal(placed+fallback,selected,'A surveyed stop has neither shelter nor post')
}
