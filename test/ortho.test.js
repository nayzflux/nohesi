import test from 'node:test'
import assert from 'node:assert/strict'
import { unpack, tileId } from '../src/lyon.js'
import { segmentAt, road, nearest } from '../src/road.js'
import { surfaceY } from '../src/surface.js'
import { crosswalks, paintCrosswalk } from '../src/pavement.js'
import tiles from '../src/map/tiles.js'
import data from '../src/map/ortho.js'
import { surveyMarks, refineCrosswalks, paintSurvey, paintStop } from '../src/ortho.js'

const packed=unpack(data)
const keys=Object.keys(packed).map(Number)
const marks=keys.flatMap(surveyMarks)
const zebras=marks.filter(m=>m.survey.count>1)
const stops=marks.filter(m=>m.survey.count===1)

test('Each surveyed band has a matching, exposed road at its level',()=>{
  assert.equal(marks.length,Object.values(packed).flat().length)
  assert.ok(zebras.length>100 && stops.length>0)
  for(const key of keys)for(const m of surveyMarks(key)){
    assert.equal(tileId(m.centre.x,m.centre.z),key)
    const q=segmentAt(m.s)
    assert.ok(!q.tunnel&&!q.fast&&!q.private)
    let faces=0
    assert.ok(paintSurvey(m,{face(...args){
      faces++
      for(const [x,y,z] of args.slice(0,4)){
        assert.ok(Math.abs(y-surfaceY(q,x,z)-.02)<1e-6)
        const owner=nearest(x,z,-1,14,q.id,m.centre.y,r=>!r.tunnel&&!r.fast,0)
        assert.ok(owner,'paint outside lane at '+x+' '+z)
        const above=nearest(x,z,-1,14,-1,undefined,r=>!r.tunnel&&
          r.id!==q.id&&r.a.y+((x-r.a.x)*r.dx+(z-r.a.z)*r.dz)*r.grade>y+1.5,0)
        assert.ok(!above,'paint below another road')
      }
    }}))
    assert.ok(faces>=m.survey.count)
  }
})

test('Replacing a nearby OSM node preserves another level and the neighbouring tile',()=>{
  for(const m of zebras){
    const key=tileId(m.centre.x,m.centre.z)
    const original={...m,survey:undefined}
    const other={...original,centre:{...m.centre,y:m.centre.y-5}}
    const result=[original,other]
    refineCrosswalks({key},result)
    assert.ok(result.includes(other)&&!result.includes(original))
    assert.equal(result.filter(v=>v===m).length,1)
    const neighbour=[original]
    refineCrosswalks({key:key-1},neighbour)
    assert.ok(!neighbour.includes(original)&&!neighbour.includes(m))
  }
})

test('Surveyed stop lines require the matching approach and direction',()=>{
  for(const m of stops) {
    const s=m.survey.station/10
    const p={s,segment:segmentAt(s),...road(s)}
    let faces=0
    const batch={face(){faces++}}
    assert.equal(paintStop(p,-m.survey.dir,batch,[]),false)
    assert.equal(paintStop(p,m.survey.dir,batch,[{centre:m.centre,width:2}]),false)
    assert.equal(faces,0)
    assert.ok(paintStop(p,m.survey.dir,batch,[]))
    assert.equal(faces,1)
  }
})
test('The tiled street renderer emits measured stripes once, with the surveyed spacing',()=>{
  let drawn=0
  for(const key of keys){
    const points=unpack(tiles[key])[5]
    const crossings=crosswalks({key,points})
    for(const mark of surveyMarks(key)){
      if(mark.survey.count===1) continue
      assert.equal(crossings.filter(m=>Math.abs(mark.centre.y-m.centre.y)<1.4 &&
        Math.hypot(m.centre.x-mark.centre.x,m.centre.z-mark.centre.z)<3.2).length,1)
      assert.ok(crossings.includes(mark))
      const heads=[]
      paintCrosswalk(mark,{face(a,b){
        assert.ok(Math.abs(Math.hypot(a[0]-b[0],a[2]-b[2])-mark.survey.band)<1e-5)
        heads.push(a)
      }})
      const steps=Math.ceil(mark.survey.length/.78)
      assert.equal(heads.length,steps*mark.survey.count)
      assert.ok(Math.abs(Math.hypot(heads[0][0]-heads[steps][0],
        heads[0][2]-heads[steps][2])-mark.survey.pitch)<1e-5)
      drawn++
    }
  }
  assert.equal(drawn,zebras.length)
})
