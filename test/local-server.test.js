import test from 'node:test'
import assert from 'node:assert/strict'
import { createGameServer } from '../scripts/server.mjs'
import { listenLocal } from '../scripts/local.mjs'
import { tclHandler } from '../scripts/tcl.mjs'

test('Local game keeps TCL on loopback, reuses reports, and falls back when the port is taken',async t=>{
  const first=createGameServer()
  const origin=await listenLocal(first,0)
  t.after(()=>first.close())
  assert.equal((await fetch(origin+'tcl.json')).status,404)
  let calls=0,now=0
  const localTransit=tclHandler({clock:()=>now,traces:async()=>null,frame:async()=>{
    calls++
    if(calls===2)throw Error('private upstream error')
    return {vehicles:[{id:'one',line:'T1'}],time:now}
  }})
  assert.throws(()=>createGameServer({publicOrigin:'https://example.org',localTransit}))
  const server=createGameServer({localTransit})
  const url=await listenLocal(server,first.address().port)
  t.after(()=>server.close())
  assert.notEqual(origin,url)
  assert.equal(server.address().address,'127.0.0.1')
  const call=(headers={},method='GET')=>fetch(url+'tcl.json',{method,headers:{'X-Rhone':'1',...headers}})
  assert.equal((await fetch(url+'tcl.json')).status,403)
  assert.equal((await call({},'POST')).status,403)
  assert.equal((await call({origin:'http://example.org'})).status,403)
  assert.equal((await call({'sec-fetch-site':'cross-site'})).status,403)
  assert.equal(calls,0)
  const [a,b]=await Promise.all([call({origin:url.slice(0,-1)}),call()])
  assert.equal(a.headers.get('cache-control'),'no-store')
  assert.deepEqual((await a.json()).vehicles,(await b.json()).vehicles)
  assert.equal(calls,1)
  now+=16000
  const offline=await call()
  assert.equal(offline.status,503)
  assert.equal(await offline.text(),'null')
  now+=16000
  assert.equal((await call()).status,200)
  assert.equal(calls,3)
})

test('Local multiplayer loads the shared world once, only on the first valid room request',async t=>{
  let count=0
  const server=createGameServer({load:async()=>{count++;if(count===1)throw Error('retry');return {}}})
  const url=await listenLocal(server,0)
  t.after(()=>server.close())
  const call=()=>fetch(url+'api/race',{method:'POST',headers:{origin:url.slice(0,-1),'content-type':'application/json'},
    body:JSON.stringify({name:'Sam',action:'create'})})
  assert.equal((await fetch(url+'api/race')).status,405)
  assert.equal(count,0)
  assert.equal((await call()).status,400)
  const rooms=await Promise.all([call(),call()])
  assert.deepEqual(rooms.map(x=>x.status),[200,200])
  assert.equal(count,2)
})
