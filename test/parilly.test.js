import test from 'node:test'
import assert from 'node:assert/strict'
import { addParillySolids, drawParilly, isParillyFootprint } from '../src/parilly.js'
import survey from '../src/map/parilly.js'
import { terrain, landHeight } from '../src/terrain.js'
import { footprints, inBuilding } from '../src/placement.js'
import { prism, roadCandidates } from '../src/clearance.js'

const {x,z,base,lower,sill,upper,count,phase}=survey
const tile=terrain(x,z)
function radial(i,r) {
  const a=(phase+i*360/count)*Math.PI/180
  return [x+r*Math.cos(a),z+r*Math.sin(a)]
}

function area(a,b,c) {
  const [u,v,w]=b.map((t,i)=>t-a[i]),[p,q,r]=c.map((t,i)=>t-a[i])
  return Math.hypot(v*r-w*q,w*p-u*r,u*q-v*p)/2
}

test('Parilly replaces just the 55 m OSM extrusion in the owning tile',()=>{
  const retired=footprints(tile).filter(([,,,rings])=>isParillyFootprint(tile,rings))
  assert.equal(tile.key,21015)
  assert.equal(retired.length,1)
  assert.equal(retired[0][0],550)
  const other={key:tile.key+1}
  assert.equal(isParillyFootprint(other,retired[0][3]),false)
  drawParilly(other,{face:assert.fail})
  addParillySolids(other,assert.fail)
})

test('Parilly keeps both tanks, the roof and the open galleries at both distances',()=>{
  const counts=[]
  for(const far of [false,true]) {
    const levels=new Set()
    let triangles=0,walk=0
    drawParilly(tile,{face(a,b,c,d,ink,material){
      const pts=d?[a,b,c,d]:[a,b,c]
      assert.ok(pts.flat().every(Number.isFinite)&&Number.isInteger(ink))
      assert.equal(material,undefined)
      assert.ok(area(a,b,c)>1e-6&&(!d||area(a,c,d)>1e-6))
      for(const q of roadCandidates(pts,.28,-.38,6.05))
        assert.ok(!prism(pts,q,.28,-.38,q.tunnel?6.05:4.15),q.name)
      for(const [,y] of pts)levels.add(y)
      if(ink===0xc4b296) {
        const [u,h,v]=a.map((n,i)=>(n+b[i]+c[i])/3)
        assert.ok(Math.abs(h-landHeight(u,v,false)-.03)<.001)
        walk+=area(a,b,c)
      }
      triangles+=pts.length-2
    }},far)
    if(!far)assert.ok(walk>64&&walk<65)
    for(const y of [lower,sill,upper,survey.cap,survey.rim,survey.dome])assert.ok(levels.has(y))
    counts.push(triangles)
  }
  assert.ok(counts[0]<8000&&counts[1]<1800&&counts[1]>800,counts.join('/'))
})

test('Parilly arcade gaps, annex and shaft agree with the real collision grid',()=>{
  assert.equal(count,16)
  assert.ok(Math.abs(base-landHeight(x,z))<.25)
  let shapes=0
  addParillySolids(tile,([ring],low,high)=>{
    assert.ok(high>low&&ring.length>=8&&ring.every(Number.isFinite))
    shapes++
  })
  assert.equal(shapes,2*count+4)
  assert.ok(inBuilding(x,z,base,.9,1.3))
  for(let i=0;i<count;i++) {
    const pier=radial(i,14.1), gap=radial(i+.5,13.4)
    assert.ok(inBuilding(...pier,base,.2,1.3))
    assert.ok(inBuilding(...pier,sill+3,.2,1.3))
    assert.equal(inBuilding(...gap,base,.9,1.3),i===6)
    assert.equal(inBuilding(...gap,sill+3,.9,1.3),false)
    for(const floor of [lower,upper])assert.ok(inBuilding(...gap,floor+1,.2,1.3))
  }
})
