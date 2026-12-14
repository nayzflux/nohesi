import assert from 'node:assert/strict'
import test from 'node:test'
import { unpack } from '../src/lyon.js'
import city from '../src/map/models.js'
import municipal from '../src/map/municipal.js'
import { replacedCity } from '../src/map/landmark-extra.js'
import table from '../src/map/landmark-cuts.js'
import { landmarkMask, originalBlocks } from '../src/landmark-cuts.js'
import { prism, roadCandidates } from '../src/clearance.js'
import { terrain, landHeight } from '../src/terrain.js'
import { inBuilding, visibleShell } from '../src/placement.js'

function row(key,id){
  const rows=city[key]?unpack(city[key]):[]
  if(municipal[key]){
    const [version,first,,models]=unpack(municipal[key])
    assert.equal(version,1)
    assert.equal(first,rows.length)
    rows.push(...models)
  }
  const [bridge,xyz,indices]=rows[id]
  return {bridge,xyz,indices,mask:landmarkMask({key},id,xyz,indices)}
}

test('All replacement identities match the loaded meshes, including municipal supplements',()=>{
  for(const [key,models] of Object.entries(table)){
    for(const id of Object.keys(models)){
      const {mask,indices}=row(key,id)
      assert.ok(mask,`Stale identity ${key}/${id}`)
      if(mask===true)continue
      assert.equal(mask.length,indices.length/3)
      assert.ok(mask.includes(0)&&mask.includes(1))
    }
  }
  for(const [key,models] of Object.entries(replacedCity))
    for(const id of models)assert.equal(row(key,id).mask,true)
})

test('An unrelated model in the same slot is never removed, even after reading a valid mask',()=>{
  for(const [key,id] of [[-5003,1],[-3002,19]]){
    const {xyz,indices,mask}=row(key,id)
    assert.ok(mask)
    xyz[0]++
    assert.equal(landmarkMask({key},id,xyz,indices),null)
    xyz[0]--
    indices[indices.length-1]++
    assert.equal(landmarkMask({key},id,xyz,indices),null)
  }
})

test('The two Quatre-Vents decks are replaced. The metal tower keeps both outbuildings',()=>{
  for(const id of [1,2]){
    const {bridge,mask}=row(-5003,id)
    assert.ok(bridge)
    assert.equal(mask,true)
  }
  const {xyz,indices,mask}=row(-4003,5)
  const removed=new Set(),retained=new Set()
  indices.forEach((v,i)=>(mask[Math.floor(i/3)]?removed:retained).add(v))
  assert.equal(removed.size,48)
  assert.equal(retained.size,40)
  assert.ok([...removed].every(i=>!retained.has(i)))
  assert.ok([...removed].some(i=>xyz[i*3+1]>3600))
  assert.ok([...retained].every(i=>xyz[i*3+1]<2900))
})

test('Retain the adjoining wings, enclosed courts and the shared Part-Dieu podia',()=>{
  // Bounds refer to the surviving geometry, not the centroid of the block.
  for(const [key,id,x,z,y] of [
    [-3002,19,-528,-310,181],[-3002,19,-463,-295,181],
    [-4002,15,-867,-436,313],[2998,15,818,-332,194],
    [-1,26,207,-80,193],[4997,9,1335,-615,178],
    [5998,2,1520,-400,178],[6998,3,1710,-395,185]
  ]){
    const {mask,xyz,indices}=row(key,id)
    assert.ok(mask instanceof Uint8Array)
    const kept=indices.filter((_,i)=>!mask[Math.floor(i/3)])
    const axis=j=>kept.map(i=>xyz[i*3+j]/10)
    assert.ok(Math.max(...axis(1))<=y,`Tower residue ${key}/${id}`)
    for(const [coord,j] of [[x,0],[z,2]])
      assert.ok(Math.min(...axis(j))<coord&&Math.max(...axis(j))>coord)
  }
  for(const id of [25,31,33,36])assert.equal(row(-1,id).mask,null)
})

test('A lower Hôtel-Dieu courtyard terrace does not erase the roof above it',()=>{
  const {mask,xyz,indices}=row(-1,26)
  function height(x,z){
    let high=0
    for(let i=0;i<indices.length;i+=3){
      if(mask[i/3])continue
      const [a,b,c]=indices.slice(i,i+3).map(j=>xyz.slice(3*j,3*j+3).map(n=>n/10))
      const det=(b[0]-a[0])*(c[2]-a[2])-(c[0]-a[0])*(b[2]-a[2])
      if(Math.abs(det)<.01)continue
      const s=((x-a[0])*(c[2]-a[2])-(z-a[2])*(c[0]-a[0]))/det
      const t=((z-a[2])*(b[0]-a[0])-(x-a[0])*(b[2]-a[2]))/det
      if(s>=0&&t>=0&&s+t<=1)high=Math.max(high,a[1]+s*(b[1]-a[1])+t*(c[1]-a[1]))
    }
    return high
  }
  assert.ok(height(173,7)>183)
  assert.ok(height(156,-16)>189)
})

test('Surviving triangles have contacts at street level, including detached city objects',()=>{
  let samples=0
  for(const [key,models] of Object.entries(table)){
    const col=Math.round(key/1000),tile=terrain(240*col,240*(key-1000*col))
    for(const id of Object.keys(models)){
      const {mask,xyz,indices}=row(key,id)
      if(mask===true)continue
      const kept=visibleShell(tile,+id,xyz,indices)
      assert.deepEqual(kept,indices.filter((_,i)=>!mask[Math.floor(i/3)]))
      for(let i=0;i<kept.length;i+=3){
        const [a,b,c]=kept.slice(i,i+3).map(j=>xyz.slice(3*j,3*j+3))
        const twice=(a[0]-c[0])*(b[2]-c[2])-(a[2]-c[2])*(b[0]-c[0])
        if(Math.abs(twice)<80)continue
        const x=(a[0]+b[0]+c[0])/30,z=(a[2]+b[2]+c[2])/30
        assert.ok(inBuilding(x,z,landHeight(x,z),.3),`${key}/${id} at ${x},${z}`)
        samples++
      }
    }
  }
  assert.ok(samples>850)
})

test('Original landmark solids keep courtyards open and clear the road at vehicle height',()=>{
  const tested=new Set()
  let courts=0
  for(const rows of Object.values(originalBlocks))for(const [rings,base,top] of rows){
    const token=JSON.stringify([rings,base])
    if(tested.has(token))continue
    tested.add(token)
    assert.ok(base<top)
    if(rings.length>1)courts++
    for(const ring of rings){
      assert.ok(ring.length>=6&&ring.length%2===0&&ring.every(Number.isFinite))
      for(let j=ring.length-2,i=0;i<ring.length;j=i,i+=2){
        const x=ring[i]/10,z=ring[i+1]/10,X=ring[j]/10,Z=ring[j+1]/10
        const points=[[x,base,z],[X,base,Z],[X,top,Z],[x,top,z]]
        for(const q of roadCandidates(points,0,-.38,6.05))
          assert.ok(!prism(points,q,0,-.38,q.tunnel?6.05:4.15),q.name+' '+x+','+z)
      }
    }
  }
  assert.ok(tested.size>=32&&courts>0)
})
