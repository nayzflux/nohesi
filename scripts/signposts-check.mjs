// Replay the shipped directions and triangulated posts on the real road mesh.
import assert from 'node:assert/strict'
import survey from '../src/map/signposts.js'
import {raw,release,size} from '../src/lyon.js'
import {terrain,evict} from '../src/terrain.js'
import {fixtures} from '../src/placement.js'
import {controls,controlApproaches,heads,scan} from '../src/signals.js'
import {obstructs,volume} from '../src/clearance.js'
import {nearest} from '../src/road.js'

const counts={}
for(const [id,rows] of Object.entries(survey)){
  const key=Number(id)
  const i=Math.round(key/1000),j=key-i*1000
  const x=(i+.5)*size,z=(j+.5)*size
  scan(x,z,0)
  const points=raw(key)[5]
  for(const [kind,X,Z,extra,angle,dir] of rows){
    const now=kind==='add'?'sign':kind
    const p=points.find(p=>p[0]===now&&p[1]===X&&p[2]===Z)
    assert.ok(p)
    assert.equal(p[8].heading,angle/1000)
    assert.equal(p[8].dir,dir)
    const rec=counts[kind]??={matched:0,attached:0,viaOneWay:0,oppositeFallback:0,wrongSideRemoved:0}
    rec.matched++
    const name=X+','+Z
    if(kind==='add'){
      assert.equal(heads.has(name),false)
      const fixture=fixtures(terrain(x,z)).find(f=>f.id==='sign:'+name)
      if(!fixture)continue
      assert.equal(fixture.yaw,angle/1000)
      assert.ok(!obstructs(volume(fixture.x,fixture.y+1.325,fixture.z,.78,2.65,.24,fixture.yaw),.16,-.32,4.2))
      if(extra==='B1'||extra.startsWith('B1,')){
        const hit=nearest(fixture.x,fixture.z,-1,18,-1,fixture.y,q=>!q.private&&!q.tunnel)
        if(!hit?.segment.one||Math.cos(hit.yaw-fixture.yaw)>-.94)rec.oppositeFallback++
      }
      rec.attached++
    }else if(kind!=='sign'&&heads.has(name)){
      const rule=heads.get(name)
      const hit=nearest(X/10,Z/10,-1,16,-1,undefined,q=>!q.private&&!q.tunnel)
      const rules=controls.get(hit.segment.id).filter(r=>r.name===name)
      assert.ok(rules.length,name)
      if(!dir){
        // A rotation without an explicit approach may still identify a
        // working rule on a single-direction road. Check both invariants.
        assert.ok(hit.segment.one && Math.cos(angle/1000-hit.yaw)>.94,name)
        rec.viaOneWay++
      }else if(controlApproaches(kind,hit,X/10,Z/10).some(a=>a.dir===-dir))rec.wrongSideRemoved++
      if(rule.dir!==(dir||1))rec.oppositeFallback++
      else assert.ok(rules.every(r=>r.dir===(dir||1)))
      rec.attached++
    }
  }
  evict(x,z)
  release(key)
}
console.table(counts)
for(const rec of Object.values(counts))assert.equal(rec.oppositeFallback,0)
for(const kind of ['add','traffic_signals','stop','give_way'])assert.equal(counts[kind].matched,counts[kind].attached,kind)
