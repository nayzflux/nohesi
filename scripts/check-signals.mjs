// Count source points, not lamps, supports or directions. Run this in
// a separate process so each decoded scenery tile can be released at once.
import assert from 'node:assert/strict'
import tiles from '../src/map/tiles.js'
import { raw, release, size } from '../src/lyon.js'
import { network } from '../src/road.js'
import { scan, heads, forbiddenEntry, lampIndex, state, cycle } from '../src/signals.js'

const counts = {}, missing = []
for (const key of Object.keys(tiles).map(Number)) {
  const i=Math.round(key/1000), j=key-i*1000
  scan((i+.5)*size,(j+.5)*size,0)
  for(const [kind,x,z,extra] of raw(key)[5]) {
    if(kind==='stop' && extra) continue
    if(!['traffic_signals','stop','give_way'].includes(kind)) continue
    const row=counts[kind]??={total:0,attached:0,unmatched:0}
    row.total++
    const rule=heads.get(x+','+z)
    if(rule?.kind!==kind) {
      row.unmatched++
      missing.push({kind,x:x/10,z:z/10})
      continue
    }
    row.attached++
    if(kind==='traffic_signals'){
      const lamps=new Set()
      for(let t=0;t<cycle;t++){
        const lamp=lampIndex(rule,t)
        assert.equal(lamp,2-state(rule,t))
        lamps.add(lamp)
      }
      assert.equal(lamps.size,3)
    }
  }
  release(key)
}
console.table(counts)
console.log('Additional entry restrictions on two-way axes',
  network.filter(r=>forbiddenEntry(r.start,1)||forbiddenEntry(r.start,-1)).map(r=>r.segments[0].name))
if(process.argv.includes('--missing'))console.log(JSON.stringify(missing))
