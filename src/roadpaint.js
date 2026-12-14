import { tileId, unpack } from './lyon.js'
import { nearest, network } from './road.js'
import { surfaceY } from './surface.js'
import { slices } from './polygons.js'
import { decal } from './map-mesh.js'
import { paintShape, publicLane, axisFor, clearOfCrossings, routeStamp } from './roadpaint-core.js'
import paint, { strokes } from './map/roadpaint.js'

// Compiled into street packs. Keep the survey in dev/offline builds only.
const source=typeof __STREET_VERSION__==='undefined'||!__STREET_VERSION__ ? paint : null
const strokeData=typeof __STREET_VERSION__==='undefined'||!__STREET_VERSION__ ? strokes : null
let tiles,lines
const validated=new Map()
const empty=[]

export function photoPaint(key){
  if(!source)return empty
  if(validated.has(key))return validated.get(key)
  tiles??=unpack(source)
  if(!tiles[key])return empty
  const result=[]
  for(const row of tiles[key]){
    const mark=paintShape(row)
    const axis=axisFor(mark,row[8],row[9]/10)
    if(!axis||Math.abs(axis.y-row[9]/10)>.22)continue
    result.push({...mark,axis,confidence:row[7]/100})
  }
  validated.set(key,result)
  return result
}

// Suppress a procedural yield only if a photographed row occupies the
// very same approach, at its own deck level and with a clear crossing.
export function paintYield(p,dir,batch,crossings) {
  const q=p.segment
  const t=p.s-q.s
  const x=q.a.x+t*q.dx,z=q.a.z+t*q.dz
  const key=tileId(x,z)
  for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++){
    for(const m of photoPaint(key+i*1000+j)){
      if(m.kind||Math.hypot(m.x-x,m.z-z)>6.2||Math.abs(m.axis.y-p.y)>1.3)continue
      if(m.axis.segment.id!==q.id&&Math.abs(q.dx*m.dx+q.dz*m.dz)>.44)continue
      if(!q.one&&((m.z-z)*q.dx-(m.x-x)*q.dz)*dir<-.35)continue
      if(clearOfCrossings(m,m.axis.y,crossings))return true
    }
  }
  return false
}

export function paintArrows(tile,batch,crossings){
  for(const m of photoPaint(tile.key)){
    const {x,z,dx,dz,axis}=m
    if(!clearOfCrossings(m,axis.y,crossings))continue
    const id=axis.segment.id
    // Short, separately lifted facets stay on crests. If this particular
    // route was superseded, drop the complete stencil instead of a fragment.
    const faces=[]
    let stale=false
    for(const poly of m.polys){
      const parts=m.kind?slices(poly,x,z,dx,dz,.65,null):[poly]
      for(const piece of parts){
        const top=piece.map(([X,Z])=>{
          const p=nearest(X,Z,-1,13,id,axis.y,publicLane,-.07)
          if(!p){stale=true;return}
          return [X,surfaceY(p.segment,X,Z)+.017,Z]
        })
        for(let i=1;i+1<top.length;i++)faces.push([top[0],top[i],top[i+1]])
      }
    }
    if(!stale)for(const [a,b,c] of faces)batch.face(a,b,c,null,0xf2eee3,decal)
  }
}

// The normal street clipping still controls the clear intervals at every
// junction. Only retire procedural dashes over an evidenced span, including
// the measured empty space between consecutive dashes.
export function observedIntervals(q,lane,intervals,band){
  if(!intervals.length||!strokeData||!publicLane(q))return intervals
  lines??=unpack(strokeData)
  const data=lines[q.id]
  if(!data)return intervals
  const route=network[q.id]
  if(!route||routeStamp(route)!==data[0])return intervals
  const s=q.s-route.start
  const strokes=data[1][q.lanes*10+lane]
  if(!strokes)return intervals
  let i=0,hi=strokes.length
  while(i<hi){
    const j=(i+hi)>>>1
    if(strokes[j][1]/100+13<s)i=j+1
    else hi=j
  }
  let free=intervals
  for(;i<strokes.length;i++){
    const [A,B,D,W,,period]=strokes[i]
    if(A/100>s+q.len+13)break
    const a=(A/100-s)/q.len,b=(B/100-s)/q.len
    const bleed=period?Math.max(.16,(period-B+A)/200+.11):.38
    const left=a-bleed/q.len,right=b+bleed/q.len
    if(left>=1||right<=0)continue
    for(const [u,v] of intervals){
      const start=Math.max(a,u),end=Math.min(b,v)
      if((end-start)*q.len>.012)band(start,end,2*lane/q.lanes-1,
        (D-W*.5)/100,(D+W*.5)/100,.012,.012,0xeee9d9)
    }
    const next=[]
    for(const [u,v] of free){
      if(u<left)next.push([u,Math.min(v,left)])
      if(v>right)next.push([Math.max(u,right),v])
    }
    free=next
  }
  return free
}
