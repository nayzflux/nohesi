import test from 'node:test'
import assert from 'node:assert/strict'
import { Scene } from 'three'
import { roadClosures, worksiteFeed, worksiteHandler, worksiteSnapshot } from '../scripts/worksites.mjs'
import { liveConditions } from '../scripts/live.mjs'
import { createWorksites, matchWorksites } from '../src/worksites.js'
import { createWorksiteView, worksiteAnchor } from '../src/worksites-view.js'
import { road, axis, nearest, segmentAt } from '../src/road.js'
import { roadAt } from '../src/surface.js'
import { terrain } from '../src/terrain.js'
import { fixtures, inBuilding } from '../src/placement.js'
import { createGame, setWorksites } from '../src/game.js'
import { guide, itinerary } from '../src/gps.js'
import { volume, obstructs } from '../src/clearance.js'

const now=Date.parse('2026-12-14T09:30:00Z')
const iso=t=>new Date(t).toISOString()
const gps=([x,z])=>[x/77800+4.83365,45.7578-z/111140]
const lane=axis(nearest(6703.6,-2447.9,-1,5,-1,170,q=>q.name==='Rue Condorcet').s)
const at=(s,d=0)=>{
  const p=road(lane.start+s,d)
  return [p.x,p.z]
}
// Synthetic works on an actual road. No test relies on today's incidents.
const ring=[at(12,-5),at(12,5),at(142,5),at(142,-5)]
const geometry={type:'MultiPolygon',coordinates:[[[...ring,ring[0]].map(gps)]]}
const works=extra=>({geometry,properties:{
  gid:1,nom:'Rue Condorcet',insee:'69100',debutchantier:'2026-12-13',finchantier:'2026-12-15',
  typeperturbation:'Circulation interdite',avancement:'Chantier en cours',validite:'A vérifier',
  descripchantierinternet:'8h30-11h30 et 13h30-16h30',...extra
}})
const confirmation=extra=>({geometry,properties:{
  etat:'Ouvert',adresse:'10 Rue Condorcet',code_insee:69100,date_debut:'2026-12-08',date_fin:'2026-12-30',
  mesures_police:'Circulation interdite',...extra
}})
const cut=extra=>({properties:{etat:'N',est_a_jour:true,last_update:iso(now),gid:22,...extra},
  geometry:{type:'LineString',coordinates:[at(20),at(80),at(135)].map(gps)}})
const sites=worksiteSnapshot([works()],[confirmation()],now).sites
const wait=()=>new Promise(resolve=>setImmediate(resolve))

test('PVO requires actual local dates and parsed local hours, plus validation or overlapping open LYVIA works',()=>{
  const read=(p={},l={},t=now)=>worksiteSnapshot([works(p)],l?[confirmation(l)]:[],t).sites
  assert.equal(sites.length,1)
  assert.equal(sites[0].closed,true)
  assert.equal(read({},null).length,0)
  assert.equal(read({validite:'Validé'},null)[0].proof,'pvo')
  assert.equal(read({},{mesures_police:''})[0].closed,false)
  assert.equal(read({},{etat:'Validé'}).length,0)
  assert.equal(read({},{adresse:'Rue Condorcet bis',date_fin:'2026-12-13'}).length,0)
  assert.equal(read({},{adresse:'Rue de la République'}).length,0)
  assert.equal(read({},{code_insee:69387}).length,0)
  assert.equal(read({debutchantier:'2026-12-15'}).length,0)
  assert.equal(read({descripchantierinternet:'Sens sud → nord'}).length,0)
  assert.equal(read({descripchantierinternet:'Du mardi au jeudi de 7h30 à 16h30'}).length,0)
  assert.equal(read({descripchantierinternet:'Entre 7h et 18h'}).length,1)
  assert.equal(read({},{},now+3600000).length,0)
  assert.equal(read({},{},now+3*3600000).length,1)
  const late=Date.parse('2026-12-14T10:27:00Z')
  assert.equal(worksiteSnapshot([works()],[confirmation()],late).until,late+180000)
  const other=confirmation()
  other.geometry={type:'Polygon',coordinates:[geometry.coordinates[0][0].map(([x,y])=>[x+.001,y])]}
  assert.equal(worksiteSnapshot([works()],[other],now).sites.length,0)
})

test('CRITER only sends recent, current N reports and only slows the measured direction',()=>{
  const rows=roadClosures([cut({etat:'R'}),cut({est_a_jour:false}),cut({last_update:iso(now-300000)}),
    cut({last_update:iso(now+90000)}),cut()],now)
  assert.equal(rows.length,1)
  const index=matchWorksites([],rows)
  const s=lane.start+70
  assert.equal(index.closures,1)
  assert.equal(index.closed(s,1,16),true)
  assert.equal(index.closed(s,-1,16),false)
  assert.equal(index.speed(s,-1,16),16)
  assert.ok(index.speed(s,1,16)<4)
  assert.equal(index.delay(s,-1,24),0)
  assert.equal(index.delay(lane.start+169,1,30),0)
  const reverse=matchWorksites([],[{...rows[0],line:rows[0].line.slice().reverse()}])
  assert.equal(reverse.closed(s,1,16),false)
  assert.equal(reverse.closed(s,-1,16),true)
  assert.equal(matchWorksites([{...sites[0],name:'rue inconnue'}]),null)
})

test('A closure arriving during load clears the initial fleet but leaves live and shared drivers alone',()=>{
  const works=matchWorksites(sites)
  const game=createGame(0,{density:1},lane.start)
  const inside=t=>works.closed(t.s,t.direction,25)
  const seeded=game.traffic.slice()
  assert.ok(seeded.some(inside),'The start must exercise the initial seeded vehicles')
  assert.equal(setWorksites(game,works),true)
  assert.ok(game.traffic.length>0 && !game.traffic.some(inside))
  assert.ok(seeded.filter(t=>!inside(t)).every(t=>game.traffic.includes(t)))
  for(const flags of [{elapsed:.01},{sharedTraffic:true}]){
    const moving={...game,...flags,traffic:seeded}
    assert.equal(setWorksites(moving,works),false)
    assert.equal(moving.traffic,seeded)
  }
})

test('An active closure changes the local route without stranding a destination or rewriting the base GPS graph',()=>{
  const index=matchWorksites(sites)
  const from=lane.start,to=from+193,p=road(from)
  const game={car:p,location:{s:from,yaw:p.yaw},worksites:index}
  const before=guide(from,1,to)
  const detour=itinerary(game,{s:to})
  assert.ok(detour.total>before.total+40)
  assert.ok(detour.points.some(p=>axis(p.s)!==lane))
  assert.ok(guide(from+30,1,from+65,'',index).duration>100)
  assert.ok(guide(from+38,-1,from+35,'',index))
  assert.equal(guide(from,1,to).duration,before.duration)
  assert.equal(guide(from,1,to).total,before.total)
  const caution=matchWorksites([{...sites[0],closed:false}])
  assert.ok(caution.speed(from+80,1,22)<6)
  assert.equal(caution.closed(from+80,1,10),false)
  assert.ok(caution.delay(from+80,1,10)<5)
})

test('Visible notices require a streamed sidewalk clear of buildings, road and furniture and vanish when disabled',()=>{
  // The actual Montée Saint-Barthélemy has a steep, changing sidewalk.
  const s=nearest(-766,-337,-1,10,-1,248,q=>q.name==='Montée Saint Barthélémy').s
  const p=road(s),q=segmentAt(s)
  const span={a:s+5,b:s+48,id:q.id,dir:1,closed:false,key:'w1'}
  fixtures(terrain(p.x,p.z))
  const sign=worksiteAnchor(span,1)
  assert.ok(sign)
  const {x,y,z,yaw}=sign
  const hit=roadAt(x,z,y)
  assert.ok(hit.walk&&hit.q.id===q.id&&Math.abs(hit.y-y)<.01)
  assert.equal(!!inBuilding(x,z,y,.59,1.8),false)
  assert.equal(!!obstructs(volume(x,y+.89,z,1.07,1.78,.52,yaw),.14,-.3,4.2),false)
  const scene=new Scene(),draw=createWorksiteView(scene)
  draw({spans:[span]},p)
  assert.ok(scene.children.some(m=>m.visible&&m.count))
  draw({spans:[{...span,closed:true}]},p)
  assert.equal(scene.children.length,2)
  assert.ok(scene.children.every(mesh=>mesh.geometry.attributes.position.array.every(Number.isFinite)))
  draw(null,p)
  assert.ok(scene.children.every(m=>!m.visible))
})

test('Server uses fixed feeds once for all callers, rejects cross-site requests, drops contacts and stale data',async()=>{
  let t=now,calls=0
  const request=async url=>{
    calls++
    const row=url.includes('lyvchantier')?confirmation({contact_mail:'private'}):works({document_joint:'private'})
    return {ok:true,json:async()=>({features:[row],timeStamp:iso(now)})}
  }
  const handler=worksiteHandler({request,clock:()=>t})
  async function invoke(site='same-origin',method='GET'){
    const res={writeHead(status){this.status=status;return this},end(body){this.body=body}}
    await handler({method,headers:{'sec-fetch-site':site}},res)
    return res
  }
  assert.equal((await invoke('cross-site')).status,403)
  assert.equal((await invoke('same-origin','POST')).status,405)
  assert.equal(calls,0)
  const results=await Promise.all([invoke(),invoke(),invoke()])
  assert.equal(calls,2)
  for(const r of results){
    assert.equal(r.status,200)
    assert.equal(r.body.includes('private'),false)
    assert.deepEqual(JSON.parse(r.body).sites,sites)
  }
  t+=600000
  assert.equal((await invoke()).status,503)
  assert.equal((await invoke()).status,503)
  assert.equal(calls,4)
})

test('Vite registers exactly one middleware without returning a post-hook, and traffic shares its N reports',async()=>{
  const plugin=worksiteFeed()
  for(const install of [plugin.configureServer,plugin.configurePreviewServer]){
    const calls=[]
    const middlewares={use(...args){calls.push(args);return this}}
    assert.equal(install({middlewares}),undefined)
    assert.equal(calls.length,1)
    assert.equal(calls[0][0],'/api/worksites')
    assert.equal(typeof calls[0][1],'function')
  }
  let requests=0
  const live=liveConditions({clock:()=>now,request:async()=>{
    requests++
    return {ok:true,json:async()=>({features:[cut(),cut({etat:'V',gid:31})]})}
  }})
  const {traffic}=await live('t')
  assert.equal(requests,1)
  assert.equal(traffic.mean,0)
  assert.equal(traffic.closures.length,1)
  const client=createWorksites({clock:()=>now,online:()=>true,request:async()=>({ok:false})})
  assert.equal(client.refresh(true,traffic.closures).closures,1)
  assert.equal(client.refresh(false,traffic.closures),null)
})

test('Refresh is opt-in, expires on local time, and ignores a late response after joining a race',async()=>{
  let connected=true,t=now,resolve,calls=0
  const client=createWorksites({online:()=>connected,clock:()=>t,request:()=>{
    calls++
    return new Promise(r=>{resolve=()=>r({ok:true,json:async()=>({at:now,until:now+30000,sites})})})
  }})
  assert.equal(client.refresh(false),null)
  assert.equal(calls,0)
  client.refresh(true)
  client.refresh(false)
  resolve()
  await wait()
  assert.equal(client.refresh(true),null)
  assert.equal(calls,2)
  resolve()
  await wait()
  const first=client.refresh(true)
  assert.equal(first.count,1)
  assert.equal(client.refresh(true),first)
  t+=31000
  assert.equal(client.refresh(true),null)
  connected=false
  assert.equal(client.refresh(true),null)
  resolve()
  await wait()
})
