// Match only the actual road or path used at bake time. Never attach a cached
// bicycle marking to a replacement street or a different bridge deck.
import data from './map/cycle-survey.js'
import { unpack } from './lyon.js'
import { network } from './road.js'
import { reserve } from './clearance.js'

const cache = new WeakMap()

// A changed survey can keep the same number of segments but change sides.
export function cycleFingerprint(key){
  const text=data[key]
  let hash=2166136261
  for(let i=0;i<text.length;i++)hash=Math.imul(hash^text.charCodeAt(i),16777619)
  return hash>>>0
}

function digest(coords, h=2166136261) {
  for (const value of coords) h=Math.imul(h^value,16777619)
  return h>>>0
}

export function cycleRun(segments,start,end,expected) {
  let hash=2166136261
  if(!segments || start<0 || start>=end || end>segments.length)return false
  for(let i=start;i<end;i++){
    const {a,b,tunnel,fast,private: restricted}=segments[i]
    if(tunnel || fast || restricted)return false
    hash=digest([a.x,a.z,b.x,b.z,a.y,b.y].map(v=>Math.round(v*10)),hash)
  }
  return hash===expected
}

function rail([x,z,u,v,y,h,w]) {
  const len=Math.hypot(u-x,v-z)/10
  return {a:{x:x/10,z:z/10,y:y/10},b:{x:u/10,z:v/10,y:h/10},
    len,dx:(u-x)/(10*len),dz:(v-z)/(10*len),grade:(h-y)/(10*len),width:w/20}
}

export function cycleSurvey(tile) {
  if(!data[tile.key])return
  if(cache.has(tile))return cache.get(tile)
  const [runs,styles,tracks]=unpack(data[tile.key])
  const roads=[],paths=new Map(),rails=tracks.map(rail)
  let stale=false
  for(const [id,start,end,hash,gid,left,right] of runs){
    const segments=network[id]?.segments
    if(!cycleRun(segments,start,end,hash)){stale=true;continue}
    for(let i=start;i<end;i++)roads.push({q:segments[i],gid,left,right})
  }
  for(const [index,hash,gid,style] of styles) {
    const path=tile.paths[index]
    if(!path || path[2] || path[4] || digest(path[3])!==hash)continue
    if(style==='walk' ? !['path','footway','pedestrian'].includes(path[0]) : path[0]!=='cycleway')continue
    paths.set(path[3],{gid,style})
  }
  const survey={roads,paths,rails,stale}
  cache.set(tile,survey)
  return survey
}

export function cycleStyle(tile,path) {
  if(!path || path[2] || path[4] || path[6])return
  return cycleSurvey(tile)?.paths.get(path[3])?.style
}

// Subtract only the rail bed on this level. The same test applies to the
// transparent shared-use paint and to the opaque asphalt of separate tracks.
export function cycleClearance(tile,batch) {
  const rails=cycleSurvey(tile)?.rails
  return rails?.length ? reserve(batch,{roads:rails,margin:.1,bottom:-1.55,top:1.55}) : batch
}
