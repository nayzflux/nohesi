import test from 'node:test'
import assert from 'node:assert/strict'
import { terrain, landHeight, inWater } from '../src/terrain.js'
import { groundAt } from '../src/ground.js'
import { roadAt } from '../src/surface.js'
import { buildings, blockAt, inBuilding } from '../src/placement.js'
import { obstructs, volume, prism, roadCandidates } from '../src/clearance.js'
import { pathProfiles } from '../src/path-profiles.js'
import { enclosures } from '../src/enclosures.js'
import { drawRhonePool, rhonePoolKey, isRhonePoolFence, isRhonePoolPath, isRhonePoolModel } from '../src/rhone-pool.js'
import { fitRhonePoolTerrain, poolEdge, poolUV, poolXYZ } from '../src/rhone-pool-ground.js'
import { datum, west, east } from '../src/map/rhone-pool-ground.js'
import { lights, north, south, paddling } from '../src/map/rhone-pool.js'

const world=(u,v)=>{
  const [x,,z]=poolXYZ(u,0,v)
  return [x,z]
}
const site=terrain(datum.x,datum.z)
const tiles=[terrain(120,360),terrain(120,600),site,terrain(360,600)]

test('Tony-Bertrand bay lights share one material per window and leave opaque rails, roof and deck dark',()=>{
  const panes=[],sky=[]
  const batch={prop(){},face(a,b,c,d,ink,material){
    if(!material?.userData.glazing)return
    assert.equal(material.userData.glazing,'hall')
    const [u,v]=poolUV(a[0],a[2])
    if(a[1]===b[1]){
      assert.equal(ink,0x7fadb9,'only the round rooflight has luminous horizontal faces')
      for(const p of [a,b,c,d]){
        const [x,z]=poolUV(p[0],p[2])
        assert.ok(Math.hypot(x-11.98,z-47.41)<2.2)
      }
      sky.push(material)
      return
    }
    assert.ok(a[1]>=165.95&&b[1]<174&&u>=3.19&&u<24.09&&Math.abs(v)<57)
    panes.push({u,v,lo:a[1],hi:b[1],material})
  }}
  drawRhonePool(site,batch,true)
  assert.equal(panes.length+sky.length,0)
  drawRhonePool(site,batch,false)
  assert.equal(sky.length,8)
  assert.equal(new Set(sky).size,1)
  const street=panes.filter(p=>p.u>24)
  assert.equal(street.length,66*3+4)
  const river=panes.filter(p=>Math.abs(p.u-8.17)<.001)
  assert.equal(river.length,32*4)
  for(const [side,n] of [[street,66],[river,32]]){
    const groups=Map.groupBy(side,p=>p.v.toFixed(3))
    assert.equal(groups.size,n)
    for(const group of groups.values()){
      assert.equal(new Set(group.map(p=>p.material)).size,1)
      for(let j=1;j<group.length;j++)assert.ok(group[j-1].hi<=group[j].lo)
    }
  }
  assert.ok(panes.filter(p=>p.hi<168).length>=76,'changing rooms below the terrace')
})

test('Tony-Bertrand selects the combined survey object and replaces internal routes only',()=>{
  assert.equal(site.key,rhonePoolKey)
  const valid=tiles.flatMap(t=>buildings(t).filter(([,xyz])=>isRhonePoolModel(t,xyz)))
  assert.equal(valid.length,1)
  assert.equal(isRhonePoolModel(site,[3100,1670,4400,3170,2000,4310]),false)
  const replaced=[]
  for(const tile of tiles) {
    for(const [kind,,,points] of pathProfiles(tile)){
      if(isRhonePoolPath(kind,points))replaced.push(kind)
    }
    for(const {p,r,style} of enclosures(tile)){
      assert.equal(isRhonePoolFence((p[0]+r[0])/2,(p[2]+r[2])/2,style),false)
    }
  }
  assert.ok(replaced.filter(a=>a==='steps').length>=2)
  assert.ok(replaced.filter(a=>a==='footway').length>=2)
  assert.ok(!replaced.includes('cycleway'))
  assert.ok(!isRhonePoolPath('footway',[-3250,4700,-3270,4710]))
})

test('The three outdoor basins clear the DEM without cutting the public paths',()=>{
  const level=datum.apron-.045
  for(const pool of [north,south,paddling]){
    for(let i=0;i<pool.length;i++) {
      const [u,v]=pool[i],[a,b]=pool[(i+1)%pool.length]
      const count=Math.ceil(Math.hypot(u-a,v-b)*2)
      for(let j=0;j<count;j++){
        const [x,z]=world(u+(a-u)*j/count,v+(b-v)*j/count)
        assert.ok(landHeight(x,z)<level-.025,'terrain at '+[x,z])
        assert.equal(inWater(x,z),false)
      }
    }
  }
  let touched=0
  for(const tile of tiles){
    const h=new Float32Array(121*121).fill(170)
    fitRhonePoolTerrain(tile,h,2,120)
    for(let k=0;k<h.length;k++) {
      if(h[k]===170)continue
      const [u,v]=poolUV(tile.x0+(k%121)*2,tile.z0+Math.floor(k/121)*2)
      assert.ok(v>=-222&&v<=164&&u>=poolEdge(west,v)&&u<=20.6)
      touched++
    }
  }
  assert.ok(touched>3000)
  for(let x=282;x<=342;x+=2)assert.ok(Math.abs(landHeight(x,479.9999)-landHeight(x,480.0001))<.003)
})

test('Solid changing rooms, four towers and railings leave the gallery and both banks open',()=>{
  const y=datum.apron
  for(const [u,v] of [...lights,[14,0],[12,-42],[14,42]])assert.ok(inBuilding(...world(u,v),y,.25))
  for(const v of [-201,-142,-55,0,66,119,145]) {
    const u=poolEdge(west,v)
    assert.ok(blockAt(...world(u-.24,v),163.79,.73))
    assert.ok(!blockAt(...world(u-2.42,v),163.79,.73))
  }
  for(const [u,v] of [[-8,0],[-8,-7.9],[0,92],[3,-98],[0,-195]])
    assert.ok(!inBuilding(...world(u,v),y,.34))
  assert.ok(!blockAt(...world(28,0),168,.95))
  assert.ok(blockAt(...world(24.28,0),168,.95))
})

test('Wheel samples follow the high landing and leave the low riverside path untouched',()=>{
  const wheel=(u,v,y)=>groundAt(...world(u,v),y).y
  for(const [v,y] of [[-210,169.7],[-120,168.4],[-60,168.1],[80,167.9],[145,168.2],[160,167]]) {
    const edge=poolEdge(east,v)
    for(const delta of [.32,.83,1.56,2.13]) {
      assert.ok(Math.abs(wheel(edge+delta,v,y)-y)<.28,'upper rim '+[v,delta])
    }
    const u=poolEdge(west,v)-2.4
    // At the northern bend the public route includes a service lane.
    const expected=roadAt(...world(u,v),163.7)?.y??landHeight(...world(u,v))
    assert.equal(wheel(u,v,163.7),expected,'lower bank '+v)
  }
  assert.ok(wheel(24.34,0,168)>wheel(26.42,0,168)+.39)
  assert.equal(wheel(0,39,164.4),datum.apron)
  assert.equal(wheel(29,0,168),landHeight(...world(29,0)))
})

test('Pool and skyline meshes have finite geometry, no blocked driving lanes and a bounded far LOD',()=>{
  const count=far=>{
    let triangles=0,high=0,lamps=0
    const batch={
      face(a,b,c,d,tint) {
        const p=d?[a,b,c,d]:[a,b,c]
        assert.ok(p.flat().every(Number.isFinite))
        assert.ok(Number.isInteger(tint))
        for(const q of roadCandidates(p,.15,-.32,4.2))assert.ok(!prism(p,q,.15,-.32,4.2))
        if(tint===0xffe6b6)lamps++
        triangles+=d?2:1
      },
      prop(x,y,z,w,h,d,tint,yaw,kind,pitch,roll){
        assert.ok([x,y,z,w,h,d,yaw,pitch,roll].every(Number.isFinite))
        assert.ok(w>0&&h>0&&d>0)
        assert.ok(!obstructs(volume(x,y,z,w,h,d,yaw,pitch,roll),.15,-.32,4.2))
        high=Math.max(high,y+h/2)
        triangles+=kind==='box'?12:kind==='drum'?48:kind==='crown'?20:120
      }
    }
    drawRhonePool(tiles[0],batch,far)
    assert.equal(triangles,0)
    drawRhonePool(site,batch,far)
    assert.ok(high>205&&high<206)
    if(!far)assert.equal(lamps,4*73)
    return triangles
  }
  const near=count(false),far=count(true)
  assert.ok(near<70000)
  assert.ok(far<near*.24)
})
