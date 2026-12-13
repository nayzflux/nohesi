import test from 'node:test'
import assert from 'node:assert/strict'
import { request } from 'node:http'
import { createGameServer } from '../scripts/server.mjs'
import { raceLobby, loadWorld } from '../scripts/rooms.mjs'
import { roomWorld } from '../src/room-world.js'
import { road, segmentAt } from '../src/road.js'
import { guardPanels } from '../src/guards.js'
import { terrain, streetBorders } from '../src/terrain.js'
import { fixtures } from '../src/placement.js'

const auth=({room,token},action='sync')=>({action,room,token})
const host='rush.example.org',origin='https://'+host

test('Standalone server accepts the configured proxy origin only and never serves private files',async t=>{
  for(const publicOrigin of ['http://'+host,origin+'/',origin+'/path'])
    assert.throws(()=>createGameServer({publicOrigin}))
  const server=createGameServer({publicOrigin:origin,directory:'.',world:{}})
  await new Promise((resolve,reject)=>server.once('error',reject).listen(0,'127.0.0.1',resolve))
  t.after(()=>server.close())
  function call(path,headers={},method=path==='/api/race'?'POST':'GET'){
    return new Promise((resolve,reject)=>{
      const req=request({hostname:'127.0.0.1',port:server.address().port,path,method,
        headers:{host,origin,'Content-Type':'application/json',...headers}},res=>{
        res.resume()
        res.on('end',()=>resolve(res.statusCode))
      })
      req.on('error',reject)
      req.end(method==='POST'?JSON.stringify({action:'create',name:'Camille'}):undefined)
    })
  }
  assert.equal(await call('/'),200)
  assert.equal(await call('/index.html?x=1',{},'HEAD'),200)
  for(const path of ['/tcl.json','/.env','/src/game.js','/assets/../index.html','/assets/%2e%2e/index.html'])
    assert.equal(await call(path),404)
  assert.equal(await call('/api/race'),200)
  for(const headers of [{host:'localhost'},{origin:'https://other.example.org'},{'sec-fetch-site':'cross-site'}])
    assert.equal(await call('/api/race',headers),403)
})

test('Only host enables contacts, each pilot gets an opposite impulse once, disabling clears pending hits',()=>{
  let now=1000
  const lobby=raceLobby(()=>now)
  const a=lobby({action:'create',name:'A'})
  const b=lobby({action:'join',room:a.room,name:'B'})
  assert.equal(b.collisions,false)
  assert.throws(()=>lobby({...auth(b,'options'),collisions:true}),{code:'host'})
  assert.throws(()=>lobby({...auth(a,'options'),density:-1}))
  lobby({...auth(a,'options'),collisions:true,density:.5})
  const move=(who,z,speed)=>lobby({...auth(who),pose:{x:0,y:100,z,yaw:0,speed}})
  move(a,6,24)
  assert.equal(move(b,0,0).density,.5)
  now+=100
  const hit=move(a,3.6,24)
  assert.equal(hit.impacts.length,1)
  const opposite=move(b,0,0)
  assert.ok(hit.impacts[0].dvz>0)
  assert.equal(opposite.impacts[0].dvz,-hit.impacts[0].dvz)
  assert.deepEqual(lobby({...auth(b),ack:opposite.impacts[0].seq}).impacts,[])
  lobby({...auth(a,'options'),collisions:false})
  assert.deepEqual(move(a,2,24).impacts,[])
})

test('Real fleet and map damage survive retries, late join and in-flight local destruction until reset',async()=>{
  let now=1000
  const lobby=raceLobby(()=>now,await loadWorld())
  const pose={...road(500),speed:30}
  const a=lobby({action:'create',name:'A',pose})
  const panel=guardPanels(segmentAt(500))[0]
  const damage=[[panel.id,panel.key,20,30],['invented',panel.key,20,30]]
  const state=lobby({...auth(a),pose,damage})
  assert.equal(state.cursor,1)
  assert.equal(state.damage[0].len,panel.len)
  assert.ok(state.traffic.length)
  assert.equal(lobby({...auth(a),pose,damage}).cursor,1)
  const b=lobby({action:'join',room:a.room,name:'B',pose})
  assert.deepEqual(b.traffic,state.traffic)
  assert.deepEqual(b.damage,state.damage)
  const game={car:{...pose,lateral:0},elapsed:0}
  const local=roomWorld()
  local.receive(game,b,{},0,game.car)
  const body=local.report(game,b,false)
  assert.equal(body.cursor,1)
  const start=road(0)
  const tile=terrain(start.x,start.z)
  streetBorders(tile)
  const tree=fixtures(tile).find(f=>f.kind==='tree')
  game.broken=new Map(game.broken).set('mine',{key:1,vx:4,vz:6})
  now+=100
  lobby({...auth(a),pose:{...pose,x:tree.x,y:tree.y,z:tree.z},damage:[[tree.id,tree.key,15,30]]})
  const reply=lobby({...auth(b),...body})
  assert.equal(reply.damage.length,1)
  assert.equal(reply.damage[0].kind,'tree')
  local.receive(game,reply,body,0,game.car)
  assert.ok(game.broken.has(tree.id)&&game.broken.has(panel.id))
  assert.deepEqual(local.report(game,b,false).damage,[['mine',1,4,6]])
  lobby(auth(a,'reset'))
  const reset=lobby({...auth(a),pose,round:1,damage})
  assert.equal(reset.cursor,0)
  local.receive(game,reset,{},0,game.car)
  assert.equal(game.broken.size,0)
})
