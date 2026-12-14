import test from 'node:test'
import assert from 'node:assert/strict'
import { addLugdunumSolids, drawLugdunum, isLugdunumFootprint,
  lugdunumSurface, fitLugdunumTerrain } from '../src/lugdunum.js'
import plans from '../src/map/lugdunum.js'
import { terrain, landHeight, stride } from '../src/terrain.js'
import { footprints, inBuilding } from '../src/placement.js'
import { prism, roadCandidates } from '../src/clearance.js'
import { groundAt } from '../src/ground.js'

const bowl=terrain(-1072,-215),museum=terrain(-1030,-264)

function area(a,b,c){
  const [x,y,z]=b.map((v,i)=>v-a[i]),[u,v,w]=c.map((v,i)=>v-a[i])
  return Math.hypot(y*w-z*v,z*u-x*w,x*v-y*u)*.5
}

function clear(points,high=0){
  for(const q of roadCandidates(points,.28,-.38-high,6.05)){
    assert.ok(!prism(points,q,.28,-.38-high,q.tunnel?6.05:4.15),q.name)
  }
}

test('Lugdunum has finite road-safe faces in both LODs, with the same physical masonry',()=>{
  for(const tile of [bowl,museum]){
    const counts=[]
    for(const far of [false,true]){
      let n=0
      drawLugdunum(tile,{face(a,b,c,d,ink,mat,u,v,uv){
        const p=d?[a,b,c,d]:[a,b,c]
        assert.ok(p.flat().every(Number.isFinite)&&Number.isInteger(ink))
        assert.ok(area(a,b,c)>1e-6&&(!d||area(a,c,d)>1e-6))
        if(far)assert.equal(mat,undefined)
        if(uv)assert.ok(uv.every(Number.isFinite))
        clear(p)
        n+=p.length-2
      }},far)
      counts.push(n)
    }
    assert.ok(counts[0]>counts[1]&&counts[1]>15&&counts[0]<17000,counts.join('/'))
    let solids=0
    addLugdunumSolids(tile,([ring],low,high)=>{
      const points=[]
      for(let i=0;i<ring.length;i+=2)points.push([ring[i]/10,low,ring[i+1]/10])
      assert.ok(high>low&&area(...points)>1e-6)
      clear(points,high-low)
      solids++
    })
    assert.ok(solids>=2)
  }
})

test('The Odeon loses only its former pitched roof. Access and the orchestra stay open',()=>{
  assert.equal(footprints(bowl).filter(row=>isLugdunumFootprint(bowl,row[3])).length,1)
  assert.equal(footprints(museum).filter(row=>isLugdunumFootprint(museum,row[3])).length,0)
  assert.ok(inBuilding(-1030.9,-264.9,270,.2,1.3))
  assert.ok(inBuilding(-1005.8,-252.3,267,.2,1.3))
  for(const p of plans){
    const theta=p.yaw*Math.PI/180
    assert.equal(inBuilding(p.x-5*Math.cos(theta),p.z-5*Math.sin(theta),259.7,.6,1.3),false)
  }
})

test('All 41 measured rings clear terrain and report the same wheel height as their treads',()=>{
  assert.deepEqual(plans.map(p=>p.rows.length),[25,16])
  const measured=plans.map(p=>new Set(p.rows.map(row=>row[1])))
  drawLugdunum(bowl,{face(a,b,c,d){
    if(!d||[b,c,d].some(p=>p[1]!==a[1]))return
    const x=(a[0]+b[0]+c[0]+d[0])/4,z=(a[2]+b[2]+c[2]+d[2])/4
    const i=z< -150?0:1,plan=plans[i]
    if(Math.hypot(x-plan.x,z-plan.z)>plan.rows.at(-1)[0]+2)return
    if(!plan.rows.some(row=>row[1]===a[1]))return
    assert.equal(lugdunumSurface(x,z,0),a[1])
    measured[i].delete(a[1])
  }})
  assert.deepEqual(measured.map(set=>set.size),[0,0])
  let samples=0
  for(const plan of plans){
    for(const [i,[start,y,l,h]] of plan.rows.entries()){
      const end=plan.rows[i+1]?.[0]??start+(plan.wall?1.75:1.12)
      for(let a=l+.5;a<h;a+=1.2){
        const theta=(180-a+plan.yaw)*Math.PI/180
        const r=start+(end-start)*.68
        const x=plan.x+r*Math.cos(theta),z=plan.z+r*Math.sin(theta)
        assert.ok(landHeight(x,z)<y-.005,'Terrain at '+x+','+z)
        assert.equal(lugdunumSurface(x,z,0),y)
        assert.equal(groundAt(x,z,y).y,y)
        samples++
      }
      const t=(180+plan.yaw)*Math.PI/180,r=start+.23
      const lower=plan.rows[i-1]?.[1]??(plan.wall?259.34:259.67)
      assert.equal(lugdunumSurface(plan.x+r*Math.cos(t),plan.z+r*Math.sin(t),0),.5*(y+lower))
    }
  }
  assert.ok(samples>4000)
})

test('The upper theatre and museum share the same terrain heights across their seam',()=>{
  const count=240/stride,length=(count+1)**2
  const a=new Float32Array(length).fill(300),b=a.slice()
  fitLugdunumTerrain(bowl,a,stride,count)
  fitLugdunumTerrain(museum,b,stride,count)
  assert.ok(a.slice(0,count+1).some(y=>y<275))
  assert.deepEqual(a.slice(0,count+1),b.slice(-count-1))
  assert.equal(lugdunumSurface(-986,-310,281),281)
})
