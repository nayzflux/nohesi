import { stairLevels, walkSurvey } from './walk-survey.js'
import profiles from './map/path-decks.js'
import { tracks } from './map/track-survey.js'
import steps from './map/step-survey.js'
import { unpack } from './lyon.js'

// Keep the survey untouched for other consumers. Both the renderer and
// the moving vehicles must see the same connector, including at a seam.
const cache=new WeakMap(),measures=new WeakMap()
export const pathMeasurement=path=>measures.get(path)
export function pathProfiles(tile) {
  if(!tile || !(profiles[tile.key] || tracks[tile.key] || steps[tile.key]))return tile?.paths??[]
  if(cache.has(tile))return cache.get(tile)
  const paths=tile.paths.slice()
  for(const [index,kind,x,z,levels,part,rest,deck] of profiles[tile.key]??[]){
    const source=paths[index]
    if(!source || source[0]!==kind || source[3][0]!==x || source[3][1]!==z)continue
    const points=part??source[3]
    if(points.length!==2*levels.length)continue
    paths[index]=[kind,source[1],1,points,levels,deck]
    if(rest)paths.push([kind,source[1],0,rest])
  }
  // Keep the solved deck and approach heights intact. On the ground,
  // stations, traffic and the visible pair of rails share the fitted axis.
  if(tracks[tile.key])for(const [i,x,z,X,Z,line] of unpack(tracks[tile.key])){
    const source=paths[i]
    if(source?.[0]!=='tram' || source[2] || source[4])continue
    const p=source[3]
    if(p[0]===x && p[1]===z && p.at(-2)===X && p.at(-1)===Z){
      paths[i]=['tram',source[1],0,line.map(cm=>cm/10)]
    }
  }
  const decks=new Map()
  if(steps[tile.key])for(const [i,kind,x,z,X,Z,w,line,cuts,levels] of unpack(steps[tile.key])){
    const source=paths[i]
    if(source?.[0]!==kind || source[2] || source[4])continue
    const p=source[3]
    if(p[0]===x && p[1]===z && p.at(-2)===X && p.at(-1)===Z){
      const laser=kind==='steps' && stairLevels(tile,source)
      const points=line.map(cm=>cm/10)
      const profile={width:w/100,points,cuts,levels}
      paths[i]=[kind,source[1],0,p,null,null,profile]
      if(laser){
        measures.set(paths[i],{...profile,levels:laser,laser:true})
        for(const k of [0,1]){
          const j=k?p.length-2:0
          decks.set(p[j]+':'+p[j+1],{x:points[2*k],z:points[2*k+1],width:w/100,y:laser[k]})
        }
      }
    }
  }
  // At the head of a flight the tiny connector to the upper sidewalk
  // is often projected onto the lower street by the DTM. Carry the landing
  // across that link, retaining the actual OSM connection and PCRS width.
  if(decks.size)for(const [i,path] of paths.entries()){
    if(path[0]!=='footway'||path[2]||path[4]||path[6]||path[3].length!==4||walkSurvey(tile,path))continue
    const p=path[3],a=decks.get(p[0]+':'+p[1]),b=decks.get(p[2]+':'+p[3])
    if((!a&&!b)||Math.hypot(p[0]-p[2],p[1]-p[3])>27||a&&b&&Math.abs(a.y-b.y)>33)continue
    const t=a||b
    const xy=[a?.x??p[0],a?.z??p[1],b?.x??p[2],b?.z??p[3]]
    measures.set(path,{width:t.width,points:xy,cuts:[],
      levels:[a?.y??t.y,b?.y??t.y],laser:true,landing:true})
  }
  cache.set(tile,paths)
  return paths
}
