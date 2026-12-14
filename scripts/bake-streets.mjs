import { mkdirSync, existsSync, writeFileSync, renameSync, copyFileSync, statSync } from 'node:fs'
import { deflateSync } from 'node:zlib'
import { streetVersion, streetCache } from './street-version.mjs'
import tiles from '../src/map/tiles.js'
import { size } from '../src/lyon.js'
import { recordStreets } from '../src/street-pack.js'
import { evict, terrain, streetBorders, streets } from '../src/terrain.js'

const version = streetVersion()
const cache = streetCache(version)
const dest = 'dist/streets/' + version
const save = process.argv.includes('--publish')
mkdirSync(cache, { recursive:true })
if (save) mkdirSync(dest, { recursive:true })
const start = performance.now()
let built=0, total=0, cells=0, bytes=0
const keys=Object.keys(tiles).map(Number).sort((a,b)=>a-b)
// Optional independent contiguous ranges for offline cache generation.
const slice=process.argv.find(s=>s.startsWith('--part='))
if(slice){
  const [index,count]=slice.slice(7).split('/').map(Number)
  if(save||!Number.isInteger(index)||!Number.isInteger(count)||index<1||index>count)throw Error('Use --part=i/n without --publish')
  const start=Math.floor(keys.length*(index-1)/count),end=Math.floor(keys.length*index/count)
  keys.length=end
  keys.splice(0,start)
}
for (const key of keys) {
  const name = '/' + key + '.bin'
  const file = cache + name
  if (!existsSync(file)) {
    const i=Math.round(key/1000), j=key-i*1000
    const x=(i+.5)*size, z=(j+.5)*size
    evict(x,z)
    const tile=terrain(x,z)
    if (tile.key !== key) throw Error('Wrong tile ' + key)
    cells += streetBorders(tile).size
    const data = recordStreets(tile, streets)
    writeFileSync(file+'.tmp', deflateSync(data, {level:4}))
    renameSync(file+'.tmp', file)
    built++
  }
  bytes+=statSync(file).size
  if (save) copyFileSync(file,dest+name)
  if (++total%200===0 && built) console.log(total, keys.length, Math.round((performance.now()-start)/1000)+'s', Math.round(bytes/1e6)+' MB')
}
console.log({version, total, built, newCuts:cells, bytes, seconds:Math.round((performance.now()-start)/1000)})
