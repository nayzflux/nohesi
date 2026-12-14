import { test } from 'node:test'
import assert from 'node:assert/strict'
import { campus, campusOccupied, isCampusModel, isCampusShell, addCampusSolids } from '../src/campus.js'
import { studio } from '../src/campus-kit.js'
import core from '../src/map/campus-owners.js'
import extra from '../src/map/campus-extra.js'
import { footprintKey } from '../src/facades.js'
import { raw } from '../src/lyon.js'
import { buildings, inBuilding } from '../src/placement.js'
import { obstructs, prism, roadCandidates, volume } from '../src/clearance.js'

const keys = Object.keys({...core,...extra}).map(Number)

function geometry(key, far) {
  const faces=[], props=[]
  campus({key},{
    face(a,b,c,d,ink,material,u,v,uv) {
      faces.push({points:d?[a,b,c,d]:[a,b,c],ink,material,uv})
    },
    prop(x,y,z,w,h,d,ink,yaw,shape,pitch,roll) {
      props.push({x,y,z,w,h,d,ink,yaw,shape,pitch,roll})
    }
  },far)
  return {faces,props}
}

test('Dedicated campus meshes replace each assigned footprint exactly once', () => {
  for (const key of keys) {
    const assigned=raw(key)[3].map(b=>b[3]).filter(rings=>isCampusModel({key},rings))
    // Two cadastral levels share the Rotonde's polygon.
    const expected=[...core[key]??[],...extra[key]??[]]
    assert.deepEqual([...new Set(assigned.map(footprintKey))].sort(),expected.sort())
    assert.ok(assigned.every(rings=>!isCampusModel({key:0},rings)))
  }
  assert.deepEqual(geometry(0,false),{faces:[],props:[]})
})

test('Only the matching municipal shell is hidden under the Atrium',()=>{
  const tile={key:9989,buildings:raw(9989)[3]}
  const models=buildings(tile)
  const hidden=models.flatMap(([,xyz],i)=>isCampusShell(tile,i,xyz)?[i]:[])
  assert.deepEqual(hidden,[1])
  const xy=Array.from(models[1][1])
  assert.ok(!isCampusShell({key:9990},1,xy))
  assert.ok(!isCampusShell(tile,2,xy))
  xy[0]++
  assert.ok(!isCampusShell(tile,1,xy))
})

test('The detached parts of Galilée, Haefely and the MDE are owned by their main models',()=>{
  for(const [key,parts] of [[11989,[305473,11715859]],[9987,[8511841,15347525,16726751]],
    [12987,[7582190]]]) {
    const models=raw(key)[3].filter(b=>parts.includes(footprintKey(b[3])))
    assert.equal(models.length,parts.length)
    for (const [,,,rings] of models)assert.ok(isCampusModel({key},rings))
  }
})

test('The open hall reserves only its roof footprint against tree and street furniture placement',()=>{
  const {at}=studio(null,false,2991,-2636)
  for(const [u,v,expected] of [[0,0,true],[17.55,13.4,true],[-17.52,-14.5,true],
    [17.71,0,false],[0,-14.76,false],[0,13.57,false],[-18,9,false],[100,100,false]]) {
    const [x,,z]=at(u,0,v)
    assert.equal(campusOccupied(x,z),expected)
  }
  // Two tree crowns reach the eaves despite their trunks lying outside.
  assert.ok(campusOccupied(2998,-2622.8,2))
  assert.ok(campusOccupied(2983.4,-2650.5,2))
  assert.ok(!campusOccupied(2973.5,-2618.8,2))
})

function area(a,b,c) {
  const [u,v,w]=a.map((x,i)=>x-b[i]), [l,m,n]=a.map((x,i)=>x-c[i])
  return Math.hypot(v*n-w*m,w*l-u*n,u*m-v*l)/2
}

for (const key of keys) {
  test('Campus tile '+key+' has valid geometry at both distances and leaves roads clear', () => {
    const peaks=[]
    for (const far of [false,true]) {
      const {faces,props}=geometry(key,far)
      const blockers=[]
      let peak=0, triangles=0
      for (const {points,ink,material,uv} of faces) {
        assert.ok(Number.isInteger(ink) && points.flat().every(Number.isFinite))
        assert.ok(area(...points)>1e-6)
        if(points.length===4)assert.ok(area(points[0],points[2],points[3])>1e-6)
        triangles+=points.length-2
        if (far)assert.equal(material,undefined)
        else assert.ok(material?.isMaterial)
        if (uv)assert.ok(uv.every(t=>t>=0 && t<=1))
        for(const [,y] of points)peak=Math.max(peak,y)
        if(roadCandidates(points,.1,.08,4.1).some(q=>prism(points,q,.1,.08,4.1)))
          blockers.push(points[0])
      }
      for(const {x,y,z,w,h,d,ink,yaw,pitch,roll} of props) {
        assert.ok(Number.isInteger(ink) && [x,y,z,w,h,d,yaw,pitch,roll].every(Number.isFinite))
        assert.ok(Math.min(w,h,d)>0)
        const bounds=volume(x,y,z,w,h,d,yaw,pitch,roll)
        peak=Math.max(peak,y+bounds.rise)
        if(obstructs(bounds))blockers.push([x,y,z])
      }
      assert.deepEqual(blockers,[])
      assert.ok(peak>178 && peak<211)
      assert.ok(triangles>0 && triangles<(far?550:5000))
      assert.ok(far ? props.length===0 : props.length>0 && props.length<1800)
      peaks.push(peak)
    }
    assert.ok(Math.abs(peaks[0]-peaks[1])<.5)
  })
}

test('I-Factory has forty full-height asymmetric concrete Ys and no survey crane',()=>{
  const {props}=geometry(12989,false)
  assert.equal(props.filter(p=>p.h>23).length,40)
  assert.equal(props.filter(p=>p.w>19 && Math.abs(p.roll)>1).length,40)
})

test('The three saddle halls retain the measured centre and corner diagonals in the skyline',()=>{
  for(const [key,x,z,h] of [[11988,2988.3,-2742.5,177.29],
    [12988,3128.8,-2737.7,178.01],[12988,3272.1,-2731.5,178.13]]) {
    const {at}=studio(null,false,x,z)
    for (const far of [false,true]) {
      const points=geometry(key,far).faces.filter(p=>p.ink===0x535664).flatMap(p=>p.points)
      const y=(u,v)=>{
        const [px,,pz]=at(u,0,v)
        return points.find(([a,,b])=>Math.hypot(a-px,b-pz)<.001)?.[1]
      }
      assert.ok(Math.abs(y(0,0)-h)<.01)
      for (const r of [11.46,-11.46]) {
        assert.ok(y(r,r)>h+3)
        assert.ok(y(r,-r)<h-3)
      }
    }
  }
})

test('Campus collision envelopes follow the same metric plans and leave the lane prism clear',()=>{
  for(const key of keys) {
    let count=0
    addCampusSolids({key},([ring],base,top)=>{
      assert.ok(ring.length>=6 && ring.length%2===0 && ring.every(Number.isFinite))
      assert.ok(base<top && top<211)
      const points=[]
      for(let i=0;i<ring.length;i+=2)points.push([ring[i]/10,base,ring[i+1]/10])
      const roads=roadCandidates(points,.1,.08-(top-base),4.1)
      assert.ok(!roads.some(q=>prism(points,q,.1,.08-(top-base),4.1)))
      count++
    })
    assert.ok(count>=1 && count<80)
  }
})

test('Local collision queries respect piloti, stairs, underpasses and cantilevers',()=>{
  const inside=(x0,z0)=>(u,z,y=169.4)=>{
    const [x,,v]=studio(null,false,x0,z0).at(u,y,z)
    return inBuilding(x,v,y,.1,1.3)
  }
  const factory=inside(3141.7,-2627.1)
  assert.ok(factory(.36,.34))
  assert.ok(!factory(.36,2.4))
  assert.ok(factory(2.15,2.4))
  const cpe=inside(2689.5,-2915.9)
  assert.ok(!cpe(76.8,31.9))
  assert.ok(cpe(76.8,31.9,175))
  assert.ok(!cpe(39.6,-2.8))
  assert.ok(cpe(39.6,-2.8,176))
  assert.ok(!cpe(26,28))
  assert.ok(cpe(49,33))
  const library=inside(2842.7,-2707.9)
  assert.ok(library(39,31))
  assert.ok(!library(-2,24,173.6))
  assert.ok(library(-2,24,180))
  assert.ok(inside(3145.3,-2894.35)(0,-24))
  assert.ok(inside(2988.3,-2742.5)(14.8,-14.8))
  const canopy=inside(2991,-2636)
  assert.ok(canopy(-10.52,13.3))
  assert.ok(canopy(17.46,-.565))
  for(let z=-14;z<14;z++)assert.ok(!canopy(0,z))
  assert.ok(canopy(0,0,176.8))
  const mendel=inside(2821.2,-2580.9)
  assert.ok(mendel(-2.39,3.65))
  assert.ok(!mendel(-2.39,7))
})
