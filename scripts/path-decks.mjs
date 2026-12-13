// Compile a shared vertical profile across OSM way splits and tile borders.
// Input and output use the decimetre grid of the offline Lyon survey.
import { writeFileSync } from 'node:fs'
import tiles from '../src/map/tiles.js'
import { raw,release } from '../src/lyon.js'
import { nearbySegments } from '../src/road.js'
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
    ways.push({kind,w,bridge,p,h,tile,index,a,b})
  }
  release(tile)
}

// Galliéni's west abutment spans all four carriageways. The surveyed
// bridge tag ends above the first lane. Continue the rails up to the
// grade-level crossing on Gailleton, leaving the rest draped as before.
const approaches=new Map([
  ['tram/-2469/9855',1],['tram/-2488/9888',-1],
  ['footway/-2443/9812',-1],['cycleway/-2454/9833',-1]
])
const crest=[[-282,168.9],[-274,169.2],[-261,170.5],[-249,171.9],[-238,172.6],
  [-229,172.95],[-221,172.85],[-213,172.45],[-203,171.6],[-198,171.5]]
function gallieni(x){
  const i=crest.findIndex(([u])=>u>=x)
  if(i<1)return i===0?crest[0][1]:crest.at(-1)[1]
  const [a,y]=crest[i-1],[b,z]=crest[i]
  return y+(z-y)*(x-a)/(b-a)
}
const links=new Map()
for(const way of ways){
  const {kind,a,b,p}=way
  if(way.bridge||way.h)continue
  if(b==='path/-2456/9800' && a==='path/-2554/9732'){
    // The accessible ramp doubles back from the quay to the cycle deck.
    const distance=[0]
    for(let i=2;i<p.length;i+=2)
      distance.push(distance.at(-1)+Math.hypot(p[i]-p[i-2],p[i+1]-p[i-1]))
    way.h=distance.map(d=>1668+53*d/distance.at(-1))
    continue
  }
  if(approaches.has(a)||approaches.has(b)){
    if(kind==='tram'){
      // Split at the original surveyed vertex nearest the crossing.
      const k=approaches.has(a)?4:p.length-6
      way.rest=approaches.has(a)?p.slice(k):p.slice(0,k+2)
      way.p=approaches.has(a)?p.slice(0,k+2):p.slice(k)
      if(approaches.has(a)){
        // Interpolate a control on the long survey segment at the same
        // abutment as the opposite rail, before crossing the surface road.
        way.p.splice(-2,2,-2755,9727)
        way.rest.splice(0,0,-2755,9727)
      }
    }
    way.h=way.p.filter((_,i)=>!(i%2)).map(x=>10*gallieni(x/10))
    continue
  }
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
    if(x>=-282&&x<-198&&Math.abs(z-992-(x+240)*.445)<12)
      node.y=Math.max(node.y,gallieni(x))
    const prev=line.at(-1)
    line.push(node)
    if(!prev)continue
    const dx=x-prev.x,dz=z-prev.z,len=Math.hypot(dx,dz)
    if(len<.05)continue
    const limit=Math.max(Math.abs(prev.base-node.base),len*(kind==='tram'||kind==='rail'?.072:.108))
    prev.edges.push([node,limit])
    node.edges.push([prev,limit])
    const offset=half+.2
    const sides=n=>[-offset,offset].map(t=>[n.x-t*dz/len,0,n.z+t*dx/len])
    const box=[...sides(prev),...sides(node).reverse()]
    for(const road of nearbySegments((x+prev.x)/2,(z+prev.z)/2,half+len/2+12)){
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
for(const {line,tile,index,h,bridge,kind,p,rest} of ways){
  if(!line)continue
  const levels=line.map((n,i)=>Math.min(h[i]+22,Math.ceil(n.y*100-.0001)/10))
  if(bridge && h.every((v,i)=>v===levels[i]))continue
  const original=rest && !approaches.has(key(kind,p[0],p[1])) ? rest : p
  const record=[index,kind,original[0],original[1],levels]
  if(rest)record.push(p,rest)
  ;(data[tile]??=[]).push(record)
  if(!bridge)joined++
  changed++
}
const output='// Generated by node scripts/path-decks.mjs\nexport default {\n'+
  Object.entries(data).map(([k,v])=>'  "'+k+'":'+JSON.stringify(v)).join(',\n')+'\n}\n'
console.log({changed,joined,bytes:output.length})
writeFileSync(new URL('../src/map/path-decks.js',import.meta.url),output)
