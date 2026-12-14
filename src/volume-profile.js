// Roof levels in decimetres NGF. Each upper outline is contained in the
// previous tier, including its courtyards. The street footprint never grows.
import terraces from './map/terraces.js'
import data from './map/volumes.js'
import campus from './map/campus-volumes.js'
import {unpack} from './lyon.js'

// Footprints are recognised by their outline, so a re-baked tile cannot
// attach a record to another building.
export function footprintKey(rings) {
  let hash = 2166136261
  for (const v of rings[0]) hash = Math.imul(hash ^ (v & 0xffff), 16777619)
  return (hash >>> 4) & 0xffffff
}

const decoded=new WeakMap()

export function volumeProfile(tile,rings,datum,height) {
  const primary=data[tile.key],extra=terraces[tile.key],survey=campus[tile.key]
  if(!primary&&!extra&&!survey)return null
  if(!decoded.has(tile))decoded.set(tile,{
    ...(extra?unpack(extra):{}),
    ...(primary?unpack(primary):{}),
    ...(survey?unpack(survey):{})
  })
  const record=decoded.get(tile)[footprintKey(rings)]
  if(!record)return null
  const [stamp,oldHeight,base,first,rim,levels]=record
  let hash=2166136261
  for(const ring of rings) {
    hash=Math.imul(hash^(ring.length&65535),16777619)
    for(const v of ring)hash=Math.imul(hash^(v&65535),16777619)
  }
  if((hash>>>0)!==stamp||Math.round(height*10)!==oldHeight)return null
  // The distant LOD has a coarse terrain tile. Reuse the same vertical
  // reference as the foreground, including on steep and split parcels.
  if(datum!=null&&Math.abs(base-datum*10)>.55)return null
  let peak=levels.length?levels.at(-1)[0]/10:first/10
  for(const [,,,cap] of levels)if(cap) {
    for(const p of cap[0])peak=Math.max(peak,p[1]/100)
    if(cap[3])peak=Math.max(peak,cap[3][3]/10)
  }
  return {tile,base:base/10,top:first/10,rim,levels,peak}
}
