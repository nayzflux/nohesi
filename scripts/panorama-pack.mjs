import { createHash } from 'node:crypto'
import groups from '../src/map/panorama.js'

// One background request, lazy decompression per district. At a 5.65 km
// radius more than half of all districts are visible from the city centre.
export function panoramaPack() {
  const buffers = [], index = {}
  let offset = 0
  for (const [group,encoded] of Object.entries(groups)) {
    const data = Buffer.from(encoded,'base64')
    index[group]=[offset,data.length]
    buffers.push(data)
    offset+=data.length
  }
  const source=Buffer.concat(buffers)
  const hash=createHash('sha256').update(source).digest('hex').slice(0,20)
  const fileName='panorama/'+hash+'.bin'
  return {file:{fileName,type:'asset',source}, manifest:{fileName,index,size:offset}}
}
