// Bake only named, physically fitted storefronts. A search result belongs
// to the public road its door opens onto, not to the closest car park.
import assert from 'node:assert/strict'
import { readFileSync, writeFileSync } from 'node:fs'
import { deflateSync } from 'node:zlib'
import { size, unpack } from '../src/lyon.js'
import { terrain, evict } from '../src/terrain.js'
import { nearest } from '../src/road.js'
import { architecture } from '../src/architecture.js'
import { shopLocations } from '../src/storefronts.js'
import tiles from '../src/map/tiles.js'
import stores from '../src/map/commerce.js'

const wall={userData:{}}
const materials={stone:Array(4).fill(wall),business:wall,church:wall,hall:wall,quays:wall,renaissance:wall,canut:wall}
const batch={prop(){},face(){}}
const keys=Object.keys(tiles).map(Number).sort((a,b)=>a-b)
const stats={tiles:0,fronts:0,named:0,shops:0,numbers:0,extra:0}
const rows=[], streets=new Map()
for(const key of keys){
  if(!stores[key]&&!unpack(tiles[key])[5].some(p=>p[0]==='shop'))continue
  const i=Math.round(key/1000),j=key-1000*i
  const x=(i+.5)*size,z=(j+.5)*size
  evict(x,z)
  for(let di=-1;di<=1;di++)for(let dj=-1;dj<=1;dj++){
    const t=terrain(x+di*size,z+dj*size)
    if(t && !t.fronts)architecture(t,batch,materials)
  }
  for(const shop of shopLocations(terrain(x,z))){
    stats.fronts++
    const {text,wall,x:cx,z:cz,y,source,number}=shop
    if(!shop.named&&!source)continue
    const name=text.trim().replace(/\s+/gu,' ')
    if(name.length<2||name.length>90||!/[\p{L}]/u.test(name))continue
    stats.named++
    const front=nearest(cx,cz,-1,50,wall.street,y,q=>!q.tunnel&&!q.bridge&&!q.private&&!q.fast)
    if(!front||!front.segment.name||/^(Route à |Bretelle$)/.test(front.segment.name))continue
    const street=front.segment.name
    if(!streets.has(street))streets.set(street,streets.size)
    rows.push([name,streets.get(street),number||'',Math.round(cx*10),Math.round(cz*10)])
    stats.shops++
    if(number)stats.numbers++
    if(source)stats.extra++
  }
  if(++stats.tiles%200===0)console.log(stats)
}
const encoded=deflateSync(Buffer.from(JSON.stringify([[...streets.keys()],rows])),{level:9}).toString('base64')
const text='// Named storefronts · © OpenStreetMap contributors, BAN, Sirene · scripts/shop-search.mjs\nexport default '+JSON.stringify(encoded)+'\n'
console.log({...stats,streets:streets.size,bytes:Buffer.byteLength(text)})
assert.ok(rows.length>500 && stats.extra>0)
const path='src/map/shop-search.js'
if(process.argv.includes('--check')) assert.ok(readFileSync(path,'utf8').replace(/\r/g,'')===text,'Stale storefront index')
else writeFileSync(path,text)
