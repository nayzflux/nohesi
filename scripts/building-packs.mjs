import { stock } from '../src/municipal.js'
import { unpack } from '../src/lyon.js'
import { footprintKey } from '../src/facades.js'
import { readings } from '../src/apertures.js'
import { capTopology, projectShell } from '../src/building-topology.js'
import tiles from '../src/map/tiles.js'
import { createHash } from 'node:crypto'
import { deflateSync } from 'node:zlib'
import municipal from '../src/map/municipal.js'
import recess from '../src/map/recess.js'
import roofs from '../src/map/roof.js'
import apertures from '../src/map/apertures.js'
import landmarks, { locations } from '../src/map/landmark.js'

// Stable, independent cache keys for terrain/roads and detailed buildings.
// Changes to one house cause only one extra tile to be re-downloaded.
export function buildingPacks() {
  const blocks = new Map()
  const block = key => {
    if (!Number.isInteger(key)) throw Error('Missing building tile')
    if (!blocks.has(key)) blocks.set(key, {key,version:1})
    return blocks.get(key)
  }
  for (const [key,data] of Object.entries(municipal)) block(+key).municipal=data
  for (const [key,data] of Object.entries(recess)) block(+key).recess=data
  for (const [key,roof] of Object.entries(roofs)) block(+key).roof=roof
  for (const [key,data] of Object.entries(apertures)) block(+key).openings=data
  for (const [id,data] of Object.entries(landmarks))
    (block(+locations[id]).monuments??=[]).push([+id,data])
  // Keys and geometry are based on the exact same inventory the client
  // assembles, after municipal replacement of the old OSM outlines.
  for (const [k,encoded] of Object.entries(tiles)) {
    const key=+k, tile={key,buildings:unpack(encoded)[3]}
    const {models,footprints=[],first}=stock(tile)
    if(!models.length&&!footprints?.length)continue
    const seen=readings(tile)?.lookup
    const confidence=[]
    const hulls=models.map(([bridge,xyz,indices],id)=>{
      // Provenance is per source object. It does not assert that every
      // surface was observed or that a replacement is still displayed.
      confidence.push((id<first?1:2)|(seen?.has(id)?4:0)|(bridge?8:0))
      return bridge?null:projectShell(xyz,indices)
    })
    const caps=(footprints??[]).map(([,,,rings])=>{
      const id=footprintKey(rings)
      confidence.push(seen?.has(0x1000000+id)?4:0)
      return [id,capTopology(rings).faces]
    })
    block(key).shape={schema:1,hulls,caps,confidence}
  }
  const index={}, files=[]
  for(const [key,value] of blocks) {
    const source=deflateSync(Buffer.from(JSON.stringify(value)),{level:6})
    const hash=createHash('sha256').update(source).digest('hex').slice(0,20)
    index[key]=hash
    files.push({fileName:'buildings/'+hash+'.bin',type:'asset',source})
  }
  return {index,files}
}
