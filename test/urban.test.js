import test from 'node:test'
import assert from 'node:assert/strict'
import { prism, roadCandidates } from '../src/clearance.js'
import { network, road, segmentAt, width, nearbySegments, roadTiles } from '../src/road.js'
import { blockAt, inBuilding } from '../src/placement.js'
import { landHeight, terrain } from '../src/terrain.js'
import { structure } from '../src/structures.js'
import { retainingWalls, hitRetaining, drawRetaining } from '../src/retaining.js'
import packed from '../src/map/banks.js'
import { roadLevels } from '../src/surface.js'
import { tileId, unpack } from '../src/lyon.js'
import { sector } from '../src/horizon.js'

test('Road profiles group connected asphalt but keep overpasses independent of enumeration order',()=>{
  const p=road(698200254,4.76),near=nearbySegments(p.x,p.z,20)
  const stack=roadLevels(near,p.x,p.z,5)
  assert.deepEqual(stack,roadLevels(near.reverse(),p.x,p.z,5))
  const lower=stack.find(l=>l.strips.some(s=>s.q.id===6982))
  const upper=stack.find(l=>l.strips.some(s=>s.q.id===7031))
  assert.ok(upper.low-lower.high>4)
  assert.ok(stack.every(l=>l.high-l.low<=.6))
})

test('Vivier-Merle — no false junction halfway through a covered parallel carriageway',()=>{
  for(const [x,z] of [[1911.94,-244.64],[1913.70,-238.93],[1946.75,.65],[1940.99,-42.78]]){
    // Include shoulders. A corrected merge may now put a kerb, rather
    // than the asphalt itself, just beside the original overlap point.
    const stack=roadLevels(nearbySegments(x,z,15),x,z,1.5)
    const bore=stack.find(l=>l.strips.some(s=>s.q.tunnel))
    const street=stack.find(l=>l.strips.some(s=>!s.q.tunnel))
    assert.ok(bore&&street&&street.low-bore.high>=4.5,'headroom at '+[x,z])
  }
})

test('Tchécoslovaques — the parallel exit ramp meets the tunnel at its real portal',()=>{
  const x=1996.51,z=1009.97
  const stack=roadLevels(nearbySegments(x,z,15),x,z)
  assert.ok(stack.some(l=>l.high-l.low<.1&&l.strips.some(s=>s.q.tunnel)&&l.strips.some(s=>!s.q.tunnel)))
})

test('Converging ramps never intersect a bore at head height before the merge',()=>{
  for(const [from,to] of [[683000280,683000349],[490300020,490300135]]){
    for(let s=from;s<to;s+=.25){
      const p=road(s)
      assert.ok(Math.abs(road(s+.25).y-p.y)<.06,'step at '+s)
      for(const level of roadLevels(nearbySegments(p.x,p.z,16),p.x,p.z)){
        const gap=level.low-p.y
        assert.ok(gap<.8||gap>=3.8,'obstructed at '+s+' by '+gap)
      }
    }
  }
})

test('All automatic banks have increasing chainage and disjoint footprints per side',()=>{
  const ends=new Map()
  for(const {id,side,levels} of unpack(packed)){
    const key=id*2+(side===1?1:0)
    assert.ok(levels[0][0]>=(ends.get(key)??0))
    assert.ok(levels.at(-1)[0]<=network[id].size+.005)
    for(let i=1;i<levels.length;i++){
      assert.ok(levels[i][0]>levels[i-1][0])
      assert.ok(Number.isFinite(levels[i][1]))
    }
    ends.set(key,levels.at(-1)[0])
  }
})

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

test('bridge abutments and steep banks clear driving envelopes and overhead approaches',()=>{
  let count=0,above=0,below=0
  for(const key of roadTiles.keys())for(const {a,b,abutment,bank} of retainingWalls(key)) {
    if(!abutment&&!bank)continue
    count++
    const points=[[a.x,a.y,a.z],[b.x,b.y,b.z],[b.x,b.cap,b.z],[a.x,a.cap,a.z]]
    for(const q of roadCandidates(points,.28,.05,6.06)) {
      assert.equal(prism(points,q,.28,.05,q.tunnel?6.06:4.24),null,'opening blocked at '+q.s)
    }
    const x=(a.x+b.x)/2,z=(a.z+b.z)/2
    for(const q of nearbySegments(x,z,4)) {
      const u=x-q.a.x,v=z-q.a.z,t=u*q.dx+v*q.dz
      if(t<0||t>q.len||Math.abs(u*q.dz-v*q.dx)>q.width+1)continue
      const car=road(q.s+t)
      if(car.y<(a.cap+b.cap)/2-.2)below++
      else above++
      hitRetaining(car,()=>assert.fail('hit on the driving line at '+(q.s+t)))
    }
  }
  assert.ok(count>0&&above>0&&below>0)
})

test('Gailleton — four continuous runs, trimmed caps and embankments clear both levels',()=>{
  const keys=[-1996,-996]
  const walls=keys.flatMap(retainingWalls).filter(w=>w.bank)
  for(const [id,side,start,end] of [[6982,1,135,285],[6982,-1,180,221],[6978,1,152,285],[6978,-1,221,255]]) {
    // Test the whole fitted run containing this interval. Endpoints
    // follow the scan and are no longer prescribed by hand.
    const bank=unpack(packed).find(p=>p.id===id&&p.side===side&&p.levels[0][0]<=start&&p.levels.at(-1)[0]>=end)
    assert.ok(bank,'missing span '+[id,side,start,end])
    const run=walls.filter(w=>w.q.id===id&&w.side===side&&
      w.q.s+w.q.len>network[id].start+bank.levels[0][0]&&w.q.s<network[id].start+bank.levels.at(-1)[0]).sort((a,b)=>a.q.s-b.q.s)
    assert.ok(run.length>3)
    const chain=(w,p)=>w.q.s-network[id].start+(p.x-w.q.a.x)*w.q.dx+(p.z-w.q.a.z)*w.q.dz
    assert.ok(Math.abs(chain(run[0],run[0].a)-bank.levels[0][0])<1)
    assert.ok(Math.abs(chain(run.at(-1),run.at(-1).b)-bank.levels.at(-1)[0])<1)
    for(let i=1;i<run.length;i++){
      const p=run[i-1].b,r=run[i].a
      assert.ok(Math.hypot(p.x-r.x,p.z-r.z,p.cap-r.cap)<.002,'open joint at '+run[i].q.s)
    }
  }
  // Check all four newly aligned runs with 28 cm of extra clearance.
  // Existing portal walls in the same tiles have a 2.5 cm design margin.
  const portals=keys.flatMap(retainingWalls).filter(w=>!w.abutment&&!w.bank)
  for(const key of keys)drawRetaining(key,{face(a,b,c,d){
    const points=d?[a,b,c,d]:[a,b,c]
    const portal=portals.some(w=>a[0]===w.a.x&&a[2]===w.a.z&&b[0]===w.b.x&&b[2]===w.b.z)
    const margin=portal ? .025 : .28
    for(const q of roadCandidates(points,margin,.05,6.06))
      assert.equal(prism(points,q,margin,.05,q.tunnel?6.06:4.24),null,'trim crossing lane '+q.s)
  }})
})

test('Gailleton — continuous river bank and median around the curved lower road',()=>{
  for(let s=698200195;s<=698200216;s+=.25) {
    const p=road(s),q=segmentAt(s)
    const walls=retainingWalls(tileId(p.x,p.z))
    for(const side of [-1,1]) {
      const along=v=>(v.x-p.x)*q.dx+(v.z-p.z)*q.dz
      const level=side===1?2:.72
      const present=walls.some(w=>{
        const {a,b}=w
        // The shared mitre can put the hit just inside the next section.
        if(!w.bank||w.q.id!==q.id||w.side!==side||along(a)>0||along(b)<0)return false
        const t=-along(a)/(along(b)-along(a))
        const x=a.x+(b.x-a.x)*t-p.x,z=a.z+(b.z-a.z)*t-p.z
        const offset=side*(z*q.dx-x*q.dz)
        return offset>4.7&&offset<4.9&&a.y+(b.y-a.y)*t<=p.y+.15&&a.cap+(b.cap-a.cap)*t>=p.y+level
      })
      assert.ok(present,'missing bank at '+s+' on side '+side)
      let blocked=false
      hitRetaining(road(s,side*4.22),()=>{blocked=true})
      assert.ok(blocked,'passable bank at '+s+' on side '+side)
    }
    hitRetaining(p,()=>assert.fail('lower lane blocked at '+s))
  }
})

test('Galliéni — the curved ramp rests on the bank, both levels remain driveable',()=>{
  for(let s=698200248;s<=698200263;s+=.5) {
    const p=road(s),q=segmentAt(s)
    const walls=retainingWalls(tileId(p.x,p.z))
    const along=v=>(v.x-p.x)*q.dx+(v.z-p.z)*q.dz
    const wall=walls.find(w=>(w.abutment||w.bank)&&w.q===q&&w.side===1&&along(w.a)<=0&&along(w.b)>=0)
    assert.ok(wall,'gap along the quay at '+s)
    const {a,b}=wall
    const t=-along(a)/(along(b)-along(a))
    assert.ok(a.y+(b.y-a.y)*t<=p.y&&a.cap+(b.cap-a.cap)*t>=p.y+3.8)
    hitRetaining(p,()=>assert.fail('lower lane blocked at '+s))
    let hit=false
    hitRetaining(road(s,4.2),()=>{hit=true})
    assert.ok(hit,'passable wall at '+s)
  }
  for(let s=703100198;s<703100217;s+=.25) {
    hitRetaining(road(s),()=>assert.fail('upper lane blocked at '+s))
  }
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
