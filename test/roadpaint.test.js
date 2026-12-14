import test from 'node:test'
import assert from 'node:assert/strict'
import { unpack } from '../src/lyon.js'
import { network } from '../src/road.js'
import { photoPaint, paintArrows, paintYield, observedIntervals } from '../src/roadpaint.js'
import { upperSurface, clearOfCrossings, routeStamp } from '../src/roadpaint-core.js'
import marks, { strokes } from '../src/map/roadpaint.js'

test('the compiled 5 cm stencils fit their own road level and leave zebra crossings clear', () => {
  let triangles = 0, arrows = 0, yields = 0
  const mesh = { face(a,b,c) {
    assert.ok([...a,...b,...c].every(Number.isFinite))
    triangles++
  } }
  for(const [id,rows] of Object.entries(unpack(marks))){
    const key = Number(id)
    const items = photoPaint(key)
    assert.equal(items.length,rows.length)
    for(const m of items){
      assert.ok(upperSurface(m,m.axis))
      assert.ok(!m.axis.segment.tunnel)
      assert.ok(m.confidence>0 && m.confidence<=1)
      const zebra = {centre:{x:m.x,z:m.z,y:m.axis.y},dx:m.dx,dz:m.dz,len:12,width:3}
      assert.equal(clearOfCrossings(m,m.axis.y,[zebra]),false)
      assert.equal(clearOfCrossings(m,m.axis.y+5,[zebra]),true)
      if(m.kind)arrows++
      else {
        yields++
        const dir = m.axis.offset>=0 ? 1 : -1
        assert.ok(paintYield(m.axis,dir,mesh,[]))
        assert.ok(!paintYield({...m.axis,y:m.axis.y+5},dir,mesh,[]))
      }
    }
    const before = triangles
    paintArrows({key},mesh,[])
    assert.ok(triangles-before>=items.length*3)
  }
  assert.ok(arrows && yields)
})

test('lane paint respects junction cuts and never overlaps the procedural fallback',()=>{
  let drawn = 0
  for(const [id,[stamp,lanes]] of Object.entries(unpack(strokes))){
    const route = network[id]
    assert.equal(routeStamp(route),stamp)
    for(const q of route.segments){
      for(let lane=1;lane<q.lanes;lane++){
        if(!lanes[q.lanes*10+lane])continue
        const seen = []
        const free = observedIntervals(q,lane,[[0,.44],[.56,1]],(a,b,k,x,y)=>{
          assert.ok(!q.tunnel && a>=0 && a<b && b<=1 && x<y)
          assert.ok(b<=.44 || a>=.56)
          seen.push([a,b])
          drawn++
        })
        for(const [u,v] of free)for(const [a,b] of seen)assert.ok(a>=v || b<=u)
      }
    }
  }
  assert.ok(drawn>0,'Missing measured longitudinal marks')
})
