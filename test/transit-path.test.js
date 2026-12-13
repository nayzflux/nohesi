import test from 'node:test'
import assert from 'node:assert/strict'
import { lineIndex, matchLine } from '../scripts/tcl-lines.mjs'
import { positions } from '../scripts/tcl.mjs'
import { movement, vehiclePose } from '../src/transit-path.js'
import { transitNear, updateTransit } from '../src/transit.js'

const feature=(id,sens,coords)=>({
  properties:{ligne:'C9',code_trace:id,sens},
  geometry:{type:'MultiLineString',coordinates:[coords.map(([x,z])=>[4.83365+x/77800,45.7578-z/111140])]}
})
const start={x:850,z:-255,line:'C9',id:'A',dir:-1,bearing:270,tram:false}
const end={...start,x:910,z:-315,bearing:90}
const curve=[[910,-370],[910,-255],[800,-255]]
const index=lineIndex([feature('out','Aller',curve),feature('back','Retour',curve)])

test('A duplicated SIRI reference uses the latest direction and timestamp, regardless of record order',()=>{
  const now=Date.now()
  const fix=(age,direction)=>({RecordedAtTime:new Date(now-age).toISOString(),
    MonitoredVehicleJourney:{VehicleRef:'A',LineRef:'ActIV:Line::C9:SYTRAL',
      VehicleLocation:{Latitude:45.7578,Longitude:4.83365},DirectionRef:{value:direction}}})
  const VehicleActivity=[fix(0,'inbound'),fix(16000,'outbound')]
  const {vehicles}=positions({Siri:{ServiceDelivery:{VehicleMonitoringDelivery:{VehicleActivity}}}})
  assert.equal(vehicles.length,1)
  assert.equal(vehicles[0].dir,-1)
  assert.equal(vehicles[0].recorded,now)
})

test('Successive fixes recover the order of a reversed return geometry despite stale bearings',()=>{
  const trace=matchLine(index,end,start)
  assert.equal(trace.id,'back')
  assert.equal(trace.sign,-1)
  const motion=movement({...end,trace,fromX:start.x,fromZ:start.z},p=>({...p,y:160}))
  assert.equal(motion.length,120)
  const elbow=vehiclePose(motion,.5)
  assert.ok(elbow.x>907&&elbow.z>-258)
  assert.ok(Math.cos(elbow.yaw-Math.PI/4)>.99)
  let a=vehiclePose(motion,0)
  for(let i=1;i<=180;i++){
    const b=vehiclePose(motion,i/180)
    assert.ok((b.x-a.x)*Math.sin(b.yaw)-(b.z-a.z)*Math.cos(b.yaw)>0)
    assert.ok(Math.cos(a.yaw-b.yaw)>.96)
    a=b
  }
  assert.equal(a.speed,0)
  assert.ok(Math.abs(a.yaw)<.01)
})

test('A fast tram keeps moving over a 51 second report gap and a kilometre of rail',()=>{
  const routes=lineIndex([feature('long','Retour',[[850,-255],[1960,-255]])])
  const first={...start,tram:true,recorded:1000}
  const last={...first,x:1850,recorded:52000}
  const trace=matchLine(routes,last,first)
  try{
    updateTransit([first],0)
    updateTransit([{...last,trace}],51000)
    const pos={x:1650,z:-255}
    const [head]=transitNear(pos,0,180,91000)
    assert.ok(head.x>1625&&head.x<1645)
    assert.ok(Math.sin(head.yaw)>.98)
    assert.ok(head.speed>19&&head.speed<20)
  }finally{updateTransit([])}
})

for(const tram of [false,true])test((tram?'Tram':'Bus')+' follows the official bend and repeated reports do not reset motion',()=>{
  const trace=matchLine(index,end,start)
  const v={...end,tram,trace,recorded:31000}
  try{
    updateTransit([{...start,tram,recorded:1000}],0)
    updateTransit([v],30000)
    const near=now=>transitNear(start,0,180,now)
    const units=near(45000)
    assert.equal(units.length,tram?3:1)
    assert.ok(units[0].x>900 && units[0].z>-268)
    assert.ok(units[0].speed===4)
    if(tram)assert.ok(Math.cos(units[0].yaw-units[2].yaw)<.95)
    updateTransit([v],45000)
    assert.deepEqual(near(45000),units)
    const head=near(55000)[0]
    assert.ok(Math.cos(head.yaw)>.9 && head.z<units[0].z-28)
    const stopped=near(60000)
    assert.equal(stopped[0].speed,0)
    updateTransit([{...v,bearing:180,recorded:61000}],60000)
    assert.deepEqual(near(62000),stopped)
  }finally{updateTransit([])}
})
