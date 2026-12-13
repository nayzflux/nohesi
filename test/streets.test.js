import test from 'node:test'
import assert from 'node:assert/strict'
import { deflateSync } from 'node:zlib'
import { road } from '../src/road.js'
import { terrain, streets, streetBorders } from '../src/terrain.js'
import { vergeHeight } from '../src/verge.js'
import { recordStreets, unpackStreets } from '../src/street-pack.js'

for (const [site,s] of [['Fourvière',2446],['Perrache',1870],['Farges',622300041]]) {
  test(site + ' — local and precalculated meshes agree to the millimetre', () => {
    const {x,z}=road(s), tile=terrain(x,z)
    const borders=streetBorders(tile)
    assert.ok(borders.size>0)
    let triangles=0
    for (const tris of borders.values()) {
      assert.equal(tris.length%3,0)
      for (let i=0;i<tris.length;i+=3) {
        const [a,b,c]=tris.slice(i,i+3)
        const sum=k=>(a[k]+b[k]+c[k])/3
        const height=vergeHeight([a,b,c],sum(0),sum(2))
        if (height===undefined) continue // collinear edge of a fan
        assert.ok(Math.abs(height-sum(1))<.001)
        triangles++
      }
    }
    assert.ok(triangles>100)
    const bytes=recordStreets(tile,streets)
    const packed=deflateSync(bytes)
    assert.throws(()=>unpackStreets(packed,tile.key+1))
    const result=unpackStreets(packed,tile.key)
    const copy=recordStreets({key:tile.key,borders:result.borders,tin:result.tin},(_,batch,road)=>{
      for (const step of result.replay(batch,road)) {}
    })
    assert.equal(Buffer.compare(bytes,copy),0)
  })
}
