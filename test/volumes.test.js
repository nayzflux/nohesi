import test from 'node:test'
import assert from 'node:assert/strict'
import {unpack} from '../src/lyon.js'
import tiles from '../src/map/tiles.js'
import data from '../src/map/volumes.js'
import {volumeProfile,drawVolumes} from '../src/volumes.js'

function profile(tiers) {
  for(const key in data) {
    const tile={key}
    for(const [h,,,rings] of unpack(tiles[key])[3]) {
      const v=volumeProfile(tile,rings,null,h/10)
      if(v&&(tiers==='crown'?v.levels.some(level=>level[3]):Boolean(v.levels.length)===tiers))
        return {v,rings,h:h/10}
    }
  }
  assert.fail('No matching volume found')
}

test('reject obsolete courtyard, altitude and height records',()=>{
  const {v,rings,h}=profile(true)
  const courtyard=[0,0,1,0,1,1,0,1]
  assert.ok(volumeProfile(v.tile,rings,v.base,h))
  assert.equal(volumeProfile(v.tile,[...rings,courtyard],v.base,h),null)
  assert.equal(volumeProfile(v.tile,rings,v.base+2,h),null)
  assert.equal(volumeProfile(v.tile,rings,v.base,h+3),null)
})

test('near and far volumes both contain all the measured terraces',()=>{
  const {v,rings}=profile(true)
  for(const far of [false,true]) {
    const heights=new Set()
    const batch={face(a,b,c,d){
      for(const p of d?[a,b,c,d]:[a,b,c]) {
        assert.ok(p.every(Number.isFinite))
        assert.ok(p[1]>=v.top)
      }
      if(!d&&a[1]===b[1]&&a[1]===c[1])heights.add(a[1])
    },prop(){}}
    drawVolumes(batch,v,rings,0xaabbcc,0xcccccc,{userData:{}},far)
    for(const y of [v.top,...v.levels.map(part=>part[0]/10)])assert.ok(heights.has(y))
  }
})

test('surveyed parapet is present in foreground only',()=>{
  const {v,rings}=profile(false)
  for(const far of [false,true]) {
    let rim=false
    const expected=v.top+v.rim[0]/10
    drawVolumes({face(a,b,c){if(a[1]===expected&&b[1]===expected&&c[1]===expected)rim=true},prop(){}},
      v,rings,0xeeeeee,0x999999,null,far)
    assert.equal(rim,!far)
  }
})

test('crown has a shared boundary with the cladding at both LODs',()=>{
  const {v,rings}=profile('crown')
  const [,,,cap]=v.levels.find(level=>level[3])
  const [vertices,indices,edges]=cap
  const boundary=new Set()
  for(let i=0;i<indices.length;i+=3)for(let k=0;k<3;k++){
    const a=indices[i+k], b=indices[i+(k+1)%3]
    assert.ok(vertices[a] && vertices[b] && a!==b)
    const edge=[Math.min(a,b),Math.max(a,b)].join(',')
    if(!boundary.delete(edge))boundary.add(edge)
  }
  assert.deepEqual(boundary,new Set(edges.map(edge=>edge.join(','))))
  for(const far of [false,true]) {
    let peak=-Infinity
    const batch={face(a,b,c,d,colour,material,u,v,uv){
      for(const p of d?[a,b,c,d]:[a,b,c])peak=Math.max(peak,p[1])
      if(uv)assert.ok(uv.every(Number.isFinite))
    },prop(){}}
    drawVolumes(batch,v,rings,0xaabbcc,0x776666,{userData:{}},far)
    assert.equal(peak,v.peak)
  }
})
