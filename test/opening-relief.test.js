import test from 'node:test'
import assert from 'node:assert/strict'
import { entranceProfiles, entranceFaces } from '../src/opening-relief.js'
import { bandTable } from '../src/apertures.js'

function example(side,dx=1,dz=0) {
  const x=101,z=321
  const p=(u,v)=>[x+dx*u,160+v,z+dz*u]
  const left=x*dx+z*dz
  const bands=[[
    {x:2,y:.02,w:2.4,h:5.7,shape:12,depth:5,code:1},
    {x:6,y:.02,w:4.6,h:3,shape:0,depth:0,code:2},
    {x:10,y:1.04,w:1.6,h:2.1,shape:0,depth:0,code:0}
  ]]
  const wall={dx,dz,plane:z*dx-x*dz,base:160,top:172,left,right:left+12,record:{scan:{side}},bands}
  return {p,wall}
}

test('recessed fanlights conserve the whole wall and close only external jambs',()=>{
  for(const [side,dx,dz] of [[1,1,0],[-1,0,1],[1,.6,-.8],[-1,-.8,.6]]){
    const {p,wall}=example(side,dx,dz)
    wall.entrances=entranceProfiles(wall)
    assert.equal(wall.entrances.length,2)
    const faces=[],jambs=[]
    const a=p(0,0),b=p(12,0),c=p(12,12),d=p(0,12)
    for(const points of [[a,b,c],[a,c,d]])
      entranceFaces(wall,points,face=>faces.push(face),(...args)=>jambs.push(args))
    let size=0,behind=0
    const depth=([x,,z])=>(wall.plane-z*dx+x*dz)*side
    const u=([x,,z])=>x*dx+z*dz-wall.left
    for(const face of faces){
      assert.ok(face.length===3||face.length===4)
      assert.ok(face.every(v=>Number.isFinite(depth(v)) && Math.abs(depth(v)-depth(face[0]))<1e-5))
      for(let j=2;j<face.length;j++){
        const [p,q,r]=[face[0],face[j-1],face[j]]
        const area=((u(q)-u(p))*(r[1]-p[1])-(u(r)-u(p))*(q[1]-p[1]))*.5
        assert.ok(area>0)
        size+=area
        if(depth(p)>.01)behind+=area
      }
    }
    assert.ok(Math.abs(size-144)<1e-5)
    assert.ok(behind>26 && behind<27.6)
    assert.ok(jambs.length>=16)
    for(const [a,b,c,d] of jambs){
      assert.ok(Math.abs(depth(a))<1e-5 && Math.abs(depth(b))<1e-5)
      assert.ok(depth(c)>.14 && Math.abs(depth(c)-depth(d))<1e-5)
      // No internal fin where the original diagonal crosses the arch.
      assert.ok(wall.entrances.some(entry=>entry.edges.some(([l,y,x,v])=>
        [a,b].every(point=>Math.abs(x*(point[1]-160-y)-v*(u(point)-l))<1e-5))))
    }
    const table=bandTable(wall.bands,12,{r:0,g:0,b:0})
    assert.equal(table[14],12*256+128+5)
    assert.equal(table[30],0)
  }
})

test('duplicated, occluded or unsupported doors never acquire a second wall',()=>{
  const {wall}=example(1)
  assert.equal(entranceProfiles(wall,()=>false).length,0)
  assert.equal(entranceProfiles(wall,()=>true).length,0)
  const [door,shop]=wall.bands[0]
  wall.bands[0].push({...door,x:2.4},{...shop,x:11})
  assert.equal(entranceProfiles(wall).length,2)
  wall.inclined=true
  assert.deepEqual(entranceProfiles(wall),[])
})
