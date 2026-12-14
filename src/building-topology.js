import { ShapeUtils, Vector2 } from 'three'

// Same fingerprint as the roof survey, computed before projecting the
// integer decimetres back to metres. Triangle order is part of the key.
export function meshStamp(xyz,indices) {
  let n=2166136261
  for(const a of [xyz,indices])for(const v of a)n=Math.imul(n^(v&65535),16777619)
  return n
}

// Keep the triangle numbers of the original CityGML shell. The points stay
// in the original mesh, including courtyard edges and overhanging wings.
export function projectShell(xyz, indices) {
  let low=Infinity, high=-Infinity
  const faces=[]
  for(let i=0;i<indices.length;i+=3) {
    const a=indices[i]*3,b=indices[i+1]*3,c=indices[i+2]*3
    low=Math.min(low,xyz[a+1],xyz[b+1],xyz[c+1])
    high=Math.max(high,xyz[a+1],xyz[b+1],xyz[c+1])
    const twiceArea=(xyz[b]-xyz[a])*(xyz[c+2]-xyz[a+2])-(xyz[b+2]-xyz[a+2])*(xyz[c]-xyz[a])
    if(Math.abs(twiceArea)>=15)faces.push(i/3)
  }
  return indices.length?[low,high,faces]:null
}

// ShapeUtils removes a repeated closing vertex before indexing the holes.
// Normalise it on the cached and uncached paths, before flattening rings.
const baked=new WeakMap()
export function attachCaps(rings,faces) {
  baked.set(rings,faces)
}
export function capTopology(rings) {
  const contours=rings.map(r=>{
    const points=[]
    for(let i=0;i<r.length;i+=2) points.push(new Vector2(r[i]/10,r[i+1]/10))
    if(points.length>2 && points[0].equals(points.at(-1)))points.pop()
    return points
  })
  const faces=baked.get(rings)??ShapeUtils.triangulateShape(contours[0],contours.slice(1)).flat()
  return {points:contours.flat(),faces}
}
