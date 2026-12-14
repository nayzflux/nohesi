import { capTopology, projectShell } from '../src/building-topology.js'
import { footprintKey, wallLayout } from '../src/facades.js'
import { readRepair, repairShell, missingFaces } from '../src/shells.js'
import { terrain, evict } from '../src/terrain.js'
// Run against the same zlib blocks a visitor receives. A mismatched frame,
// stale content address or accidentally embedded raw table must fail the build.
import { mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { strict as assert } from 'node:assert'
import { hasTile, unpack } from '../src/lyon.js'
import { decodeBlock } from '../src/building-data.js'
import { readings, observedBuilding } from '../src/apertures.js'
import { buildingPacks, buildingTile } from './building-packs.mjs'
import municipal from '../src/map/municipal.js'
import { stock } from '../src/municipal.js'
import apertures from '../src/map/apertures.js'
import roofs from '../src/map/roof.js'
import recesses from '../src/map/recess.js'
import monuments, { locations } from '../src/map/landmark.js'

const publish = process.argv.includes('--publish')
const {index,files} = buildingPacks()
const stats = {panelFaces:0,panelGroups:0,patches:0,retired:0,roofRecords:0,recessRecords:0,hulls:0,capTriangles:0,capRings:0,sourced:0,tiles:0, bytes:0, median:0, p95:0, max:0, roofs:0, recesses:0, monuments:0,
  municipal:0, outlines:0, buildings:0, walls:0, recent:0, windows:0, doors:0, shops:0, inferred:0, profiles:0, arches:0, balconies:0, canopies:0, loggias:0}
const sizes = [], seen = new Set()
const keys = new Map(Object.entries(index).map(([key,hash])=>[hash,+key]))
assert.equal(files.length,keys.size)
const dist = 'dist/'
if (publish) {
  const script = readdirSync(dist+'assets').filter(name=>name.endsWith('.js'))
    .map(name=>readFileSync(dist+'assets/'+name, 'utf8')).join('\n')
  // Only the small cache key index should be in the startup bundle.
  const shipped = new Set(script.match(/[a-f0-9]{20}/g))
  for (const hash of Object.values(index)) assert.ok(shipped.has(hash),'Missing building lookup '+hash)
  for (const [label,table] of Object.entries({apertures,roofs,recesses,monuments,municipal})) {
    const sample = Object.values(table).sort((a,b)=>b.length-a.length)[0]
    assert.ok(sample.length>100 && !script.includes(sample.slice(0,100)),label+' embedded in startup bundle')
  }
}
for (const {fileName,source} of files) {
  const bytes = publish ? readFileSync(dist+fileName) : source
  const hash = createHash('sha256').update(bytes).digest('hex').slice(0,20)
  const tileKey = keys.get(hash)
  assert.equal(fileName,'buildings/'+hash+'.bin')
  assert.ok(hasTile(tileKey) && !seen.has(tileKey),'Unexpected building tile '+tileKey)
  seen.add(tileKey)
  const block = decodeBlock(bytes,tileKey)
  if(block.shape) {
    assert.equal(block.shape.schema,2)
    const {hulls,caps,panels,confidence,observations}=block.shape
    // Reconstruct from the actual game inventory. A mismatch in active OSM
    // outlines (renewals, replacements) invalidates all caps on the tile.
    const u=Math.round(tileKey/1000),v=tileKey-u*1000
    evict(u*240,v*240)
    const live=terrain(u*240,v*240)
    const {models,footprints,first}=stock(live)
    const packed=stock({...buildingTile(tileKey),block})
    assert.equal(packed.hulls?.length,models.length,'Unusable shape on '+tileKey)
    assert.equal(observations.length,confidence.length)
    for(const [id,[total,measured,recent,flags]] of observations.entries()){
      assert.ok(recent<=measured && measured<=total && Number.isInteger(flags) && flags>=0 && flags<=3)
      assert.equal(Boolean(measured),Boolean(confidence[id]&4))
      if(flags&1)stats.roofRecords++
      if(flags&2)stats.recessRecords++
    }
    assert.equal(hulls.length,models.length)
    assert.equal(caps.length,footprints?.length??0)
    assert.equal(confidence.length,hulls.length+caps.length)
    stats.sourced+=confidence.length
    for(const [id,[bridge,xyz,indices]] of models.entries()){
      assert.equal(confidence[id]&3,id<first?1:2)
      assert.deepEqual(hulls[id],bridge?null:projectShell(xyz,indices))
      assert.deepEqual(packed.hulls[id],hulls[id])
      if(hulls[id])stats.hulls++
      if(bridge){assert.equal(panels[id],null);continue}
      const record=packed.panels[id],points=[]
      assert.ok(record,'Stale model '+tileKey+'/'+id)
      let low=Infinity
      for(let i=0;i<xyz.length;i+=3){
        points.push([xyz[i]/10,xyz[i+1]/10,xyz[i+2]/10])
        low=Math.min(low,xyz[i+1]/10)
      }
      const layout=wallLayout(points,indices,record[1])
      assert.deepEqual(layout,wallLayout(points,indices),'Wall grouping '+tileKey+'/'+id)
      stats.panelFaces+=record[1].filter(Boolean).length
      stats.panelGroups+=layout.groups.size
      const replay=readRepair(points,indices,record[2])
      const fresh=repairShell(points,indices,low,missingFaces)
      assert.deepEqual(replay.patches,fresh.patches,'Repairs '+tileKey+'/'+id)
      assert.deepEqual(replay.skip,fresh.skip)
      stats.patches+=replay.patches.length/3
      stats.retired+=replay.skip?.reduce((a,b)=>a+b,0)??0
    }
    for(const [i,[key,faces]] of caps.entries()){
      const rings=footprints[i][3]
      assert.equal(key,footprintKey(rings))
      assert.deepEqual(faces,capTopology(rings).faces)
      stats.capTriangles+=faces.length/3
      stats.capRings++
    }
  }
  stats.tiles++
  stats.bytes+=bytes.length
  sizes.push(bytes.length)
  assert.equal(block.municipal,municipal[tileKey])
  if(block.municipal) {
    const [,base,owners,meshes]=unpack(block.municipal)
    const inventory=stock(buildingTile(tileKey))
    assert.equal(inventory.first,base)
    assert.equal(inventory.models.length,base+meshes.length,'stale municipal block '+tileKey)
    assert.equal(new Set(owners.map(([i])=>i)).size,owners.length)
    stats.municipal+=meshes.length
    stats.outlines+=owners.length
  }
  assert.equal(block.roof,roofs[tileKey])
  assert.equal(block.recess,recesses[tileKey])
  assert.equal(block.openings,apertures[tileKey])
  if (block.roof) stats.roofs++
  if (block.recess) stats.recesses+=unpack(block.recess).length
  for (const [id,data] of block.monuments??[]) {
    assert.equal(+locations[id],tileKey)
    assert.equal(monuments[id],data)
    stats.monuments++
  }
  if (!block.openings) continue
  const tile = {key:tileKey}
  const {lookup} = readings(tile)
  stats.buildings+=lookup.size
  for (const [id,{count,slots}] of lookup) {
    const model = observedBuilding(tile,id,count)
    for (const slot of slots.keys()) {
      const {scan} = model.wall(slot)
      assert.ok(scan.width>0 && scan.height>0)
      stats.walls++
      stats.recent+=Number(scan.recent)
      stats.profiles+=scan.members.length
      for (const {x,y,w,d,k} of scan.slabs) {
        assert.ok(x>w*.5 && x+w*.5<scan.width && y>0 && y<scan.height && d>0 && d<=1.4 && k<3,
          'Invalid projecting slab on '+tileKey+'/'+id+'/'+slot)
        stats[['balconies','canopies','loggias'][k]]++
      }
      for (const row of scan.rows) {
        let left = -1
        for (const bay of row) {
          const type = bay.code&3
          assert.ok(type<3 && bay.w>0 && bay.h>0 && bay.x>=left && bay.x<=scan.width+.05,
            'Invalid bay on '+tileKey+'/'+id+'/'+slot)
          left = bay.x
          stats[['windows','doors','shops'][type]]++
          if (bay.code&128) stats.inferred++
          if (bay.shape&15) stats.arches++
        }
      }
    }
  }
}
sizes.sort((a,b)=>a-b)
stats.median=sizes[Math.floor(.5*sizes.length)]
stats.p95=sizes[Math.floor(.95*sizes.length)]
stats.max=sizes.at(-1)
assert.equal(stats.monuments,Object.keys(monuments).length)
assert.ok(stats.panelGroups && stats.panelFaces && stats.patches && stats.roofRecords && stats.recessRecords)
assert.ok(stats.hulls && stats.capTriangles && stats.walls && stats.recesses && stats.monuments && stats.roofs)
console.log(stats)
mkdirSync('.geo',{recursive:true})
writeFileSync('.geo/buildings-audit.json',JSON.stringify(stats,null,2))
