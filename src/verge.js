import { pathBeds } from './excavation.js'
import { addBreaklines } from './breaklines.js'
// Constrain only cells touched by a street. Every other cell keeps the
// surveyed terrain. The same triangles are used by tyres and by the renderer.
import { roadTiles } from './road.js'
import { shapes } from './pavement.js'
import { clip, subtract, contains, area } from './polygons.js'
import { sample, surfaceY } from './surface.js'

// In small steps, so a tile can be cut over several frames. `stale` says that
// the answer is no longer wanted: someone has worked it out in one go meanwhile.
export function* borderSteps(tile, h, openings, stride, count, stale) {
  const {x0,z0,key}=tile, n=count+1
  const cells=new Map(), result=new Map(), structures=new Set(), bores=new Set(), caps=new Map()
  // A road lives with its midpoint, sometimes across the tile boundary.
  for(let di=-1;di<=1;di++)for(let dj=-1;dj<=1;dj++){
    for(const q of roadTiles.get(key+di*1000+dj)??[]){
      yield
      if(stale?.())return null
      // A deck does not cut the ground under it. A bore keeps its hillside.
      if(q.bridge||q.tunnel){
        // A neighbouring street's kerb can end in a portal or on a bridge
        // abutment. Keep the existing clearance there, above AND below a
        // bore. Pinning to the kerb would pull the hillside into the tube.
        const {a,b,dx,dz,len}=q
        const r=Math.max(q.width,a.half??0,b.half??0)+stride*.72
        const first=Math.max(0,Math.floor((Math.min(a.x,b.x)-r-x0)/stride))
        const last=Math.min(count-1,Math.floor((Math.max(a.x,b.x)+r-x0)/stride))
        const top=Math.max(0,Math.floor((Math.min(a.z,b.z)-r-z0)/stride))
        const bottom=Math.min(count-1,Math.floor((Math.max(a.z,b.z)+r-z0)/stride))
        for(let j=top;j<=bottom;j++)for(let i=first;i<=last;i++){
          const x=x0+(i+.5)*stride-a.x,z=z0+(j+.5)*stride-a.z
          const t=Math.max(0,Math.min(len,x*dx+z*dz))
          if((x-t*dx)**2+(z-t*dz)**2<r*r){
            const k=j*n+i
            structures.add(k)
            // Cutting into a bank below a bridge is safe. Guard only
            // tunnel roofs close enough to be exposed by the flight.
            if(q.tunnel && Math.min(h[k],h[k+1],h[k+n],h[k+n+1])<a.y+q.grade*t+9.2)bores.add(k)
          }
        }
        continue
      }
      const {lane,walk}=shapes(q)
      for(const list of [lane,walk])for(const shape of list){
        const [l,r,t,b]=shape.box
        const first=Math.max(0,Math.floor((l-x0)/stride))
        const last=Math.min(count-1,Math.floor((r-x0)/stride))
        const top=Math.max(0,Math.floor((t-z0)/stride))
        const end=Math.min(count-1,Math.floor((b-z0)/stride))
        if(first>last||top>end)continue
        const edge={q,p:shape.p,walk:list===walk}
        for(let j=top;j<=end;j++)for(let i=first;i<=last;i++){
          const k=j*n+i
          if(openings?.has(k))continue
          // Keep the ground in a trench below an untagged elevated approach.
          const y=sample(q,x0+(i+.5)*stride,z0+(j+.5)*stride).y
          // If only one corner touches the upper pavement, subtracting
          // its whole footprint would open the lower bank to the sky.
          // Keep the continuous cut bed, as at a bridge abutment.
          if(y>Math.min(h[k],h[k+1],h[k+n],h[k+n+1])+1.65){
            structures.add(k)
            // The high side of a trench may carry a blended junction,
            // lower than the raw profile used for the initial cut. Keep
            // both ground triangles and lower only vertices on that lane.
            if(!edge.walk)for(const m of [k,k+1,k+n,k+n+1]){
              const x=x0+(m%n)*stride,z=z0+Math.floor(m/n)*stride
              const p=sample(q,x,z)
              if(!p.inside || Math.abs(p.c)>p.half)continue
              const roof=surfaceY(q,x,z)-.075
              if(roof<h[m])caps.set(m,Math.min(caps.get(m)??Infinity,roof))
            }
            continue
          }
          if(!cells.has(k))cells.set(k,[])
          cells.get(k).push(edge)
        }
      }
    }
  }
  // Apply after classification so one cut cannot turn its neighbours
  // into additional trench cells.
  // In a trench, the upper wall already retains the bank. Corners
  // outside the old road-only cut can still stick up through the lower
  // sidewalk. Recess just the triangles that touch that sidewalk.
  for(const k of structures){
    const edges=cells.get(k)
    if(!edges)continue
    for(const edge of edges){
      if(!edge.walk)continue
      const x=x0+(k%n)*stride,z=z0+Math.floor(k/n)*stride
      const y=sample(edge.q,x+stride*.5,z+stride*.5).y
      const corners=[k,k+1,k+n,k+n+1]
      if(!corners.some(m=>h[m]>y+.2)||corners.every(m=>h[m]>y+.2))continue
      if(!clip([[x,z],[x+stride,z],[x+stride,z+stride],[x,z+stride]],edge.p))continue
      for(const m of corners){
        if(h[m]<=y+.04||h[m]-y>5.5)continue
        const p=sample(edge.q,x0+(m%n)*stride,z0+Math.floor(m/n)*stride)
        caps.set(m,Math.min(caps.get(m)??Infinity,p.y-.04))
      }
    }
  }
  for(const [m,y] of caps)h[m]=y
  let cutCells=0
  for(const [k,edges] of cells){
    if(++cutCells%6===0){
      yield
      if(stale?.())return null
    }
    const x=x0+(k%n)*stride,z=z0+Math.floor(k/n)*stride
    // Keep an unbroken bed at approach transitions. It has already been
    // lowered by the cut, or raised above a deep tunnel.
    if(structures.has(k))continue
    const a=[x,z],b=[x+stride,z],c=[x+stride,z+stride],d=[x,z+stride]
    let parts=[[a,b,c],[a,c,d]], cut=false
    for(const e of edges){
      const rest=[]
      for(const p of parts){
        if(!clip(p,e.p)){rest.push(p);continue}
        cut=true
        rest.push(...subtract(p,e.p,e))
      }
      parts=rest
      if(!parts.length)break
    }
    if(!cut)continue
    const triangles=[]
    result.set(k,triangles)
    function vertex([u,v]){
      const f=(u-x)/stride,g=(v-z)/stride
      const base=h[k]*(1-Math.max(f,g))+h[k+n+1]*Math.min(f,g)+(f>g?h[k+1]:h[k+n])*Math.abs(f-g)
      let y=Infinity
      for(const e of edges) {
        if(!contains(e.p,u,v,.00001))continue
        const target=surfaceY(e.q,u,v)+(e.walk?.103:-.018)
        if(target<base+1.65)y=Math.min(y,target)
      }
      return [u,y===Infinity?base:y,v]
    }
    // A convex subtraction extends its cut line beyond the actual kerb.
    // Split the neighbouring polygon at those T-junctions as well. If a
    // new vertex is on a grid edge, interpolate between the two shared
    // endpoints there (the adjacent cell may not have that vertex).
    const points=parts.flat().map(vertex)
    const free=([u,,v])=>!edges.some(e=>contains(e.p,u,v,.00001))
    for (const pt of points) {
      const axis=pt[0]===x||pt[0]===x+stride?0:pt[2]===z||pt[2]===z+stride?2:-1
      if(axis===-1||!free(pt))continue
      const dir=2-axis
      let a,b
      for (const p of points) {
        if (p[axis]!==pt[axis])continue
        const t=p[dir]-(dir?z:x)
        if(t>1e-6&&t<stride-1e-6&&free(p))continue
        if(p[dir]<pt[dir]&&(!a||p[dir]>a[dir]))a=p
        if(p[dir]>pt[dir]&&(!b||p[dir]<b[dir]))b=p
      }
      if(a&&b)pt[1]=a[1]+(b[1]-a[1])*(pt[dir]-a[dir])/(b[dir]-a[dir])
    }
    let start=0
    for(const p of parts){
      const pts=points.slice(start,start+p.length)
      start+=p.length
      if(area(p)<1e-5)continue
      const ring=[]
      for(let j=0;j<pts.length;j++){
        const a=pts[j],b=pts[(j+1)%pts.length],dx=b[0]-a[0],dz=b[2]-a[2]
        const len=dx*dx+dz*dz, cuts=[]
        ring.push(a)
        for(const v of points){
          const x=v[0]-a[0],z=v[2]-a[2],t=x*dx+z*dz
          if(t>1e-6 && t<len-1e-6 && Math.abs(x*dz-z*dx)<1e-6)cuts.push([t,v])
        }
        let last=0
        for(const [t,v] of cuts.sort((a,b)=>a[0]-b[0]))if(t-last>1e-6){
          last=t
          ring.push(v)
        }
      }
      if(ring.length===pts.length){
        for(let j=1;j+1<pts.length;j++)triangles.push(pts[0],pts[j+1],pts[j])
      }else{
        const mid=[0,0,0]
        for(const p of pts)for(let i=0;i<3;i++)mid[i]+=p[i]/pts.length
        for(let j=0;j<ring.length;j++)triangles.push(mid,ring[(j+1)%ring.length],ring[j])
      }
    }
  }
  if(stride===2&&count===120){
    yield
    if(stale?.())return null
    pathBeds(tile,h,result,openings,bores)
    yield
    if(stale?.())return null
    addBreaklines(tile,h,result,openings,cells,structures)
  }
  return result
}

export function borders(tile, h, openings, stride, count) {
  const steps=borderSteps(tile,h,openings,stride,count)
  let step
  do step=steps.next()
  while(!step.done)
  return step.value
}

export function vergeHeight(triangles,x,z) {
  for(let i=0;i<triangles.length;i+=3) {
    const a=triangles[i],b=triangles[i+1],c=triangles[i+2]
    const u=b[0]-a[0],v=b[2]-a[2],p=c[0]-a[0],q=c[2]-a[2]
    const det=u*q-v*p
    if(Math.abs(det)<1e-9)continue
    const m=((x-a[0])*q-(z-a[2])*p)/det
    const n=((z-a[2])*u-(x-a[0])*v)/det
    if(m>=-1e-6&&n>=-1e-6&&m+n<=1.000001)return a[1]+m*(b[1]-a[1])+n*(c[1]-a[1])
  }
}
