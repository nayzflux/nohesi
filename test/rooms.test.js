import test from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'node:http'
import { raceLobby, raceHandler } from '../scripts/rooms.mjs'

const pose = { x:14, y:189, z:317, speed:10, yaw:.4 }
const auth = ({ room, token }, action='sync') => ({ action,room,token })

test('Private rooms never expose guest tokens, reject a seventh seat and pass the host role on leave', () => {
  const race = raceLobby()
  const a = race({ action:'create', name:'Lou', pose })
  assert.match(a.room, /^[A-HJ-NP-Z2-9]{10}$/)
  assert.match(a.token, /^[a-f0-9]{48}$/)
  assert.equal(a.track, null)
  const join = name => race({ action:'join', room:a.room.toLowerCase(), name })
  const b = join('Raphaël')
  assert.notEqual(a.token, b.token)
  assert.ok(!JSON.stringify(b).includes(a.token))
  assert.equal(b.host, a.id)
  assert.throws(() => race({ ...auth(b), token:b.id }), { code:'session' })
  assert.throws(() => race(auth(b,'reset')), { code:'host' })
  assert.throws(() => race(auth(a,'start')), { code:'start' })
  for (let i=0;i<4;i++) join(String(i))
  assert.throws(() => join('Encore'), { code:'full' })
  assert.deepEqual(race(auth(a,'leave')), { ok:true })
  const state = race(auth(b))
  assert.equal(state.host, b.id)
  assert.equal(state.players.length, 5)
  assert.equal(state.token, b.token)
  assert.throws(() => race(auth(a)), { code:'session' })
})

test('Only host starts the countdown, gate progress is monotone and server finish times survive retries', () => {
  let now = 100
  const race = raceLobby(() => now)
  const a = race({ action:'create', name:'A', track:'quais-1' })
  const b = race({ action:'join', room:a.room, name:'B' })
  const move = (user,gate,finished=false) => race({ ...auth(user), pose:{ ...pose,gate,finished } })
  assert.throws(() => race(auth(b,'start')), { code:'host' })
  const start = race(auth(a,'start'))
  assert.equal(start.startAt, now+4000)
  assert.equal(race(auth(b)).startAt, start.startAt)
  assert.throws(() => race(auth(a,'start')), { code:'start' })
  assert.throws(() => race({ action:'join', room:a.room, name:'C' }), { code:'started' })
  now = start.startAt-1
  assert.equal(move(a,10,true).players[0].finishMs, null)
  now += 4201
  assert.equal(move(b,1).players[0].id, b.id)
  assert.equal(move(b,0).players[0].pose.gate, 1)
  assert.equal(move(a,2).players[0].id, a.id)
  assert.equal(move(b,3,true).players[0].finishMs, 4200)
  now += 2000
  move(a,3,true)
  const result = move(b,0)
  assert.equal(result.players[0].id, b.id)
  assert.deepEqual(result.players.map(p => p.finishMs), [4200,6200])
  const reset = race({ ...auth(a,'reset'), track:null })
  assert.equal(reset.startAt, null)
  assert.equal(reset.track, null)
  assert.ok(reset.players.every(p => p.finishMs===null && !p.pose.finished && p.pose.gate===0))
})

test('A network interruption retains the driver, then inactivity removes each seat independently', () => {
  let now = 0
  const race = raceLobby(() => now)
  const a = race({ action:'create', name:'Camille' })
  const b = race({ action:'join', room:a.room, name:'Sam' })
  now = 60_000
  assert.equal(race(auth(b)).players.length,2)
  now += 31_000
  assert.equal(race(auth(b)).host,b.id)
  assert.throws(() => race(auth(a)), { code:'session' })
  now += 91_000
  assert.throws(() => race(auth(b)), { code:'missing' })
})

test('Invalid names, tracks, NaNs, out-of-bounds poses and nonnumeric gates are rejected', () => {
  const race = raceLobby()
  const create = { action:'create', name:'Sam' }
  for (const name of ['', ' ', '<b>', 'a'.repeat(21), {}, 42]) assert.throws(() => race({ ...create,name }))
  assert.throws(() => race({ ...create, track:'../../url' }))
  for (const bad of [{x:Infinity},{speed:'0'},{roll:NaN},{brake:3},{vy:999},{gate:'10'},{gate:-1},{finished:1},{yaw:NaN},{z:50000}]) {
    assert.throws(() => race({ ...create, pose:{...pose,...bad} }))
  }
})

test('A complete roll and its angular velocity survive the lobby relay',()=>{
  const race=raceLobby()
  const a=race({action:'create',name:'A',pose:{...pose,roll:3*Math.PI,rollRate:6,pitch:-2.6,pitchRate:-4}})
  const b=race({action:'join',name:'B',room:a.room})
  const p=b.players.find(p=>p.name==='A').pose
  assert.deepEqual([p.roll,p.rollRate,p.pitch,p.pitchRate],[3*Math.PI,6,-2.6,-4])
  assert.throws(()=>race({...auth(a),pose:{...pose,rollRate:Infinity}}))
})

test('HTTP accepts local same-origin JSON only and does not cache or echo private inputs', async t => {
  const server = createServer(raceHandler())
  await new Promise((resolve,reject) => server.once('error',reject).listen(0,'127.0.0.1',resolve))
  t.after(() => server.close())
  const origin = 'http://127.0.0.1:' + server.address().port
  const body = JSON.stringify({ action:'create', name:'Test', pose:{...pose, private:'do-not-echo'} })
  const post = (payload=body, headers={}) => fetch(origin+'/api/race',{
    method:'POST', headers:{ origin, 'content-type':'application/json', ...headers }, body:payload
  })
  const response = await post()
  assert.equal(response.status,200)
  assert.equal(response.headers.get('cache-control'),'no-store')
  assert.equal(response.headers.get('access-control-allow-origin'),null)
  assert.ok(!(await response.text()).includes('do-not-echo'))
  assert.equal((await post(body,{origin:'https://example.org'})).status,403)
  assert.equal((await post(body,{'content-type':'text/plain'})).status,415)
  assert.equal((await post('bad json')).status,400)
  assert.equal((await post('a'.repeat(8193))).status,413)
  assert.equal((await fetch(origin+'/api/race')).status,405)
})
