import test from 'node:test'
import assert from 'node:assert/strict'
import { terrain, walkHeight } from '../src/terrain.js'
import { architecture } from '../src/architecture.js'
import { shopLocations, storefront } from '../src/storefronts.js'
import { furniture } from '../src/furniture.js'

function prepare(x,z) {
  const wall={userData:{}}
  const materials={stone:Array(4).fill(wall),business:wall,church:wall,hall:wall,quays:wall,renaissance:wall,canut:wall}
  for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++)
    architecture(terrain(x+i*240,z+j*240),{prop(){},face(){}},materials)
  return terrain(x,z)
}

test('Old Lyon shopfronts respect surveyed bays, verified addresses and commercial floor height',()=>{
  const shops=shopLocations(prepare(-597,-47))
  assert.ok(shops.length>10)
  assert.ok(shops.some(s=>s.aligned))
  assert.ok(shops.some(s=>s.cuisine))
  assert.ok(shops.some(s=>s.number))
  assert.equal(shops.filter(s=>s.text==="L'Alibi").length,1)
  for(const shop of shops){
    const {x,y,z,half,wall,aligned,yaw,number,streetMatch}=shop
    const centre=x*wall.dx+z*wall.dz
    assert.ok(centre-half>=wall.start && centre+half<=wall.end)
    if(aligned) {
      const bay=(centre-wall.first)/wall.pitch
      assert.ok(Math.abs(bay-Math.round(bay))<1e-5)
    }
    if(number)assert.ok(streetMatch)
    const floor=walkHeight(x-Math.sin(yaw)*.66,z+Math.cos(yaw)*.66,y)
    assert.ok(Math.abs(floor-y)<=.6)
    let signs=0
    storefront(shop,(u,h,v,w,height,d)=>{
      assert.ok([u,h,v,w,height,d].every(Number.isFinite))
      assert.ok(w>0 && height>0 && d>0)
    },(text,colour)=>{
      signs++
      assert.equal(text,shop.text)
      assert.equal(colour.split('|')[4],number??'')
    })
    assert.equal(signs,1)
  }
})

test('Dense Presqu’île blocks retain shop signs beyond the first 64 addresses',()=>{
  const tile=prepare(-39,-853)
  const shops=shopLocations(tile)
  assert.ok(shops.length>100)
  const sheets=new Set()
  let signs=0
  furniture(tile,{prop(){},face(a,b,c,d,ink,material,u,v,uv){
    if(!material?.userData?.rows)return
    sheets.add(material)
    if(Math.hypot(a[0]-b[0],a[2]-b[2])>2 && Math.abs(c[1]-b[1]-.54)<.001)signs++
    assert.ok(uv.every(t=>t>=-1e-8 && t<=1.00000001))
  }})
  assert.equal(sheets.size,1)
  assert.equal(signs,shops.length)
})
