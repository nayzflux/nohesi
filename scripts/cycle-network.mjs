// Export the actual aligned road and rail axes, including deck adjustments.
// JSON travels to cycle_survey.py over a pipe, never to the browser.
import { network } from '../src/road.js'
import { pathProfiles } from '../src/path-profiles.js'
import { unpack, tileId } from '../src/lyon.js'
import tiles from '../src/map/tiles.js'

const dm = x => Math.round(x*10)
for (const {id,segments} of network) {
  const rows=[]
  for (const [i,q] of segments.entries()) {
    if(q.fast || q.private || q.tunnel || q.len<.25)continue
    const {a,b}=q
    rows.push([tileId((a.x+b.x)/2,(a.z+b.z)/2),id,i,q.name,+q.one,+q.bridge,q.order,
      dm(a.x),dm(a.z),dm(b.x),dm(b.z),dm(a.y),dm(b.y)])
  }
  if(rows.length)console.log(JSON.stringify(['roads',rows]))
}
for(const [id,value] of Object.entries(tiles)){
  const paths=pathProfiles({key:+id,paths:unpack(value)[4]})
  const rows=[]
  for(const [i,[kind,w,bridge,p,levels]] of paths.entries()){
    if(!['cycleway','bankCycle','path','footway','pedestrian','bankWalk','tram','rail'].includes(kind))continue
    rows.push([+id,i,kind,w,bridge,p,levels])
  }
  if(rows.length)console.log(JSON.stringify(['paths',rows]))
}
