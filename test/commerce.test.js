import test from 'node:test'
import assert from 'node:assert/strict'
import { terrain, evict } from '../src/terrain.js'
import { tileId, unpack } from '../src/lyon.js'
import tiles from '../src/map/tiles.js'
import { architecture } from '../src/architecture.js'
import { shopLocations, shopBay, storefront } from '../src/storefronts.js'
import { merchantBay } from '../src/commerce.js'
import stores from '../src/map/commerce.js'
import numbers from '../src/map/commerce-numbers.js'

test('Approved signs have unique addresses and no conflicting bay across tile seams',()=>{
  const keys = new Set(), centres=[]
  for(const [owner,rows] of Object.entries(stores)) for(const row of rows){
    const [x,z,street,number,type,name,zone,u,v]=row
    assert.equal(tileId(x,z),+owner)
    assert.ok(street && number && type && name)
    assert.ok([0,1,2].includes(zone))
    assert.ok(Math.hypot(u-x,v-z)<6.01)
    assert.ok(!keys.has(x+','+z))
    keys.add(x+','+z)
    assert.ok(centres.every(([a,b])=>Math.hypot(a-u,b-v)>2.1))
    centres.push([u,v])
  }
  assert.ok(keys.size>=35)
  const records = new Map()
  const links = unpack(numbers)
  assert.ok(Object.keys(links).length>=700)
  for(const id of Object.keys(links)){
    const [x,z,type]=id.split(',')
    // Tile ownership uses full-precision OSM coordinates before rounding.
    const possible=new Set()
    for(const dx of [-.05,.05])for(const dz of [-.05,.05])
      possible.add(tileId(x/10+dx,z/10+dz))
    assert.ok([...possible].some(key=>{
      if(!tiles[key])return false
      if(!records.has(key))records.set(key,unpack(tiles[key])[5].filter(p=>p[0]==='shop'))
      return records.get(key).some(p=>p[1]===+x&&p[2]===+z&&p[4]===type)
    }),id)
  }
})

test('Commercial zoning cannot replace a measured window, arch or protected façade',()=>{
  const row=[0,0,'rue Test','1','bakery','Boulangerie',2]
  const wall={dx:1,dz:0,start:-5,end:5,side:1,plane:0,streetKey:'ruetest',commercial:true}
  for(const flags of [
    {landmark:true}, {streetKey:'autrerue'}, {commercial:false}, {measured:true},
    {measured:true,openings:[{u:0,w:3,kind:0}]},
    {measured:true,openings:[{u:0,w:3,kind:2},{u:2,w:2,kind:1,arch:2}]}
  ]) assert.equal(merchantBay(row,[{...wall,...flags}],[],shopBay),undefined)
})

test('BAN numbers preserve OSM allocations and new signs fit unobstructed shop windows',t=>{
  const material={userData:{}}
  const materials={stone:Array(4).fill(material),business:material,church:material,hall:material,quays:material,renaissance:material,canut:material}
  const keys=process.env.COMMERCE_AUDIT ? Object.keys(stores) : ['3999']
  let added=0, measured=0, checked=0
  for(const key of keys){
    const [x,z]=stores[key][0]
    evict(x,z)
    for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++){
      const n=terrain(x+i*240,z+j*240)
      if(n && !n.fronts)architecture(n,{prop(){},face(){}},materials)
    }
    const tile=terrain(x,z)
    const original=shopLocations(tile,false)
    const all=shopLocations(tile)
    const before=all.filter(s=>!s.source)
    const pose=s=>[s.text,s.x,s.y,s.z,s.half,s.yaw]
    assert.deepEqual(before.map(pose),original.map(pose))
    for (const s of before) if (s.numberSource==='ban') {
      assert.ok(s.number && s.streetMatch && !s.wall.landmark)
      checked++
    }
    const extras=all.filter(s=>s.source==='sirene')
    assert.equal(extras.length,stores[key].length,'tile '+key)
    for(const shop of extras){
      const {x,z,number,trade,wall,opening,half}=shop
      const u=x*wall.dx+z*wall.dz
      assert.ok(!wall.landmark && number && trade)
      assert.ok(all.every(s=>s===shop || Math.hypot(s.x-x,s.z-z)>s.half+half))
      assert.ok(u-half>=wall.start && u+half<=wall.end)
      if (opening) {
        assert.equal(opening.kind,2)
        assert.ok(Math.abs(u-opening.u)<1e-5)
        measured++
      } else assert.ok(!wall.measured && wall.commercial)
      let boards=0
      storefront(shop,()=>{},(text,colour)=>{
        assert.equal(text,shop.text)
        assert.equal(colour.split('|')[4],number)
        boards++
      })
      assert.equal(boards,1)
      added++
    }
  }
  t.diagnostic(JSON.stringify({added,measured,checked}))
  assert.ok(checked>0)
  assert.ok(measured>0)
})
