import test from 'node:test'
import assert from 'node:assert/strict'
import { tracks, course } from '../src/tracks.js'
import { crosses } from '../src/race.js'
import { follow } from '../src/gps.js'
import { crossing, road, width, segmentAt, zone } from '../src/road.js'
import { surfaceY } from '../src/surface.js'

test('Race catalogue covers the river banks, a climb, a tunnel and closed circuits',()=>{
  assert.equal(new Set(tracks.map(track=>track.id)).size,tracks.length)
  assert.ok(tracks.filter(track=>track.loop).length>=2)
  assert.ok(tracks.filter(track=>!track.loop).length>=4)
  const route=id=>course(tracks.find(track=>track.id===id)).route
  const quays=route('deux-ponts')
  assert.ok(quays.points.some(p=>zone(p.s)==='Pont Lafayette'))
  assert.ok(quays.points.some(p=>zone(p.s)==="Pont de l'Université"))
  assert.ok(route('saone').points.some(p=>zone(p.s)==='Quai Romain Rolland'))
  assert.ok(route('traversee').points.some(p=>segmentAt(p.s).tunnel))
  const climb=route('fourviere')
  assert.ok(climb.y-climb.points[0].y>35)
})

for (const track of tracks) {
  test(track.label+' — directed gates remain on the actual road, including ramps',()=>{
    const {route,gates}=course(track)
    assert.ok(route.total>1000)
    const start=road(track.start.s)
    const first=route.points[0]
    assert.ok(Math.cos(first.yaw-start.yaw-(track.start.reverse?Math.PI:0))>.9)
    assert.equal(route.label,track.label)
    assert.equal(gates.at(-1).s,route.to)
    assert.ok(Math.abs(gates.at(-1).distance-route.total)<.001)
    if(track.loop)assert.equal(route.to,track.start.s)
    let previous=0
    for(const gate of gates) {
      const q=segmentAt(gate.s)
      const p=road(gate.s)
      assert.ok(gate.distance-previous>50 && gate.distance-previous<145)
      assert.equal(gate.width,width(gate.s))
      assert.ok(gate.width>1.5)
      assert.ok(!gate.reverse || !q.one)
      assert.ok(!q.private)
      assert.equal(gate.x,p.x)
      assert.equal(gate.z,p.z)
      assert.equal(gate.y,surfaceY(q,p.x,p.z))
      assert.ok(!crossing(p.x,p.z,gate.s,1),gate.s+' in crossing')
      previous=gate.distance
    }
    // Replay the full GPS, not just the finish: a parallel ramp or the
    // starting line on a lap must not move the cursor ahead of the driver.
    let index=0,passed=0,previousPoint=first
    for(const p of route.points){
      if(passed<gates.length && crosses(gates[passed],previousPoint,p))passed++
      previousPoint=p
      const nav=follow(route,p.x,p.z,p.y)
      assert.ok(!nav.lost && Math.abs(route.total-nav.remaining-p.at)<.01)
      if(Math.abs(gates[index]?.distance-p.at)<.001){
        const gate=gates[index++]
        assert.ok(Math.cos(gate.yaw-p.yaw)>.8)
        assert.ok(Math.hypot(gate.x-p.x,gate.z-p.z)<gate.width)
      }
    }
    assert.equal(index,gates.length)
    assert.equal(passed,gates.length)
    assert.equal(course(track).route.index,0)
  })
}
