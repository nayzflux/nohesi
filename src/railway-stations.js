// Only the station shells are replaced. Keep original survey indices for
// other owners, and all path and clearance calculations.
import { stock } from './municipal.js'
import { footprintKey } from './facades.js'
import owners from './map/railway-stations.js'
import { stationKit } from './railway-stations-kit.js'
import { perrache } from './railway-stations-perrache.js'
import { beraudier, villetteSouth } from './railway-stations-part-dieu.js'
import { saintPaul } from './railway-stations-saint-paul.js'

const footprints = {7998:3352056,7999:9695429}
const checked = new WeakMap()

function verify(key,{models,footprints:rows}) {
  if(footprints[key] && !rows?.some(row=>footprintKey(row[3])===footprints[key]))return null
  const masks={}
  for(const [id,[digest,ranges]] of Object.entries(owners[key]??{})) {
    const model=models[id]
    if(!model || model[0])return null
    const [,xyz,indices]=model
    let h=2166136261
    for(const source of [xyz,indices])for(const v of source)h=Math.imul(h^(v&65535),16777619)
    if((h>>>0)!==digest)return null
    const mask=new Uint8Array(indices.length/3)
    for(let i=0;i<ranges.length;i+=2)mask.fill(1,ranges[i],ranges[i+1])
    masks[id]={xyz,indices,mask}
  }
  return masks
}

function selection(tile) {
  const owner=stock(tile)
  if(!checked.has(owner))checked.set(owner,verify(tile.key,owner))
  return checked.get(owner)
}

export function stationMask(tile,id,xyz,indices) {
  if(!owners[tile.key]?.[id])return null
  const row=selection(tile)?.[id]
  return row && xyz===row.xyz && indices===row.indices ? row.mask : null
}

export function stationParts(tile,id,xyz,indices) {
  const mask=stationMask(tile,id,xyz,indices)
  return mask ? indices.filter((_,i)=>!mask[Math.floor(i/3)]) : indices
}

export function stationFootprint(tile,rings) {
  const key=footprints[tile.key]
  return !!key && footprintKey(rings)===key && !!selection(tile)
}

export function addStationSolids(tile,add) {
  railwayStations(tile,{face(){},solid:add},true)
}

export function railwayStations(tile,batch,far=false) {
  // The detailed Saint-Paul landmark and its original solid stay in place.
  if(tile.key===-3004)return saintPaul(stationKit(batch,far,-523.78,-925.43,42.1))
  if(!owners[tile.key]&&!footprints[tile.key])return
  if(!selection(tile))return
  if(tile.key===-2996)perrache(stationKit(batch,far,-716.5,1006.7,30.75))
  else {
    const kit=stationKit(batch,far,2008,-310,2.45)
    if(tile.key===7998)beraudier(kit)
    else villetteSouth(kit)
  }
}
