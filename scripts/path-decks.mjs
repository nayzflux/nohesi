// Compile a shared vertical profile across OSM way splits and tile borders.
// Input and output use the decimetre grid of the offline Lyon survey.
import { writeFileSync } from 'node:fs'
import tiles from '../src/map/tiles.js'
import { raw,release } from '../src/lyon.js'
import { nearbySegments } from '../src/road.js'
import { sample } from '../src/surface.js'
import { ground } from '../src/terrain.js'
import { prism } from '../src/clearance.js'

const ways=[], ends=new Map(), graph=new Map()
const kinds=['tram','rail','cycleway','footway','path','pedestrian']
const key=(kind,x,z)=>kind+'/'+x+'/'+z
for(const tile of Object.keys(tiles).map(Number)){
  for(const [index,[kind,w,bridge,p,h]] of raw(tile)[4].entries()){
    if(!kinds.includes(kind)||p.length<4)continue
    const a=key(kind,p[0],p[1]), b=key(kind,p.at(-2),p.at(-1))
    if(bridge && h){
      ends.set(a,h[0])
      ends.set(b,h.at(-1))
    }
    ways.push({kind,w,bridge,p,h,tile,index,a,b,original:p})
  }
  release(tile)
}

const links=new Map()
for(const way of ways){
  const {kind,a,b,p}=way
  if(way.bridge||way.h)continue
  const len=Math.hypot(p[0]-p.at(-2),p[1]-p.at(-1))
  if(len>250||p.length>10||len<1)continue
  for(const [from,to] of [[a,b],[b,a]]){
    if(!links.has(from))links.set(from,[])
    links.get(from).push({to,way,len})
  }
}

// Only join a short chain if both ends land on known decks of the same
// type and grade. Never continue along an arbitrary branch down to a quay.
function connect(from,here,length,chain){
  for(const edge of links.get(here)??[]){
    if(edge.to===from||chain.includes(edge)||length+edge.len>250)continue
    const path=[...chain,edge], total=length+edge.len
    if(!ends.has(edge.to)){
      if(path.length<3 && links.get(edge.to).length===2)connect(from,edge.to,total,path)
      continue
    }
    const start=ends.get(from), rise=ends.get(edge.to)-start
    if(Math.abs(rise)>total*.09)continue
    let at=0
    for(const {way,to,len} of path){
      const p=way.p
      way.h=p.filter((_,i)=>i%2===0).map((_,i)=>{
        const u=Math.hypot(p[i*2]-p[0],p[i*2+1]-p[1])/len
        return start+rise*(at+len*(to===way.b?u:1-u))/total
      })
      at+=len
    }
  }
}
for(const from of ends.keys())connect(from,from,0,[])

// Follow uninterrupted, nearly straight bridge runs through arbitrary way
// splits. Never branch onto a ramp. Work in metres inside the fitted frame.
const decks=ways.filter(w=>w.h && ['tram','cycleway','footway'].includes(w.kind))
const at=new Map()
for(const way of decks)for(const id of [way.a,way.b]){
  if(!at.has(id))at.set(id,[])
  at.get(id).push(way)
}
function run(seed){
  const chain=[seed]
  const [x,z]=seed.p
  const dx=seed.p.at(-2)-x,dz=seed.p.at(-1)-z,len=Math.hypot(dx,dz)
  if(len<5)return
  const u=dx/len,v=dz/len
  const offset=(X,Z)=>((Z-z)*u-(X-x)*v)/10
  const along=(X,Z)=>((X-x)*u+(Z-z)*v)/10
  for(let id of [seed.a,seed.b]){
    while(at.get(id)?.length===2){
      const next=at.get(id).find(q=>!chain.includes(q))
      if(!next||next.p.some((x,i,p)=>!(i%2)&&Math.abs(offset(x,p[i+1]))>2))break
      chain.push(next)
      id=next.a===id?next.b:next.a
    }
  }
  let lo=Infinity,hi=-Infinity
  for(const {p} of chain)for(let i=0;i<p.length;i+=2){
    const t=along(p[i],p[i+1])
    lo=Math.min(lo,t)
    hi=Math.max(hi,t)
  }
  return {chain,offset,along,u,v,lo,hi}
}

// Only unify actually co-travelling strips. Proximity at a single crossing
// or a parallel bridge on a different level is insufficient.
const bundles=[]
for(const seed of decks){
  if(seed.kind!=='tram'||seed.deck)continue
  const r=run(seed)
  if(!r||r.hi-r.lo<25)continue
  const {offset,along,lo,hi,u,v}=r
  const spans=new Map()
  for(const w of decks){
    if(w.deck)continue
    const {p}=w
    const a=along(...p.slice(0,2)),b=along(...p.slice(-2))
    if(Math.max(a,b)<lo-.5||Math.min(a,b)>hi+.5||Math.abs(b-a)<.3)continue
    const d=offset(p[0],p[1]),e=offset(...p.slice(-2))
    if(Math.abs(d)>12||Math.abs(d-e)>Math.max(.15,.12*Math.abs(a-b)))continue
    spans.set(w,{a,b,d:(d+e)/2})
  }
  const peer=(kind,from,to)=>[...spans].filter(([w,s])=>w.kind===kind&&s.d>=from&&s.d<=to)
  for(const sign of [-1,1]){
    const lane=(kind,from,to)=>sign>0?peer(kind,from,to):peer(kind,-to,-from)
    const strips=[lane('tram',-1.6,1.6),lane('tram',2.4,5),lane('cycleway',5,8),lane('footway',7,11)]
    if(!strips.every(list=>list.reduce((d,[,s])=>d+Math.abs(s.b-s.a),0)>(hi-lo)*.75))continue
    const profile=strips[0].flatMap(([w])=>w.h.map((h,i)=>[along(w.p[2*i],w.p[2*i+1]),h]))
    if(strips.flat().some(([w])=>w.h.some((h,i)=>{
      const t=along(w.p[2*i],w.p[2*i+1])
      return !profile.some(([d,y])=>Math.abs(t-d)<8&&Math.abs(h-y)<11)
    })))continue
    const width=Math.max(...strips[3].map(([w,s])=>sign*s.d+(w.w/20||.875)))
    const slab=[+(-v*sign).toFixed(6),+(u*sign).toFixed(6),+width.toFixed(2)]
    const bundle={members:[],along}
    for(const [i,list] of strips.entries())for(const [w,s] of list){
      // Extrude the common slab once. Fit railings only at the two
      // exposed edges and the separation between cycles and tracks.
      const outward=sign*Math.sign(s.b-s.a)
      w.deck=[i===2?0:i===0?-outward:outward,...(i===0?slab:[])]
      bundle.members.push(w)
    }
    bundles.push(bundle)
    break
  }
}

// Continue a raised end up to the nearest at-grade crossing. Leave the
// rest of a long way draped on the original terrain. Intersect the actual
// line, not a resampled road chord. Avoid extending the opposite bank
// where all four strips already reach the ground.
const untagged=ways.filter(w=>!w.h&&!w.bridge)
for(const bundle of bundles){
  const {members,along}=bundle
  const connected=new Map()
  for(const w of members)for(const id of [w.a,w.b])connected.set(id,connected.has(id)?null:w)
  const ramps=[]
  for(const [id,w] of connected){
    if(!w)continue
    const candidates=untagged.filter(q=>!q.h&&(q.a===id||q.b===id))
    if(candidates.length!==1)continue
    const next=candidates[0],reverse=next.b===id
    const p=reverse?reverseLine(next.p):next.p
    const x=p[0]/10,z=p[1]/10,y=(w.a===id?w.h[0]:w.h.at(-1))/10
    const split=nearbySegments(x,z,10).some(q=>{
      const s=sample(q,x,z)
      return s.inside&&Math.abs(s.c)<s.half+2.5&&s.y<y-2.6
    })
    if(!split)continue
    const anchor=[...p.slice(0,2)]
    let length=0,rest=[],end
    for(let i=2;i<p.length;i+=2){
      const X=p[i-2],Z=p[i-1],dx=p[i]-X,dz=p[i+1]-Z
      const len=Math.hypot(dx,dz)/10
      const steps=Math.ceil(len)
      for(let j=1;j<=steps;j++){
        const d=length+len*j/steps
        if(d>42)break
        const x=Math.round(X+dx*j/steps)/10,z=Math.round(Z+dz*j/steps)/10
        if(d<6)continue
        for(const q of nearbySegments(x,z,7)){
          const s=sample(q,x,z)
          if(!q.bridge&&!q.tunnel&&s.inside&&Math.abs(s.c)<s.half-.25&&Math.abs(s.y-y)<1.9){
            end=s.y
            anchor.push(Math.round(10*x),Math.round(10*z))
            rest=[...anchor.slice(-2),...p.slice(j===steps?i+2:i)]
            break
          }
        }
        if(end!==undefined)break
      }
      length+=len
      if(end!==undefined||length>42)break
      anchor.push(p[i],p[i+1])
    }
    if(end===undefined){
      if(length>28)continue
      end=ground(p.at(-2)/10,p.at(-1)/10)
      if(Math.abs(end-y)>2.2)continue
    }
    const p2=reverse?reverseLine(anchor):anchor
    if(rest.length>2)next.rest=reverse?reverseLine(rest):rest
    next.p=p2
    next.h=interpolate(p2,reverse?end:y,reverse?y:end)
    const delta=path=>along(...path.slice(-2))-along(path[0],path[1])
    const span=Math.hypot(p2.at(-2)-p2[0],p2.at(-1)-p2[1])/10
    if(Math.abs(delta(p2))>span*.85){
      next.deck=[w.deck[0]*Math.sign(delta(p2)*delta(w.p)),...w.deck.slice(1)]
    }else next.deck=[0]
    members.push(next)
    ramps.push(next)
  }
  for(const ramp of ramps){
    for(const other of untagged){
      if(other.h||other.kind!=='path'||other.p.length<8)continue
      const {p}=other
      const shares=(x,z)=>[0,ramp.p.length-2].some(i=>ramp.p[i]===x&&ramp.p[i+1]===z)
      const a=shares(p[0],p[1]),b=shares(...p.slice(-2))
      if(a===b)continue
      const start=ground(p[0]/10,p[1]/10),end=ground(p.at(-2)/10,p.at(-1)/10)
      if(Math.abs(end-start)>5)continue
      other.h=interpolate(p,start,end)
      other.joint={ramp,at:a?0:other.h.length-1}
    }
  }
}
function reverseLine(p){
  const out=[]
  for(let i=p.length-2;i>=0;i-=2)out.push(p[i],p[i+1])
  return out
}
function interpolate(p,y0,y1){
  const d=[0]
  for(let i=2;i<p.length;i+=2)d.push(d.at(-1)+Math.hypot(p[i]-p[i-2],p[i+1]-p[i-1]))
  return d.map(t=>10*(y0+(y1-y0)*t/d.at(-1)))
}

for(const way of ways){
  if(!way.h)continue
  const {kind,p,h,w}=way
  const half=(w/10 || (kind==='tram'||kind==='rail'?2.75:kind==='cycleway'?2.7:kind==='pedestrian'?4:1.75))/2
  const line=way.line=[]
  for(let i=0;i<p.length;i+=2){
    const x=p[i]/10,z=p[i+1]/10,y=h[i/2]/10
    let id=key(kind,p[i],p[i+1])
    // Identical plan coordinates can describe different storeys.
    if(graph.has(id) && Math.abs(graph.get(id).base-y)>1.5)id+='/'+h[i/2]
    if(!graph.has(id))graph.set(id,{x,y,z,base:y,edges:[]})
    const node=graph.get(id)
    node.y=Math.max(node.y,y)
    const prev=line.at(-1)
    line.push(node)
    if(!prev)continue
    const dx=x-prev.x,dz=z-prev.z,len=Math.hypot(dx,dz)
    if(len<.05)continue
    const limit=Math.max(Math.abs(prev.base-node.base),len*(kind==='tram'||kind==='rail'?.072:.108))
    prev.edges.push([node,limit])
    node.edges.push([prev,limit])
    const offset=half+.2
    // Check the whole concrete slab, including the space between rails,
    // paths and cycle lanes, against the lower carriageways.
    const [,nx=-dz/len,nz=dx/len,right=offset]=way.deck??[]
    const sides=n=>[-offset,right].map(t=>[n.x+t*nx,0,n.z+t*nz])
    const box=[...sides(prev),...sides(node).reverse()]
    for(const road of nearbySegments((x+prev.x)/2,(z+prev.z)/2,right+len/2+12)){
      // Preserve same-level crossings. Lifting a deck is preferable to
      // cutting a slot through it where the lower roadway lacks headroom.
      const clipped=prism(box,road,.16,-Infinity,Infinity)
      if(!clipped)continue
      const top=Math.max(...clipped.map(([u,,v])=>road.a.y+road.grade*((u-road.a.x)*road.dx+(v-road.a.z)*road.dz)))
      const gap=(y+h[i/2-1]/10)/2-top
      if(gap<2.6 || gap>7)continue
      const min=top+(road.tunnel?6.05:4.15)+.56
      if(min-Math.min(node.base,prev.base)>2.2)continue
      node.y=Math.max(node.y,min)
      prev.y=Math.max(prev.y,min)
    }
  }
}
// Impose common headroom across the entire deck. Connect neighbouring
// samples along the shared longitudinal axis rather than assuming matching
// survey vertices or equal spacing on each track.
for(const {members,along} of bundles){
  const vertices=members.flatMap(w=>w.line.map(n=>[along(n.x*10,n.z*10),n]))
  vertices.sort(([a],[b])=>a-b)
  for(let i=1;i<vertices.length;i++){
    const [a,p]=vertices[i-1],[b,q]=vertices[i]
    if(p===q)continue
    // Limit the shared grade to 5.5% so articulated units stay on the
    // tracks as they straddle a high point over a lower lane.
    const limit=(b-a)*.055
    p.edges.push([q,limit]);q.edges.push([p,limit])
  }
}
for(const {joint,line} of ways)if(joint){
  const a=line[joint.at]
  const b=joint.ramp.line.find(p=>p.x===a.x&&p.z===a.z)
  if(b)a.edges.push([b,0]),b.edges.push([a,0])
}
// Least elevation satisfying the clearance and grade constraints.
const queue=[...graph.values()]
for(let i=0;i<queue.length;i++){
  const n=queue[i]
  for(const [b,limit] of n.edges)if(b.y<n.y-limit-.0001){
    b.y=n.y-limit
    queue.push(b)
  }
}
const data={}
let changed=0,joined=0
for(const {line,tile,index,h,bridge,kind,p,rest,original,deck} of ways){
  if(!line)continue
  const levels=line.map((n,i)=>Math.min(bridge?h[i]+22:Infinity,Math.ceil(n.y*100-.0001)/10))
  if(!deck && bridge && h.every((v,i)=>v===levels[i]))continue
  const record=[index,kind,original[0],original[1],levels]
  if(rest||deck)record.push(rest?p:null,rest??null,deck??null)
  ;(data[tile]??=[]).push(record)
  if(!bridge)joined++
  changed++
}
const output='// Generated by node scripts/path-decks.mjs\nexport default {\n'+
  Object.entries(data).map(([k,v])=>'  "'+k+'":'+JSON.stringify(v)).join(',\n')+'\n}\n'
console.log({changed,joined,bundles:bundles.length,bytes:output.length})
writeFileSync(new URL('../src/map/path-decks.js',import.meta.url),output)
