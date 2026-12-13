import test from 'node:test'
import assert from 'node:assert/strict'
import { raw } from '../src/lyon.js'
import { paths } from '../src/paths.js'
import { pathProfiles } from '../src/path-profiles.js'
import { stationTracks } from '../src/stations.js'
import { terrain } from '../src/terrain.js'
import { vergeHeight } from '../src/verge.js'
import { roadCandidates,prism } from '../src/clearance.js'
import profiles from '../src/map/path-decks.js'

test('Path corrections match their source ways and do not obstruct lanes below',()=>{
  let count=0
  for(const [id,rows] of Object.entries(profiles)){
    const tile={key:+id,paths:raw(+id)[4]}
    const adjusted=pathProfiles(tile)
    const changes=[]
    for(const [i,kind,x,z,levels,part,rest] of rows){
      const original=tile.paths[i],way=adjusted[i]
      assert.deepEqual([original[0],...original[3].slice(0,2)],[kind,x,z])
      assert.equal(way[4],levels)
      assert.equal(way[3].length,levels.length*2)
      if(rest){
        const [start,end]=part[0]===x && part[1]===z?[part,rest]:[rest,part]
        assert.deepEqual(start.slice(0,2),[x,z])
        assert.deepEqual(start.slice(-2),end.slice(0,2))
        assert.deepEqual(end.slice(-2),original[3].slice(-2))
        assert.ok(adjusted.some(([k,,raised,p])=>k===kind && !raised && p===rest))
      }
      if(original[4])assert.ok(levels.every((h,j)=>h-original[4][j]<=22.001))
      changes.push(way)
    }
    paths({paths:changes},{prop(){},face(a,b,c,d){
      const points=d?[a,b,c,d]:[a,b,c]
      for(const q of roadCandidates(points,-.22,.25,4.05)){
        assert.ok(!prism(points,q,-.22,.25,q.tunnel?5.95:4.05),'lane '+q.s+' tile '+id)
      }
      count++
    }})
  }
  assert.ok(count>1000)
})

test('Shared decks keep one slab frame, railings and elevations across way splits',()=>{
  const ends=new Map()
  let joints=0,slabs=0
  for(const id of Object.keys(profiles)){
    const tile={key:+id,paths:raw(+id)[4]}
    for(const [kind,,bridge,p,h,deck] of pathProfiles(tile)){
      if(!deck)continue
      assert.ok(bridge)
      assert.ok([-1,0,1].includes(deck[0]))
      if(deck.length===4){
        const [,nx,nz,width]=deck
        assert.equal(kind,'tram')
        assert.ok(Math.abs(Math.hypot(nx,nz)-1)<1e-5 && width>0)
        slabs++
      }else assert.equal(deck.length,1)
      for(const i of [0,h.length-1]){
        const key=[kind,p[2*i],p[2*i+1]].join('/')
        if(ends.has(key)){
          const other=ends.get(key)
          assert.ok(Math.abs(other.y-h[i])<.01,key)
          assert.deepEqual(deck.slice(1),other.frame,key)
          joints++
        }
        ends.set(key,{y:h[i],frame:deck.slice(1)})
      }
    }
  }
  assert.ok(slabs>1 && joints>slabs)
})

test('Galliéni tramways and cycleway span the ramps continuously at the simulated rail height',()=>{
  const deck=[],bed=[],bike=[]
  for(const key of [-1997,-1996,-996]){
    const elevated=pathProfiles({key,paths:raw(key)[4]}).filter(p=>p[2])
    paths({paths:elevated},{prop(){},face(a,b,c,d,ink){
      const out=ink===0x7d8964?bed:ink===0xa66050?bike:ink===0x928977?deck:null
      if(!out)return
      out.push(a,b,c)
      if(d)out.push(a,c,d)
    }})
  }
  let checks=0
  for(const p of stationTracks(terrain(-227,997))){
    if(p.kind!=='tram')continue
    for(let d=.05;d<p.len;d+=.25){
      const x=p.a.x+d*p.dx,z=p.a.z+d*p.dz
      if(x< -250||x> -197)continue
      const y=vergeHeight(bed,x,z)
      assert.ok(Math.abs(y+.017-p.y-p.rise*d/p.len)<.04,'rail '+x+','+z)
      checks++
    }
  }
  assert.ok(checks>390)
  for(let x=-245;x<-200;x+=.25){
    const z=992+(x+240)*.445
    assert.ok(vergeHeight(bike,x,z-6)>171,'cycle '+x)
    for(let u=-8;u<1;u+=.25)assert.ok(vergeHeight(deck,x,z+u)>170,'deck '+x+','+u)
  }
})
