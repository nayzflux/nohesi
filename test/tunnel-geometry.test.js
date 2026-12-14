import test from 'node:test'
import assert from 'node:assert/strict'
import { network, nearbySegments, segmentAt } from '../src/road.js'
import { prism } from '../src/clearance.js'
import { structure } from '../src/structures.js'

test('tunnel forks and portal cheeks stay clear above the vehicle envelope',()=>{
  let tubes=0,panels=0,cheeks=0
  for(const way of network)for(const q of way.segments){
    if(!q.tunnel || q.bridge)continue
    tubes++
    const others=nearbySegments((q.a.x+q.b.x)/2,(q.a.z+q.b.z)/2,q.len/2+q.width+14)
    structure(q,{
      prop(){},
      face(a,b,c,d,ink){
        if(ink===0xc9bdab)panels++
        else if(ink===0x968675)cheeks++
        else return
        for(const other of others){
          if(other===q)continue
          const part=prism(d?[a,b,c,d]:[a,b,c],other,-.35,2.45,3.8)
          // A shared vertical edge has zero surface area.
          if(!part || !part.some(p=>Math.hypot(p[0]-part[0][0],p[2]-part[0][2])>.01))continue
          const heights=part.map(p=>p[1])
          assert.ok(Math.max(...heights)-Math.min(...heights)<.1,
            q.name+' '+q.s+' hangs across '+other.name+' '+other.s)
        }
      }
    })
  }
  assert.ok(tubes>3000 && panels>3000 && cheeks>100)
})

test('the ceiling meets both shoulders at the same vertices, including inside a split',()=>{
  for(const s of [494800013,683000315,490300075,490300310]){
    const q=segmentAt(s)
    const roof=[],shoulders=[]
    structure(q,{
      prop(){},
      face(a,b,c,d,ink){
        if(ink===0x444249)roof.push(a,b,c,d)
        if(ink===0x645d54)shoulders.push(a,b,c,d)
      }
    })
    assert.ok(roof.length && shoulders.length,q.name)
    // Centre panels may also have new vertices on a higher road's cut.
    // Only the four original corners are shared with shoulder panels.
    for(const end of [q.a,q.b])for(const side of [-.66,.66]){
      const x=end.x+end.nx*side*end.half,z=end.z+end.nz*side*end.half
      const p=roof.find(v=>v && Math.hypot(v[0]-x,v[2]-z)<.001)
      assert.ok(p && shoulders.some(r=>r &&
        Math.hypot(r[0]-p[0],r[1]-p[1],r[2]-p[2])<.001),q.name+' at '+s)
    }
  }
})
