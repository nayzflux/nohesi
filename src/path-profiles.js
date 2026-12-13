import profiles from './map/path-decks.js'

// Keep the survey untouched for other consumers. Both the renderer and
// the moving vehicles must see the same connector, including at a seam.
const cache=new WeakMap()
export function pathProfiles(tile) {
  if(!tile || !profiles[tile.key])return tile?.paths??[]
  if(cache.has(tile))return cache.get(tile)
  const paths=tile.paths.slice()
  for(const [index,kind,x,z,levels,part,rest,deck] of profiles[tile.key]){
    const source=paths[index]
    if(!source || source[0]!==kind || source[3][0]!==x || source[3][1]!==z)continue
    const points=part??source[3]
    if(points.length!==2*levels.length)continue
    paths[index]=[kind,source[1],1,points,levels,deck]
    if(rest)paths.push([kind,source[1],0,rest])
  }
  cache.set(tile,paths)
  return paths
}
