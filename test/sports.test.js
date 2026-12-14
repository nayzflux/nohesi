import test from 'node:test'
import assert from 'node:assert/strict'
import { sports, sportsFootprint, addSportsSolids, replacedSportsWall } from '../src/sports.js'
import { decodeSurveyWalls } from '../src/survey-walls.js'
import { gerland, astroballe, velodrome, lapRadius, straight, sportsPoints, paintSports, sportsResolution } from '../src/map/sports.js'
import { terrain, landHeight } from '../src/terrain.js'
import { footprints, inBuilding } from '../src/placement.js'
import { prism, volume, obstructs, roadCandidates } from '../src/clearance.js'
import { tileId } from '../src/lyon.js'
import { groundAt, blockAt } from '../src/ground.js'
import { trackHeight } from '../src/sports-ground.js'

const owners=[-985,-984,22996,6988]
const tile=key=>terrain(Math.round(key/1000)*240,(key-Math.round(key/1000)*1000)*240)
const point=({yaw,x,z},u,v)=>[x+Math.cos(yaw)*u-Math.sin(yaw)*v,z+Math.sin(yaw)*u+Math.cos(yaw)*v]

test('Night glazing is confined to the Gerland lounges and entrance panes, and to Astroballe glass',()=>{
  const panes=(key,site,far=false)=>{
    const c=Math.cos(site.yaw),s=Math.sin(site.yaw),rows=[]
    sports({key},{prop(){},face(a,b,d,e,tint,material){
      const kind=material?.userData.glazing
      if(!kind)return
      assert.ok(e&&a[1]===b[1]&&d[1]===e[1]&&a[1]<d[1],'vertical glazing only')
      const x=(a[0]+b[0])/2-site.x,z=(a[2]+b[2])/2-site.z
      rows.push({u:c*x+s*z,v:c*z-s*x,lo:a[1],hi:d[1],kind})
    }},far)
    return rows
  }
  const lounges=panes(-985,gerland)
  assert.equal(lounges.length,216)
  for(const {u,v,lo,hi,kind} of lounges){
    assert.equal(kind,'hall')
    assert.ok(Math.abs(u)>66.8&&Math.abs(u)<74.2&&Math.abs(v)<60)
    assert.ok((lo>=172.68&&hi<=176.63)||(lo>=169&&hi<=171.88))
  }
  const arena=panes(22996,astroballe)
  assert.equal(arena.filter(p=>p.kind==='office').length,28)
  assert.equal(arena.filter(p=>p.kind==='hall').length,144)
  assert.ok(!arena.some(({u,v,lo})=>u>28&&Math.abs(v-.2)<2.36&&lo<185),'rolling shutter stays opaque')
  assert.deepEqual(panes(-984,gerland),[])
  assert.deepEqual(panes(6988,velodrome),[])
  for(const key of owners)assert.deepEqual(panes(key,gerland,true),[])
})

test('Sports buildings retire only their source footprints, including the small western annexe at Astroballe',()=>{
  for(const [key,n] of [[-985,7],[-984,3],[22995,1],[22996,3],[6988,0]]){
    const t=tile(key)
    assert.equal(t.key,key)
    assert.equal(footprints(t).filter(([,,,rings])=>sportsFootprint(t,rings)).length,n)
  }
  assert.ok(!sportsFootprint({key:-985},[[101,0,109,0,124,5]]))
})

test('Sports geometry stays outside the road clearance, including the Bonnevay cantilever',()=>{
  for(const key of owners){
    const t=tile(key)
    let triangles=0,top=-Infinity
    const check=values=>assert.ok(values.every(Number.isFinite))
    const batch={
      face(a,b,c,d,ink){
        const q=d?[a,b,c,d]:[a,b,c]
        check([...q.flat(),ink])
        for(const lane of roadCandidates(q,.3,-.4,4.2))assert.ok(!prism(q,lane,.3,-.4,4.2),'road under '+[key,...a])
        top=Math.max(top,...q.map(p=>p[1]))
        triangles+=d?2:1
      },
      prop(x,y,z,w,h,d,ink,yaw,shape,pitch,roll){
        check([x,y,z,w,h,d,ink,yaw,pitch,roll])
        assert.ok(Math.min(w,h,d)>0)
        assert.ok(!obstructs(volume(x,y,z,w,h,d,yaw,pitch,roll),.3,-.4,4.2),'road at '+[x,z])
        triangles+=shape==='box'?12:48
      }
    }
    sports(t,batch)
    assert.ok(triangles>=1000&&triangles<35000)
    triangles=0
    sports(t,{face:batch.face},true)
    assert.ok(triangles>=40&&triangles<1850)
    // Measure the shell vertices. The thin tension frames and flags are
    // separate instances above the 190.3 m crown of the fabric roof.
    const target=new Map([[-985,205],[-984,190.3],[22996,196.4],[6988,190]])
    assert.ok(Math.abs(top-target.get(key))<.8,'unexpected crest at '+key+' '+top)
    let solids=0
    addSportsSolids(t,([ring],base,high)=>{
      check([...ring,base,high])
      assert.ok(high>base&&ring.length>=6)
      solids++
      for(let j=0;j<ring.length;j+=2){
        const x=ring[j]/10,z=ring[j+1]/10
        assert.ok(x>=t.x0-100&&x<t.x0+340&&z>=t.z0-100&&z<t.z0+340,'outside collision search halo')
      }
    })
    assert.ok(solids>=10&&solids<225)
  }
})

test('Passages and playing surfaces remain clear while the stands, pillars, arena and track edge collide',()=>{
  function check(site,u,v,expected) {
    const [x,z]=point(site,u,v),h=landHeight(x,z)
    assert.equal(!!inBuilding(x,z,h,.22,1.9),expected,[x,z,h,u,v].join(','))
  }
  check(gerland,0,0,false)
  for(const s of [-1,1]){
    check(gerland,s*55,0,true)
    check(gerland,0,s*86,true)
    check(gerland,s*77.1,60.7,true)
    check(gerland,s*77.1,68.2,false)
    check(gerland,s*77.1,-68.2,false)
    check(velodrome,s*45,0,true)
    check(velodrome,s*36.03-.4,0,true)
    check(velodrome,s*31,0,false)
  }
  check(astroballe,0,0,true)
  for(const v of [-40,0,36,45])check(astroballe,-30,v,false)
})

test('Stadium surface paint is confined to the source tiles. No second track mesh or tree on the infield',()=>{
  const keys=[]
  const ctx=new Proxy({}, {get:()=>()=>{}})
  for(let i=-5;i<24;i++)for(let j=-16;j<=20;j++){
    const x=i*240,z=j*240
    if(!sportsResolution(x,z,240))continue
    paintSports(ctx,x,z,240)
    keys.push(tileId(x,z))
  }
  assert.deepEqual(keys,[-985,-984,6988,6989])
  assert.ok(Math.abs(4*straight+2*Math.PI*lapRadius-333.33)<.001)
  const p=['tree',17349,-27020],q=['wood',17349,-27020]
  const points=[p,q,['street_lamp',17349,-27020]]
  assert.equal(sportsPoints(1234,points),points)
  assert.deepEqual(sportsPoints(6988,points),[p,points[2]])
  for(const k of [6988,6989]){
    const t=tile(k)
    assert.equal(t.points.length,sportsPoints(k,t.points).length)
  }
})

test('Only PCRS risers on the outer velodrome bank yield to its continuous rail',()=>{
  const [x,z]=point(velodrome,22,10)
  assert.ok(!replacedSportsWall({p:[x,167,z],r:[x,167,z+2]}))
  assert.ok(!replacedSportsWall({p:[x+90,168,z],r:[x+90,168,z-12]}))
  let retained=0,replaced=0
  for(const key of [6988,6989]){
    for(const panel of decodeSurveyWalls(key)){
      if(replacedSportsWall(panel))replaced++
      else retained++
    }
  }
  assert.ok(replaced>0&&replaced<30)
  assert.ok(retained>100)
})

test('Cars can cross each Gerland portal at both levels, with no sudden ramp on the service lane',()=>{
  for(const s of [-1,1])for(const d of [-1,1]){
    for(const dv of [-2,0,2]){
      let level=163.3
      for(let u=64;u<=91;u+=.25) {
        const [x,z]=point(gerland,s*u,d*68.2+dv)
        const h=groundAt(x,z,level).y
        assert.ok(h>162.9&&h<163.6)
        if(u>64)assert.ok(Math.abs(level-h)<.025)
        assert.ok(!blockAt(x,z,h,.9,1.3),'service lane '+[x,z,h])
        level=h
      }
    }
    for(const u of [74,79.8])for(let v=58.6;v<=77.9;v+=.25) {
      const [x,z]=point(gerland,s*u,d*v)
      const y=groundAt(x,z,168.84).y
      assert.ok(Math.abs(y-168.9)<.19)
      assert.ok(!blockAt(x,z,y,.7,1.3),'gallery '+[x,z,y])
    }
  }
})

test('The surveyed bank steepens progressively without changing the grade of the infield',()=>{
  const h=(r,a)=>trackHeight(-.4+r*Math.cos(a),.95+straight+r*Math.sin(a))
  assert.ok(Math.abs(trackHeight(31.6,.95)-167.9)<.05)
  assert.ok(h(32,Math.PI/2)-h(30,Math.PI/2)>1.75)
  assert.ok(h(32,.1)-h(30,.1)<.86)
  for(const a of [0,.5,1,1.5]){
    const [x,z]=point(velodrome,-.4+31*Math.cos(a),.95+straight+31*Math.sin(a))
    assert.ok(Math.abs(landHeight(x,z)-h(31,a))<.32)
  }
})
