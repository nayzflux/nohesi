import test from 'node:test'
import assert from 'node:assert/strict'
import { terrain } from '../src/terrain.js'
import { prism, volume, obstructs, roadCandidates } from '../src/clearance.js'
import { buildings, footprints, inBuilding } from '../src/placement.js'
import { pathProfiles } from '../src/path-profiles.js'
import { stationMask, stationParts, stationFootprint, railwayStations,
  addStationSolids } from '../src/railway-stations.js'

const sites=[terrain(-650,1030),terrain(2030,-310),terrain(2030,-200),terrain(-526,-914)]

test('Only station components are hidden, survey and neighbourhood triangle IDs remain valid',()=>{
  const removed=[]
  for(const tile of sites){
    for(const [id,[,xyz,indices]] of buildings(tile).entries()){
      const mask=stationMask(tile,id,xyz,indices)
      const parts=stationParts(tile,id,xyz,indices)
      if(!mask){assert.equal(parts,indices);continue}
      const count=mask.reduce((sum,n)=>sum+n,0)
      assert.equal(indices.length-parts.length,count*3)
      removed.push([tile.key,id,count])
      const vertices=new Set(parts)
      for(let i=0;i<indices.length;i++)if(mask[Math.floor(i/3)])
        assert.ok(!vertices.has(indices[i]),'Cut through a connected component')
      assert.equal(stationMask(tile,id,xyz.slice(),indices),null)
    }
  }
  assert.deepEqual(removed,[[-2996,4,222],[-2996,5,509],[7998,0,220],
    [7998,1,320],[7998,2,64],[7998,3,246]])
  assert.deepEqual(sites.map(t=>footprints(t).filter(f=>stationFootprint(t,f[3])).length),[0,1,1,0])
})

function area(a,b,c) {
  const [x,y,z]=b.map((v,i)=>v-a[i]),[u,v,w]=c.map((v,i)=>v-a[i])
  return Math.hypot(y*w-z*v,z*u-x*w,x*v-y*u)*.5
}

for(const tile of sites) {
  test('Station '+tile.key+' keeps both LODs, props and collisions out of road space',()=>{
    const peaks=[]
    for(const far of [false,true]){
      let peak=0,triangles=0,props=0
      railwayStations(tile,{
        face(a,b,c,d,ink,material,u,v,uv){
          const pts=d?[a,b,c,d]:[a,b,c]
          assert.ok(pts.flat().every(Number.isFinite)&&Number.isInteger(ink))
          assert.ok(area(a,b,c)>1e-6&&(!d||area(a,c,d)>1e-6))
          if(far)assert.equal(material,undefined)
          if(uv)assert.ok(uv.every((t,i)=>t>=0&&t<=(i%2?v:u)))
          peak=Math.max(peak,...pts.map(p=>p[1]))
          triangles+=pts.length-2
          for(const q of roadCandidates(pts,.28,-.38,6.05))
            assert.ok(!prism(pts,q,.28,-.38,q.tunnel?6.05:4.15),q.name)
        },
        prop(x,y,z,w,h,d,ink,yaw,shape,pitch,roll){
          assert.ok([x,y,z,w,h,d,yaw,pitch,roll].every(Number.isFinite))
          assert.ok(Math.min(w,h,d)>0&&Number.isInteger(ink))
          assert.ok(!obstructs(volume(x,y,z,w,h,d,yaw,pitch,roll),.28,-.38,4.15))
          props++
        }
      },far)
      assert.ok(triangles>=20 && triangles< (far?600:1800))
      assert.ok(far?props===0:props>50&&props<1500)
      peaks.push(peak)
    }
    assert.ok(peaks[0]>170&&Math.abs(peaks[0]-peaks[1])<.1)
    let solids=0
    addStationSolids(tile,([ring],low,high)=>{
      assert.ok(low<high)
      const pts=[]
      for(let i=0;i<ring.length;i+=2)pts.push([ring[i]/10,low,ring[i+1]/10])
      assert.ok(area(...pts)>1e-6)
      for(const q of roadCandidates(pts,.28,-.38-(high-low),4.15))
        assert.ok(!prism(pts,q,.28,-.38-(high-low),4.15),q.name)
      solids++
    })
    assert.ok(solids>1)
  })
}

test('A stale station footprint keeps its original CityGML neighbours and emits no replacement',()=>{
  const tile={key:7998,buildings:[]}
  const [,xyz,indices]=buildings(tile)[0]
  assert.equal(stationMask(tile,0,xyz,indices),null)
  assert.equal(stationParts(tile,0,xyz,indices),indices)
  railwayStations(tile,{face:assert.fail,prop:assert.fail})
  addStationSolids(tile,assert.fail)
})

test('Saint-Paul keeps the terminus building, shelter, two island platforms and their solids',()=>{
  const tile=sites[3]
  const [,xyz,indices]=buildings(tile)[42]
  assert.equal(stationParts(tile,42,xyz,indices),indices)
  let dial=0,ridge=0,platforms=0
  railwayStations(tile,{
    prop(){},
    face(a,b,c,d,ink,mat){
      const points=[a,b,c,d].filter(Boolean)
      if(mat?.alphaTest&&points[0][1]>192.8&&points[2][1]>195){
        const [x,y,z]=points[0].map((v,i)=>(v+points[2][i])*.5)
        assert.ok(Math.hypot(x+508.58,y-193.99,z+912.8)<.09)
        dial++
      }
      if(d&&c[1]===179.58&&d[1]===179.58)ridge+=Math.hypot(c[0]-d[0],c[2]-d[2])*.5
      if(d&&points.every(p=>p[1]===175.18))platforms+=area(a,b,c)+area(a,c,d)
    }
  })
  assert.equal(dial,1)
  assert.ok(ridge>95&&ridge<99)
  assert.ok(platforms>1000&&platforms<1350)
  const probe=(x,z)=>{
    const theta=42.1*Math.PI/180,c=Math.cos(theta),s=Math.sin(theta)
    return inBuilding(-523.78+c*x-s*z,-925.43+s*x+c*z,175.3,.15,1.3)
  }
  assert.equal(probe(-48,20.13),true,'Missing canopy upright')
  assert.equal(probe(-48,21.32),false,'The platform aisle should remain passable')
})

test('All 27 mapped tracks clear the collision mesh, platform edges and truss supports',()=>{
  for(const [x,z,deg,span,count,first,last,y] of [
    [-716.5,1006.7,30.75,103,11,0,206,173.7],[2008,-310,2.45,0,12,-112,172,173],
    [-523.78,-925.43,42.1,-40,4,-140,-10,174.55]
  ]){
    const props=[],edges=[]
    const tiles=count===11?[sites[0]]:count===4?[sites[3]]:sites.slice(1,3)
    for(const tile of tiles)railwayStations(tile,{
      face(a,b,c,d){
        // The curved Saint-Paul platforms use quads instead of box props.
        if(count===4&&d&&[a,b,c,d].every(p=>p[1]===175.18))
          edges.push([a,d],[b,c])
      },
      prop(X,Y,Z,w,h,d,ink,yaw,shape,pitch,roll){
        const {rise}=volume(X,Y,Z,w,h,d,yaw,pitch,roll)
        if(Y-rise>y+3.2||Y+rise<y) return
        props.push({X,Z,c:Math.cos(yaw),s:Math.sin(yaw),w:w/2,d:d/2})
      }
    })
    const c=Math.cos(deg*Math.PI/180),s=Math.sin(deg*Math.PI/180)
    const local=(X,Z)=>{
      const u=(X/10-x)*c+(Z/10-z)*s,v=(Z/10-z)*c-(X/10-x)*s
      return count===12?[v,u]:[u,v]
    }
    let tracks=0
    for(let i=-2;i<=2;i++)for(let j=-2;j<=2;j++){
      for(const [kind,,,p] of pathProfiles(terrain(x+i*240,z+j*240))){
        if(kind!=='rail')continue
        for(let n=2;n<p.length;n+=2){
          const [a,u]=local(p[n-2],p[n-1]),[b,v]=local(p[n],p[n+1])
          if(a===b)continue
          const begin=Math.max(first,Math.ceil(Math.min(a,b)*2)/2)
          const end=Math.min(last,Math.max(a,b))
          for(let t=begin;t<end;t+=.5){
            const side=u+(v-u)*(t-a)/(b-a)
            if(count===12?side<1||side>108:side< -14||side>53)continue
            if(t===span)tracks++
            const [along,across]=count===12?[side,t]:[t,side]
            const X=x+along*c-across*s,Z=z+along*s+across*c
            if(!(t%2))assert.equal(inBuilding(X,Z,y,1.3,2.2),false,'Invisible rail collision')
            for(const [[ax,,az],[bx,,bz]] of edges){
              const dx=bx-ax,dz=bz-az
              const f=Math.max(0,Math.min(1,((X-ax)*dx+(Z-az)*dz)/(dx*dx+dz*dz)))
              assert.ok(Math.hypot(X-ax-f*dx,Z-az-f*dz)>1.3,'Platform edge too close to rail')
            }
            for(const q of props){
              const dx=X-q.X,dz=Z-q.Z
              const a=Math.max(0,Math.abs(dx*q.c+dz*q.s)-q.w)
              const b=Math.max(0,Math.abs(dz*q.c-dx*q.s)-q.d)
              assert.ok(a*a+b*b>1.3**2)
            }
          }
        }
      }
    }
    assert.equal(tracks,count)
  }
})
