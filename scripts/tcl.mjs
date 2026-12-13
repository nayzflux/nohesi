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

export async function fetchTcl() {
  const config=join(homedir(),'.config','tui_map','transit_auth.json')
  const {username,password}=JSON.parse(await readFile(config,'utf8'))
  if(!username||!password)throw Error('Missing local TCL configuration')
  const token=Buffer.from(username+':'+password).toString('base64')
  const response=await fetch(url,{
    redirect:'error',signal:AbortSignal.timeout(10000),
    headers:{Authorization:'Basic '+token,Accept:'application/json'}
  })
  if(!response.ok)throw Error('TCL HTTP '+response.status)
  return positions(await response.json())
}

// The preview server alone has access to the account. No credentials in dist.
export function liveTransit(){
  let next=0,pending,lines,refresh=0
  const previous=new Map()
  return {
    name:'local-tcl',
    configurePreviewServer(server){
      if(server.config.mode!=='tcl')return
      server.middlewares.use('/tcl.json',async(req,res)=>{
        if(req.method!=='GET'||req.headers.host!=='127.0.0.1:4178'||
           req.headers['sec-fetch-site']==='cross-site'||req.headers['x-rhone']!=='1'){
          res.writeHead(403).end()
          return
        }
        if(Date.now()>next){
          next=Date.now()+15000
          if(Date.now()>refresh){
            refresh=Date.now()+6*3600000
            lines=fetchLines().catch(()=>{refresh=Date.now()+60000;return null})
          }
          pending=Promise.all([fetchTcl(),lines]).then(([frame,index])=>{
            if(index)for(const v of frame.vehicles)v.trace=matchLine(index,v,previous.get(v.id))
            previous.clear()
            for(const v of frame.vehicles)previous.set(v.id,v)
            return frame
          }).catch(()=>null)
        }
        const data=await pending
        res.writeHead(data?200:503,{'Content-Type':'application/json','Cache-Control':'no-store'})
        res.end(JSON.stringify(data))
      })
    }
  }
}
