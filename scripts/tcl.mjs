import { fetchLines, matchLine } from './tcl-lines.mjs'
import { readFile } from 'node:fs/promises'
import { homedir } from 'node:os'
import { join } from 'node:path'

const url='https://data.grandlyon.com/siri-lite/2.0/vehicle-monitoring.json'
const many=v=>Array.isArray(v)?v:v?[v]:[]
const ref=v=>String(v?.value??v??'')

export function positions(payload) {
  const service=payload.Siri?.ServiceDelivery
  // A delivery can contain multiple reports per VehicleRef, even on
  // different lines near a terminus. Keep just the newest measurement.
  const latest=new Map()
  for(const delivery of many(service?.VehicleMonitoringDelivery)){
    for(const entry of many(delivery.VehicleActivity)){
      const journey=entry.MonitoredVehicleJourney
      const pos=journey?.VehicleLocation
      if(!pos)continue
      const x=Math.round((Number(pos.Longitude)-4.83365)*77800)
      const z=Math.round((45.7578-Number(pos.Latitude))*111140)
      if(!(x>=-5760&&x<7200&&z>=-5760&&z<7680))continue
      const parts=ref(journey.LineRef).split(':').filter(Boolean)
      const line=(['LOC','SYTRAL'].includes(parts.at(-1))?parts.at(-2):parts.at(-1))||'?'
      if(/^(?:[ABCD]|F[12])$/.test(line))continue
      const id=ref(journey.VehicleRef)||ref(entry.VehicleMonitoringRef)
      const time=Date.parse(entry.RecordedAtTime??service.ResponseTimestamp)
      if(!id || !Number.isFinite(time) || Date.now()-time>180000)continue
      if(latest.get(id)?.time >= time)continue
      const vehicle={x,z,id,recorded:time,line:line.slice(0,8),bearing:Number(journey.Bearing)||0,tram:/^T\d/.test(line)||line==='RX'}
      const direction=ref(journey.DirectionRef)
      if(direction==='inbound'||direction==='outbound')vehicle.dir=direction==='outbound'?1:-1
      latest.set(id,{time,vehicle})
    }
  }
  return {time:Date.parse(service?.ResponseTimestamp)||Date.now(),vehicles:Array.from(latest.values(),v=>v.vehicle)}
}

export const transitConfig=join(homedir(),'.config','tui_map','transit_auth.json')

export async function fetchTcl(auth) {
  const {username,password}=auth??JSON.parse(await readFile(transitConfig,'utf8'))
  if(!username||!password)throw Error('Missing local TCL configuration')
  const token=Buffer.from(username+':'+password).toString('base64')
  const response=await fetch(url,{
    redirect:'error',signal:AbortSignal.timeout(10000),
    headers:{Authorization:'Basic '+token,Accept:'application/json'}
  })
  if(!response.ok)throw Error('TCL HTTP '+response.status)
  return positions(await response.json())
}

// Share the short-lived cache across game tabs. No account data leaves the
// server apart from the authenticated request to the fixed SYTRAL URL.
export function tclHandler({frame=fetchTcl,traces=fetchLines,clock=Date.now}={}){
  let next=0,pending,lines,refresh=0
  const previous=new Map()
  return async (req,res)=>{
    const host='127.0.0.1:'+req.socket.localPort
    if(req.method!=='GET'||req.socket.remoteAddress!=='127.0.0.1'||
       req.headers.host!==host||req.headers['x-rhone']!=='1'||
       (req.headers.origin && req.headers.origin!=='http://'+host)||
       (req.headers['sec-fetch-site'] && req.headers['sec-fetch-site']!=='same-origin')){
      return res.writeHead(403).end()
    }
    const now=clock()
    if(!pending||now>=next){
      next=now+15000
      if(!lines||now>=refresh){
        refresh=now+6*3600000
        lines=Promise.resolve().then(traces).catch(()=>{refresh=clock()+60000;return null})
      }
      pending=Promise.all([Promise.resolve().then(frame),lines]).then(([data,index])=>{
        if(index)for(const v of data.vehicles)v.trace=matchLine(index,v,previous.get(v.id))
        previous.clear()
        for(const v of data.vehicles)previous.set(v.id,v)
        return data
      }).catch(()=>null)
    }
    const data=await pending
    res.writeHead(data?200:503,{'Content-Type':'application/json','Cache-Control':'no-store'})
    res.end(JSON.stringify(data))
  }
}

export function liveTransit(){
  return {
    name:'local-tcl',
    configurePreviewServer(server){
      if(server.config.mode==='tcl')server.middlewares.use('/tcl.json',tclHandler())
    }
  }
}
