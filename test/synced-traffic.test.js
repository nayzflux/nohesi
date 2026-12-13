import test from 'node:test'
import assert from 'node:assert/strict'
import { trafficFrame } from '../scripts/traffic.mjs'
import { advance, createGame, moveTraffic, planTraffic } from '../src/game.js'
import { collide, collideFleet } from '../src/collisions.js'
import { trafficRow, receiveTraffic, sendHits, predictTraffic } from '../src/synced-traffic.js'
import { road, trafficPose, laneOffset } from '../src/road.js'

const pose = s => ({...road(s,laneOffset(s,1,1)),speed:0,lateral:0})
function lobby(...starts) {
  const players = new Map(starts.map((s,id) => [id,{id,last:0,pose:pose(s)}]))
  return {players,createdAt:0,density:1}
}

test('Shared fleet advances only once per tick and covers distant players', () => {
  const room = lobby(300,300,27720)
  const [a,b,c] = room.players.values()
  const first = trafficFrame(room,a,0)
  assert.ok(first.length > 10 && first.length <= 45)
  assert.deepEqual(trafficFrame(room,b,0),first)
  const distant = trafficFrame(room,c,0)
  assert.ok(distant.length > 10 && distant.length <= 45)
  const ids = new Set(first.map(row => row[0]))
  assert.ok(distant.every(row => !ids.has(row[0])))
  const later = trafficFrame(room,b,100)
  assert.deepEqual(trafficFrame(room,a,100),later)
  assert.ok(later.some(row => first.some(old => old[0] === row[0] && old[1] !== row[1])))
  assert.ok(later.every(row => row.every(Number.isFinite)))
  room.density = 0
  assert.deepEqual(trafficFrame(room,a,200),[])
})

test('Very dense rooms send the expanded fleet to both nearby drivers', () => {
  const room = lobby(500, 500)
  room.density = 2
  const [a, b] = room.players.values()
  const frame = trafficFrame(room, a, 0)
  assert.ok(frame.length > 100)
  assert.deepEqual(trafficFrame(room, b, 0), frame)
  assert.ok(frame.every(row => row.every(Number.isFinite)))
})

test('Shared client predicts motion and turn blends, stops on lost sync and never populates locally', () => {
  const game = createGame(0,{},300)
  game.sharedTraffic = game.streaming = true
  const t = {...game.traffic[0],id:7,s:400,speed:20,direction:1,
    blend:.6,bx:100,by:24,bz:-10,byaw:2,bgrade:.03}
  receiveTraffic(game,[trafficRow(t)],50)
  assert.ok(Math.abs(game.traffic[0].s-401)<.01)
  assert.ok(trafficPose(game.traffic[0]).x !== road(401,t.offset).x)
  predictTraffic(game,1)
  assert.ok(Math.abs(game.traffic[0].s-406)<.01)
  predictTraffic(game,.1)
  assert.ok(Math.abs(game.traffic[0].s-406)<.01)
  receiveTraffic(game,[trafficRow({...t,s:407})],0)
  assert.ok(Math.abs(game.traffic[0].s-406)<.01)
  predictTraffic(game,.1)
  assert.ok(game.traffic[0].s>408 && game.traffic[0].s<409)
  receiveTraffic(game,[],0)
  advance(game,{gas:0,steer:0,brake:0},.1)
  assert.deepEqual(game.traffic,[])
})

test('Player impact reaches peers, but remote, malformed, wrong-level and duplicate hits are ignored', () => {
  const room = lobby(300,300)
  const [a,b] = room.players.values()
  trafficFrame(room,a,0)
  const game = createGame(0,{},300)
  const t = room.fleet.traffic[0]
  Object.assign(t,{s:303.4,direction:1,offset:game.location.offset,speed:5})
  const before = trafficFrame(room,a,0)
  receiveTraffic(game,before,0)
  game.sharedTraffic = true
  game.car.speed = 35
  assert.ok(collide(game)?.severity>1)
  const hits = sendHits(game)
  assert.equal(hits.length,1)
  assert.equal(hits[0][0],t.id)
  assert.ok(JSON.stringify(hits).length < 1024)
  assert.deepEqual(sendHits(game),[])
  a.pose.y += 6
  trafficFrame(room,a,0,hits)
  a.pose = pose(450)
  trafficFrame(room,a,0,hits)
  a.pose = pose(300)
  trafficFrame(room,a,0,[null,[t.id,NaN,0,0,100]])
  assert.equal(t.speed,5)
  trafficFrame(room,a,0,hits)
  assert.ok(t.speed>5 && t.stun>0)
  const peer = {traffic:[]}
  receiveTraffic(peer,trafficFrame(room,b,0,[[t.id,0,0,0,100]]),0)
  const match = peer.traffic.find(p => p.id===t.id)
  assert.equal(match.speed,t.speed)
  assert.equal(match.stun,t.stun)
})

test('Server resolves secondary civilian impacts even without a player in contact', () => {
  const game=createGame(0,{},300)
  const a={...game.traffic[0],s:300,direction:1,speed:30}
  const b={...a,s:303.5,speed:0}
  collideFleet([a,b])
  assert.ok(a.speed < 30 && b.speed > 0 && b.stun > 0)
})

test('A flash requests yielding only from the vehicle in front on the same road level', () => {
  const room = lobby(300)
  const player = room.players.get(0)
  trafficFrame(room,player,0)
  const game = createGame(0,{},300)
  const t = room.fleet.traffic[0]
  Object.assign(t,{s:318,direction:1,offset:game.location.offset,speed:14})
  game.sharedTraffic = true
  receiveTraffic(game,trafficFrame(room,player,0),0)
  advance(game,{flash:true,gas:0,steer:0,brake:0},.02)
  const hits = sendHits(game)
  player.pose.y+=6
  trafficFrame(room,player,0,hits)
  assert.equal(t.yield,0)
  player.pose=pose(300)
  trafficFrame(room,player,0,hits)
  assert.equal(t.yield,7)
})

test('Civilian drivers anticipate the Gambetta hairpin and carry the outside lane across its seam', () => {
  const game = createGame(0,{},300)
  const t = {...game.traffic[0],s:603800205,speed:14,offset:3.28,lane:2,direction:1,wait:50}
  game.traffic = [t]
  planTraffic(game,[])
  assert.ok(t.desired < 9)
  Object.assign(t,{s:603800222.9,speed:3.6,desired:3.6})
  const p = trafficPose(t)
  moveTraffic(game,.05)
  const q = trafficPose(t)
  const angle = q.yaw+t.angle-p.yaw
  assert.ok(Math.hypot(q.x-p.x,q.z-p.z) < .35)
  assert.ok(Math.abs(Math.atan2(Math.sin(angle),Math.cos(angle))) < .1)
})

test('Comfort acceleration and braking limit jerk without delaying a hard stop', () => {
  const game=createGame(0,{},300)
  const t={...game.traffic[0],s:300,speed:12,desired:25}
  game.traffic=[t]
  let accel=0
  for (let i=0;i<60;i++) {
    if (i===30) t.desired=10
    const speed=t.speed
    moveTraffic(game,.05)
    const a=(t.speed-speed)/.05
    assert.ok(Math.abs(a-accel)/.05 <= 6.001)
    accel=a
  }
  t.emergency=true
  t.desired=0
  moveTraffic(game,.05)
  assert.equal(t.accel,-9)
})

test('A fallen lamp makes traffic brake and use a free lane unless a driver is closing from behind', () => {
  const game=createGame(0,{},300)
  const t={...game.traffic[0],s:300,speed:12,lane:0,direction:1,offset:laneOffset(300,0),wait:2}
  const p=road(332,t.offset)
  const debris={...p,id:'a',kind:'street_lamp',time:0,vx:15*Math.sin(p.yaw),vz:-15*Math.cos(p.yaw)}
  game.elapsed=30
  game.broken=new Map([['a',debris]])
  game.traffic=[t]
  const car={...pose(269),speed:30}
  planTraffic(game,[{car,location:{s:269,offset:laneOffset(269,1),yaw:car.yaw}}])
  assert.equal(t.lane,0)
  assert.ok(t.desired < t.speed)
  planTraffic(game,[])
  assert.equal(t.lane,1)
  assert.equal(t.signal,1)
})
