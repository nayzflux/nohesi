// Absolute roof peaks in decimetres NGF. The same small table is available
// before any streaming, also in collision and skyline passes. Each sorted
// entry packs the 24-bit footprint key, elevation, and a geometry check.
import levels from './map/roof-level.js'

const decoded=new Map()
export function roofTop(tile,rings,defaultTop) {
  const key=tile.key
  if (!levels[key]) return defaultTop
  let bytes=decoded.get(key)
  if (!bytes) {
    bytes=atob(levels[key])
    decoded.set(key,bytes)
  }
  // Same outer-ring hash as footprintKey, without importing the facade
  // renderer or its placement dependencies into the collision pass.
  let h=2166136261
  for (const n of rings[0]) h=Math.imul(h^(n&65535),16777619)
  const id=(h>>>4)&0xffffff
  let lo=0, hi=bytes.length/6
  while (lo<hi) {
    const mid=(lo+hi)>>>1, i=mid*6
    const k=bytes.charCodeAt(i) | bytes.charCodeAt(i+1)<<8 | bytes.charCodeAt(i+2)<<16
    if (k<id) lo=mid+1
    else if (k>id) hi=mid
    else {
      // Check the unused bits of the exterior and include interior wells.
      let sum=((h>>>28)<<4)|(h&15)
      for (let j=1;j<rings.length;j++) {
        sum=Math.imul(sum^rings[j].length,16777619)
        for (const n of rings[j]) sum=Math.imul(sum^(n&65535),16777619)
      }
      if ((sum&255)!==bytes.charCodeAt(i+5)) return defaultTop
      return (bytes.charCodeAt(i+3) | bytes.charCodeAt(i+4)<<8)/10
    }
  }
  return defaultTop
}
