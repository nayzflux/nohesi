// Scan every compiled road stencil in the same frame used by the game.
// No renderer, network, or original GIS cache is needed.
import assert from 'node:assert/strict'
import data from '../src/map/cycle-survey.js'
import baked from '../src/map/cycle-paint.js'
import { unpack } from '../src/lyon.js'
import { cycleSurvey,cycleFingerprint } from '../src/cycle-survey.js'
import { cyclePaint,cycleMaterial } from '../src/cycle-markings.js'
import { terrain,evict } from '../src/terrain.js'
import { contains } from '../src/polygons.js'
import { crosswalks,lanes } from '../src/pavement.js'
import { prism } from '../src/clearance.js'

const ids=new Set(), marked=new Set()
const counts={roads:0,metres:0,stencils:0,dashes:0,bridges:0,gradeSeparated:0,tracks:{}}
let x=-1e9,z=-1e9
for(const key of Object.keys(data).map(Number).sort((a,b)=>a-b)){
  const i=Math.round(key/1000),j=key-i*1000
  if(Math.hypot(i-x,j-z)>3){evict(i*240,j*240);x=i;z=j}
  const tile=terrain(i*240,j*240)
  const survey=cycleSurvey(tile)
  const [runs,paths]=unpack(data[key])
  assert.equal(survey.stale,false,'Stale roads in '+key)
  assert.equal(survey.paths.size,paths.length,'Stale paths in '+key)
  assert.equal(survey.roads.length,runs.reduce((n,r)=>n+r[2]-r[1],0))
  for(const {style,gid} of survey.paths.values()){
    ids.add(gid)
    counts.tracks[style]=(counts.tracks[style]??0)+1
  }
  if(!runs.length)continue
  const [checksum,plans]=unpack(baked[key])
  assert.equal(checksum,cycleFingerprint(key),'Stale cycle bake in '+key)
  assert.equal(plans.length,survey.roads.length*2)
  const masks=survey.rails.slice()
  for(let u=-1;u<=1;u++)for(let v=-1;v<=1;v++){
    masks.push(...crosswalks(terrain(tile.x0+u*240,tile.z0+v*240)))
  }
  let owner,source,support
  cyclePaint(tile,{
    inspectCycle(q,gid){
      assert.ok(!q.fast&&!q.private&&!q.tunnel)
      ids.add(gid)
      source=gid
      owner=q
      support=null
      counts.roads++
      counts.metres+=q.len
      if(q.bridge)counts.bridges++
    },
    face(a,b,c,d,ink,material,u,v,uv){
      support??=lanes(owner)
      const points=[a,b,c,d]
      const where=key+' '+source+' '+owner.name
      assert.ok(points.every(p=>p.every(Number.isFinite)),where)
      assert.ok(support.some(({p})=>points.every(([x,y,z])=>contains(p,x,z,.003))),
        'Stencil outside its own carved lane '+where)
      for(const mask of masks){
        if(!prism(points,mask,0,-80,80))continue
        assert.ok(!prism(points,mask,0,-1.45,1.45),'Track or pedestrian crossing '+where)
        counts.gradeSeparated++
      }
      if(material===cycleMaterial){
        counts.stencils++
        assert.ok(uv.length===8 && uv.every(Number.isFinite),where)
      }else counts.dashes++
      marked.add(source)
    }
  })
}
console.log({...counts,matchedIds:ids.size,roadIdsPainted:marked.size})
