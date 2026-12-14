// Offline CityGML gate, before municipal blocks replace the OSM owners.
// node scripts/municipal-road.mjs [directory] [--report] [--check]
// node scripts/municipal-road.mjs --selftest
import {readFileSync,writeFileSync} from 'node:fs'
import {join} from 'node:path'
import {deepEqual,ok} from 'node:assert/strict'
import {unpack} from '../src/lyon.js'
import {roadTiles} from '../src/road.js'
import {shapes,streetSurface} from '../src/pavement.js'
import {contains} from '../src/polygons.js'

// Coordinates in metres. Only inset the physical kerb, never the diagonal
// between asphalt triangles, the cut at a crossroads or a tile boundary.
// Preserve the original footprint even for small kerb conflicts. Positive
// insets are diagnostics only, never a licence to narrow the carriageway.
const setbacks=[0,.10,.20,.35], chosen=0
const bottom=.08, car=2.2, truck=4.15
const areaFloor=.025
const stats={tiles:0,models:0,groups:0,faces:0,segments:0,asphalt:0}

function cut(p,plane,offset=0) {
  if(!p)return null
  const out=[]
  let a=p.at(-1), u=plane(a)-offset
  for(const b of p) {
    const v=plane(b)-offset
    if(u*v<0) {
      const t=u/(u-v)
      out.push([a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1]),a[2]+t*(b[2]-a[2])])
    }
    if(v>=0)out.push(b)
    a=b;u=v
  }
  return out.length>=3 ? out : null
}

function area(p,projection=false) {
  if(!p)return 0
  const [x,y,z]=p[0]
  let sum=0
  for(let i=2;i<p.length;i++){
    const [a,b,c]=p[i-1],[u,v,w]=p[i]
    const ny=Math.abs((a-x)*(w-z)-(c-z)*(u-x))
    sum+=projection?ny:Math.hypot(ny,(b-y)*(w-z)-(c-z)*(v-y),(a-x)*(v-y)-(b-y)*(u-x))
  }
  return sum*.5
}

function edge(x,z,X,Z,sign=1) {
  const n=Math.hypot(X-x,Z-z)/sign
  return p=>((X-x)*(p[2]-z)-(Z-z)*(p[0]-x))/n
}

function facet(a,b,c,kerbs) {
  const dx=b[0]-a[0],dz=b[2]-a[2],ex=c[0]-a[0],ez=c[2]-a[2]
  const det=dx*ez-ex*dz
  if(Math.abs(det)<1e-8)return
  const u=((b[1]-a[1])*ez-(c[1]-a[1])*dz)/det
  const v=((c[1]-a[1])*dx-(b[1]-a[1])*ex)/det
  const y=p=>a[1]+u*(p[0]-a[0])+v*(p[2]-a[2])
  const pts=[a,b,c]
  const sides=pts.map((p,i)=>{
    const q=pts[(i+1)%3]
    return edge(p[0],p[2],q[0],q[2],Math.sign(det))
  })
  return {sides,kerbs,y,box:bounds(pts)}
}

function asphalt(q) {
  const road={},out=[]
  const lanes=shapes(q).lane.map(({p})=>{
    const kerbs=[]
    for(const [i,[x,z,e]] of p.entries()){
      if(e.k!=='side'&&e.k!=='rim'&&!(e.k==='end'&&(e.n?q.b:q.a).terminal))continue
      const [X,Z]=p[(i+1)%p.length]
      if(Math.hypot(X-x,Z-z)>.0001)kerbs.push(edge(x,z,X,Z))
    }
    return {p,kerbs}
  })
  // Not supplying slabs makes stone carriageways use the same material
  // sentinel. No pavement, paint, support, or retaining wall uses it.
  streetSurface(q,{prop(){},face(a,b,c,d,tint,material){
    if(material!==road)return
    const x=(a[0]+b[0]+c[0])/3,z=(a[2]+b[2]+c[2])/3
    const lane=lanes.find(({p})=>contains(p,x,z,.0001))
    const f=facet(a,b,c,lane?.kerbs??[])
    if(f)out.push(f)
  }},road)
  stats.segments++
  stats.asphalt+=out.length
  return out
}

function bounds(pts) {
  let x=Infinity,z=Infinity,X=-Infinity,Z=-Infinity,low=Infinity,high=-Infinity
  for(const p of pts){
    x=Math.min(p[0],x); X=Math.max(p[0],X)
    z=Math.min(p[2],z); Z=Math.max(p[2],Z)
    low=Math.min(p[1],low); high=Math.max(p[1],high)
  }
  return {x,z,X,Z,low,high}
}

function overlaps(a,b) {return a.x<=b.X&&a.X>=b.x&&a.z<=b.Z&&a.Z>=b.z}

function roadIndex() {
  const bins=new Map()
  function cells(b,visit) {
    for(let i=Math.floor(b.x/32);i<=Math.floor(b.X/32);i++)
      for(let j=Math.floor(b.z/32);j<=Math.floor(b.Z/32);j++)visit(i*10000+j)
  }
  for(const list of roadTiles.values())for(const q of list) {
    const {a,b}=q
    const reach=p=>(p.half??q.width)*Math.max(1,Math.hypot(p.nx??0,p.nz??0))
    const w=Math.max(reach(a),reach(b))
    const item={q,x:Math.min(a.x,b.x)-w,X:Math.max(a.x,b.x)+w,
      z:Math.min(a.z,b.z)-w,Z:Math.max(a.z,b.z)+w}
    cells(item,k=>{
      if(!bins.has(k))bins.set(k,[])
      bins.get(k).push(item)
    })
  }
  return box=>{
    const hits=new Set()
    cells(box,k=>{
      for(const item of bins.get(k)??[])if(overlaps(box,item))hits.add(item)
    })
    return hits
  }
}

function contacts(points,f,low,high,collider,result) {
  let part=points
  for(const side of f.sides)if(!(part=cut(part,side)))return
  const h=p=>p[1]-f.y(p)
  for(const [i,margin] of setbacks.entries()) {
    if(i)for(const edge of f.kerbs)if(!(part=cut(part,edge,margin)))return
    const solid=cut(cut(part,h,bottom),p=>truck-h(p))
    result[i].wall+=area(solid)
    result[i].low+=area(cut(solid,p=>car-h(p)))
    // Same per-model Y interval and triangular footprint as placement.js.
    // Include a roof bridging a street even when both walls miss the lane.
    if(collider)result[i].block+=area(cut(cut(part,p=>high-f.y(p),bottom),p=>f.y(p)+car-low),true)
  }
}

const tally=()=>setbacks.map(()=>({wall:0,low:0,block:0}))
const blocked=s=>s.wall>=areaFloor||s.block>=areaFloor

function inspect(model,index,hits) {
  const [bridge,xyz,indices]=model
  ok(!bridge&&xyz.length%3===0&&indices.length%3===0&&xyz.every(Number.isFinite))
  const pts=[]
  for(let i=0;i<xyz.length;i+=3)pts.push([xyz[i]/10,xyz[i+1]/10,xyz[i+2]/10])
  const box=bounds(pts)
  const low=box.low-.45,high=box.high
  const facets=[]
  for(const road of index(box)){
    for(const f of road.mesh??=asphalt(road.q)){
      if(overlaps(box,f.box)&&low<f.box.high+truck&&high>f.box.low+bottom)facets.push(f)
    }
  }
  stats.models++
  stats.faces+=indices.length/3
  if(!facets.length)return
  for(let i=0;i<indices.length;i+=3){
    const triangle=[pts[indices[i]],pts[indices[i+1]],pts[indices[i+2]]]
    const bbox=bounds(triangle)
    const collider=area(triangle,true)>=.075-1e-8&&bbox.X-bbox.x>=.025&&bbox.Z-bbox.z>=.025
    for(const f of facets)if(overlaps(bbox,f.box))contacts(triangle,f,low,high,collider,hits)
  }
}

function selftest(){
  const f=facet([0,5,0],[20,7,0],[0,5,10],[p=>p[2]])
  const probe=(points,base=4,top=18)=>{
    const result=tally()
    contacts(points,f,base,top,area(points,true)>.075,result)
    return result
  }
  const wall=(z,y)=>probe([[-10,y,z],[28,y,z],[5,y+5,z]])
  ok(wall(1,4)[chosen].low>1)
  ok(!blocked(wall(-.4,4)[0]))
  ok(blocked(wall(.14,4)[chosen])&&blocked(wall(.14,4)[1])&&!blocked(wall(.14,4)[2]))
  ok(!blocked(wall(1,11)[chosen]))
  const roof=[[2,17,1],[9,17,1],[2,17,4]]
  ok(probe(roof)[chosen].block>9&&!blocked(probe(roof,13,17)[chosen]))
  const crossing=[[2,6,1],[16,6,1],[2,6,2]]
  const sliced=probe(crossing)[chosen]
  ok(sliced.low>1&&sliced.low<area(crossing))
  // Smoke-test the actual street emitter too. A changed material contract
  // must not silently turn an empty asphalt set into an all-clear report.
  for(const list of roadTiles.values())for(const q of list){
    if(q.len<5||q.width<2||q.tunnel||q.bridge)continue
    const mesh=asphalt(q)
    if(!mesh.some(f=>f.kerbs.length))continue
    const {a,b,dx,dz}=q
    const x=(a.x+b.x)/2,z=(a.z+b.z)/2,y=(a.y+b.y)/2
    const xyz=[x-dx,y-1,z-dz,x+dx,y-1,z+dz,x,y+5,z].map(v=>Math.round(10*v))
    const hits=tally()
    inspect([0,xyz,[0,1,2]],()=>[{mesh}],hits)
    if(hits[chosen].low<.5)continue
    console.log('Road checks passed (wall, kerb, slope, floor, overhead clearance, emitted asphalt).')
    return
  }
  throw Error('No drivable asphalt found')
}

function main(){
  const args=process.argv.slice(2)
  if(args.includes('--selftest'))return selftest()
  const dir=args.find(v=>!v.startsWith('--'))??process.env.LYON_MUNICIPAL??'F:/lyon-work/municipal'
  const source=readFileSync(join(dir,'candidates.js'),'utf8')
  const blocks=JSON.parse(source.slice(source.indexOf('{'),source.lastIndexOf('}')+1))
  const index=roadIndex(),drop={},details=[]
  const sensitivity=setbacks.map(m=>({inset:m,total:0,walls:0,low:0,collisionOnly:0}))
  for(const [key,data] of Object.entries(blocks)){
    const [version,,owners,models,modelIds,ownerIds]=unpack(data)
    ok(version===1&&models.length===modelIds.length&&owners.length===ownerIds.length)
    const groups=new Map()
    for(const [i,model] of models.entries()){
      const id=modelIds[i]
      ok(Number.isInteger(id)&&id>=0)
      if(!groups.has(id))groups.set(id,tally())
      inspect(model,index,groups.get(id))
    }
    stats.tiles++
    stats.groups+=groups.size
    for(const [group,hits] of groups){
      for(const [i,value] of hits.entries())if(blocked(value)){
        const s=sensitivity[i]
        s.total++
        if(value.wall>=areaFloor)s.walls++
        else s.collisionOnly++
        if(value.low>=areaFloor)s.low++
      }
      if(blocked(hits[chosen]))(drop[key]??=[]).push(group)
      if(blocked(hits[0]))details.push({key,group,hits})
    }
  }
  ok(!stats.segments||stats.asphalt>0,'Road generation produced no asphalt')
  for(const ids of Object.values(drop))ids.sort((a,b)=>a-b)
  const file=join(dir,'road.json')
  if(args.includes('--check'))deepEqual(JSON.parse(readFileSync(file,'utf8')),drop)
  else writeFileSync(file,JSON.stringify(drop))
  if(args.includes('--report'))writeFileSync(join(dir,'road-details.json'),
    JSON.stringify({stats,sensitivity,details,margin:setbacks[chosen],areaFloor}))
  console.log({stats,sensitivity,excluded:sensitivity[chosen].total})
}
main()
