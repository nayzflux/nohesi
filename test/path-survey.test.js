import test from 'node:test'
import assert from 'node:assert/strict'
import { raw, unpack } from '../src/lyon.js'
import { terrain } from '../src/terrain.js'
import { pathProfiles } from '../src/path-profiles.js'
import { stairProfile, paths } from '../src/paths.js'
import { roadCandidates, prism, volume } from '../src/clearance.js'
import { platformSurvey, stationTracks, stopAxis } from '../src/stations.js'
import steps from '../src/map/step-survey.js'
import { tracks } from '../src/map/track-survey.js'
import { byStop } from '../src/map/platforms.js'

test('Measured treads and ramp handrails follow the bank and leave all road levels clear',()=>{
  let flights=0,ramps=0,edges=0
  for(const key of Object.keys(steps)){
    const tile={key:+key,paths:raw(+key)[4]}
    const all=pathProfiles(tile).filter(p=>p[6])
    assert.equal(all.length,unpack(steps[key]).length)
    const seen=new Set()
    for(const [kind,,bridge,p,,,survey] of all){
      assert.equal(bridge,0)
      assert.ok(!seen.has(p))
      seen.add(p)
      const fit=stairProfile(survey,kind==='steps')
      if(!fit)continue
      if(kind==='steps')flights++
      else ramps++
      if(fit.regular){
        const first=fit.line[0]
        // Long landings can be subdivided to follow the embankment.
        // Every measured riser must still be a mesh boundary.
        for(const cm of survey.cuts)assert.ok(fit.line.some(n=>
          Math.abs(Math.hypot(n.x-first.x,n.z-first.z)-cm/100)<.001))
        edges+=survey.cuts.length
      }
      for(const [i,n] of fit.line.entries()){
        assert.ok(n.y>=n.floor && n.y<=n.floor+1.45)
        if(i && fit.regular)assert.ok(Math.abs(n.y-fit.line[i-1].y)<=.261)
      }
    }
    function clear(points,rise=0){
      for(const road of roadCandidates(points,-.05,.14-rise,6+rise)){
        assert.ok(!prism(points,road,-.05,.14-rise,(road.tunnel?5.95:4.05)+rise),
          'tile '+key+' road '+road.s)
      }
    }
    // Exclude rejected fits here: the original, uncorrected walking path
    // may use a textured material for which Node has no canvas.
    paths({paths:all.filter(p=>stairProfile(p[6],p[0]==='steps'))},{
      face(a,b,c,d){clear(d?[a,b,c,d]:[a,b,c])},
      prop(x,y,z,w,h,d,color,yaw){
        const {corners,rise}=volume(x,y,z,w,h,d,yaw)
        clear(corners,rise)
      }
    })
  }
  assert.ok(flights>200 && ramps>0 && edges>2500)
})

test('Paired survey rails preserve OSM joints and only correct surface tracks',()=>{
  let matched=0,edges=0
  for(const key of Object.keys(tracks)){
    const tile={key:+key,paths:raw(+key)[4]}
    const result=pathProfiles(tile)
    for(const [i] of unpack(tracks[key])){
      const [kind,,bridge,p]=result[i]
      assert.equal(kind,'tram')
      if(bridge)continue
      assert.deepEqual(p.slice(0,2),tile.paths[i][3].slice(0,2))
      assert.deepEqual(p.slice(-2),tile.paths[i][3].slice(-2))
      assert.notEqual(p,tile.paths[i][3])
      matched++
    }
  }
  for(const stop of Object.keys(byStop)){
    const [x,z]=stop.split(',').map(d=>Number(d)/10)
    const survey=platformSurvey(x,z,stopAxis(x,z,stationTracks(terrain(x,z))))
    if(!survey?.edge)continue
    assert.ok(!survey.tunnel && survey.edge>=1.48 && survey.edge<=1.78)
    edges++
  }
  assert.ok(matched>350 && edges>0)
})
