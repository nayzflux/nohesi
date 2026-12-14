import { createHash } from 'node:crypto'
import { mkdirSync, existsSync, readFileSync, writeFileSync } from 'node:fs'
import { size } from '../src/lyon.js'
import { evict } from '../src/terrain.js'
import tiles from '../src/map/tiles.js'
import { streetVersion, streetCache } from './street-version.mjs'
import { auditTile, roadIndex, assertClear } from './street-audit.mjs'

const start=performance.now()
const current=streetVersion()
const version=process.argv.find(s=>s.startsWith('--version='))?.slice(10)??current
if(!/^[a-f0-9]{16}$/.test(version))throw Error('Invalid street version')
if(version!==current)console.warn('Comparing older packs against current road data',version,current)
const cacheDir=streetCache(version)
const dir=process.argv.includes('--publish')?'dist/streets/'+version:cacheDir
const cacheFile=cacheDir+'/clearance.json'
const report='.geo/street-audit.json'
mkdirSync(cacheDir,{recursive:true})

// Invalidate when the validator, generation inputs, or additional live
// geometry change. Independently hash each actual delivered binary.
const hash=createHash('sha256').update(current).update(version)
for(const name of ['scripts/check-street-packs.mjs','scripts/street-audit.mjs',
  'src/survey-walls.js','src/map/survey-walls.js','src/retaining.js','src/retaining-backs.js','src/map/banks.js','src/map-mesh.js']){
  hash.update(name)
  if(existsSync(name))hash.update(readFileSync(name))
}
const fingerprint=hash.digest('hex')
const cache={fingerprint,tiles:{}}
let previous={}
if(!process.argv.includes('--force')&&existsSync(cacheFile)){
  try{
    const old=JSON.parse(readFileSync(cacheFile,'utf8'))
    if(old.fingerprint===fingerprint)previous=old.tiles??{}
  }catch{ console.warn('Rechecking geometry after unreadable audit cache') }
}
const counts={},hits=[],keys=Object.keys(tiles).map(Number).sort((a,b)=>a-b)
let checked=0,index
for(const key of keys){
  const path=dir+'/'+key+'.bin'
  const bytes=readFileSync(path)
  const digest=createHash('sha256').update(bytes).digest('hex')
  let result=previous[key]
  if(result?.digest!==digest){
    index??=roadIndex()
    const i=Math.round(key/1000)
    evict((i+.5)*size,(key-1000*i+.5)*size)
    try{
      result={digest,...auditTile(key,bytes,index)}
    }catch(cause){throw Error('Cannot audit '+path,{cause})}
    checked++
  }
  cache.tiles[key]=result
  for(const [kind,n] of Object.entries(result.counts))counts[kind]=(counts[kind]??0)+n
  hits.push(...result.hits)
}
const summary={version,current,tiles:keys.length,counts,blocking:hits.filter(p=>p.blocking).length,
  surfaceOverlaps:hits.filter(p=>p.kind==='surface').length,contacts:hits.length}
writeFileSync(cacheFile,JSON.stringify(cache))
writeFileSync(report,JSON.stringify({...summary,hits},null,2))
console.log({...summary,checked,report,seconds:Math.round((performance.now()-start)/100)/10})
assertClear(hits)
