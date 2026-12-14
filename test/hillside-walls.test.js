import test from 'node:test'
import assert from 'node:assert/strict'
import { compress, exposed, medianRail, openings } from '../scripts/survey-walls.mjs'
import { decodeSurveyWalls, drawSurveyWall } from '../src/survey-walls.js'
import { enclosureContact, enclosures } from '../src/enclosures.js'
import { nearbySegments, network } from '../src/road.js'
import { terrain } from '../src/terrain.js'
import { sample } from '../src/surface.js'

const upper={a:{x:0,z:-8,y:220,rightWalk:2,leftWalk:2},b:{x:0,z:8,y:220,rightWalk:2,leftWalk:2},
  dx:0,dz:1,len:16,width:3,grade:0}
const a=[3.8,-4,217,220.3],b=[3.8,4,218,220.4]

test('Measured parallel walls can bound a narrow footway but cannot close a cross street or tunnel',()=>{
  assert.deepEqual(openings(a,b,.2,[upper]),[[0,1]])
  assert.deepEqual(openings(a,b,.2,[{...upper,width:4}]),[])
  assert.deepEqual(openings(a,b,.2,[{...upper,tunnel:true}]),[])
  const cross={...upper,a:{x:-8,z:0,y:220},b:{x:8,z:0,y:220},dx:1,dz:0,width:1.55}
  assert.equal(openings(a,b,.2,[cross]).length,2)
  assert.ok(exposed(a,b,[upper]))
  for(const q of [{...upper,tunnel:true},{...upper,bridge:true},{...upper,fast:true},cross,
    {...upper,a:{...upper.a,y:217}}])assert.ok(!exposed(a,b,[q]))
})

test('Rail end posts respect finite openings and contacts stop below an upper road',()=>{
  for(const code of [7,15,25,26]){
    const [w]=decodeSurveyWalls(0,compress([[code,a,b]],0,0))
    const points=[]
    drawSurveyWall(w,{face:(...face)=>points.push(...face.slice(0,4))})
    assert.ok(points.length>12)
    for(const [x,y,z] of points){
      assert.ok(Math.abs(x-a[0])<=w.radius+.029 && z>=a[1] && z<=b[1])
      assert.ok(y<=220.4 && y>=217)
    }
    assert.ok(enclosureContact({x:3.2,y:220,z:0,yaw:0},w))
    assert.ok(!enclosureContact({x:3.2,y:215,z:0,yaw:0},w))
    assert.ok(!enclosureContact({x:3.2,y:220,z:7,yaw:0},w))
  }
})

test('A measured divider can only move between two opposing roads of the same level',()=>{
  const left={...upper,id:1,name:'Boulevard',major:true,one:true}
  const right={...left,id:2,a:{...left.b,x:8},b:{...left.a,x:8},dz:-1}
  const p=[3,-3,220,221.56],q=[3,3,220,221.56]
  for(const other of [{...right,name:'Quai'},{...right,bridge:true},{...right,tunnel:true},
    {...right,a:{...right.a,y:224},b:{...right.b,y:224}}]){
    assert.ok(!medianRail(p,q,[left,other]))
  }
  assert.ok(medianRail(p,q,[left,right]))
  assert.equal(p[0],4)
  assert.equal(q[0],4)
  assert.deepEqual(openings(p,q,.11,[left,right]),[[0,1]])
})

test('Jardin des Curiosités keeps a clear gate, a low lookout lip and a protected outer terrace',()=>{
  const walls=[...decodeSurveyWalls(-4999),...decodeSurveyWalls(-3999)]
  function near(x,z,d){
    return walls.filter(({p,len,dx,dz})=>{
      const t=Math.max(0,Math.min(len,(x-p[0])*dx+(z-p[2])*dz))
      return Math.hypot(x-p[0]-dx*t,z-p[2]-dz*t)<d
    })
  }
  assert.equal(near(-977.3,320.26,2.1).length,0)
  assert.ok(near(-966,317.25,.25).some(w=>w.survey===1))
  assert.ok(near(-923.4,326.9,.25).some(w=>w.survey===15))
  for(const z of [299,305,311,317]){
    const lip=near(-902.2,z,.36)
    assert.ok(lip.length>0)
    assert.ok(lip.every(w=>w.survey===3&&Math.max(w.p[1],w.r[1])+w.height<245.8))
  }
})

test('Génovéfains has continuous masonry uphill opposite nos. 11–15, across the tile seam',()=>{
  const hill=[-6999,-5999,-5998,-6998].flatMap(key=>decodeSurveyWalls(key))
  const road=network.find(({segments:[q]})=>q?.name==='Montée des Génovefains'&&
    Math.hypot(q.a.x+1364.4,q.a.z-505.6)<1)
  assert.ok(road)
  for(let i=49;i<=148;i++){
    const q=road.segments.find(q=>q.s+q.len>=road.start+i)
    const s=road.start+i-q.s
    const x=q.a.x+s*q.dx,z=q.a.z+s*q.dz,y=q.a.y+s*q.grade
    const wall=hill.find(w=>{
      if(w.survey!==41)return false
      const t=((x-w.p[0])*q.dx+(z-w.p[2])*q.dz)/(q.dx*w.dx+q.dz*w.dz)
      if(t<-.025||t>w.len+.025)return false
      const right=(w.p[2]+t*w.dz-z)*q.dx-(w.p[0]+t*w.dx-x)*q.dz
      const rise=w.p[1]+w.height+t*(w.r[1]-w.p[1])/w.len-y
      return right>2&&right<5.5&&rise>3.75&&rise<5.9
    })
    assert.ok(wall,'Missing uphill masonry at '+i+' m')
  }
})

test('Raised OSM masonry in the bend has two solid faces and a finite top',()=>{
  const w=enclosures(terrain(-1548,421)).find(w=>w.raised&&w.height>3.5&&
    Math.hypot(w.p[0]+1548,w.p[2]-421)<8)
  assert.ok(w)
  for(const d of [-.6,.6]){
    const car={x:(w.p[0]+w.r[0])/2-d*w.dz,z:(w.p[2]+w.r[2])/2+d*w.dx,
      y:(w.p[1]+w.r[1])/2+w.height-.6,yaw:Math.atan2(w.dx,-w.dz)}
    assert.ok(enclosureContact(car,w))
    assert.ok(!enclosureContact({...car,y:car.y+2},w))
  }
})

test('The Choulans median stays outside both traffic directions',()=>{
  const fences=[-5999,-4999,-5998,-4998].flatMap(key=>decodeSurveyWalls(key))
  let protectedLength=0
  for(const w of fences){
    if(w.survey!==4)continue
    const x=(w.p[0]+w.r[0])/2,z=(w.p[2]+w.r[2])/2
    const sides=nearbySegments(x,z,16).filter(q=>q.name==='Chemin de Choulans'&&q.one)
      .map(q=>sample(q,x,z,{})).filter(s=>s.inside&&s.c<0)
    if(sides.length!==2)continue
    assert.ok(sides.every(s=>-s.c-s.half>w.radius+.2))
    protectedLength+=w.len
  }
  assert.ok(protectedLength>50)
})
