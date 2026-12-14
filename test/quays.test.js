import test from 'node:test'
import assert from 'node:assert/strict'
import { bankPatch, bankSample, coastCells } from '../src/quays.js'
import { terrain, surface, landHeight, streetBorders } from '../src/terrain.js'
import { prism, roadCandidates } from '../src/clearance.js'
import { paths } from '../src/paths.js'
import { vergeHeight } from '../src/verge.js'
import { segmentAt } from '../src/road.js'
import { roadAt, surfaceY } from '../src/surface.js'

test('A mixed shore square can contain dry 2 m terrain cells, but not over an inlet',()=>{
  const land=[0,0,40,0,40,30,30,40,0,40]
  const inside=[12,10,10,10,10,12,12,12]
  const tile={x0:0,z0:0,shore:[[0,[[land,inside]]]]}
  assert.deepEqual(coastCells(tile),new Set([0,122]))
})

test('A terminal driveway does not depress the next pavement past its end',()=>{
  const upper=segmentAt(615800879),lower=segmentAt(1729600000)
  assert.ok(Math.abs(surfaceY(upper,-522.871,-90.167)-166.08)<.05)
  // The actual lane uses the common, blended junction altitude. Only the
  // unsupported pavement beyond it is allowed to change.
  const y=surfaceY(lower,lower.a.x,lower.a.z)
  assert.ok(Math.abs(y-164.652)<.01)
  assert.ok(Math.abs(roadAt(lower.a.x,lower.a.z,y).y-y)<.01)
})

test('Fulchiron bike paint continues along the water side and onto the crossing',()=>{
  const tile=terrain(-524,-90)
  streetBorders(tile)
  const bike=tile.paths.find(([k,,,p])=>k==='cycleway'&&p[0]===-5601)
  const walk=tile.paths.find(([k,,,p])=>k==='footway'&&p[0]===-5830)
  function triangles(path){
    const list=[]
    paths({paths:[path]},{face(a,b,c,d){
      list.push(a,b,c)
      if(d)list.push(a,c,d)
    }})
    return list
  }
  const red=triangles(bike),beige=triangles(walk),line=bike[3]
  let count=0
  for(let i=4;i<=8;i+=2){
    const x=line[i-2]/10,z=line[i-1]/10
    const dx=line[i]/10-x,dz=line[i+1]/10-z
    const len=Math.hypot(dx,dz)
    for(let d=.35;d<len-.35;d+=.27)for(let u=0;u<=1.21;u+=.2){
      const a=x+(dx*d-dz*u)/len,b=z+(dz*d+dx*u)/len
      const top=vergeHeight(red,a,b),foot=vergeHeight(beige,a,b)
      assert.ok(top>166 && top<166.85,'missing bike lane at '+a+','+b)
      if(foot!==undefined)assert.ok(top>foot+.004,'coplanar paint at '+a+','+b)
      count++
    }
  }
  assert.ok(count>1200)
})

test('Lower walking shelf follows the surveyed quay without isolated decal triangles',()=>{
  const tile=terrain(-552,-42)
  const path=tile.paths.find(([k,,,p])=>k==='footway' && p[0]===-5785 && p[1]===24)
  let end,n=0
  paths({paths:[path]},{face(a,b,c,d,ink){
    if(ink===0xc9bea8){
      if(end)assert.deepEqual([a,b],end)
      assert.equal(a[1],b[1])
      assert.equal(c[1],d[1])
      for(const [x,y,z] of [a,b,c,d])assert.ok(y>landHeight(x,z,false))
      end=[d,c]
      n++
    }
    const points=d?[a,b,c,d]:[a,b,c]
    for(const q of roadCandidates(points,-.12,.1,6)){
      assert.ok(!prism(points,q,-.12,.1,q.tunnel?5.95:4.05))
    }
  }})
  assert.ok(n>12)
})

test('Shore polygons preserve their area and share every TIN cut with their wall',()=>{
  const land=[],walls=[]
  const top=(x,z)=>166 + .13*x-.2*z+.38*Math.abs(x-z)+.2*Math.abs(x-2)
  bankPatch([[0,0,40,0,33,40,0,40]],0,0,top,()=>162,{face(a,b,c,d){
    if(!d)land.push([a,b,c])
    else if(a[1]>164 && b[1]>164)walls.push([a,b])
  }},0xbbae92)
  let area=0
  for(const [a,b,c] of land){
    area+=Math.abs((b[0]-a[0])*(c[2]-a[2])-(b[2]-a[2])*(c[0]-a[0]))/2
    // A triangle spanning the diagonal would interpolate the wrong altitude.
    const h=top((a[0]+b[0]+c[0])/3,(a[2]+b[2]+c[2])/3)
    assert.ok(Math.abs((a[1]+b[1]+c[1])/3-h)<1e-6)
  }
  assert.ok(Math.abs(area-14.6)<1e-6)
  assert.ok(walls.length>=3)
  for(const v of walls.flat()){
    assert.ok(land.flat().some(p=>Math.hypot(...p.map((x,i)=>x-v[i]))<1e-6))
  }
})

test('Saône cycling terrace has a continuous rideable crossfall above the lower quay',()=>{
  const tile=terrain(-585,-42)
  const [,width,,line]=tile.paths.find(([k,,,p])=>k==='cycleway' && p[0]===-5601)
  let checks=0
  for(let i=2;i<=4;i+=2){
    const dx=(line[i]-line[i-2])/10,dz=(line[i+1]-line[i-1])/10
    const len=Math.hypot(dx,dz),half=(width||27)/20
    for(let d=0;d<len;d+=.3)for(let u=-half+.06;u<half;u+=.18){
      const x=line[i-2]/10+(dx*d-dz*u)/len,z=line[i-1]/10+(dz*d+dx*u)/len
      // Check the surveyed TIN before the road cut, independently of
      // whether a preceding test warmed the street pack. In a cut-out
      // cell the visible support is the pavement tested above.
      const y=landHeight(x,z,false)
      const grade=Math.hypot(landHeight(x+.01,z,false)-y,landHeight(x,z+.01,false)-y)/.01
      assert.ok(grade<.46, 'crossfall at '+x+','+z)
      checks++
    }
  }
  assert.ok(checks>1500)
  assert.equal(bankSample(-546,-40)>>>14,3)
  assert.ok(landHeight(-546,-40)<landHeight(-556,-40)-2)
})

test('Stone banks and water edges leave carriageways clear at bridges and tunnel mouths',()=>{
  let caps=0,faces=0,patches=0
  for(const [x,z] of [[-585,-42],[129,902],[160,0],[-455,144],[-224,994],[-1804,-3025]]){
    const tile=terrain(x,z)
    const borders=streetBorders(tile), source=new Map(borders)
    const batch={terrainMesh:true,relief(x,z,stride,n,h,land,tint,open,hidden,cuts){
      for(const [k,tris] of cuts){
        if(source.get(k)===tris)continue
        assert.ok(!hidden.has(k))
        patches++
        for(let i=0;i<tris.length;i+=3){
          const [a,b,c]=tris.slice(i,i+3)
          assert.ok((b[0]-a[0])*(c[2]-a[2])-(c[0]-a[0])*(b[2]-a[2])<0)
          batch.face(a,b,c)
        }
      }
    },face(a,b,c,d,ink){
      const points=d?[a,b,c,d]:[a,b,c]
      assert.ok(points.flat().every(Number.isFinite))
      for(const q of roadCandidates(points,-.12,.1,6)){
        assert.ok(!prism(points,q,-.12,.1,q.tunnel?5.95:4.05),'road '+q.s+' tile '+tile.key)
      }
      if(ink===0xd2c3a9)caps++
      faces++
    }}
    surface(tile,batch)
    assert.equal(borders.size,source.size)
    for(const [k,tris] of source)assert.equal(borders.get(k),tris)
  }
  assert.ok(caps>100 && faces>3000 && patches>500)
})
