import { segmentAt } from './road.js'
import { sample, surfaceY, roadAt } from './surface.js'

// Keep the stations fixed in *route* space. Moving the GPS cursor, or
// rebuilding a different window of the same route, never moves a vertex.
export const spacing = .5
const radius = 10
const weights = Array.from({length:radius}, (_,i) => (1-((i+1)/(radius+1))**2)**3)
const weight = 1+2*weights.reduce((a,b)=>a+b,0)
const mix = (a,b,t) => a+(b-a)*t

// Points are already in the selected lane. Resample by metres before
// filtering, so short junction pieces have no more weight than long ones.
function at(points,d) {
  let lo=0, hi=points.length-1
  while (lo+1<hi) {
    const m=(lo+hi)>>1
    if(points[m].at<=d)lo=m
    else hi=m
  }
  const a=points[lo], b=points[hi]
  const t=(d-a.at)/(b.at-a.at||1)
  return {x:mix(a.x,b.x,t),z:mix(a.z,b.z,t),y:mix(a.y,b.y,t),s:t<.5?a.s:b.s,at:d}
}

function centre(points,p,end,grid,k) {
  let x=p.x, z=p.z
  // Symmetric support shrinks towards each terminal, pinning both ends.
  const step=Math.min(spacing,p.at/radius,(end-p.at)/radius)
  for(let i=1;i<=radius;i++){
    const a=step===spacing?grid[k-i]:at(points,p.at-i*step)
    const b=step===spacing?grid[k+i]:at(points,p.at+i*step)
    x+=(a.x+b.x)*weights[i-1]
    z+=(a.z+b.z)*weights[i-1]
  }
  return {x:x/weight,z:z/weight,y:p.y,at:p.at,q:Number.isFinite(p.s)?segmentAt(p.s):null}
}

function lift(p,x,z) {
  if(!p.q)return p.y
  // Look at the route's deck first. A sample just beyond its mitre may
  // belong to the next section or to an intersecting carriageway.
  const local=sample(p.q,x,z)
  const inside=local.inside && Math.abs(local.c)<=local.half
  // A slip lane can be over a metre above the profile before its
  // surface blends into the main road. Prefer its own axis at the join.
  const hit=inside?null:roadAt(x,z,p.y,1.5,1.5)
  const y=hit?.y??surfaceY(p.q,x,z)
  // The blend can switch branches at an isolated point between slip roads
  // (notably the eastern ring). Keep the route's deck through such spikes.
  const tolerance=inside||hit?.q.id===p.q.id ? .85 : .5
  return Math.abs(y-p.y)>tolerance?p.y:y
}

// Return shared left/centre/right rows. The centre column keeps a crown or
// grade change from turning a wide quad into a diagonal across the asphalt.
export function guidePath(points,from=0,to=Infinity) {
  if(points.length<2)return []
  const end=points.at(-1).at
  if(!(end>0))return []
  const first=Math.max(0,Math.floor(from/spacing)-2)
  const last=Math.min(Math.ceil(end/spacing),Math.ceil(to/spacing)+2)
  const path=[],grid=[]
  // Neighbouring windows share all but one sample of the filter kernel.
  const base=Math.max(0,first-radius)
  for(let i=base;i<=last+radius&&i*spacing<=end;i++)grid.push(at(points,i*spacing))
  for(let i=first;i<=last;i++){
    const d=Math.min(end,i*spacing)
    if(d<end && end-d<spacing*.4)continue
    path.push(centre(points,grid[i-base]??at(points,end),end,grid,i-base))
  }
  const rows=[]
  for(let i=0;i<path.length;i++){
    const p=path[i]
    if(p.at<from||p.at>to)continue
    const a=path[i-1]??p,b=path[i+1]??p
    const u=Math.hypot(p.x-a.x,p.z-a.z),v=Math.hypot(b.x-p.x,b.z-p.z)
    const ux=u>1e-6?(p.x-a.x)/u:0,uz=u>1e-6?(p.z-a.z)/u:0
    const vx=v>1e-6?(b.x-p.x)/v:0,vz=v>1e-6?(b.z-p.z)/v:0
    const length=Math.hypot(ux+vx,uz+vz)
    if(length<1e-5)continue
    // At a hairpin shorten the inside mitre before neighbouring sections
    // can cross. At most 45% of a chord can be consumed at either end.
    const bend=Math.abs(ux*vz-uz*vx)/(1+ux*vx+uz*vz+1e-10)
    const half=bend>0?Math.min(.67,.45*Math.min(u,v)/bend):.67
    const nx=-(uz+vz)*half/length,nz=(ux+vx)*half/length
    const column=k=>{
      const x=p.x+nx*k,z=p.z+nz*k
      return [x,lift(p,x,z)+.047,z]
    }
    rows.push({at:p.at,left:column(-1),middle:column(0),right:column(1)})
  }
  return rows
}
