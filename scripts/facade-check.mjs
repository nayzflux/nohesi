import assert from 'node:assert/strict'
import tiles from '../src/map/facades.js'
import { surveyOf, distantPalette } from '../src/survey.js'
import { openingsFor, ledger } from '../src/facades.js'

const stats={tiles:0,buildings:0,blind:0,seen:0,inferred:0,borrowed:0,adjusted:0,bays:0,rows:0}
for(const key of Object.keys(tiles)) {
  const tile={key},survey=surveyOf(tile)
  stats.tiles++
  for(const [id,item] of tile.survey.index) {
    const {count}=item
    const model=id[0]==='m'
    const building=model?survey.model(+id.slice(1),count):survey.footprint(+id.slice(1),count)
    const palette=distantPalette(tile,model?+id.slice(1):id)
    assert.equal(building.roof,palette.roof)
    assert.ok(Number.isInteger(palette.tint))
    stats.buildings++
    for(let i=0;i<count;i++) {
      const wall=building.wall(i)
      if(!wall)continue
      if(!wall.n)stats.blind++
      else if(wall.source)stats[['','seen','inferred','borrowed'][wall.source]]++
      if(!wall.profile)continue
      stats.adjusted++
      assert.equal(wall.profile.length,2*(wall.n+wall.m))
      for(let j=0;j<wall.profile.length;j+=2)if(wall.profile[j+1])stats[j<wall.n*2?'bays':'rows']++
    }
  }
}
console.table(stats)
assert.ok(stats.adjusted>35000 && stats.seen>55000)

// Triangular gable with an unsupported upper-left bay. Keep the others,
// including the one with an individually measured displacement.
const wall={left:0,right:10,base:0,top:10,dx:1,dz:0,triangles:[[[0,0,0],[10,0,0],[10,10,0]]]}
const record={first:2,sill:1,pitch:6,storey:3,ww:1,wh:1,n:2,m:2,tint:0xe9dcba,profile:[0,0,253,23,0,0,0,0]}
const data=openingsFor(wall,record)
assert.ok(Math.abs(data[4]+.15)<1e-6 && Math.abs(data[5]-1.15)<1e-6)
assert.equal(data[14],1)
const sheet=ledger()
for(let i=0;i<300;i++)sheet.add(Array(16).fill(0),data)
const mat=sheet.material
sheet.finish()
const tex=mat.map.image.data
for(let i=0;i<300;i++) {
  const index=tex[i*16+15]*4
  assert.ok(Math.abs(tex[index+4]+.15)<1e-6)
  assert.equal(tex[index+14],1)
}
