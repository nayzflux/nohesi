// Official SYTRAL journey variants are directional. Index the active
// polylines once in the local preview, never in the offline game bundle.
const base='https://data.grandlyon.com/fr/geoserv/ogc/features/v1/collections/sytral:tcl_sytral.tclligne'
const options='_2_0_0/items?f=application/geo%2Bjson&limit=5000&sortby=gid&crs=EPSG:4171'
export async function fetchLines(){
  const collections=await Promise.all(['bus','tram'].map(async mode=>{
    const response=await fetch(base+mode+options,{signal:AbortSignal.timeout(30000)})
    if(!response.ok)throw Error('SYTRAL HTTP '+response.status)
    return (await response.json()).features
  }))
  return lineIndex(collections.flat())
}

export function lineIndex(features){
  const index=new Map()
  for(const {properties:p,geometry:g} of features){
    if(!g||!p.ligne)continue
    const parts=g.type==='LineString'?[g.coordinates]:g.type==='MultiLineString'?g.coordinates:[]
    for(const coords of parts){
      let last
      const points=[]
      for(const [lon,lat] of coords){
        const x=(lon-4.83365)*77800,z=(45.7578-lat)*111140
        const length=last?Math.hypot(x-last.x,z-last.z):0
        if(last&&length<.2)continue
        last={x,z,s:(last?.s??0)+length}
        points.push(last)
      }
      if(points.length<2)continue
      const line=p.ligne.trim()
      if(!index.has(line))index.set(line,[])
      index.get(line).push({points,id:p.code_trace,dir:p.sens==='Aller'?1:p.sens==='Retour'?-1:0})
    }
  }
  return index
}

function candidates(points,p,max){
  const result=[]
  for(let i=1;i<points.length;i++){
    const a=points[i-1],b=points[i]
    if(p.x<Math.min(a.x,b.x)-max||p.x>Math.max(a.x,b.x)+max||
       p.z<Math.min(a.z,b.z)-max||p.z>Math.max(a.z,b.z)+max)continue
    const len=b.s-a.s,dx=(b.x-a.x)/len,dz=(b.z-a.z)/len
    const u=Math.max(0,Math.min(len,(p.x-a.x)*dx+(p.z-a.z)*dz))
    const d=Math.hypot(a.x+dx*u-p.x,a.z+dz*u-p.z)
    if(d>max)continue
    const yaw=Math.atan2(dx,-dz)
    result.push({s:a.s+u,d,yaw})
  }
  return result
}

// SIRI destination areas are not platform IDs. Use line, direction, both
// GPS reports and their order along the trace, even on a self-crossing loop.
export function matchLine(index,v,prev){
  const separation=prev?Math.hypot(v.x-prev.x,v.z-prev.z):0
  const moving=prev&&prev.line===v.line&&separation>3&&separation<(v.tram?1250:800)
  let best=Infinity,match
  for(const route of index.get(v.line)??[]){
    const now=candidates(route.points,v,v.tram?25:32)
    if(!now.length)continue
    const prior=moving?candidates(route.points,prev,35):[]
    // Some official return journeys (e.g. C9, TB11) list vertices
    // in the same order as the outbound line. Geometry order and public
    // direction are separate. Score both orders against actual motion.
    for(const p of now)for(const sign of [1,-1]){
      let cost=p.d*p.d
      if(route.dir&&v.dir&&route.dir!==v.dir)cost+=320
      if(v.bearing!=null)cost+=42*(1-sign*Math.cos(p.yaw-v.bearing*Math.PI/180))
      if(prev?.trace?.id===route.id && prev.dir===v.dir){
        cost-=12
        if(sign!==prev.trace.sign)cost+=moving?25:100
      }
      if(moving){
        let distanceCost=700
        for(const q of prior){
          const ds=sign*(p.s-q.s)
          if(ds<.5||ds>Math.min(v.tram?1350:900,2*separation+48))continue
          distanceCost=Math.min(distanceCost,q.d*q.d*.8+.015*(ds-separation)**2)
        }
        cost+=distanceCost
      }
      if(cost<best){best=cost;match={...p,route,sign}}
    }
  }
  if(!match)return
  const {route,s,sign}=match
  // Only relay the local interval, in decimetres, including the rear of
  // an articulated tram. Linear segments can extend outside this window.
  const path=[]
  const first=sign>0?0:route.points.length-1
  for(let i=first;i>=0&&i<route.points.length;i+=sign){
    const p=route.points[i]
    if(sign*(route.points[i+sign]?.s-s)<(v.tram?-1390:-940))continue
    if(sign*(route.points[i-sign]?.s-s)>30)break
    path.push(Math.round(10*sign*(p.s-s)),Math.round(10*p.x),Math.round(10*p.z))
  }
  return {id:route.id,sign,path}
}
