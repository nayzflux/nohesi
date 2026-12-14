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
  const index={}, files=[]
  for(const [key,value] of blocks) {
    const source=deflateSync(Buffer.from(JSON.stringify(value)),{level:6})
    const hash=createHash('sha256').update(source).digest('hex').slice(0,20)
    index[key]=hash
    files.push({fileName:'buildings/'+hash+'.bin',type:'asset',source})
  }
  return {index,files}
}
