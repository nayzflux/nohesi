import test from 'node:test'
import assert from 'node:assert/strict'
import { Scene } from 'three'
import { guidePath } from '../src/guide-path.js'
import { guidance } from '../src/guide.js'
import { course, tracks } from '../src/tracks.js'
import { roadAt } from '../src/surface.js'
import { destinations, road, segmentAt } from '../src/road.js'
import { guide, itinerary } from '../src/gps.js'
import { streetSurface } from '../src/pavement.js'
import { vergeHeight } from '../src/verge.js'

function continuous(rows) {
  for(let i=1;i<rows.length;i++){
    const a=rows[i-1],b=rows[i]
    const dx=b.middle[0]-a.middle[0],dz=b.middle[2]-a.middle[2]
    assert.ok(b.at>a.at && b.at-a.at<.71)
    for(const key of ['left','middle','right']){
      const p=a[key],q=b[key]
      assert.ok(q.every(Number.isFinite))
      assert.ok((q[0]-p[0])*dx+(q[2]-p[2])*dz>0,'folded strip at '+b.at)
    }
  }
}

test('GPS rounds tight corners without moving the terminals or folding the rails',()=>{
  const points=[{at:0,x:0,z:0,y:0},{at:20,x:0,z:-20,y:2},
    {at:40,x:20,z:-20,y:0},{at:40.1,x:20.1,z:-20,y:0}]
  const rows=guidePath(points)
  continuous(rows)
  assert.ok(Math.abs(rows[0].middle[2])<1e-8)
  assert.ok(Math.abs(rows.at(-1).middle[0]-20.1)<1e-8)
  const elbow=rows.find(p=>p.at===20)
  assert.ok(elbow.middle[0]>.4 && elbow.middle[0]<1.4)
  assert.ok(Math.abs(elbow.middle[0]-elbow.middle[2]-20)<1e-6)
})

test('Fourvière uses the asphalt height, with identical sections across streaming boundaries',()=>{
  const {route}=course(tracks.find(t=>t.id==='fourviere'))
  const rows=guidePath(route.points)
  continuous(rows)
  assert.deepEqual(guidePath(route.points,288,320),rows.filter(r=>r.at>=288 && r.at<=320))
  for(const {middle:[x,y,z]} of rows){
    const ground=roadAt(x,z,y,.6,.6)
    assert.ok(ground&&!ground.walk)
    assert.ok(y-ground.y>.015 && y-ground.y<.09)
  }
})

function fromM7(label) {
  const car=road(500)
  return itinerary({car,location:{s:500,yaw:car.yaw}},destinations.find(d=>d.label===label))
}

test('Both edges of the GPS ribbon stay inside the Rue des Farges hairpin',()=>{
  const route=fromM7('Fourvière')
  const rows=guidePath(route.points,3245,3252)
  continuous(rows)
  assert.ok(rows.length>10)
  for(const row of rows)for(const edge of [row.left,row.right]){
    const [x,y,z]=edge
    const lane=roadAt(x,z,y,1,1)
    assert.ok(lane&&!lane.walk && y>lane.y && y<lane.y+.1)
    assert.ok(Math.hypot(x-row.middle[0],z-row.middle[2])>.25)
  }
})

function asphaltFacets(q) {
  const triangles=[],asphalt={}
  streetSurface(q,{prop(){},face(a,b,c,d,ink,material){
    if(material===asphalt)triangles.push(a,b,c)
  }},asphalt)
  return triangles
}

test('Eastern ring GPS clears the actual ramp facet at the merge',()=>{
  const route=fromM7('Périphérique Est')
  const rows=guidePath(route.points,7569,7572)
  continuous(rows)
  assert.ok(rows.some(row=>row.at===7570.5))
  // At the merge some rails fall on ramp triangles and others on the
  // through lane that cuts them away. Check the rendered facets of both.
  const facets=new Map()
  for(const row of rows)for(const [x,y,z] of [row.left,row.middle,row.right]){
    const lane=roadAt(x,z,y,.5,.5)
    assert.ok(lane&&!lane.walk)
    if(!facets.has(lane.q))facets.set(lane.q,asphaltFacets(lane.q))
    const level=vergeHeight(facets.get(lane.q),x,z)
    assert.ok(Number.isFinite(level),'missing asphalt at '+row.at)
    assert.ok(y>level+.01 && y<level+.09)
  }
  assert.ok(facets.has(segmentAt(834000477)) && facets.size>1)
})

test('GPS uses the clipped-in lane for the exposed edge of a sloping merge',()=>{
  for(const [label,at] of [['Croix-Rousse',5301.5],['Perrache',1871.5]]){
    const [row]=guidePath(fromM7(label).points,at,at)
    const [x,y,z]=row.left
    const {q}=roadAt(x,z,y,.5,.5)
    const level=vergeHeight(asphaltFacets(q),x,z)
    assert.ok(Math.abs(y-level-.047)<.001,label+' clearance '+(y-level))
  }
})

test('Moving by a fraction of a segment advances the fade without touching the map cursor or mesh',()=>{
  const scene=new Scene(), draw=guidance(scene)
  const route={index:0,x:0,y:0,z:-60,points:[{at:0,x:0,y:0,z:0},{at:60,x:0,y:0,z:-60}]}
  draw(route,0,{x:0,y:0,z:0})
  const line=scene.children[0]
  const version=line.geometry.attributes.position.version
  let before=0
  for(let i=1;i<=120;i++){
    draw(route,i/60,{x:.1,y:0,z:-i/5})
    const d=line.material.uniforms.cursor.value
    assert.ok(d>before&&d-before<.201)
    before=d
    assert.equal(route.index,0)
    assert.equal(line.geometry.attributes.position.version,version)
  }
})

test('Tunnel guidance follows the bore, including across a GPS index update and rewind',()=>{
  const {s}=destinations.find(d=>d.label==='Tunnel de Fourvière')
  const route=guide(s-160,1,s+260)
  const scene=new Scene()
  const update=guidance(scene)
  update(route,2)
  const line=scene.children.find(c=>c.isMesh)
  const pos=line.geometry.attributes.position
  const version=pos.version,initial=pos.array.slice()
  assert.ok(line.geometry.drawRange.count>0)
  route.index=3
  update(route,2.25)
  assert.equal(pos.version,version)
  route.index=50
  update(route,4)
  assert.ok(pos.version>version)
  const cursor=line.material.uniforms.cursor.value
  const saved=route.points[50]
  assert.equal(cursor,saved.at)
  const rows=guidePath(route.points,cursor-20,cursor+20)
  continuous(rows)
  for(const {middle:[x,y,z]} of rows){
    const hit=roadAt(x,z,y,.5,.5)
    assert.ok(hit.q.tunnel && y>hit.y && y-hit.y<.09)
  }
  route.index=0
  update(route,1)
  assert.deepEqual(pos.array,initial)
  update(null,4)
  assert.ok(scene.children.every(c=>!c.visible))
})
