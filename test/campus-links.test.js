import { test } from 'node:test'
import assert from 'node:assert/strict'
import { campusLinks, addCampusLinkSolids, campusLinkOccupied } from '../src/campus-links.js'
import links from '../src/map/campus-links.js'
import { studio } from '../src/campus-kit.js'
import { obstructs, prism, roadCandidates, volume } from '../src/clearance.js'
import { inBuilding } from '../src/placement.js'
import { ground } from '../src/terrain.js'
import { hasTile } from '../src/lyon.js'

const sites=Object.values(links).flat()
const local=(id,u,v)=>{
  const [,,x,z]=sites.find(row=>row[0]===id)
  const [a,,b]=studio(null,false,x/100,z/100).at(u,0,v)
  return [a,b]
}
const inside=(id,u,v,y)=>{
  const [x,z]=local(id,u,v)
  return inBuilding(x,z,y??ground(x,z),.083,1.3)
}

test('Campus links keep unique IDs and do not claim a missing sector',()=>{
  assert.equal(new Set(sites.map(r=>r[0])).size,sites.length)
  assert.equal(sites.filter(([key])=>key>0).length,122)
  for(const key of Object.keys(links))assert.ok(hasTile(+key))
  for(const [,type,x,z,w,d,h] of sites) {
    assert.ok(type && [x,z,w,d,h].every(Number.isInteger))
    assert.ok(w>0 && d>0 && h>16900 && h<19600)
  }
  campusLinks({key:0},{})
  addCampusLinkSolids({key:0},()=>assert.fail())
  assert.ok(!campusLinkOccupied(0,0))
})

test('Both rows of dugouts include the shorter middle shelter',()=>{
  const benches=sites.filter(([,type])=>type==='bench')
  assert.equal(benches.length,6)
  for(const [id,,,,w,d] of benches){
    assert.ok(id<0 ? d<300 : d>400)
    assert.ok(campusLinkOccupied(...local(id,w/200,d/200)))
    assert.ok(inside(id,w/200,d/200))
  }
})

test('Scenery exclusions follow the L-shaped walkways around Grignard and Sapin',()=>{
  assert.ok(campusLinkOccupied(...local(170046126,8,2)))
  assert.ok(!campusLinkOccupied(...local(170046126,8,5)))
  assert.ok(campusLinkOccupied(...local(170046126,8,4),2))
  assert.ok(!campusLinkOccupied(...local(170000940,5,19)))
  assert.ok(campusLinkOccupied(...local(170000940,12,19)))
})

function area(a,b,c) {
  const [x,y,z]=a.map((v,i)=>v-b[i]),[u,v,w]=a.map((n,i)=>n-c[i])
  return Math.hypot(y*w-z*v,z*u-x*w,x*v-y*u)/2
}

for(const key of Object.keys(links).map(Number)) {
  test('Campus links '+key+' keep geometry, supports and clearances at both distances',()=>{
    let count=0
    const tile={key},blocked=[]
    function check(points,rise=0) {
      const roads=roadCandidates(points,.1,.08-rise,4.1)
      if(roads.some(s=>prism(points,s,.1,.08-rise,4.1)))blocked.push(points[0])
    }
    for(const far of [false,true]) {
      let tris=0,props=0
      campusLinks(tile,{
        face(a,b,c,d,ink,material) {
          const points=d?[a,b,c,d]:[a,b,c]
          assert.ok(points.flat().every(Number.isFinite) && Number.isInteger(ink))
          assert.ok(area(a,b,c)>1e-6 && (!d || area(a,c,d)>1e-6))
          if(far)assert.equal(material,undefined)
          else assert.ok(material?.isMaterial)
          check(points)
          tris+=points.length-2
        },
        prop(x,y,z,w,h,d,ink,yaw,shape,pitch,roll) {
          assert.ok(!far && [x,y,z,w,h,d,yaw,pitch,roll].every(Number.isFinite))
          assert.ok(Math.min(w,h,d)>0 && Number.isInteger(ink))
          if(obstructs(volume(x,y,z,w,h,d,yaw,pitch,roll)))blocked.push([x,y,z])
          props++
        }
      },far)
      assert.ok(tris>0 && tris<(far?450:1900),String(tris))
      assert.ok(props<950)
    }
    addCampusLinkSolids(tile,([ring],low,high)=>{
      assert.ok(low<high && high<196 && ring.every(Number.isFinite))
      assert.ok(ring.length>=6 && ring.length%2===0)
      const points=[]
      for(let i=0;i<ring.length;i+=2)points.push([ring[i]/10,low,ring[i+1]/10])
      check(points,high-low)
      count++
    })
    assert.ok(count>0)
    assert.deepEqual(blocked.slice(0,4),[])
  })
}

test('A car can pass between Grignard supports, under the Rotonde link and across the Jacquard lightwell',()=>{
  assert.ok(inside(170046126,.21,2.53))
  // Where the second roof begins the covered route shifts to the outer
  // aisle. Continuing straight would hit the existing Grignard stair core.
  for(let u=1;u<137;u+=.25) {
    const shift=Math.min(1,Math.max(0,(u-89.5)/3))
    const [x,z]=local(170046126,u,1.34+2.56*shift)
    assert.ok(!inBuilding(x,z,ground(x,z),.98,1.65),'Grignard arcade at '+u)
  }
  assert.ok(inside(170046126,106,1.34))
  assert.ok(!inside(170046126,2.7,1.61))
  assert.ok(inside(170046126,2.7,1.61,177))
  assert.ok(!inside(170046126,112.3,4.1))
  assert.ok(!inside(170046698,3.3,4))
  assert.ok(inside(170046698,3.3,4,172.91))
  assert.ok(!inside(16075235,7.2,8.94,173.25))
  assert.ok(inside(16075235,13.2,8.94,173.25))
  assert.ok(!inside(39777607,3.53,2.78))
  assert.ok(!inside(170045736,2,2))
  assert.ok(inside(170045736,25,2))
})
