import assert from 'node:assert/strict'
import test from 'node:test'
import { collide, tunnelReach } from '../src/collisions.js'
import { createCar, playerHalfLength, playerHalfWidth } from '../src/physics.js'
import { locate, network, road, segmentAt } from '../src/road.js'
import { structure } from '../src/structures.js'

const jayr = network.flatMap(r => r.segments.filter(q => q.tunnel && q.name==='Quai Jayr'))

function driver(pose,s) {
  const car = Object.assign(createCar(),pose)
  return {car, location:locate(car,s), traffic:[], broken:new Map()}
}

test('Quai Jayr: deep nose, glancing and rear contacts resolve against both rendered walls', () => {
  const q = jayr.find(q => q.len>5)
  let count = 0
  structure(q, {
    face(a,b,c,d,colour) {
      if (colour!==0x7d7771 || !d) return
      count++
      const x=(a[0]+b[0])/2, y=(a[1]+b[1])/2+.42, z=(a[2]+b[2])/2
      const yaw=Math.atan2(b[0]-a[0],a[2]-b[2])
      const side=Math.sign((x-q.a.x)*-q.dz + (z-q.a.z)*q.dx)
      const nx=Math.cos(yaw)*side, nz=Math.sin(yaw)*side
      const roof={x:x-2*nx,y,z:z-2*nz}
      const behind={x:x+4*nx,z:z+4*nz}
      const reach=tunnelReach(roof,behind)
      assert.ok(reach>.2 && reach<.3)
      assert.equal(tunnelReach({...roof,y:y+9},behind),1)
      for (const [turn,speed,lateral] of [[Math.PI/2,65,0],[-Math.PI/2,-20,0],[0,40,5]]) {
        const pose={x:x-.61*nx, y, z:z-.61*nz, yaw:yaw+side*turn, speed, lateral:side*lateral}
        const g=driver(pose,q.s+q.len/2)
        const hit=collide(g)
        assert.ok(hit?.wall && hit.severity>1)
        const clearance=(x-g.car.x)*nx+(z-g.car.z)*nz
        assert.ok(clearance >= (turn ? playerHalfLength : playerHalfWidth)-.001)
        assert.equal(g.broken.size,0)
        if (!turn) assert.ok(g.car.speed>35)
        const above=driver({...pose,y:y+9},q.s+q.len/2)
        assert.equal(collide(above),null)
      }
    },
    prop(){}
  })
  assert.equal(count,2)
})

test('Quai Jayr: real entrance pillars hold even before entering the tunnel segment', () => {
  const q=jayr[0]
  let count=0
  structure(q,{
    face(){},
    prop(x,y,z,w,h,d,tint,yaw) {
      if (h<2 || w<.5 || d<.5) return
      count++
      const g=driver({x:x-2.1*q.dx,z:z-2.1*q.dz,y:q.a.y,yaw,speed:48},q.s-2)
      assert.equal(segmentAt(g.location.s).tunnel,false)
      assert.ok(collide(g)?.wall)
      assert.ok((x-g.car.x)*q.dx+(z-g.car.z)*q.dz >= playerHalfLength+d/2-.001)
      assert.equal(g.broken.size,0)
    }
  })
  assert.equal(count,2)
})

test('Bores and clipped openings stay clear at the start, midpoint and end of every tunnel segment', () => {
  let count=0
  for (const r of network) for (const q of r.segments) {
    if (!q.tunnel) continue
    for (const k of [0,.5,.998]) {
      const s=q.s+q.len*k
      const g=driver(road(s),s)
      if (k===.998) g.car.yaw+=Math.PI
      assert.equal(collide(g),null,q.name+' at '+s)
      count++
    }
  }
  assert.ok(count>10000)
})
