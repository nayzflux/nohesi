import test from 'node:test'
import assert from 'node:assert/strict'
import {drawRim,attachOverhangs} from '../src/overhangs.js'
import {balconyRelief} from '../src/facade-balconies.js'
import {road} from '../src/road.js'
import measures from '../src/map/overhangs.js'

function wallAt(x,y,z,side=1) {
  const left=x-4,right=x+4
  const a=[left,y,z], b=[right,y,z], c=[right,y-5,z], d=[left,y-5,z]
  return {
    original:{left,right,dx:1,dz:0,plane:z,triangles:[[a,b,c],[a,c,d]]},
    top:y,base:y-5,rim:[1,4,0,160,Math.round(y*10),side*45,0,6,794,40],recess:side*.45
  }
}

function faces(wall) {
  const faces=[]
  drawRim({face:(a,b,c,d)=>faces.push([a,b,c,d].filter(Boolean))},wall)
  return faces
}

test('the eave trim follows the old soffit on either side without a second top face',()=>{
  for(const sign of [-1,1]){
    const wall=wallAt(200,475,100,sign),drawn=faces(wall)
    assert.equal(drawn.length,8)
    for(const face of drawn){
      assert.ok(face.some(([,y])=>y<475))
      for(const [x,y,z] of face) {
        assert.ok(x>196 && x<204)
        assert.ok(y>=474.84 && y<=475)
        assert.ok((100-z)*sign>0 && (100-z)*sign<.1)
      }
    }
    assert.ok(drawn.flat().some(p=>p[1]===475))
  }
})

test('no strip across gables, missing returns, shallow offsets or the driving prism',()=>{
  const wall=wallAt(50,475,50)
  assert.equal(faces({...wall,original:null}).length,0)
  assert.equal(faces({...wall,recess:.21}).length,0)
  wall.original.triangles[0][1][1]-=1
  assert.equal(faces(wall).length,0)
  const {x,y,z}=road(513100042)
  assert.equal(faces(wallAt(x,y+3.8,z)).length,0)
})

test('distributed roof addresses and depths must match the loaded survey',()=>{
  const [key,rows]=Object.entries(measures).find(([,rows])=>rows.some(r=>r.length===10))
  const row=rows.find(r=>r.length===10)
  const [id,count,slot,w,y,d,slope]=row
  const tile={key:+key},wall={left:0,right:w*.05,top:y*.1}
  attachOverhangs(tile,id,count,slot,wall)
  assert.equal(wall.rim,undefined)
  wall.reading={depth:d*.01,slope:slope*.0001,quality:202}
  attachOverhangs(tile,id,count+1,slot,wall)
  assert.equal(wall.rim,undefined)
  attachOverhangs(tile,id,count,slot,wall)
  assert.equal(wall.rim,row)
})

test('a short shelf must have a repeated measurement, continuous support and clearance',()=>{
  const shelf={x:3,y:9,w:2,d:.55,k:0}
  let built=0
  const draw=(deck,support=true,clear=true,bays=[])=>balconyRelief(
    [{...deck,onPlaced(){built++}}],[bays],false,0,0,()=>support,()=>clear)
  draw(shelf)
  shelf.compact=true
  draw(shelf,false)
  draw(shelf,true,false)
  draw(shelf,true,true,[{x:3,y:7,w:1,h:2.1}])
  assert.equal(built,0)
  const blocks=draw(shelf)
  assert.equal(built,1)
  assert.equal(blocks({x:3,y:9.2,w:1}),true)
})

test('compact decks do not duplicate or mutate a packed facade',()=>{
  let checked=0
  for(const [key,rows] of Object.entries(measures))for(const r of rows){
    if(r.length===10)continue
    const [id,count,slot,w,base,side,decks]=r
    assert.ok(decks.length>=2)
    const windows=decks.map(([x,y])=>[{x:x*.01,y:y*.01+.15,w:1,h:1.9,code:0}])
    const slabs=[],tile={key:+key}
    const wall={left:0,right:w*.05,record:{scan:{base:base*.1,side,slabs,rows:windows}}}
    attachOverhangs(tile,id,count,slot,wall)
    attachOverhangs(tile,id,count,slot,wall)
    assert.equal(slabs.length,0)
    assert.equal(wall.record.scan.slabs.length,decks.length)
    checked++
  }
  assert.ok(checked>0)
})
