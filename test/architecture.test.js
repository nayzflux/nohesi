import test from 'node:test'
import assert from 'node:assert/strict'
import { architecture, missingFaces } from '../src/architecture.js'
import { supportedSpans } from '../src/storefronts.js'
import { trim } from '../src/facades.js'
import { buildings } from '../src/placement.js'
import { terrain } from '../src/terrain.js'
import { prism, reserve } from '../src/clearance.js'

const box=[[0,0,0],[6,0,0],[6,0,5],[0,0,5],[0,9,0],[6,9,0],[6,9,5],[0,9,5]]
const floor=[0,1,2,2,3,0], roof=[4,5,6,6,7,4]
const front=[0,1,5,5,4,0], back=[2,3,7,7,6,2]
const ends=[1,2,6,6,5,1,3,0,4,4,7,3]
const sides=[...front,...back,...ends]

test('repair the actual missing roof and wall faces without changing source indices',()=>{
  assert.deepEqual(missingFaces(box,[...roof,...sides,...floor],0),[])
  const open=[...sides,...floor,4,5,6]
  const snapshot=open.slice()
  const cap=missingFaces(box,open,0)
  assert.deepEqual(open,snapshot)
  assert.deepEqual(new Set(cap),new Set([box[4],box[6],box[7]]))
  const wall=missingFaces(box,[...roof,...back,...ends,...floor],0)
  assert.equal(wall.length,6)
  assert.ok(wall.every(p=>p[2]===0))
  // Quantisation can merge distinct indices into the same point.
  const repeated=[...box,[...box[0]]]
  assert.deepEqual(missingFaces(repeated,[...sides,...roof,8,...floor.slice(1)],0),[])
})

test('courtyards and through-passages have no opposite skin to stitch to',()=>{
  assert.deepEqual(missingFaces(box,sides,0),[])
  assert.deepEqual(missingFaces(box,[...floor,...roof,...ends],0),[])
  const outer=box.map(([x,y,z])=>[x*2-3,y,z*2-2.5])
  const indices=sides.map(i=>i+8)
  for(let i=0;i<4;i++) {
    const j=(i+1)%4
    // Both slabs go around the well. Leave its inside edges open.
    for(const k of [0,4])indices.push(i+k,j+k,j+k+8,j+k+8,i+k+8,i+k)
  }
  assert.deepEqual(missingFaces([...box,...outer],indices,0),[])
})

test('a repaired wall still passes through the road and tunnel cutting stage',()=>{
  const q={a:{x:3,y:0,z:-2},b:{x:3,y:0,z:2},tunnel:true,len:4,dx:0,dz:1,width:1,grade:0}
  const faces=[]
  const batch=reserve({face:(a,b,c)=>faces.push([a,b,c])},{roads:[q],tunnelTop:6.05,margin:.28})
  const wall=missingFaces(box,[...roof,...back,...ends,...floor],0)
  for(let i=0;i<wall.length;i+=3)batch.face(...wall.slice(i,i+3))
  assert.ok(faces.length>2)
  for(const tri of faces)assert.equal(prism(tri,q,.27,0,6.04),null)
})

test('Farges model 58 receives its missing roof triangle in the rendered batch',()=>{
  const tile=terrain(-925,30)
  const [,xyz]=buildings(tile)[58]
  const vertices=[9,11,50].map(i=>xyz.slice(3*i,3*i+3).map(v=>v/10).join(',')).sort().join('/')
  let matches=0
  const wall={userData:{}}
  const materials={stone:Array(4).fill(wall),business:wall,church:wall,hall:wall,quays:wall,renaissance:wall,canut:wall}
  architecture(tile,{prop(){},face(a,b,c,d,colour,material){
    if(!d&&!material&&[a,b,c].sort().join('/')===vertices)matches++
  }},materials)
  assert.equal(matches,1)
})

test('a gap between sample heights interrupts storefronts and cornices',()=>{
  const triangles=[]
  function rect(x,y,r,t) {
    const a=[x,y,0],b=[r,y,0],c=[r,t,0],d=[x,t,0]
    triangles.push([a,b,c],[a,c,d])
  }
  rect(0,0,4,10)
  rect(6,0,10,10)
  rect(4,0,6,1)
  rect(4,2,6,9)
  rect(4,9.3,6,10)
  const wall={left:0,right:10,dx:1,dz:0,base:0,top:10,triangles,
    frontage:{q:{y:0},side:1,x:10000,z:10000}}
  assert.deepEqual(supportedSpans(wall,.55,3.15,2.35),[[0,4],[6,10]])
  const props=[]
  const draw=()=>trim({prop:(...args)=>props.push(args)},wall,0,false,{userData:{}})
  draw()
  assert.equal(props.length,0)
  rect(4,9,6,9.3)
  draw()
  assert.equal(props.length,1)
  assert.equal(props[0][1],9.69)
})
