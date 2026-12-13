import test from 'node:test'
import assert from 'node:assert/strict'
import { crosses, raceTime, standings } from '../src/race.js'
import { tracks, course } from '../src/tracks.js'

test('Une porte est orientée et respecte le niveau, la largeur et les sauts',()=>{
  const g={x:1,y:165,z:0,yaw:Math.PI/2,width:3}
  const a={x:-3,y:165,z:2}, b={...a,x:2}
  assert.ok(crosses(g,a,b))
  assert.ok(!crosses(g,b,a))
  assert.ok(!crosses(g,{...a,y:161},{...b,y:161}))
  assert.ok(!crosses(g,{...a,z:4},{...b,z:4}))
  assert.ok(!crosses(g,a,{...b,x:80}))
  assert.equal(raceTime(123456),'02:03,45')
})

test('Le tracé jouable franchit toutes les portes dans le bon sens',()=>{
  for (const track of tracks) {
    const {route,gates}=course(track)
    let i=0, a=route.points[0]
    for(const b of route.points.slice(1)) {
      if(gates[i] && crosses(gates[i],a,b)) i++
      a=b
    }
    const last=gates.at(-1)
    if(i===gates.length-1 && crosses(last,a,{...last,x:last.x+Math.sin(last.yaw)*3,z:last.z-Math.cos(last.yaw)*3}))i++
    assert.equal(i,gates.length,track.label+' porte '+(i+1))
  }
})

test('Les pilotes à la même porte partagent leur rang avant arrivée',()=>{
  const players=[{finishMs:2500}, ...[5,5,4].map(gate=>({finishMs:null,pose:{gate}}))]
  assert.deepEqual(standings({players}).map(p=>p.rank),[1,2,2,4])
})
