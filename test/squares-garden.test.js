import test from 'node:test'
import assert from 'node:assert/strict'
import { drawSquares, squareContact } from '../src/squares.js'
import { gardenObstacles } from '../src/squares-garden.js'
import garden from '../src/map/squares-garden.js'
import { terrain, landHeight } from '../src/terrain.js'
import { volume, obstructs, prism, roadCandidates } from '../src/clearance.js'
import { hitEnclosures, blockedByFence } from '../src/enclosures.js'
import { fixtures, inBuilding } from '../src/placement.js'

const {walk,gate,chairs,trees}=garden
const tiles=[terrain(...walk[gate]),terrain(...chairs[0])]
const placed=tiles.flatMap(tile=>fixtures(tile))

test('Curiosités — no construction encroaches on a live road or adjacent wall',()=>{
  let props=0,faces=0
  for(const tile of tiles)drawSquares(tile,{
    prop(x,y,z,w,h,d,ink,yaw,type,pitch,roll) {
      const body=volume(x,y,z,w,h,d,yaw,pitch,roll)
      assert.equal(obstructs(body,.28,-.38,4.15),false)
      assert.equal(blockedByFence(x,z,y-h/2,yaw,w,d,h),false,`${type} at ${x} ${z}`)
      if(type==='foliage'){
        assert.equal(inBuilding(x,z,y,.6,1),false)
        assert.ok(placed.every(f=>Math.hypot(f.x-x,f.z-z)>f.radius+.68))
      }
      props++
    },
    face(a,b,c,d) {
      const pts=d?[a,b,c,d]:[a,b,c]
      assert.ok(pts.every(p=>p.every(Number.isFinite)))
      for(const q of roadCandidates(pts,.28,-.38,6.05))
        assert.ok(!prism(pts,q,.28,-.38,q.tunnel?6.05:4.15))
      faces++
    }
  })
  assert.ok(props>300&&props<550&&faces>500&&faces<1200)
})

test('Six Curiosités seats and gate supports are solid, clear of other furniture',()=>{
  assert.equal(chairs.length,6)
  for(const {center:[x,,z]} of gardenObstacles) {
    const y=landHeight(x,z)
    assert.equal(inBuilding(x,z,y,.32,1),false)
    assert.ok(placed.every(f=>Math.hypot(f.x-x,f.z-z)>1))
    assert.ok(squareContact({x,y,z,yaw:0}))
    assert.equal(squareContact({x,y:y+4,z,yaw:0}),undefined)
  }
  for(const [x,z,yaw] of chairs) {
    let n=0
    hitEnclosures({x,z,yaw,y:landHeight(x,z)},()=>n++)
    assert.equal(n,1)
  }
})

test('The concrete approach, gate opening and footbridge keep a clear centreline',()=>{
  for(let i=gate-1;i<walk.length-2;i++){
    const [a,b]=walk[i],[u,v]=walk[i+1]
    const yaw=Math.atan2(u-a,b-v)
    for(let j=0;j<20;j++){
      const x=a+(u-a)*j/20,z=b+(v-b)*j/20
      assert.equal(squareContact({x,z,yaw,y:landHeight(x,z)}),undefined,`at ${x} ${z}`)
    }
  }
})

test('LiDAR backs the two benches facing the Part-Dieu skyline',()=>{
  assert.equal(Object.keys(garden.bearings).length,2)
  for(const key of Object.keys(garden.bearings)) {
    const bench=placed.find(f=>f.id==='bench:'+key)
    assert.ok(bench)
    assert.ok(-Math.cos(bench.yaw)>.95)
  }
})

test('The eight extra trees come with individual destructible trunks',()=>{
  assert.equal(Object.values(trees).flat().length,8)
  for(const [kind,u,v] of Object.values(trees).flat()) {
    assert.equal(kind,'tree')
    const match=placed.filter(f=>f.id==='tree:'+u+','+v)
    assert.equal(match.length,1)
    assert.ok(placed.every(f=>f===match[0]||
      !['tree','wood'].includes(f.kind)||Math.hypot(f.x-u/10,f.z-v/10)>2))
  }
})
