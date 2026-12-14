import test from 'node:test'
import assert from 'node:assert/strict'
import { unpack } from '../src/lyon.js'
import tiles from '../src/map/tiles.js'
import surveys from '../src/map/campus-volumes.js'
import towers from '../src/map/volumes.js'
import { footprintKey, volumeProfile } from '../src/volume-profile.js'
import { drawVolumes } from '../src/volumes.js'
import { ground } from '../src/terrain.js'
import { inBuilding } from '../src/placement.js'
import { campusCladding, campusStyle } from '../src/campus-paint.js'
import { studio } from '../src/campus-kit.js'

const sites=new Map()
for(const [id,packed] of Object.entries(surveys)) {
  const tile={key:+id}, entries=unpack(packed)
  for(const [dm,,,rings] of unpack(tiles[id])[3]) {
    const key=footprintKey(rings)
    if(entries[key])sites.set(key,{tile,rings,dm,entry:entries[key]})
  }
}

function datum([outer]) {
  const levels=[]
  for(let i=0;i<outer.length;i+=Math.max(1,Math.floor(outer.length/16))*2)
    levels.push(ground(outer[i]/10,outer[i+1]/10))
  return levels.sort((a,b)=>a-b)[levels.length>>1]
}

test('La Doua has 30 outlines accepted by the current terrain and street renderer',()=>{
  assert.equal(sites.size,30)
  for(const [key,{tile,rings,dm,entry}] of sites) {
    const base=datum(rings)
    const v=volumeProfile(tile,rings,base,dm/10)
    assert.ok(v,'Rejected survey '+key)
    assert.deepEqual(v.levels,entry[5])
    assert.equal(v.top,entry[3]/10)
    assert.ok(v.top>base+2)
    assert.equal(volumeProfile(tile,rings,base+1,dm/10),null)
    assert.equal(volumeProfile(tile,rings,base,dm/10+1),null)
    assert.equal(volumeProfile(tile,[...rings,[0,0,1,1,2,0]],base,dm/10),null)
  }
})

test('Folded roofs share all their internal edges and leave eaves only on free edges',()=>{
  let count=0
  for(const {entry} of sites.values())for(const [dm,,,cap] of entry[5]) {
    if(!cap)continue
    const [vertices,indices,edges,mast,area,cladding]=cap
    assert.equal(mast,null)
    assert.equal(area,null)
    assert.ok(Number.isInteger(cladding)&&cladding>0&&cladding<=0xffffff)
    const uses=new Map()
    for(let i=0;i<indices.length;i+=3) {
      count++
      const [a,b,c]=indices.slice(i,i+3)
      const [[x,,z],[u,,v],[r,,s]]=[vertices[a],vertices[b],vertices[c]]
      assert.ok(Math.abs((u-x)*(s-z)-(v-z)*(r-x))>1000)
      for(const [p,q] of [[a,b],[b,c],[c,a]]) {
        assert.ok(vertices[p].every(Number.isInteger) && vertices[p][1]>dm*10)
        const key=[Math.min(p,q),Math.max(p,q)].join(',')
        uses.set(key,(uses.get(key)??0)+1)
      }
    }
    for(const n of uses.values())assert.ok(n===1||n===2)
    assert.deepEqual(new Set(edges.map(e=>e.join(','))),
      new Set([...uses.keys()].filter(k=>uses.get(k)===1)))
  }
  assert.ok(count>600&&count<2400)
})

test('Both detail levels keep the same crests without office glazing on plant and sheds',()=>{
  for(const {tile,dm,rings} of sites.values()) {
    const volume=volumeProfile(tile,rings,null,dm/10)
    const window={userData:{}}
    for(const far of [false,true]) {
      let peak=0,painted=0
      const batch={face(a,b,c,d,colour,material,u,v,uv){
        for(const p of d?[a,b,c,d]:[a,b,c]) {
          assert.ok(p.every(Number.isFinite))
          peak=Math.max(peak,p[1])
        }
        if(uv&&d) {
          assert.ok(uv.every(Number.isFinite))
          assert.equal(material,undefined)
          painted++
        }
      },prop(){}}
      drawVolumes(batch,volume,rings,0xeeddbb,0x949591,window,far)
      assert.equal(peak,volume.peak)
      assert.equal(painted,volume.levels.reduce((sum,row)=>sum+(row[3]?.[2].length??0),0))
    }
  }
})

test('The fifth field of a tower crown remains an area, never a wall colour',()=>{
  for(const [id,packed] of Object.entries(towers)) {
    const entries=unpack(packed),tile={key:+id}
    for(const [h,,,rings] of unpack(tiles[id])[3]) {
      if(!entries[footprintKey(rings)]?.[5].some(part=>part[3]))continue
      const volume=volumeProfile(tile,rings,null,h/10)
      if(!volume)continue
      let seen=0
      drawVolumes({face(a,b,c,d,tint,m,u,v,uv){
        if(uv){assert.equal(tint,0xffdbaa);seen++}
      },prop(){}},volume,rings,0xffdbaa,0xffffff,null,true)
      assert.ok(seen)
      return
    }
  }
  assert.fail('No tower crown to compare')
})

test('Sapin uses a single hall atlas, continuing through the measured changes in height',()=>{
  const {tile,rings}=sites.get(9795923)
  const hall=campusStyle(tile,rings)
  assert.ok(hall?.isMaterial && hall.userData.wall)
  for(const [key,site] of sites)
    assert.equal(campusStyle(site.tile,site.rings),key===9795923?hall:null)
  const lines=[]
  const batch=campusCladding({face(...args){lines.push(args)}},hall)
  const {at}=studio(null,false,2182.11,-2623)
  for(const [a,b] of [[167.3,170.4],[170.4,172.1],[172.1,174.5],[174.5,177.7]])
    batch.face(at(0,a,0),at(66,a,0),at(66,b,0),at(0,b,0))
  for(const line of lines) {
    assert.equal(line[5],hall)
    assert.ok(line[8].every(Number.isFinite))
  }
  for(let i=1;i<lines.length;i++)assert.equal(lines[i-1][8][7],lines[i][8][1])
  batch.face(at(0,177.7,0),at(66,177.7,0),at(66,177.7,3),null,0x999999)
  assert.equal(lines.at(-1)[5],undefined)
})

test('Lower roofs keep headroom beside taller wings and under localised equipment',()=>{
  function inside(origin,x,z,y) {
    const [u,,v]=studio(null,false,...origin).at(x,y,z)
    return inBuilding(u,v,y,.05,.22)
  }
  const hall=[2182.11,-2623]
  assert.ok(inside(hall,10,10,177))
  assert.ok(inside(hall,72,48,170))
  assert.ok(!inside(hall,72,48,172))
  assert.ok(!inside(hall,60,78,174))
  const grignard=sites.get(3368225).rings[0]
  const start=[grignard[0]/10,grignard[1]/10]
  assert.ok(inside(start,98,-10,176.8))
  assert.ok(!inside(start,98,-10,179))
  assert.ok(inside(start,35,3.8,186))
  assert.ok(!inside(start,12,8,184))
  const pasteur=[3074.55,-2721.06]
  assert.ok(inside(pasteur,8,37,192))
  assert.ok(!inside(pasteur,8,37,193))
  assert.ok(!inside(pasteur,4,36,188))
  const berthollet=sites.get(4204204).rings[0]
  const deck=[berthollet[0]/10,berthollet[1]/10]
  assert.ok(inside(deck,27.7,6,189.5))
  assert.ok(!inside(deck,11,6,188))
})
