import test from 'node:test'
import assert from 'node:assert/strict'
import { prism } from '../src/clearance.js'
import { network, road, segmentAt, width, nearbySegments, roadTiles } from '../src/road.js'
import { blockAt, inBuilding } from '../src/placement.js'
import { landHeight, terrain } from '../src/terrain.js'
import { structure } from '../src/structures.js'
import { retainingWalls, hitRetaining } from '../src/retaining.js'
import { tileId } from '../src/lyon.js'
import { sector } from '../src/horizon.js'

test('Retaining walls leave clearance for the lower carriageways',()=>{
  let count=0
  for(const key of roadTiles.keys())for(const {a,b} of retainingWalls(key)){
    count++
    const points=[[a.x,a.y-.32,a.z],[b.x,b.y-.32,b.z],[b.x,b.cap,b.z],[a.x,a.cap,a.z]]
    for(const q of nearbySegments((a.x+b.x)/2,(a.z+b.z)/2,50)){
      assert.equal(prism(points,q,-.35,.32,3.8),null,'obstruction at '+q.s)
    }
  }
  assert.ok(count>0)
})

test('Quai Arloing — solid approach below the quay, free road above and below',()=>{
  const mid=road(428400092)
  const walls=retainingWalls(tileId(mid.x,mid.z))
  const wall=walls.find(w=>w.q===segmentAt(428400092) && w.side===1)
  assert.ok(wall)
  const {a,b,dx,dz}=wall
  const car={x:(a.x+b.x)/2+dz*.6,z:(a.z+b.z)/2-dx*.6,y:(a.y+b.y)/2,yaw:mid.yaw}
  const hit=[]
  hitRetaining({...car,y:(a.cap+b.cap)/2+.05},()=>hit.push('upper'))
  hitRetaining(mid,()=>hit.push('lower'))
  assert.deepEqual(hit,[])
  hitRetaining(car,()=>hit.push('side'))
  assert.ok(hit.includes('side'))
})

for(const [id,name] of [[5173,'Rue du Boeuf'],[6155,'Rue Ferrachat']]) {
  test(name+' — recessed façades clear the driving line but keep walls solid',()=>{
    const route=network[id]
    assert.equal(route.segments[0].name,name)
    let underRoof=0,solid=0
    for(let s=route.start;s<route.end;s+=1.25) {
      const {x,y,z}=road(s)
      assert.equal(blockAt(x,z,y,.87),undefined,'wall on the centreline at '+s)
      if(inBuilding(x,z,y,.87,1.3)) {
        underRoof++
        assert.ok(blockAt(x,z,y+5,.87),'upper floor lost at '+s)
      }
      for(const side of [-1,1]) {
        const p=road(s,side*5)
        const hit=blockAt(p.x,p.z,p.y,.87)
        if(!hit)continue
        assert.ok(hit.depth>0 && Number.isFinite(hit.nx+hit.nz))
        solid++
      }
    }
    // Both fixtures must still exercise the discrepancy between the roof
    // footprint and ground-level geometry, not just an unobstructed road.
    assert.ok(underRoof>0)
    assert.ok(solid>route.size/1.25)
  })
}

test('street width corrections leave motorway and tunnel lanes at their surveyed widths',()=>{
  for(const [s,name,halfWidth] of [[100,'M7',5.32],[2100,'M6',3.52],[2600,'Tunnel de Fourvière',3.6]]) {
    const q=segmentAt(s)
    assert.equal(q.name,name)
    assert.ok(q.fast)
    assert.ok(Math.abs(width(s)-halfWidth)<.001)
  }
})

// Intersect a vertical ray with the actual triangles after clearance clipping.
// The upper carriageway and the terrain must not substitute for a missing roof.
function rayHeight({x,y,z},[a,b,c]) {
  const bx=b[0]-a[0],bz=b[2]-a[2],cx=c[0]-a[0],cz=c[2]-a[2]
  const det=bx*cz-bz*cx
  if(Math.abs(det)<1e-8)return Infinity
  const u=((x-a[0])*cz-(z-a[2])*cx)/det
  const v=((z-a[2])*bx-(x-a[0])*bz)/det
  if(u< -1e-7||v< -1e-7||u+v>1+1e-7)return Infinity
  const h=a[1]+u*(b[1]-a[1])+v*(c[1]-a[1])-y
  return h>0?h:Infinity
}

test('Quai Jayr — the low ceiling spans the tunnel after clipping',()=>{
  const at=segmentAt(325100165)
  assert.equal(at.name,'Quai Jayr')
  assert.ok(at.tunnel)
  const faces=[]
  const batch={prop(){},face(a,b,c,d){
    faces.push([a,b,c])
    if(d)faces.push([a,c,d])
  }}
  const tunnel=network[at.id].segments.filter(q=>q.tunnel)
  for(const q of tunnel)structure(q,batch,landHeight)
  let low=Infinity
  for(const q of tunnel) {
    const n=Math.ceil(q.len/.5)
    for(let i=0;i<n;i++)for(const fraction of [-.25,0,.25]) {
      const s=q.s+q.len*(i+.5)/n
      const point=road(s,width(s)*fraction)
      const h=faces.reduce((min,tri)=>Math.min(min,rayHeight(point,tri)),Infinity)
      assert.ok(h>=2.45&&h<=6.2,'overhead clearance '+h+' m at '+s+', offset '+fraction)
      low=Math.min(low,h)
    }
  }
  assert.ok(low<3.85,'fixture no longer exercises a low underpass')
})

test('horizon sectors keep indexed roofs, secondary blocks and water, deferring landmark towers',()=>{
  const riverside=sector(terrain(420,-750))
  const district=terrain(1500,-370)
  const normal=sector(district),landmark=sector(district,true)
  assert.ok(riverside.river)
  assert.ok(landmark.mass.geometry.index.count<normal.mass.geometry.index.count)
  for(const group of [riverside,normal,landmark]) {
    assert.ok(group.mass&&group.blocks)
    for(const obj of Object.values(group)) {
      if(!obj)continue
      const {index,attributes:{position,normal}}=obj.geometry
      assert.ok(index.count>0 && index.count%3===0)
      assert.ok(index.array.every(i=>i<position.count))
      assert.ok(position.array.every(Number.isFinite)&&normal.array.every(Number.isFinite))
      assert.equal(obj.castShadow,false)
      obj.geometry.dispose()
    }
  }
})
