import { test } from 'node:test'
import assert from 'node:assert/strict'
import * as T from 'three'
import { panoramaPack } from '../scripts/panorama-pack.mjs'
import { panoramaMesh, distantLandscape } from '../src/panorama.js'
import { visibility } from '../src/horizon.js'
import { hasTile } from '../src/lyon.js'
import tiles from '../src/map/tiles.js'

test('All landscape sectors survive the production pack, including negative origins and re-entry',()=>{
  const keys=new Set()
  const {file,manifest}=panoramaPack()
  assert.equal(file.source.length,manifest.size)
  assert.ok(manifest.size<3e6)
  assert.match(file.fileName,/^panorama\/[a-f0-9]{20}\.bin$/)
  for(const [id,[offset,n]] of Object.entries(manifest.index)){
    const packed=file.source.subarray(offset,offset+n)
    const {mesh,ranges,select}=panoramaMesh(+id,packed)
    const {index,attributes,drawRange,boundingSphere}=mesh.geometry
    assert.ok(boundingSphere.radius>0 && Number.isFinite(boundingSphere.radius))
    assert.equal(attributes.color.count,attributes.position.count)
    const saved=index.array.slice()
    for(const i of saved)if(i>=attributes.position.count)assert.fail('Bad vertex in '+id)
    assert.equal(ranges.at(-1).end,saved.length)
    for(const r of ranges){
      assert.ok(hasTile(r.key))
      assert.ok(!keys.has(r.key))
      keys.add(r.key)
      assert.ok(r.end-r.first>=12*12*6)
    }
    const last=ranges.length-1
    select(1<<last)
    assert.deepEqual(index.array.subarray(0,drawRange.count),saved.subarray(ranges[last].first))
    select(0)
    assert.ok(!mesh.visible)
    select((1<<ranges.length)-1)
    assert.deepEqual(index.array,saved)
    mesh.geometry.dispose()
  }
  assert.equal(keys.size,Object.keys(tiles).length)
})

test('Masked landscape makes way for the real neighbourhood and returns on eviction',()=>{
  const scene=new T.Scene(),camera=new T.PerspectiveCamera()
  camera.position.set(-835,294,-550)
  const ring=new Map()
  const show=distantLandscape(scene,ring,new Map(),visibility)
  assert.ok(show(camera,0,false))
  assert.equal(show(camera,Infinity,false),false)
  const partDieu=scene.children.find(m=>m.name==='panorama-999')
  assert.ok(partDieu?.visible)
  const original=partDieu.geometry.drawRange.count
  // Sector (7,-2), about 2.64 km from the observation point.
  ring.set(6998,{d:visibility.horizon})
  show(camera,0,true)
  assert.ok(partDieu.geometry.drawRange.count<original)
  ring.clear()
  show(camera,0,true)
  assert.equal(partDieu.geometry.drawRange.count,original)
  camera.position.set(-4200,214,3090)
  show(camera,Infinity,true)
  assert.ok(!partDieu.visible || !scene.children.includes(partDieu))
  assert.ok(visibility.far>visibility.panorama && visibility.panorama>5000)
  for(const m of scene.children)m.geometry.dispose()
})
