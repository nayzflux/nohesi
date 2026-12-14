import test from 'node:test'
import assert from 'node:assert/strict'
import { gzipSync } from 'node:zlib'
import { readFileSync } from 'node:fs'
import { fittingPoint, fittingPoints, drawFitting, fittingPanels } from '../src/fittings.js'
import { points, panels } from '../src/map/fittings.js'
import city from '../src/map/tiles.js'
import { unpack, size, tileId } from '../src/lyon.js'
import { fixtureContact } from '../src/impacts.js'
import { volume,obstructs } from '../src/clearance.js'
import { fixtures } from '../src/placement.js'
import { nearest, walkWidth, width } from '../src/road.js'
import { enclosures,enclosureContact } from '../src/enclosures.js'
import { terrain,walkHeight,streetBorders } from '../src/terrain.js'
import { resolveDamage } from '../scripts/damage.mjs'
import squares from '../src/map/squares.js'

test('A squeezed median gets a safe post on the same one-way carriageway, including after street bake',()=>{
  for(const [x,z] of [[6158.4,5923.8],[6091.6,5850.9],[6487.6,6192.9]]){
    const t=terrain(x,z),axis=nearest(x,z,-1,18)
    assert.ok(axis.segment.one && axis.offset<0 && axis.distance<width(axis.s))
    for(const baked of [false,true]){
      if(baked)streetBorders(t)
      const a=fixtures(t).find(f=>f.id==='bus_stop:'+Math.round(x*10)+','+Math.round(z*10))
      assert.ok(a?.compact)
      // A narrower service lane can be closer to the same pavement.
      const p=nearest(a.x,a.z,-1,18,axis.segment.id)
      assert.ok(Math.cos(p.yaw-a.yaw)>.99 && a.side===1)
      assert.ok(p.offset>width(p.s))
      assert.ok(p.offset-width(p.s)<walkWidth(p.segment,1,(p.s-p.segment.s)/p.segment.len))
      assert.ok(!obstructs(volume(a.x,a.y+1.505,a.z,.26,3.01,.81,a.yaw),.16,-.32,4.2))
      assert.ok(Math.hypot(a.x-x,a.z-z)<8.5)
      assert.ok(fixtureContact({x:a.x,y:a.y,z:a.z,yaw:a.yaw},a))
    }
  }
})

function tileFor(key) {
  const x=Math.round(key/1000)
  return terrain(x*size,(key-x*1000)*size)
}

test('A measured shelter refines its existing stop across the tile seam without changing IDs',()=>{
  let found
  for(const [key,data] of Object.entries(points)){
    const row=unpack(data).find(([kind,,,x,z,,,,name])=>kind>=1&&kind<=2&&!name&&tileId(x/100,z/100)!==+key)
    if(row){found=[key,row];break}
  }
  assert.ok(found)
  const [key,[,x,z,a,b]]=found
  const stop=['bus_stop',x,z,'École'], pole=['street_lamp',20,31,'',null,null,[2.14,3.04]]
  const updated=fittingPoints(key,[stop,pole])
  assert.equal(updated[1],pole)
  assert.deepEqual(updated[0].slice(0,4),stop)
  assert.deepEqual(updated[0][7].profile.slice(3),[a/100,b/100])
  assert.equal(stop.length,4)
  assert.equal(updated.filter(([k,u,v])=>k==='bus_stop'&&u===x&&v===z).length,1)
})

test('Stop IDs rounded onto a tile boundary remain attached to their unrounded owner',()=>{
  let samples=0
  for(const [key,data] of Object.entries(points)){
    const seam=unpack(data).filter(([code,x,z,,,,,,name])=>
      code<=2&&!name&&(x%(size*10)===0||z%(size*10)===0))
    if(!seam.length)continue
    const before=unpack(city[key])[5]
    const after=fittingPoints(key,before)
    for(const [code,x,z] of seam){
      const i=before.findIndex(([k,u,v])=>k==='bus_stop'&&x===u&&z===v)
      assert.ok(i>=0)
      assert.equal(after[i][5],code?1:0)
      if(code)assert.equal(after[i][7].fitting,code)
      samples++
    }
  }
  assert.ok(samples>0)
})

test('All fixtures fit their oriented envelopes and the nozzle is never solid',()=>{
  const counts={},ids=new Set()
  const [ax,az,dx,dz]=squares.axis
  for(const [key,packed] of Object.entries(points))for(const row of unpack(packed)){
    const point=fittingPoint(row)
    const [kind,X,Z]=point
    const id=kind+':'+X+','+Z
    assert.ok(!ids.has(id),id)
    ids.add(id)
    counts[row[0]]=(counts[row[0]]||0)+1
    if(!row[0]){
      assert.equal(point[5],0)
      continue
    }
    const {profile:[w,h,d,x,z],shape}=point[7]
    assert.ok(Math.max(w,h,d)<4.5&&Math.min(w,h,d)>.09)
    assert.ok(shape[0]<=w/2&&shape[1]<=d/2&&shape[2]<=h)
    const anchor={x,z,y:170,yaw:.79,kind,point}
    const car={x,z,y:170,yaw:.23}
    const hit=fixtureContact(car,anchor)
    if(row[0]===8){
      assert.ok(!hit)
      for(let j=0;j<15;j++)assert.ok(Math.hypot(x-ax-j*dx,z-az-j*dz)>2.79)
    }else{
      assert.ok(hit)
      assert.equal(Number.isFinite(hit.limit),[11,12].includes(row[0]))
    }
    let parts=0
    const kit={add(u,y,v,a,b,c,color,type,pitch,roll,turn){
      assert.ok(Math.min(a,b,c)>0)
      const box=volume(u,y,v,a,b,c,turn,pitch,roll)
      assert.ok(y+box.rise<=h+.001)
      for(const [p,,q] of box.corners)assert.ok(Math.abs(p)<=w/2+.001&&Math.abs(q)<=d/2+.001,JSON.stringify(row))
      parts++
    },pane(){},label(){},show(){}}
    assert.ok(drawFitting(kit,anchor,'Arrêt',13))
    assert.ok(parts>=3)
  }
  for(const code of [0,1,2,3,4,5,6,7,8,9,10,11,12])assert.ok(counts[code]>0)
  assert.ok(counts[11]>5000&&counts[1]+counts[2]>950)
  assert.ok(gzipSync(readFileSync(new URL('../src/map/fittings.js',import.meta.url))).length<500000)
})

test('Placed fittings, multiplayer hits and visible geometry share the same position',()=>{
  let solid=0,broken=0,posts=0,shelters=0
  for(const key of [0,-1000,1000,1001,1999,-1001,-1003,2000,3000,3001]){
    const tile=tileFor(key)
    streetBorders(tile)
    const list=fixtures(tile)
    for(const a of list){
      if(a.kind==='bus_stop'&&a.compact)posts++
      const code=a.point[7]?.fitting
      if(!code)continue
      const {x,y,z,yaw}=a
      const [w,h,d,u,v]=a.point[7].profile
      if(code<=2)shelters++
      else assert.ok(Math.hypot(x-u,z-v)<.01)
      assert.ok(!obstructs(volume(x,y+h/2,z,w,h,d,yaw),.15,-.31,4.19))
      if(code===8)continue
      const hit=fixtureContact({x,y,z,yaw},a)
      assert.ok(hit)
      if(Number.isFinite(hit.limit)){
        if(!broken)assert.equal(resolveDamage(a.id,tile.key,a).id,a.id)
        broken++
      }else solid++
    }
  }
  assert.ok(solid&&broken&&posts&&shelters,JSON.stringify({solid,broken,posts,shelters}))
})

test('Measured hedge and fence spans are unique, public, grounded and collidable',()=>{
  const seen=new Set(),styles=new Set()
  for(const [key,packed] of Object.entries(panels)){
    const rows=unpack(packed)
    for(const [style,x,z,u,v,h] of rows){
      const id=[[x,z],[u,v]].sort().join()
      assert.ok(!seen.has(id))
      seen.add(id)
      assert.ok(h>=7&&h<=28)
      assert.equal(tileId((x+u)/20,(z+v)/20),+key)
    }
    if(styles.size>=2)continue
    for(const w of fittingPanels(key,walkHeight)){
      const {p,r,dx,dz,len,height,radius}=w
      if(styles.has(w.style))continue
      styles.add(w.style)
      assert.ok(enclosures(tileFor(key)).some(a=>a.fitting&&a.p[0]===p[0]&&a.p[2]===p[2]))
      const x=(p[0]+r[0])/2,z=(p[2]+r[2])/2,y=(p[1]+r[1])/2,yaw=Math.atan2(dx,-dz)
      assert.ok(enclosureContact({x,y,z,yaw},w))
      assert.equal(enclosureContact({x,y:y-5,z,yaw},w),undefined)
      assert.ok(!obstructs(volume(x,y+height/2,z,2*radius,height,len,yaw),.16,-.32,6.1))
    }
  }
  assert.deepEqual(styles,new Set([4,7]))
  assert.ok(seen.size>5000)
})
