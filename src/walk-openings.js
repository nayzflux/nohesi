// A measured hillside ramp can cross a retaining wall, or run along
// the edge of a street several metres higher. Reserve a pedestrian
// corridor at this elevation only. The driving surface is never cut.
import { raw, size, tileId } from './lyon.js'
import { pathProfiles, pathMeasurement } from './path-profiles.js'
import { walkSurvey } from './walk-survey.js'
import survey from './map/walk-survey.js'
import { reserve } from './clearance.js'

const sectors=new Map()
const empty=[]
function profile(key) {
  if(!survey[key])return empty
  if(sectors.has(key))return sectors.get(key)
  const paths=raw(key)?.[4]
  if(!paths)return empty
  const tile={key,paths},segments=[]
  for(const path of pathProfiles(tile)){
    const measured=pathMeasurement(path)
    const w=measured??walkSurvey(tile,path)
    if(!w?.levels?.length)continue
    const scale=measured?.01:.1
    let a
    for(let i=0;i<w.levels.length;i++){
      const b={x:w.points[i*2]/10,z:w.points[i*2+1]/10,
        y:w.levels[i]*scale,half:(w.widths?.[i]??w.width)/2}
      if(a) {
        const len=Math.hypot(b.x-a.x,b.z-a.z)
        if(len>.05){
          const dx=(b.x-a.x)/len,dz=(b.z-a.z)/len
          const pad=Math.max(a.half,b.half)+.065
          segments.push({a,b,dx,dz,width:pad,len,grade:(b.y-a.y)/len,
            x:(a.x+b.x)*.5,z:(a.z+b.z)*.5,r:len*.5+pad})
        }
      }
      a=b
    }
  }
  sectors.set(key,segments)
  return segments
}

export function walkNear(x,z,r){
  const key=tileId(x,z)
  let result
  const reach=1+Math.floor(r/size)
  for(let i=-reach;i<=reach;i++)for(let j=-reach;j<=reach;j++){
    for(const s of profile(key+i*1000+j)){
      if(Math.abs(x-s.x)>s.r+r||Math.abs(z-s.z)>s.r+r)continue
      const u=x-s.a.x,v=z-s.a.z
      if(Math.abs(v*s.dx-u*s.dz)<r+s.width)(result??=[]).push(s)
    }
  }
  return result??empty
}

export function walkClearance(batch,runs,pad=.022,bottom=.064,top=3.1) {
  return runs.length?reserve(batch,{roads:runs,margin:pad,bottom,top}):batch
}

// Compute a continuous sill along the exposed side of a retained bank.
// Sample against each end as well as the centre of mitred walk segments.
// Lowering the top *and* its buttress keeps the rendered stone and the
// physical wall together, including narrow corners between two ramps.
export function bankProfile(a,b,runs) {
  if(!runs.length)return [a,b]
  const len=Math.hypot(b[0]-a[0],b[2]-a[2])
  const count=Math.max(1,Math.ceil(len/.36))
  const stations=[]
  let changed=false
  for(let i=0;i<=count;i++) {
    const p=a.map((n,k)=>n+(b[k]-n)*i/count)
    for(const s of runs) {
      const along=(p[0]-s.a.x)*s.dx+(p[2]-s.a.z)*s.dz
      const t=Math.max(0,Math.min(s.len,along))
      const half=s.a.half+(s.b.half-s.a.half)*t/s.len
      const gap=Math.hypot(p[0]-s.a.x-t*s.dx,p[2]-s.a.z-t*s.dz)-half
      if(gap>1.8)continue
      const h=s.a.y+t*s.grade
      // An unrelated bridge or deeply buried path is not a cut in this bank.
      if(h<p[1]-.12||h>p[3]+.28)continue
      const cap=Math.max(p[1],h-.085+Math.max(0,gap-.54)*6)
      if(cap<p[3]){p[3]=cap;changed=true}
    }
    const last=stations.at(-1),prev=stations.at(-2)
    if(prev&&Math.abs(prev[3]-2*last[3]+p[3])<.001&&
       Math.abs(prev[3]+(p[3]-prev[3])*Math.hypot(last[0]-prev[0],last[2]-prev[2])/
          Math.hypot(p[0]-prev[0],p[2]-prev[2])-last[3])<.001)stations.pop()
    stations.push(p)
  }
  return changed?stations:[a,b]
}
