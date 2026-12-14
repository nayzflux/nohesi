import { segmentAt } from './road.js'
import { sample, surfaceY, roadAt, kerb, partners } from './surface.js'
import { streetSurface } from './pavement.js'
import { vergeHeight } from './verge.js'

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

// Where a ramp meets a higher profile, the asphalt triangles interpolate
// the blend between their corners. Sample those same facets in the rare
// sections where the analytic height is far from the surveyed profile.
const facets=new WeakMap()
function asphaltHeight(q,x,z) {
  if(!facets.has(q)){
    const triangles=[],asphalt={}
    streetSurface(q,{prop(){},face(a,b,c,d,ink,material){
      if(material===asphalt)triangles.push(a,b,c)
    }},asphalt)
    facets.set(q,triangles)
  }
  return vergeHeight(facets.get(q),x,z)
}

function lift(p,x,z,edge=false) {
  if(!p.q)return p.y
  // Look at the route's deck first. A sample just beyond its mitre may
  // belong to the next section or to an intersecting carriageway.
  const local=sample(p.q,x,z)
  const inside=local.inside && Math.abs(local.c)<=local.half
  // A slip lane can be over a metre above the profile before its
  // surface blends into the main road. Prefer its own axis at the join.
  const hit=inside?null:roadAt(x,z,p.y,1.5,1.5)
  if(edge&&hit?.walk)return undefined
  const y=hit?.y??surfaceY(p.q,x,z)
  const owner=hit?.q??p.q
  // At the outer edge a triangle can straddle two levels even if its
  // centre samples exactly on the analytic grade.
  const seam=edge && partners(owner).some(q=>Math.abs(sample(q,x,z).y-y)>1)
  if(seam || Math.abs(sample(owner,x,z).y-y)>.85){
    const reach=seam?.55:kerb
    let paved=asphaltHeight(owner,x,z)
    // At a merge the renderer clips the weaker lane against the stronger
    // one. Its footprint can still contain this point even though the
    // actual triangle belongs to the through lane. Stay on this deck.
    if(paved===undefined && inside){
      const lane=roadAt(x,z,y,reach,reach)
      if(lane && !lane.walk && lane.q!==owner)paved=asphaltHeight(lane.q,x,z)
    }
    // Larger discrepancies can be the emerging upper branch of the
    // junction. Do not follow it up and back down across adjacent rows.
    if(paved!==undefined&&Math.abs(paved-y)<reach&&Math.abs(paved-p.y)<.85)return paved
  }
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
    const middle=[p.x,lift(p,p.x,p.z)+.047,p.z]
    const edge=sign=>{
      // On the inside of a tight turn smoothing may bring just one rail
      // across the kerb. Clip that rail back without moving the centreline.
      let low=0,high=1,point=middle
      for(let j=0;j<7;j++){
        const k=j?(low+high)*.5:1
        const x=p.x+nx*k*sign,z=p.z+nz*k*sign
        const y=lift(p,x,z,true)
        if(y===undefined)high=k
        else{
          point=[x,y+.047,z]
          if(!j)break
          low=k
        }
      }
      return point
    }
    rows.push({at:p.at,left:edge(-1),middle,right:edge(1)})
  }
  return rows
}
