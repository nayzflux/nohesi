import test from 'node:test'
import assert from 'node:assert/strict'
import { terrain, landHeight } from '../src/terrain.js'
import { tileId } from '../src/lyon.js'
import { fixtures, inBuilding } from '../src/placement.js'
import { enclosures, enclosureContact, hitEnclosures } from '../src/enclosures.js'
import { stairFlight } from '../src/paths.js'
import { area, clip } from '../src/polygons.js'
import { pathProfiles } from '../src/path-profiles.js'
import { volume, obstructs, roadCandidates, prism } from '../src/clearance.js'
import { drawGardens, gardenPanels, isGardenMasonry, isGardenPath } from '../src/gardens.js'
import sites from '../src/map/gardens.js'

const centres={
  gaules:[-244,-1430,46],
  voraces:[79,-1574,9],
  rosa:[-123,-2526,14],
  souvenir:[1412,-2531,31],
  jean:[-456,-366,24]
}

function around([x,z,r]) {
  const tiles=[...new Set([-r,r].flatMap(a=>[-r,r].map(b=>terrain(x+a,z+b))))]
  return {tiles,panels:tiles.flatMap(gardenPanels)}
}

for(const [name,site] of Object.entries(centres)){
  test(name+' — raw heritage geometry and contacts clear roads and furniture',()=>{
    // Probe before rendering to cover a teleport into a cold tile.
    const {tiles,panels}=around(site)
    const placed=tiles.flatMap(tile=>fixtures(tile))
    let faces=0,props=0
    for(const tile of tiles) {
      for(const w of gardenPanels(tile)){
        assert.equal(tileId((w.p[0]+w.r[0])/2,(w.p[2]+w.r[2])/2),tile.key)
      }
      drawGardens(tile,{
        prop(x,y,z,w,h,d,c,turn=0,type,p=0,r=0){
          props++
          assert.ok([x,y,z,w,h,d,c,turn,p,r].every(Number.isFinite)&&w>0&&h>0&&d>0)
          assert.equal(obstructs(volume(x,y,z,w,h,d,turn,p,r),.28,-.38,4.15),false)
          assert.equal(inBuilding(x,z,y-h/2,0,h),false,`inside building at ${x} ${z}`)
        },
        face(a,b,c,d,ink){
          faces++
          const points=d?[a,b,c,d]:[a,b,c]
          assert.ok(points.every(p=>p.every(Number.isFinite))&&Number.isFinite(ink))
          for(const q of roadCandidates(points,.28,-.38,6.1)){
            assert.ok(!prism(points,q,.28,-.38,q.tunnel?6.1:4.15),`road at ${a}`)
          }
        }
      })
    }
    assert.ok(faces+props>150&&faces+props<8000)
    assert.ok(panels.length>=8)
    for(const w of panels) {
      const x=(w.p[0]+w.r[0])/2,z=(w.p[2]+w.r[2])/2
      const top=Math.max(w.p[1],w.r[1])+w.height
      const low=Math.min(w.p[1]+w.foot,w.r[1]+w.footEnd)
      assert.ok(w.len>0&&w.radius>0&&top>low)
      assert.equal(inBuilding(x,z,w.p[1],0,w.height),false)
      assert.equal(obstructs(volume(x,(top+low)/2,z,w.len,top-low,
        w.radius*2,Math.atan2(w.dz,w.dx)),.28,-.38,4.15),false)
      const midpoint=(w.p[1]+w.r[1])/2+w.height
      assert.ok(enclosureContact({x,z,y:midpoint-.4,yaw:0},w))
      assert.equal(enclosureContact({x,z,y:top+.35,yaw:0},w),undefined)
      for(const f of placed) {
        const u=f.x-w.p[0],v=f.z-w.p[2],d=w.dx*u+w.dz*v
        if(d<=-f.radius||d>=w.len+f.radius)continue
        assert.ok(Math.abs(v*w.dx-u*w.dz)>=w.radius+f.radius,f.id)
      }
    }
    const w=panels[0]
    const x=(w.p[0]+w.r[0])/2,z=(w.p[2]+w.r[2])/2
    let contacts=0
    hitEnclosures({x,z,y:landHeight(x,z),yaw:0},()=>contacts++)
    assert.equal(contacts,1)
  })
}

test('Amphitheatre — both remaining access flights clear the stone and no generic wall is duplicated',()=>{
  const {tiles,panels}=around(centres.gaules)
  const flights=[]
  let walks=0
  for(const tile of tiles) {
    for(const w of enclosures(tile))assert.ok(!isGardenMasonry((w.p[0]+w.r[0])/2,(w.p[2]+w.r[2])/2,w.style))
    for(const path of pathProfiles(tile)){
      const [kind,,,points]=path
      if(kind==='footway'&&isGardenPath(kind,points))walks++
      if(kind!=='steps'||![-2537,-2355].includes(points[0]))continue
      const {line,width}=stairFlight(path)
      assert.equal(isGardenPath(kind,points),false)
      for(let i=1;i<line.length;i++)for(let j=0;j<=10;j++){
        const a=line[i-1],b=line[i],t=j/10
        const x=a.x+(b.x-a.x)*t,z=a.z+(b.z-a.z)*t
        for(const w of panels) {
          const u=x-w.p[0],v=z-w.p[2]
          const d=Math.min(w.len,Math.max(0,u*w.dx+v*w.dz))
          assert.ok(Math.hypot(u-d*w.dx,v-d*w.dz)>=width/2+w.radius,`stairs at ${x} ${z}`)
        }
      }
      const a=line[0],b=line.at(-1),angle=Math.atan2(b.z-a.z,b.x-a.x)
      const edge=(p,side)=>[p.x-side*width/2*Math.sin(angle),p.z+side*width/2*Math.cos(angle)]
      flights.push([edge(a,-1),edge(b,-1),edge(b,1),edge(a,1)])
    }
  }
  assert.equal(flights.length,2)
  assert.equal(walks,3)
  // The fan between two walls can fold over a stair even when both
  // wall contacts are clear. Check each surviving slab independently.
  let count=0
  for(const tile of tiles)drawGardens(tile,{prop(){},face(a,b,c,d,ink,material){
    if(!material?.userData.wall)return
    count++
    const p=(d?[a,b,c,d]:[a,b,c]).map(([x,,z])=>[x,z])
    for(const flight of flights) {
      const overlap=clip(p,flight)
      assert.ok(!overlap||Math.abs(area(overlap))<.0005,`stone covers steps at ${a}`)
    }
  }})
  assert.ok(count>1000)
  const [a,b]=sites.gaules.replace[0]
  assert.ok(isGardenMasonry((a[0]+b[0])/2,(a[1]+b[1])/2,0))
  assert.ok(!isGardenMasonry((a[0]+b[0])/2,(a[1]+b[1])/2,4))
})

test('Two replaced stairways and their measured heights survive regeneration',()=>{
  const {voraces,souvenir,jean}=sites
  assert.deepEqual(voraces.step.slice(2),[36])
  assert.equal(voraces.flight[2],24)
  assert.ok(Math.abs(voraces.levels[0]-voraces.levels[1]-5.93)<.1)
  assert.ok(Math.max(...jean.arch.map(p=>p[2]))>174.9)
  assert.ok(Math.abs(jean.apse[2]-4.35)<.2)
  assert.ok(souvenir.t>=3000&&souvenir.t<=4400)
  for(const [a,b] of [voraces.step,souvenir.stairs]) {
    const paths=pathProfiles(terrain(...a)).filter(([kind,,,p])=>isGardenPath(kind,p))
    assert.equal(paths.length,1)
    assert.equal(isGardenPath('footway',paths[0][3]),false)
    assert.equal(isGardenPath('steps',[...a.map(v=>v*10),...b.map(v=>v*10+4)]),false)
  }
})
