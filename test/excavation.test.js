import test from 'node:test'
import assert from 'node:assert/strict'
import { excavate, stairPlanes } from '../src/excavation.js'
import { vergeHeight } from '../src/verge.js'
import { streetBorders, terrain, landHeight } from '../src/terrain.js'
import { pathProfiles } from '../src/path-profiles.js'
import { stairFlight } from '../src/paths.js'

const tile=(x=0,h=170)=>{
  const a=[x,h,0],b=[x+2,h,0],c=[x+2,h,2],d=[x,h,2]
  return [a,d,c,a,c,b]
}
function area(tris){
  let sum=0
  for(let i=0;i<tris.length;i+=3){
    const [a,b,c]=tris.slice(i,i+3)
    const s=(b[2]-a[2])*(c[0]-a[0])-(b[0]-a[0])*(c[2]-a[2])
    assert.ok(s>0)
    sum+=s/2
  }
  return sum
}

test('A stair bed preserves coverage, walls and shared edges across a sloping flight',()=>{
  const planes=stairPlanes({x:.3,z:.5,y:168},{x:3.3,z:1.55,y:169},.41)
  const left=excavate(tile(),planes),right=excavate(tile(2),planes)
  for(const tris of [left,right])assert.ok(Math.abs(area(tris)-4)<1e-8)
  for(let i=0;i<=100;i++){
    const z=i/50
    assert.ok(Math.abs(vergeHeight(left,2,z)-vergeHeight(right,2,z))<1e-7)
  }
  assert.ok(Math.abs(vergeHeight(left,1.8,1.025)-168.365)<1e-6)
  assert.equal(vergeHeight(left,0,2),170)
  const above=tile(0,177),below=tile(0,165)
  assert.equal(excavate(above,planes),above)
  assert.equal(excavate(below,planes),below)
  assert.equal(area(excavate(tile(),[()=>169,()=>169])),4)
})

test('Successive turning runs carve the exact minimum and never remove ground',()=>{
  const first=stairPlanes({x:.1,z:.2,y:168.3},{x:1.45,z:.8,y:168.9},.36)
  const second=stairPlanes({x:1.45,z:.8,y:168.9},{x:.47,z:1.83,y:169.6},.36)
  const tris=excavate(excavate(tile(),first),second)
  assert.ok(Math.abs(area(tris)-4)<1e-8)
  for(let u=0;u<=28;u++)for(let v=0;v<=28;v++){
    const x=u/14,z=v/14
    let y=170
    for(const cuts of [first,second])y=Math.min(y,Math.max(...cuts.map(fn=>fn([x,y,z]))))
    assert.ok(Math.abs(vergeHeight(tris,x,z)-y)<1e-7)
  }
  assert.equal(stairPlanes({x:0,z:0,y:0},{x:2,z:0,y:17},1),undefined)
})

test('The hillside beside the Farges stairs no longer rises through the treads',()=>{
  const t=terrain(-937,46)
  const match=pathProfiles(t).find(([kind,,,p])=>kind==='steps' && p.includes(-9374))
  assert.ok(match)
  const {line,width}=stairFlight(match)
  streetBorders(t)
  let cuts=0
  for(let i=1;i<line.length;i++){
    const a=line[i-1],b=line[i]
    // Sample the outside corner itself and both approaches to it.
    // The wedge between rectangular cuts is masked at mid-flight.
    for(const t of [0,.01,.5,.99,1])for(const k of [-.5,-.4,0,.4,.5]){
      const x=(a.x+a.nx*k*width)*(1-t)+(b.x+b.nx*k*width)*t
      const z=(a.z+a.nz*k*width)*(1-t)+(b.z+b.nz*k*width)*t
      const h=landHeight(x,z)
      if(h<landHeight(x,z,false)-.05)cuts++
      assert.ok(h<a.y+(b.y-a.y)*t+.04,'corner '+x+','+z)
    }
  }
  assert.ok(cuts>3)
})
