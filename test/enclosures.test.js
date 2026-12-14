import test from 'node:test'
import assert from 'node:assert/strict'
import { fixtures } from '../src/placement.js'
import { blockedByFence, leCheval, enclosures, enclosureContact, enclosureSteps, hitEnclosures, openSpans } from '../src/enclosures.js'
import { terrain, streetBorders, landHeight } from '../src/terrain.js'
import { nearbySegments } from '../src/road.js'
import { prism } from '../src/clearance.js'
import { size } from '../src/lyon.js'

test('A driveway cuts a gap in its wall without removing another level',()=>{
  const road={a:{x:0,y:165,z:-8},b:{x:0,y:165,z:8},dx:0,dz:1,grade:0,width:2,len:16}
  const wall=y=>openSpans([-8,y,0],[8,y,0],2,.18,[road])
  const gaps=wall(165)
  assert.equal(gaps.length,2)
  assert.equal(gaps[0][0],0)
  assert.equal(gaps[1][1],1)
  assert.ok(gaps[0][1]<.35 && gaps[1][0]>.65)
  assert.deepEqual(wall(170),[[0,1]])
  assert.deepEqual(wall(159),[[0,1]])
  road.tunnel=true
  assert.equal(wall(170).length,2)
  assert.deepEqual(wall(172),[[0,1]])
})

test('A low wall is solid from both sides, with finite ends and vertical clearance',()=>{
  const wall={p:[0,20,0],r:[0,21,4],dx:0,dz:1,len:4,radius:.14,height:1,foot:-.22}
  const car={x:.8,y:20.55,z:2,yaw:0}
  const right=enclosureContact(car,wall)
  assert.ok(right.nx>.99 && right.depth>0)
  assert.ok(enclosureContact({...car,x:-.8},wall).nx<-.99)
  assert.equal(enclosureContact({...car,y:21.7},wall),undefined)
  assert.equal(enclosureContact({...car,y:18},wall),undefined)
  assert.equal(enclosureContact({...car,z:6.5},wall),undefined)
  assert.ok(enclosureContact({...car,x:1.6,yaw:Math.PI/2},wall))
})

const at=key=>terrain(Math.round(key/1000)*size,(key-Math.round(key/1000)*1000)*size)
test('The hillside wall crosses the low spot at Fourvière without floating',()=>{
  const tile=at(-4998)
  streetBorders(tile)
  const wall=enclosures(tile).find(w=>Math.hypot(w.p[0]+1154.95,w.p[2]-681.55)<.02)
  assert.ok(wall)
  const {p,r,len,radius,dx,dz,foot}=wall
  for(let i=0;i<=12;i++)for(const d of [-radius,radius]){
    const x=p[0]+i*dx*len/12-dz*d, z=p[2]+i*dz*len/12+dx*d
    assert.ok(p[1]+(r[1]-p[1])*i/12+foot<=landHeight(x,z))
  }
})

test('Real Lyon enclosures share their rendering and collision cuts with the street network',()=>{
  let faces=0,panels=0,hits=0
  for(const key of [-4998,-4990,-4000,-3997,-2998,-2996,0,1000,2003,5998,6996]){
    const tile=at(key)
    const list=enclosures(tile)
    if(!list.length)continue
    for(const step of enclosureSteps(tile,{prop(){},face(){faces++}})){}
    for(const w of list){
      const {p,r,height,radius}=w
      const up=([x,y,z])=>[x,y+height+.14,z]
      const down=point=>[point[0],point[1]+(point===r?w.footEnd??w.foot:w.foot),point[2]]
      const x=(p[0]+r[0])/2,z=(p[2]+r[2])/2
      for(const q of nearbySegments(x,z,22)){
        assert.ok(!prism([down(p),down(r),up(r),up(p)],q,radius+.12,-.28,q.tunnel?6.05:4.15))
      }
      panels++
    }
    const w=list[0]
    const car={x:w.p[0]+w.dx*w.len/2-.6*w.dz,z:w.p[2]+w.dz*w.len/2+.6*w.dx,
      y:(w.p[1]+w.r[1])/2,yaw:Math.atan2(w.dx,-w.dz)}
    hitEnclosures(car,(nx,nz)=>{assert.ok(Math.abs(Math.hypot(nx,nz)-1)<1e-6);hits++})
  }
  assert.ok(panels>20 && faces>panels && hits>0)
})

test('The Bellecour podium has sitting-height copings and a solid plinth at the artwork coordinates',()=>{
  const {x,z,yaw}=leCheval
  const edges=[...enclosures(at(-1001)), ...enclosures(at(-1000))]
    .filter(({p})=>Math.hypot(p[0]-x,p[2]-z)<18)
  assert.ok(edges.length>=4 && edges.every(w=>w.height<.55))
  let paving=0
  for(const step of enclosureSteps(at(-1000),{prop(){},face(a,b,c,d,ink){
    if(ink===0xb2967e && a.every(Number.isFinite))paving++
  }})){}
  assert.ok(paving>50)
  let hits=0
  // The car clips the surveyed plinth at +3 m and just clears it at +4 m.
  hitEnclosures({x:x+4,z,y:168,yaw},()=>hits++)
  assert.equal(hits,0)
  hitEnclosures({x:x+3,z,y:168,yaw},()=>hits++)
  assert.equal(hits,1)
  hitEnclosures({x:-126,z:15,y:167.5,yaw},()=>hits++)
  assert.equal(hits,1)
})

test('Park benches do not straddle the railings',()=>{
  const seats=fixtures(at(-5005)).filter(f=>f.kind==='bench')
  assert.ok(seats.length)
  for(const seat of seats)assert.equal(blockedByFence(seat.x,seat.z,seat.y,seat.yaw,.62,1.98,1),false)
})
