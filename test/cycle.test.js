import test from 'node:test'
import assert from 'node:assert/strict'
import { terrain } from '../src/terrain.js'
import { paths } from '../src/paths.js'
import { cycleSurvey,cycleStyle,cycleRun,cycleClearance } from '../src/cycle-survey.js'
import { cyclePaint,cyclePaintSteps,cycleMaterial,cycleU } from '../src/cycle-markings.js'
import { network } from '../src/road.js'
import { unpack } from '../src/lyon.js'
import data from '../src/map/cycle-survey.js'

test('A moving deck or closed street invalidates its cached markings',()=>{
  const [id,start,end,hash]=unpack(data[3])[0][0]
  const segments=network[id].segments.slice()
  assert.ok(cycleRun(segments,start,end,hash))
  const q=segments[start]
  segments[start]={...q,a:{...q.a,y:q.a.y+2}}
  assert.equal(cycleRun(segments,start,end,hash),false)
  segments[start]={...q,tunnel:true}
  assert.equal(cycleRun(segments,start,end,hash),false)
})

test('Greenways and bidirectional tracks retain different, aligned atlas slots',()=>{
  const tile=terrain(0,720)
  const survey=cycleSurvey(tile)
  const styles=new Set([...survey.paths.values()].map(row=>row.style))
  assert.ok(styles.has('green')&&styles.has('dual'))
  for(const path of tile.paths){
    if(cycleStyle(tile,path)){
      assert.equal(cycleStyle(tile,[...path.slice(0,2),1,path[3]]),undefined)
      assert.equal(cycleStyle(tile,[...path.slice(0,3),path[3].slice()]),undefined)
    }
  }
  assert.ok(cycleU('dual',1.8)<cycleU('green',-.3))
})

test('A rail mask clips paint on its bed without punching a deck above it',()=>{
  const tile=terrain(0,720)
  const {a,b,dx,dz,grade}=cycleSurvey(tile).rails[0]
  const y=(a.y+b.y)*.5
  const p=(s,u,rise)=>[(a.x+b.x)*.5+s*dx-u*dz,y+s*grade+rise,(a.z+b.z)*.5+s*dz+u*dx]
  let faces=0
  const layer=cycleClearance(tile,{face(){faces++}})
  for(const rise of [0,5]){
    layer.face(p(0,0,rise),p(.03,0,rise),p(.03,.03,rise),null,0xffffff)
    assert.equal(faces,rise?1:0)
  }
})

test('The precomputed paint has the same location and direction as the source calculation',()=>{
  let markings=0
  for(const tile of [terrain(0,720),terrain(480,1440),terrain(480,-240)]){
    const computed=[],replayed=[]
    const batch=out=>({face(a,b,c,d,ink,material,u,v,uv){out.push({a,b,c,d,ink,material,uv})}})
    for(const _ of cyclePaintSteps(tile,batch(computed),[]));
    cyclePaint(tile,batch(replayed))
    assert.equal(computed.length,replayed.length)
    for(const [i,p] of computed.entries()){
      const q=replayed[i]
      for(const k of ['a','b','c','d']){
        assert.ok(p[k].every((v,j)=>Math.abs(v-q[k][j])<.001))
      }
      assert.equal(p.material,q.material)
      assert.deepEqual(p.uv,q.uv)
      markings++
    }
  }
  assert.ok(markings>30)
})

test('Path integration emits finite UV triangles for tracks and roadway stencils',()=>{
  const tile=terrain(0,720)
  let tracks=0,stencils=0
  paths(tile,{face(a,b,c,d,tint,material,u,v,uv){
    if(material!==cycleMaterial)return
    assert.ok(uv.every(Number.isFinite))
    if(d)stencils++
    else tracks++
  },prop(){}})
  assert.ok(tracks>0)
  assert.ok(stencils>0)
})
