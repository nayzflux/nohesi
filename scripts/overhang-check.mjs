// Replay every candidate against the actual facade engine (offline packs).
import assert from 'node:assert/strict'
import {readFileSync,writeFileSync} from 'node:fs'
import {architecture} from '../src/architecture.js'
import {terrain,evict} from '../src/terrain.js'
import {overhangProbe} from '../src/overhangs.js'
import measures from '../src/map/overhangs.js'

const wall={userData:{}}
const materials={stone:Array(4).fill(wall),business:wall,church:wall,hall:wall,
  quays:wall,renaissance:wall,canut:wall}
const batch={face(){},prop(){},decoration(){}}
const rims=new Set(), balconies=new Set(), spatial=new Set()
let length=0, deepest=0
overhangProbe.rim=(row,start,end)=>{
  assert.ok(!rims.has(row),'duplicate fascia')
  const place=[start[0],end[0]].map(p=>p.map(x=>Math.round(x*10)).join(',')).sort().join('/')
  assert.ok(!spatial.has(place),'same fascia geometry '+place)
  spatial.add(place)
  rims.add(row)
  deepest=Math.max(deepest,Math.abs(row[5]))
  length+=Math.hypot(start[0][0]-end[0][0],start[0][2]-end[0][2])
}
overhangProbe.balcony=row=>{
  assert.ok(!balconies.has(row),'duplicate balcony')
  balconies.add(row)
}
const out={}
let count=0,totalRims=0,totalDecks=0
const keys=Object.keys(measures).map(Number).sort((a,b)=>a-b)
for(const key of keys){
  const i=Math.round(key/1000),j=key-i*1000
  const x=i*240+120,z=j*240+120
  const tile=terrain(x,z)
  assert.equal(tile.key,key)
  architecture(tile,batch,materials)
  for(const row of measures[key]){
    if(row.length===10){
      totalRims++
      if(rims.has(row))(out[key]??=[]).push(row)
    }else{
      totalDecks+=row[6].length
      const actual=row[6].filter(q=>balconies.has(q))
      if(actual.length>=2)(out[key]??=[]).push([...row.slice(0,6),actual])
    }
  }
  if(++count%80===0)console.log(count,keys.length,rims.size,balconies.size)
  if(count%12===0)evict(x,z)
}
console.log({tiles:keys.length,totalRims,totalDecks,rims:rims.size,balconies:balconies.size,
  length,deepest,retained:Object.keys(out).length})
if(process.argv.includes('--filter')){
  assert.ok(rims.size>0)
  const filename='src/map/overhangs.js'
  const prefix=readFileSync(filename,'utf8').split('export default ')[0]
  writeFileSync(filename,prefix+'export default '+JSON.stringify(out)+'\n')
}else assert.deepEqual(out,measures)
