// Simulate the HTTP build before a single supplemental tile has arrived.
// Launch as a fresh process so Vite's feature flag is set before any import.
import assert from 'node:assert/strict'
globalThis.__STREET_VERSION__='unavailable'
const { default:extraShells, landmarkBlocks, municipalFallback, replacedCity } =
  await import('../src/map/landmark-extra.js')
const { drawLandmark }=await import('../src/landmark.js')
const { stock }=await import('../src/municipal.js')
const { inBuilding }=await import('../src/placement.js')
const { terrain }=await import('../src/terrain.js')
const { unpack }=await import('../src/lyon.js')
const { default:municipal }=await import('../src/map/municipal.js')
const { landmarkData }=await import('../src/building-data.js')
let retired=0,probes=0,rendered=0
for(const [id,p,idx] of unpack(extraShells)) {
  assert.equal(landmarkData(id),undefined)
  const coords=Array.from({length:p.length/3},(_,i)=>p.slice(3*i,3*i+3).map(v=>v/10))
  let count=0
  assert.ok(drawLandmark(id,{face(){count++}},false,coords,idx))
  assert.ok(count>=idx.length/3)
  rendered++
}
for(const [key,blocks] of Object.entries(landmarkBlocks)) {
  for(const [[ring],low,high] of blocks) {
    const x=ring[0]/10,z=ring[1]/10
    assert.ok(inBuilding(x,z,low+.71,.24),'No collision at '+key+' '+x+','+z)
    probes++
  }
}
for(const [key,hidden] of Object.entries(municipalFallback)) {
  const i=Math.round(+key/1000),j=+key-1000*i
  const tile=terrain(240*i,240*j)
  assert.equal(tile.key,+key)
  assert.equal(stock(tile).extra,undefined)
  for(const id of hidden) {
    assert.ok(tile.buildings[id])
    assert.ok(!stock(tile).footprints.includes(tile.buildings[id]))
    retired++
  }
  tile.block={municipal:municipal[key]}
  const loaded=stock(tile)
  assert.ok(loaded.models.length>loaded.base.length)
  for(const id of replacedCity[key])assert.ok(loaded.models[id])
  for(const id of hidden)assert.ok(!loaded.footprints.includes(tile.buildings[id]))
}
console.log({rendered,probes,retired})
