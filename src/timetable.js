// Static service is deliberately separate from SIRI vehicle positions.
// Knowing two consecutive platforms is not a licence to drive between them.
import { unzlibSync, strFromU8 } from 'fflate'
import { directory, schedules, source } from './map/timetable.js'
import { traces, source as lineSource } from './map/timetable-paths.js'

export { source, lineSource }
const DAY=86400000
const first=Date.parse(source.from)
const last=Date.parse(source.to)
const paris=new Intl.DateTimeFormat('fr-FR',{
  timeZone:source.timezone, hourCycle:'h23', year:'numeric', month:'2-digit',
  day:'2-digit', hour:'2-digit', minute:'2-digit', second:'2-digit'
})
const baseTimes=new Map()
const runs=new Map()
const geometry=new Map()
let index

function unpack(encoded){
  const raw=atob(encoded), bytes=new Uint8Array(raw.length)
  for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i)
  return JSON.parse(strFromU8(unzlibSync(bytes)))
}

export function localTime(instant=Date.now()){
  const p={}
  for(const {type,value} of paris.formatToParts(instant))p[type]=value
  return {date:p.year+'-'+p.month+'-'+p.day, time:p.hour+':'+p.minute, seconds:+p.second}
}

// GTFS counts service time from local noon minus twelve elapsed hours.
// The day before a Sunday clock change can still have 24:xx services.
export function serviceStart(day){
  if(!baseTimes.has(day)){
    const noonUTC=first+day*DAY+12*3600000
    const hour=Number(localTime(noonUTC).time.slice(0,2))
    baseTimes.set(day,noonUTC-hour*3600000)
  }
  return baseTimes.get(day)
}

export function parisInstant(date,time){
  const utc=Date.parse(date+'T'+time+':00Z')
  if(!Number.isFinite(utc))return
  // Local time on a spring gap is absent. On an autumn fold take the first.
  for(const delta of [2,1]){
    const t=utc-delta*3600000, local=localTime(t)
    if(date===local.date && time===local.time)return t
  }
}

export function normalize(text){
  return text.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]+/g,' ').trim()
}

const modes={1:'Métro', 7:'Funiculaire', 0:'Tram', 4:'Navette fluviale', 11:'Trolleybus', 713:'Scolaire', 705:'Bus de nuit', 714:'Bus relais'}
const priorities=[1,7,0,4,11,3,702,705,711,714,713]

export function timetable(){
  if(index)return index
  const [lines,stops,points,calendars]=unpack(directory)
  const routes=lines.map(([id,name,longName,type,color,text],n)=>({
    id,name,longName,type,n,mode:modes[type]??'Bus',rank:priorities.indexOf(type),
    color:/^[a-f0-9]{6}$/i.test(color)?'#'+color:'#425672',
    text:/^[a-f0-9]{6}$/i.test(text)?'#'+text:'#ffffff'
  }))
  const stations=stops.map(([id,name],n)=>({id,name,n,x:0,z:0,platforms:[],routes:[],key:normalize(name)}))
  const platforms=points.map(([id,station,x,z,lines,label],n)=>{
    const stop=stations[station]
    const pt={id,n,x:x/10,z:z/10,station,lines,name:label||stop.name}
    stop.x+=pt.x
    stop.z+=pt.z
    stop.platforms.push(pt)
    return pt
  })
  for(const s of stations){
    s.x/=s.platforms.length
    s.z/=s.platforms.length
    const lines=new Set(s.platforms.flatMap(p=>p.lines))
    s.routes=[...lines].map(i=>routes[i]).sort((a,b)=>a.rank-b.rank || a.n-b.n)
  }
  index={routes,stations,platforms,calendars}
  return index
}

export function serves(id,day){
  if(!Number.isInteger(day)||day<0||first+day*DAY>last)return false
  const bits=timetable().calendars[id]
  return Boolean(bits && bits[day>>5] & (1<<(day&31)))
}

// Cache the routes that have been consulted, not the whole feed. Each curve
// keeps exact arrival offsets and the short list of nonzero dwelling times.
export function journeys(route){
  if(runs.has(route.n))return runs.get(route.n)
  const {platforms}=timetable()
  const patterns=unpack(schedules[route.n]).map(([direction,headsign,sequence,rows])=>{
    const stops=sequence.map(flag=>({platform:platforms[flag>>2],pickup:!(flag&1),dropoff:!(flag&2)}))
    const times=[]
    for(let i=0;i<rows.length;i+=3){
      const [intervals,dwell,starts]=[rows[i],rows[i+1],rows[i+2]]
      const arrivals=[0]
      for(const delta of intervals)arrivals.push(arrivals.at(-1)+delta)
      const departures=dwell.length?arrivals.slice():arrivals
      for(let j=0;j<dwell.length;j+=2)departures[dwell[j]]+=dwell[j+1]
      for(let j=2;j<starts.length;j+=2)starts[j]+=starts[j-2]
      times.push({arrivals,departures,starts})
    }
    return {direction,headsign,stops,times}
  })
  if(runs.size>=24)runs.delete(runs.keys().next().value)
  runs.set(route.n,patterns)
  return patterns
}

// Events keep distinct platforms and any partial termini. A drop-off only
// stop never appears on a departures board, even during a service overlap.
export function departures(station, instant=Date.now(), options={}){
  const {route,limit=12,hours=24}=options
  const now=+instant
  if(!Number.isFinite(now)||!station||limit<1||hours<=0)return []
  const end=now+Math.min(hours,48)*3600000
  const day=Math.floor((now-first)/DAY)
  const dates=[]
  for(let d=Math.max(0,day-1);d<=day+3 && first+d*DAY<=last;d++){
    const start=serviceStart(d)
    if(start>end||start+2*DAY<now)continue
    dates.push({day:d,start})
  }
  const events=[]
  for(const line of station.routes){
    if(route && route.id!==line.id)continue
    for(const pattern of journeys(line)){
      for(let i=0;i<pattern.stops.length;i++){
        const {platform,pickup}=pattern.stops[i]
        if(!pickup||platform.station!==station.n)continue
        for(const {departures,starts} of pattern.times){
          for(const date of dates){
            const base=date.start+departures[i]*1000
            if(base+starts[starts.length-2]*1000<now || base+starts[0]*1000>end)continue
            for(let k=0;k<starts.length;k+=2){
              const time=base+starts[k]*1000
              if(time>end)break
              if(time>=now && serves(starts[k+1],date.day)){
                events.push({time,route:line,platform,headsign:pattern.headsign,
                  direction:pattern.direction,day:date.day})
              }
            }
          }
        }
      }
    }
  }
  events.sort((a,b)=>a.time-b.time || a.route.rank-b.route.rank || a.platform.n-b.platform.n)
  const seen=new Set(), board=[]
  for(const e of events){
    const key=[e.time,e.route.id,e.platform.id,e.direction,e.headsign].join('|')
    if(seen.has(key))continue
    seen.add(key)
    board.push(e)
    if(board.length>=limit)break
  }
  return board
}

// Published SYTRAL traces are not GTFS shape_ids. Keep all variants, with
// their own endpoints. A missing trace stays missing rather than extrapolated.
export function routePaths(route){
  if(!route || !Object.hasOwn(traces,route.id))return []
  if(geometry.has(route.id))return geometry.get(route.id)
  const result=unpack(traces[route.id]).map(([id,direction,kind,parts])=>{
    const paths=parts.map(points=>{
      for(let i=0;i<points.length;i++)points[i]=points[i]*.5+(points[i-2]??0)
      return points
    })
    return {id,direction,kind,paths}
  })
  geometry.set(route.id,result)
  return result
}

export function findStops(query,point,limit=40){
  const key=normalize(query)
  const {stations,routes}=timetable()
  const line=key && routes.find(r=>normalize(r.name)===key)
  const matches=[]
  for(const station of stations){
    if(!station.routes.length || (line && !station.routes.includes(line)))continue
    const penalty=!key || station.key===key || line ? 0
      : station.key.startsWith(key) ? 1 : station.key.includes(key) ? 2 : 3
    if(penalty===3)continue
    const distance=Math.hypot(station.x-point.x,station.z-point.z)
    matches.push({station,distance,penalty})
  }
  return matches.sort((a,b)=>a.penalty-b.penalty||a.distance-b.distance).slice(0,limit)
}
