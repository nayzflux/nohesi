// Offline comparison of the detailed sites with ordinary CityGML solids.
// Keep the triangle numbering used by the photography and facade surveys.
import cuts from './map/landmark-cuts.js'
export { originalBlocks } from './map/landmark-cuts.js'

const decoded = new WeakMap()

// true replaces the entire shell, null leaves it untouched. Partial
// replacements have one byte per triangle, indexed by i/3 in the mesh.
export function landmarkMask(tile,id,xyz,indices) {
  const record=cuts[tile.key]?.[id]
  if(!record)return null
  let hash=2166136261
  for(const values of [xyz,indices])for(const value of values)
    hash=Math.imul(hash^value,16777619)
  // Fail open if a supplemental tile or the ordinary inventory changed.
  if((hash>>>0)!==record[0])return null
  const ranges=record[1]
  if(!ranges)return true
  if(decoded.has(record))return decoded.get(record)
  const mask=new Uint8Array(indices.length/3)
  for(let i=0;i<ranges.length;i+=2)mask.fill(1,ranges[i],ranges[i+1])
  decoded.set(record,mask)
  return mask
}
