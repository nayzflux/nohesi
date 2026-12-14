import test from 'node:test'
import assert from 'node:assert/strict'
import { deflateSync } from 'node:zlib'
import { refineTriangle, stitch } from '../src/breaklines.js'
import { streetBorders, terrain, landHeight, evict } from '../src/terrain.js'
import { recordStreets, unpackStreets } from '../src/street-pack.js'
import { vergeHeight } from '../src/verge.js'
import observations from '../src/map/breaklines.js'

function area(tris){
  let total=0
  for(let i=0;i<tris.length;i+=3){
    const [a,b,c]=tris.slice(i,i+3)
    const s=((c[0]-a[0])*(b[2]-a[2])-(b[0]-a[0])*(c[2]-a[2]))*.5
    assert.ok(s>0)
    total+=s
  }
  return total
}

test('All combinations of observed edge breaks close the original triangle',()=>{
  for(let mask=0;mask<8;mask++){
    const tris=[]
    refineTriangle(tris,[0,160,0],[0,157,2],[2,158,2],
      mask&1?[0,159,.6]:null,mask&2?[.5,158,2]:null,mask&4?[.75,158,.75]:null)
    assert.ok(Math.abs(area(tris)-2)<1e-8)
  }
})

test('A break on a shared edge is identical on both banks and cannot cross a street cut',()=>{
  const h=new Float32Array(121*121).fill(160)
  const k=121+2,borders=new Map()
  const records=[3*k, 158500*256+128]
  stitch(0,h,borders,records)
  for(const id of [k-1,k]){
    assert.equal(area(borders.get(id)),4)
    assert.equal(vergeHeight(borders.get(id),4,3.004),158.5)
  }
  assert.throws(()=>stitch(0,h,new Map([[k-1,[]]]),records),/reserved/)
  assert.throws(()=>stitch(0,h,new Map(),[3*121,158500*256+128]),/Invalid terrain edge/)
})

test('Measured crests survive the street pack and match the actual tyre geometry',()=>{
  const keys=Object.keys(observations).sort((a,b)=>observations[b].length-observations[a].length).slice(0,6)
  let edges=0
  for(const id of keys){
    const key=Number(id),i=Math.round(key/1000),j=key-1000*i
    evict(i*240,j*240)
    const t=terrain(i*240,j*240)
    const cuts=streetBorders(t)
    if(!cuts.creases)continue
    const raw=recordStreets(t,()=>{})
    const pack=unpackStreets(deflateSync(raw),key)
    assert.equal(pack.borders.size,cuts.size)
    assert.deepEqual([...pack.borders.creases.edges],cuts.creases.edges)
    for(const k of cuts.creases.cells){
      const triangles=pack.borders.get(k)
      assert.ok(Math.abs(area(triangles)-4)<1e-6)
      assert.ok(!t.tin.openings?.has(k))
      const x=t.x0+(k%121)*2+.75,z=t.z0+Math.floor(k/121)*2+.27
      assert.ok(Math.abs(landHeight(x,z)-vergeHeight(triangles,x,z))<.001)
    }
    edges+=cuts.creases.edges.length/2
  }
  assert.ok(edges>200)
})
