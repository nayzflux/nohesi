import test from 'node:test'
import assert from 'node:assert/strict'
import { stitchWalls, stitchTextureFrames } from '../src/elevations.js'
import { clad, wallLayout } from '../src/facades.js'
import { unpack } from '../src/lyon.js'
import city from '../src/map/models.js'

function manecanterie(){
  const [,xyz,indices]=unpack(city[-3002])[19]
  const points=Array.from({length:xyz.length/3},(_,i)=>xyz.slice(3*i,3*i+3).map(v=>v/10))
  const layout=wallLayout(points,indices)
  stitchWalls(layout,points,indices)
  return {layout,points,indices}
}

test('Procedural windows cross the long Manécanterie diagonals without a UV jump',()=>{
  const {layout,points,indices}=manecanterie()
  const original=structuredClone(points)
  const panels=[208,209,210,212,213,214]
  const walls=panels.map(i=>layout.faces[i])
  assert.equal(new Set(walls).size,4)
  stitchTextureFrames(layout,points,indices)
  assert.deepEqual(points,original)
  const reference=new Map()
  for(const i of panels){
    const wall=layout.faces[i],frame=wall.textureFrame
    assert.ok(frame)
    assert.equal(frame,walls[0].textureFrame)
    const tri=indices.slice(3*i,3*i+3).map(j=>points[j])
    clad({face(a,b,c,d,ink,material,u,v,uv){
      for(const [n,p] of [a,b,c].entries()){
        const pair=uv.slice(n*2,n*2+2)
        if(reference.has(p))assert.deepEqual(reference.get(p),pair)
        reference.set(p,pair)
      }
    }},...tri,frame,0xffffff,{userData:{}},false,15)
  }
  assert.ok(reference.size>=7)
  // There is a genuine vertical joint between the nave and the annexe.
  assert.notEqual(layout.faces[207].textureFrame,walls[0].textureFrame)
})

test('Measured or recessed facades keep their own registration',()=>{
  for(const attribute of ['record','recess','station','party','bands']){
    const {layout,points,indices}=manecanterie()
    const group=layout.faces[210]
    group[attribute]={}
    const snapshot={...group}
    stitchTextureFrames(layout,points,indices)
    assert.deepEqual(group,snapshot)
  }
})

test('A genuine fold or a vertical joint does not share a projection',()=>{
  for(const points of [
    [[0,0,0],[12,0,0],[12,7,0],[0,7,.8]],
    [[0,0,0],[12,0,0],[12,7,0],[24,7,.4]]
  ]){
    const indices=[0,1,2,0,2,3]
    if(points[3][0]===24)indices.splice(3,3,1,3,2)
    const layout=wallLayout(points,indices)
    stitchWalls(layout,points,indices)
    stitchTextureFrames(layout,points,indices)
    for(const g of layout.groups.values())assert.ok(!g.textureFrame)
  }
})
