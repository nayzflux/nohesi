import assert from 'node:assert/strict'
import test from 'node:test'
import { Texture, Vector2 } from 'three'
import { campusFrame, campusResolution, paintCampus } from '../src/campus-grounds-paint.js'
import { drawCampusGrounds, addCampusGroundSolids, insideCourt } from '../src/campus-grounds.js'
import { addCampusSolids } from '../src/campus.js'
import { grounds, sites, tables, location } from '../src/map/campus-grounds.js'
import intervals from '../src/map/campus-grounds-heights.js'
import { terrain, landHeight, streetBorders } from '../src/terrain.js'
import { roadAt } from '../src/surface.js'
import { size } from '../src/lyon.js'
import { fixtures, blockAt } from '../src/placement.js'
import { pathProfiles } from '../src/path-profiles.js'
import { volume, obstructs, prism, roadCandidates } from '../src/clearance.js'

function* campus() {
  for(let i=8;i<=16;i++)for(let j=-14;j<=-10;j++) {
    const tile=terrain(i*size,j*size)
    if(tile)yield tile
  }
}

test('La Doua courts and athletic tracks use metre dimensions and have one ground owner',()=>{
  assert.equal(grounds.filter(g=>g.kind==='tennis').reduce((n,g)=>n+g.a,0),14)
  assert.equal(grounds.filter(g=>g.kind==='basketball').length,2)
  assert.equal(campusResolution(240,240,size),0)
  assert.equal(campusResolution(-480,-240,size),0)
  for(const g of grounds) {
    const t=terrain(g.x,g.z)
    assert.ok(campusResolution(t.x0,t.z0,size))
  }
  const radii=[]
  const ctx=new Proxy({},{
    get(target,key) {
      if(key==='arc')return (x,z,r)=>{if(z<0&&r>20)radii.push([r,z])}
      return ()=>{}
    }
  })
  for(const t of campus())paintCampus(ctx,t.x0,t.z0,size)
  for(const length of [250,400])assert.ok(radii.some(([r,z])=>Math.abs(2*Math.PI*r-4*z-length)<.01))
})

test('Rotated land-cover UVs round trip with the canvas and preserve texel phase at seams',()=>{
  const x=3120,z=-2942
  const phase=[]
  for(const x0 of [2880,3120]) {
    const z0=-3120
    const res=campusResolution(x0,z0,size)
    assert.equal(res,1024)
    let tx,ty,scale,yaw
    const ctx={canvas:{width:res},translate(a,b){tx=a;ty=b},scale(a){scale=a},rotate(a){yaw=a}}
    const texture=new Texture()
    campusFrame(ctx,x0,z0,size)(texture)
    texture.updateMatrix()
    for(const [u,v] of [[x,z],[x0,z0],[x0+size,z0+size],[x0,z0+size],[x0+size,z0]]) {
      const uv=new Vector2((u-x0)/size,1-(v-z0)/size).applyMatrix3(texture.matrix)
      const px=tx+scale*(u*Math.cos(yaw)-v*Math.sin(yaw))
      const py=ty+scale*(v*Math.cos(yaw)+u*Math.sin(yaw))
      assert.ok(Math.abs(uv.x*res-px)<1e-6&&Math.abs((1-uv.y)*res-py)<1e-6)
      assert.ok(px>=1&&px<res-1&&py>=1&&py<res-1)
      if(u===x&&v===z)phase.push([px%1,py%1])
    }
  }
  assert.ok(phase[0].every((v,i)=>Math.abs(v-phase[1][i])<1e-6))
})

test('Campus nets, artwork, lamps and tables do not obstruct road or path prisms',()=>{
  const paths=[]
  for(const tile of campus())for(const [kind,w,bridge,p] of pathProfiles(tile)) {
    if(bridge||kind==='retaining_wall'||kind==='quay')continue
    const width=(w/10||(kind==='tram'?2.75:kind==='cycleway'?2.7:kind==='pedestrian'?4:kind==='steps'?2.45:1.75))/2
    for(let i=2;i<p.length;i+=2) {
      const a={x:p[i-2]/10,z:p[i-1]/10,y:0}, b={x:p[i]/10,z:p[i+1]/10,y:0}
      const u=b.x-a.x,v=b.z-a.z,len=Math.hypot(u,v)
      if(len>.1)paths.push({a,b,width,len,dx:u/len,dz:v/len,grade:0,kind})
    }
  }
  let triangles=0,solids=0
  for(const tile of campus()) {
    const batch={
      prop(x,y,z,w,h,d,ink,yaw,shape,pitch,roll) {
        assert.ok([x,y,z,w,h,d,ink,yaw,pitch,roll].every(Number.isFinite))
        assert.ok(Math.min(w,h,d)>0)
        assert.ok(!obstructs(volume(x,y,z,w,h,d,yaw,pitch,roll),.3,-.4,4.2),'road at '+[x,z])
        triangles+=shape==='box'?12:48
      },
      face(a,b,c,d,ink) {
        const q=d?[a,b,c,d]:[a,b,c]
        assert.ok(q.flat().every(Number.isFinite)&&Number.isInteger(ink))
        for(const lane of roadCandidates(q,.3,-.4,4.2))assert.ok(!prism(q,lane,.3,-.4,4.2))
        triangles+=d?2:1
      }
    }
    drawCampusGrounds(tile,batch)
    addCampusGroundSolids(tile,([r],base,top)=>{
      solids++
      const q=[0,2,4,6].map(i=>[r[i]/10,(base+top)/2,r[i+1]/10])
      const x=(r[0]+r[4])/20,z=(r[1]+r[5])/20
      assert.ok(base<top && q.flat().every(Number.isFinite))
      if(base-landHeight(x,z)>2)return
      for(const [u,,v] of q)assert.ok(!roadAt(u,v,landHeight(u,v),1,1),'pavement at '+[u,v])
      for(const path of paths) {
        if(Math.abs(x-path.a.x)>path.len+14||Math.abs(z-path.a.z)>path.len+14)continue
        assert.ok(!prism(q,path,0,-Infinity,Infinity),path.kind+' blocked at '+[x,z])
      }
    })
  }
  assert.ok(triangles>=25000&&triangles<55000)
  assert.ok(solids>700)
})

test('Unloaded campus collisions match the dressed terrain to the nearest decimetre',()=>{
  const saved=[]
  try {
    for(const t of campus())if(intervals[t.key]) {
      saved.push([t,t.borders])
      streetBorders(t)
    }
    let count=0
    for(const tile of campus()) {
      const source=[]
      addCampusGroundSolids(tile,([ring],a,b)=>source.push([ring,a,b]),true)
      assert.equal(source.length*2,intervals[tile.key]?.length??0,'regenerate '+tile.key)
      let n=0
      addCampusGroundSolids(tile,([ring],a,b)=>{
        const [expected,base,top]=source[n++]
        assert.deepEqual(ring,expected)
        assert.ok(Math.max(Math.abs(a-base),Math.abs(b-top))<.05001,'wrong level at '+[tile.key,n])
      })
      assert.equal(n,source.length)
      count+=n
    }
    assert.ok(count>700)
  } finally {
    for(const [tile,borders] of saved)tile.borders=borders
  }
})

test('Collision matches equipment, leaves archways open and keeps woodland out of courts',()=>{
  const hit=(x,z)=>blockAt(x,z,landHeight(x,z),.2,1.3)
  for(const {frame,lights=[]} of sites)for(const [u,v] of lights) {
    const {x,z}=location(frame,u,v)
    assert.ok(hit(x,z),'light '+[x,z])
  }
  for(const [x,z] of tables)assert.ok(hit(x,z),'table '+[x,z])
  assert.ok(hit(3313.94,-2723.01))
  assert.ok(hit(3239.43,-2775.19))
  assert.ok(!hit(3240.86,-2774))
  for(const tile of campus())if(tile.points.some(p=>p[0]==='wood'&&insideCourt(p[1]/10,p[2]/10))) {
    assert.ok(!fixtures(tile).some(a=>a.kind==='wood'&&insideCourt(a.x,a.z)))
  }
})

test('Picnic tables leave the Galilée stair and campus building entrances clear',()=>{
  const c=Math.cos(-17.8*Math.PI/180),s=Math.sin(-17.8*Math.PI/180)
  const seats=tables.map(([x,z,kind])=>{
    const r=kind==='ping'?1.37:1
    const a={x:x-r*c,z:z-r*s,y:landHeight(x,z)}
    return {a,b:{x:x+r*c,z:z+r*s},len:r*2,dx:c,dz:s,width:kind==='ping'?.76:.875,grade:0}
  })
  for(const tile of campus())addCampusSolids(tile,([ring],base,top)=>{
    for(const seat of seats) {
      if(seat.a.y+1<base||seat.a.y>top)continue
      const points=[]
      for(let j=0;j<ring.length;j+=2)points.push([ring[j]/10,seat.a.y,ring[j+1]/10])
      assert.ok(!prism(points,seat,.05,-1,1),'table at '+[seat.a.x,seat.a.z])
    }
  })
})
