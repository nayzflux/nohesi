import test from 'node:test'
import assert from 'node:assert/strict'
import { axis, departureFrom, destinations, length, road, segmentAt, zone } from '../src/road.js'
import { guide, itinerary, follow } from '../src/gps.js'

test('All 27 map pins are reachable from the default departure without reversing on a one-way street', () => {
  const {s,reverse}=departureFrom('')
  const car=road(s)
  const game={location:{s,yaw:car.yaw},car:{...car,yaw:car.yaw+(reverse?Math.PI:0)}}
  for (const target of destinations) {
    const route=itinerary(game,target)
    assert.ok(route,target.label)
    assert.ok(Number.isFinite(route.duration) && route.points.length)
    const p=road(target.s)
    if(route.shifted) {
      assert.equal(zone(target.s),zone(route.to))
      assert.ok(Math.hypot(p.x-route.x,p.z-route.z)<22)
      assert.ok(Math.abs(route.y-p.y)<1.65)
    } else assert.equal(route.to,target.s)
    let previous
    for(const point of route.points){
      if(previous){
        assert.ok(point.at-previous.at<9,target.label)
        if(axis(point.s)===axis(previous.s) && previous.s>point.s && previous.s-point.s<length/2) {
          // Some IGN roundabouts use an open axis whose terminal node
          // returns to its first coordinate. Progress wraps there too.
          const r=axis(point.s), a=road(r.start), b=road(r.end)
          const circular=previous.s===r.end && Math.hypot(a.x-b.x,a.z-b.z)<.01
          assert.ok(circular || !segmentAt((point.s+previous.s)/2).one,'Wrong way on '+zone(point.s))
        }
      }
      previous=point
    }
  }
})

test('Guidance follows the loop through its seam without an extra lap',()=>{
  const route=guide(length-12,1,16)
  assert.ok(Math.abs(route.total-28)<1)
  assert.ok(Math.abs(route.points.at(-1).s-16)<.001)
})

test('A destination inside a tunnel is not reached from the deck above it',()=>{
  const s=destinations.find(d=>d.label==='Tunnel de Fourvière').s
  const p=road(s)
  const route=guide(s-60,1,s)
  const upper=follow(route,p.x,p.z,p.y+6)
  assert.equal(upper.arrived,false)
  assert.ok(upper.lost)
  assert.ok(follow(route,p.x,p.z,p.y).arrived)
})

test('A short two-way street permits direct guidance behind the vehicle',()=>{
  const {s}=destinations.find(d=>d.label==='Boulevard des Belges')
  assert.equal(segmentAt(s).one,false)
  const route=guide(s+6,1,s)
  assert.ok(route.total<8)
  assert.ok(Math.abs(route.turns[0].turn)>2.35)
})
