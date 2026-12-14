import test from 'node:test'
import assert from 'node:assert/strict'
import { gzipSync } from 'node:zlib'
import { treePoints } from '../src/tree-survey.js'
import survey from '../src/map/tree-survey.js'
import tiles from '../src/map/tiles.js'
import { unpack, tileId } from '../src/lyon.js'
import { terrain, inWater, streetBorders } from '../src/terrain.js'
import { fixtures, inBuilding } from '../src/placement.js'
import { volume, obstructs } from '../src/clearance.js'
import { fixtureContact } from '../src/impacts.js'
import { treeProfile } from '../src/tree.js'
import { resolveDamage } from '../scripts/damage.mjs'

test('Survey preserves source positions, pole indices and a 4 m tree separation across tiles',()=>{
  assert.ok(gzipSync(JSON.stringify(survey)).length < 1e6)
  const cells=new Map(), additions=[]
  function remember(x,z) {
    const key=Math.floor(x/40)*10000+Math.floor(z/40)
    if(!cells.has(key))cells.set(key,[])
    cells.get(key).push([x,z])
  }
  let resized=0
  for(const [key,data] of Object.entries(tiles)) {
    const source=unpack(data)[5]
    for(const [kind,x,z] of source)if(kind==='tree'||kind==='wood')remember(x,z)
    const result=treePoints(+key,source)
    assert.ok(result.length>=source.length && result.length<=source.length+48)
    for(let i=0;i<source.length;i++)if(source[i]!==result[i]) {
      assert.equal(source[i][0],'tree')
      assert.equal(source[i][3],'')
      assert.deepEqual(result[i].slice(0,3),source[i].slice(0,3))
      assert.ok(result[i][3]>0 && result[i][4]>0)
      resized++
    }
    for(const [kind,x,z,h,d] of result.slice(source.length)) {
      assert.equal(kind,'tree')
      assert.equal(tileId(x/10,z/10),+key)
      assert.ok(h>=3.6 && h<=30 && d>=2 && d<=15)
      additions.push([x,z])
    }
  }
  for(const [x,z] of additions) {
    const i=Math.floor(x/40), j=Math.floor(z/40)
    for(let a=i-1;a<=i+1;a++)for(let b=j-1;b<=j+1;b++)
      for(const [u,v] of cells.get(a*10000+b)??[])assert.ok((x-u)**2+(z-v)**2>=1600)
    remember(x,z)
  }
  assert.ok(additions.length>0 && resized>0)
})

test('Additional trunks use the same positions and dimensions for placement, collisions and breakage',()=>{
  let tested=0
  for (const key of Object.keys(survey).slice(0,40)) {
    const points=treePoints(+key,[])
    if(!points.length)continue
    const [,X,Z]=points[0]
    const tile=terrain(X/10,Z/10)
    streetBorders(tile)
    const placed=fixtures(tile)
    for(const [,x,z] of points) {
      const a=placed.find(p=>p.id==='tree:'+x+','+z)
      assert.ok(a)
      assert.equal(a.x,x/10)
      assert.equal(a.z,z/10)
      const profile=treeProfile(a.point)
      assert.ok(!inWater(a.x,a.z))
      assert.ok(!inBuilding(a.x,a.z,a.y,.7,profile.h))
      assert.ok(!obstructs(volume(a.x,a.y+profile.h/2,a.z,1,profile.h,1),.2,-.3,4.1))
      const hit=fixtureContact({x:a.x,y:a.y,z:a.z,yaw:0},a)
      assert.deepEqual(hit.tree,profile)
      assert.ok(Number.isFinite(hit.limit) && hit.limit>0)
      const event=resolveDamage(a.id,tile.key,a)
      assert.deepEqual(event.tree,profile)
      assert.deepEqual([event.x,event.z],[a.x,a.z])
      tested++
    }
    if(tested>=50)break
  }
  assert.ok(tested>0)
})
