import originals from './map/models.js'
import { municipalFallback, replacedOSM } from './map/landmark-extra.js'
import { municipalData } from './building-data.js'
import { unpack } from './lyon.js'
import { footprintKey } from './facades.js'
import { attachCaps, meshStamp } from './building-topology.js'

// A replacement is atomic. If the supplement did not arrive, or the tile
// changed since it was compiled, keep the old buildings and collisions.
// The original model ids stay valid, including bridge records.
export function assemble(rows,base,hidden,extension) {
  let models=base
  let replaced
  if(extension && rows) {
    const [version,first,owners,meshes]=extension
    if(version===1 && first===base.length && owners.length && meshes.length &&
       owners.every(([i,key])=>rows[i] && footprintKey(rows[i][3])===key && !hidden?.includes(i))) {
      models=base.concat(meshes)
      replaced=new Set(owners.map(([i])=>i))
    }
  }
  const footprints=hidden?.length || replaced
    ? rows?.filter((_,i)=>!hidden?.includes(i)&&!replaced?.has(i)) : rows
  return {models,footprints,first:base.length}
}

const inventory=new WeakMap()
export function stock(tile) {
  const extra=municipalData(tile)
  const previous=inventory.get(tile)
  if(previous && previous.extra===extra && previous.block===tile.block)return previous
  const base=previous?.base ?? (originals[tile.key]?unpack(originals[tile.key]):[])
  const value=assemble(tile.buildings,base,replacedOSM[tile.key],extra&&unpack(extra))
  // Some newer landmarks own a municipal model AND its former outline.
  // Hide the latter as well when the supplemental tile is unavailable.
  const retired=municipalFallback[tile.key]
  if(retired && value.models===base)
    value.footprints=tile.buildings?.filter((_,i)=>!retired.includes(i)&&!replacedOSM[tile.key]?.includes(i))
  value.extra=extra
  value.base=base
  value.block=tile.block
  const shape=tile.block?.shape
  if(shape?.schema===2 && shape.hulls.length===value.models.length &&
     shape.panels.length===value.models.length &&
     shape.caps.length===(value.footprints?.length??0)) {
    // Don't silently apply a curtain wall or a collision projection to a
    // different mesh after reordering, even when its dimensions still fit.
    value.panels=shape.panels.map((plan,id)=>{
      if(!plan)return null
      const [bridge,xyz,indices]=value.models[id]
      return !bridge && plan[1].length*3===indices.length &&
        plan[0]===meshStamp(xyz,indices)?plan:null
    })
    value.hulls=shape.hulls.map((hull,id)=>value.panels[id]?hull:null)
    for(const [i,[key,faces]] of shape.caps.entries()) {
      const rings=value.footprints[i][3]
      if(key===footprintKey(rings))attachCaps(rings,faces)
    }
  }
  inventory.set(tile,value)
  return value
}
