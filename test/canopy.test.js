import test from 'node:test'
import assert from 'node:assert/strict'
import { gzipSync } from 'node:zlib'
import species,{ taxa } from '../src/map/canopy-species.js'
import cover from '../src/map/canopy-ground.js'
import garden from '../src/map/squares-garden.js'
import { treeRecord,treeHabit } from '../src/tree-botany.js'
import { clearOfDecks,treeDeck } from '../src/tree-clearance.js'
import { groundCover,understory } from '../src/tree-understory.js'
import { drawTree } from '../src/tree-model.js'
import { treeProfile } from '../src/tree.js'
import { terrain,landHeight } from '../src/terrain.js'

test('Inventory genus and cultivar remain tied to one original surveyed trunk',()=>{
  assert.ok(gzipSync(JSON.stringify([species,taxa])).length<400000)
  let total=0,identified=0
  for(const [key,data] of Object.entries(species)){
    const bytes=Buffer.from(data,'base64')
    const i=Math.round(+key/1000),j=+key-1000*i
    const used=new Set()
    assert.equal(bytes.length%6,0)
    for(let n=0;n<bytes.length;n+=6){
      const xy=bytes.readUIntLE(n,3)
      assert.ok(!used.has(xy))
      used.add(xy)
      const point=['tree',i*2400+(xy&4095),j*2400+(xy>>12)]
      const r=treeRecord(point)
      assert.ok(r.genus&&r.bole<=15&&r.site<=5)
      assert.ok(!['Souche','Emplacement libre','Non défini'].includes(r.genus))
      if(r.species)identified++
      total++
    }
  }
  assert.ok(total>60000&&identified>60000)
  assert.equal(treeRecord(['tree',21,949]).genus,'Platanus')
  assert.equal(treeRecord(['tree',185,11234]).variety,'Greenspire')
  assert.equal(treeRecord(['wood',21,949]),undefined)
  assert.equal(treeRecord(['tree',22,949]),undefined)
})

test('Same measured dimensions give distinct silhouettes without new materials or deck intrusions',()=>{
  const plane=['tree',21,949,12,6],cypress=['tree',13397,-32823,12,6]
  assert.equal(treeHabit(treeRecord(plane),12).shape,'plane')
  assert.equal(treeHabit(treeRecord(cypress),12).shape,'column')
  for(const point of [plane,cypress]){
    const {habit,...close}=treeProfile(point,true)
    assert.equal(habit.tint,close.tint)
    assert.deepEqual(treeProfile(point),close)
  }
  function draw(point,deck){
    const leaves=[]
    const anchor={x:0,z:0,y:0,point,crownClearance:deck?[deck]:undefined}
    drawTree(anchor,'tree',(x,y,z,w,h,d,color,yaw,shape)=>{
      assert.equal(shape,'taper')
      assert.ok(Number.isFinite(x+y+z+w+h+d+color+yaw))
    },(x,y,z,w,h,d,color,yaw,shape)=>{
      assert.equal(shape,'foliage')
      assert.ok(Number.isFinite(x+y+z+w+h+d+color+yaw))
      if(deck)assert.ok(z+.71*Math.max(w,d)<1.2)
      else assert.ok(y+h*.54<=12.481&&y-h*.54>=0)
      leaves.push(Math.hypot(x,z)+w*.5)
    })
    assert.ok(leaves.length>=4)
    return Math.max(...leaves)
  }
  assert.ok(draw(plane)>draw(cypress))
  const end=x=>({x,y:0,z:0,nx:0,nz:1,left:1.2,right:8})
  const deck=treeDeck(end(-10),end(10),1,15)
  draw(plane,deck)
  draw(cypress,deck)
})

test('Low layers have bounded footprints and independent spacing across all tile seams',()=>{
  const cells=new Map(),layers=[0,0,0,0]
  assert.ok(gzipSync(JSON.stringify(cover)).length<800000)
  for(const key of Object.keys(cover).map(Number)){
    const i=Math.round(key/1000),j=key-1000*i
    const rows=groundCover({key,x0:i*240,z0:j*240})
    assert.ok(rows.length<=59)
    for(const p of rows){
      assert.ok(p.x>=i*240&&p.x<i*240+240&&p.z>=j*240&&p.z<j*240+240)
      assert.ok(p.h>=.1&&p.h<=2.9&&p.direction<=8)
      layers[p.kind]++
      const a=Math.floor(p.x/6),b=Math.floor(p.z/6)
      for(let u=a-1;u<=a+1;u++)for(let v=b-1;v<=b+1;v++){
        for(const q of cells.get(u*10000+v)??[]){
          assert.ok(Math.hypot(p.x-q.x,p.z-q.z)+.0001>=p.radius+q.radius+1.4)
        }
      }
      const id=a*10000+b
      if(!cells.has(id))cells.set(id,[])
      cells.get(id).push(p)
    }
  }
  assert.ok(layers.slice(1).every(n=>n>500))
})

test('Shrubs use the actual ground, leave the walkway free and stay inside their reserved clump',()=>{
  let n=0
  for(const [x,z] of [[-1118,-596],[-1458,455],[-930,317],[0,0],[2246,-1856]]){
    const tile=terrain(x,z)
    const rows=groundCover(tile)
    let i=0,k=0
    const batch={prop(u,y,v,w,h,d,color,yaw,shape){
      const p=rows[i],ground=landHeight(p.x,p.z)
      assert.equal(shape,'foliage')
      assert.ok(clearOfDecks(tile,p.x,ground,p.z,p.radius,p.h))
      assert.ok(Math.hypot(u-p.x,v-p.z)+Math.max(w,d)*.71<=p.radius)
      assert.ok(y-h*.54<=ground&&y+h*.54<=ground+p.h)
      n++
      if(++k===p.kind+1){k=0;i++}
    }}
    for(const _ of understory(tile,batch)){}
    assert.equal(i,rows.length)
  }
  assert.ok(n>20)
})

test('Procedural ground cover leaves the individually surveyed flowerbeds clear',()=>{
  const tiles=new Map()
  for(const [x,z] of garden.beds){
    for(const a of [-4,4])for(const b of [-4,4]){
      const tile=terrain(x+a,z+b)
      if(!tiles.has(tile.key))tiles.set(tile.key,groundCover(tile))
      for(const p of tiles.get(tile.key))assert.ok(Math.hypot(p.x-x,p.z-z)>p.radius+1.1)
    }
  }
})
