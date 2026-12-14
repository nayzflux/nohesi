import { fold, street, inside } from '../src/worksites-geometry.js'

// The Métropole publishes the impact (PVO) separately from the footprints
// of confirmed works (LYVIA). Only relay matched street geometry, never the
// raw features, contact fields, comments, attachments or links.
const source='https://data.grandlyon.com/geoserver/ogc/features/v1/collections/metropole-de-lyon:'
const query='/items?f=application/geo%2Bjson&limit=2000&bbox=4.7596,45.6887,4.9262,45.8096'
const minute=60000
const paris=new Intl.DateTimeFormat('sv-SE',{timeZone:'Europe/Paris',year:'numeric',month:'2-digit',
  day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'})
function wall(now) {
  const part=Object.fromEntries(paris.formatToParts(now).map(x=>[x.type,x.value]))
  const date=part.year+'-'+part.month+'-'+part.day
  return {date,day:new Date(date+'T12:00Z').getUTCDay(),time:+part.hour*60+Number(part.minute)}
}
function current(date,start,end) {
  const valid=d=>typeof d==='string'&&/^\d{4}-\d\d-\d\d$/.test(d)&&Number.isFinite(Date.parse(d))&&new Date(d).toISOString().startsWith(d)
  return valid(start)&&valid(end)&&start<=date&&date<=end
}

// Accept only explicit, fully parsed daily schedules. Unsupported qualifiers
// (one direction, phases, particular dates) must not close an entire street.
function active(p,clock) {
  if(p.avancement!=='Chantier en cours'||!current(clock.date,p.debutchantier,p.finchantier))return false
  let text=fold(p.descripchantierinternet).replace(/\s+/g,' ')
  if(!text)return !/de jour|de nuit/i.test(p.typeperturbation)
  const weekdays=['dimanche','lundi','mardi','mercredi','jeudi','vendredi','samedi']
  const range=text.match(/^du (\w+) au (\w+) /)
  if(range){
    const from=weekdays.indexOf(range[1]),to=weekdays.indexOf(range[2])
    if(from<0||to<from||clock.day<from||clock.day>to)return false
    text=text.slice(range[0].length)
  }
  const span=s=>{
    const m=/^(?:entre |de )?(\d{1,2})\s*h\s*(\d{2})?\s*(?:-|a|et)\s*(\d{1,2})\s*h\s*(\d{2})?$/.exec(s)
    if(!m||+m[1]>23||+m[3]>24||+m[2]>59||+m[4]>59)return null
    const a=+m[1]*60+(+m[2]||0),b=+m[3]*60+(+m[4]||0)
    if(b>1440||a===b)return null
    return a<b?clock.time>=a&&clock.time<b:clock.time>=a||clock.time<b
  }
  if(text.startsWith('entre '))return span(text)===true
  const windows=text.split(' et ').map(span)
  return !windows.includes(null)&&windows.includes(true)
}

function project(coords,closed=false) {
  if(!Array.isArray(coords)||coords.length<(closed?4:2)||coords.length>512)return null
  const points=[]
  for(const p of coords){
    if(!Array.isArray(p)||!Number.isFinite(p[0])||!Number.isFinite(p[1]))return null
    const x=Math.round((p[0]-4.83365)*77800*10)/10,z=Math.round((45.7578-p[1])*111140*10)/10
    if(Math.abs(x)>11000||Math.abs(z)>11000)return null
    points.push([x,z])
  }
  if(closed){
    const last=points.pop()
    if(last[0]!==points[0][0]||last[1]!==points[0][1])return null
  }
  return points
}

// Reuse the same pvotrafic request as the live density map. N is a closed
// road, not just a long queue. Direction follows the oriented geometry.
export function roadClosures(features,now=Date.now()) {
  const result=[]
  for(const f of features){
    const p=f?.properties
    if(p?.etat!=='N'||p.est_a_jour!==true||f.geometry?.type!=='LineString')continue
    const at=Date.parse(p.last_update)
    if(!Number.isFinite(at)||at>now+minute||at<=now-5*minute)continue
    const line=project(f.geometry.coordinates)
    if(line&&Number.isSafeInteger(p.gid))result.push({id:p.gid,at,line})
    if(result.length>=128)break
  }
  return result
}

function polygons(geometry){
  const list=geometry?.type==='Polygon'?[geometry.coordinates]:geometry?.type==='MultiPolygon'?geometry.coordinates:[]
  if(!Array.isArray(list))return []
  const result=[]
  for(const polygon of list.slice(0,20)){
    if(!Array.isArray(polygon)||polygon.length!==1)continue // never fill holes
    const ring=project(polygon[0],true)
    if(!ring)continue
    const x=ring.map(p=>p[0]),z=ring.map(p=>p[1])
    const l=Math.min(...x),r=Math.max(...x),t=Math.min(...z),b=Math.max(...z)
    if(r-l<=1000&&b-t<=1000&&r>l&&b>t)result.push({l,r,t,b,ring})
  }
  return result
}
// Require a patch in common, not just overlapping bounding boxes or a
// shared vertex. A fixed sample budget also covers very long street works.
function overlap(a,b) {
  const x=Math.max(a.l,b.l),z=Math.max(a.t,b.t)
  const w=Math.min(a.r,b.r)-x,d=Math.min(a.b,b.b)-z
  if(w<1||d<1||w*d<10)return false
  const nx=Math.min(32,Math.ceil(w)),nz=Math.min(32,Math.ceil(d))
  let count=0
  for(let i=0;i<nx;i++)for(let j=0;j<nz;j++){
    const u=x+w*(i+.5)/nx,v=z+d*(j+.5)/nz
    if(inside(u,v,a.ring)&&inside(u,v,b.ring)&&++count>=3)return true
  }
  return false
}

export function worksiteSnapshot(pvo,lyvia,now) {
  const clock=wall(now),confirmed=[],sites=[]
  for(const f of lyvia){
    const p=f?.properties
    if(p?.etat!=='Ouvert'||!current(clock.date,p.date_debut,p.date_fin))continue
    const address=' '+street(p.adresse)+' '
    for(const shape of polygons(f.geometry))confirmed.push({shape,address,town:String(p.code_insee),police:p.mesures_police})
  }
  let until=now+10*minute
  const boundary=offset=>Math.floor(now/minute)*minute+offset*minute
  const clocks=Array.from({length:10},(_,i)=>wall(boundary(i+1)))
  for(const f of pvo){
    const p=f?.properties
    if(!p||!Number.isSafeInteger(p.gid)||!active(p,clock))continue
    const name=street(p.nom)
    if(name.length<5||name.length>100)continue
    const type=fold(p.typeperturbation)
    if(!/^circulation (reduite|alternee|interdite|sens unique)( de (jour|nuit))?$/.test(type))continue
    const validated=p.validite==='Validé'
    if(!validated&&fold(p.validite)!=='a verifier')continue
    for(const shape of polygons(f.geometry)){
      const match=validated?null:confirmed.find(c=>c.town===String(p.insee)&&c.address.includes(' '+name+' ')&&overlap(c.shape,shape))
      if(!validated&&!match)continue
      // A LYVIA match confirms works, not necessarily a ban. A restrictive
      // order or an explicitly validated PVO record is needed for B0.
      const order=fold(match?.police)
      const ban=type.startsWith('circulation interdite')&&(validated||
        order.includes('circulation interdite')&&!order.includes('restriction de'))
      sites.push({id:p.gid,name,ring:shape.ring,closed:ban,proof:validated?'pvo':'lyvia'})
      const stop=clocks.findIndex(t=>!active(p,t)||t.date!==clock.date)
      if(stop>=0)until=Math.min(until,boundary(stop+1))
      if(sites.length>=256)return {at:now,until,sites}
    }
  }
  return {at:now,until,sites}
}

async function collection(request,name,now){
  // The endpoint negotiates the GeoJSON format via ?f=. Its proxy returns
  // HTTP 406 for an explicit application/geo+json Accept header.
  const r=await request(source+name+query,{redirect:'error',signal:AbortSignal.timeout(12000)})
  if(!r.ok||Number(r.headers?.get('content-length'))>6000000)throw Error('works unavailable')
  const data=await r.json()
  if(!Array.isArray(data?.features)||data.features.length>2000||!(Math.abs(now-Date.parse(data.timeStamp))<=5*minute))throw Error('stale survey')
  return data.features
}

export function worksiteHandler({request=fetch,clock=Date.now}={}) {
  let snapshot,pending,next=0
  async function update(now) {
    const [pvo,lyvia]=await Promise.all([
      collection(request,'pvo_patrimoine_voirie.pvochantierperturbant',now),
      collection(request,'lyv_lyvia.lyvchantier',now).catch(()=>[])
    ])
    snapshot=worksiteSnapshot(pvo,lyvia,clock())
    next=Math.min(snapshot.until,snapshot.at+5*minute)
  }
  return async (req,res)=>{
    if(req.method!=='GET')return res.writeHead(405).end()
    if(req.headers['sec-fetch-site']==='cross-site')return res.writeHead(403).end()
    if(clock()>=next&&!pending){
      pending=update(clock()).catch(()=>{snapshot=null;next=clock()+minute}).finally(()=>{pending=null})
    }
    await pending
    if(!snapshot||clock()>=snapshot.until)return res.writeHead(503,{'Cache-Control':'no-store'}).end()
    res.writeHead(200,{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store'})
    res.end(JSON.stringify(snapshot))
  }
}

export function worksiteFeed(){
  const install=server=>{server.middlewares.use('/api/worksites',worksiteHandler())}
  return {name:'lyon-works',configureServer:install,configurePreviewServer:install}
}
