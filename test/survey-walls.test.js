import test from 'node:test'
import assert from 'node:assert/strict'
import { compress, openings } from '../scripts/survey-walls.mjs'
import { decodeSurveyWalls, drawSurveyWall } from '../src/survey-walls.js'
import { enclosureContact, enclosures } from '../src/enclosures.js'
import { terrain } from '../src/terrain.js'
import data from '../src/map/survey-walls.js'
import { bridgePiers, pierSurvey } from '../src/bridge-piers.js'
import { tunnelReach } from '../src/collisions.js'

const road=y=>({a:{x:0,z:-8,y,leftWalk:1,rightWalk:1},b:{x:0,z:8,y,leftWalk:1,rightWalk:1},width:3,
  dx:0,dz:1,len:16,grade:0})
const a=[-12,0,158,162],b=[12,0,157,164]
test('Walls preserve both sides of a driveway and respect independent vertical levels',()=>{
  const cuts=openings(a,b,.12,[road(160)])
  assert.equal(cuts.length,2)
  assert.ok(cuts[0][1]>.2&&cuts[0][1]<.35&&cuts[1][0]>.65&&cuts[1][0]<.8)
  for(const q of [{...road(170),bridge:true},{...road(150),tunnel:true}]){
    assert.deepEqual(openings(a,b,.12,[q]),[[0,1]])
  }
  assert.equal(openings(a,b,.12,[{...road(153),tunnel:true}]).length,2)
})

test('Vertical contact interpolates the foot and top independently under a sloping PCRS cap',()=>{
  const [wall]=decodeSurveyWalls(0,compress([[10,a,b]],0,0))
  assert.equal(wall.foot-wall.height,-4)
  assert.equal(wall.footEnd-wall.height,-7)
  const hit=(x,y)=>enclosureContact({x,y,z:.4,yaw:0},wall)
  assert.ok(!hit(-9,156))
  assert.ok(hit(9,156.5))
  assert.ok(hit(9,162.6))
  assert.ok(!hit(-9,162.6))
  assert.ok(!hit(9,165))
  const points=[]
  drawSurveyWall(wall,{face:(...vertices)=>points.push(...vertices.slice(0,4))})
  assert.equal(Math.max(...points.map(p=>p[1])),164)
  assert.equal(Math.min(...points.map(p=>p[1])),157)
})

test('Compiled walls join the normal enclosure stream, including tiles without an OSM barrier',()=>{
  const keys=Object.keys(data)
  assert.ok(keys.length>100)
  for(const key of keys.filter((_,k)=>k%100===0).map(Number)){
    const i=Math.round(key/1000),j=key-1000*i
    const t=terrain(i*240,j*240)
    const walls=enclosures(t).filter(w=>w.survey)
    assert.equal(walls.length,decodeSurveyWalls(key).length)
    for(const w of walls){
      assert.ok(w.radius>0&&w.len<8.05&&w.foot<0&&w.footEnd<0)
      drawSurveyWall(w,{face:(a,b,c,d)=>assert.ok([a,b,c,d].flat().every(Number.isFinite))})
    }
  }
})

test('Pier footprints have a single road owner and stop the chase camera only below the deck',()=>{
  const seen=new Set()
  let below=0
  for(const [q,piles] of pierSurvey()){
    assert.ok(q.bridge)
    const vertices=[]
    bridgePiers(q,{face:(a,b,c)=>vertices.push(a,b,c)},()=>0)
    for(const {gid,base,top,x,z,points} of piles){
      assert.ok(!seen.has(gid)&&base+1<top)
      seen.add(gid)
      assert.ok(vertices.some(p=>p[1]===base&&p[0]===points[0][0]))
      const y=(base+top)/2-.94
      if(tunnelReach({x:x-5,y,z},{x:x+5,z})<1)below++
      assert.equal(tunnelReach({x:x-5,y:top+45,z},{x:x+5,z}),1)
    }
  }
  assert.ok(seen.size>50&&below>seen.size*.94)
})
