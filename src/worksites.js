import { axis, nearbySegments, road } from './road.js'
import { street, inside } from './worksites-geometry.js'

// All longitudinal costs are expressed in the same metres as the GPS and
// traffic. An affected interval belongs to one axis, never a square of the
// map. An overpass, service road or parallel street cannot inherit its cost.
const minute=60000
const usable=q=>!q.private&&!q.tunnel&&!q.bridge&&!q.order
const valid=points=>Array.isArray(points)&&points.length<=512&&points.every(p=>Array.isArray(p)&&
  p.length===2&&p.every(n=>Number.isFinite(n)&&Math.abs(n)<11000))

function construction(site,add){
  const ring=site?.ring
  if(!valid(ring)||ring.length<3||!['lyvia','pvo'].includes(site.proof)||!Number.isSafeInteger(site.id))return
  const x=ring.map(p=>p[0]),z=ring.map(p=>p[1])
  const l=Math.min(...x),r=Math.max(...x),t=Math.min(...z),b=Math.max(...z)
  const radius=Math.hypot(r-l,b-t)/2
  if(radius<2||radius>450)return
  for(const q of nearbySegments((l+r)/2,(t+b)/2,radius+8)){
    if(!usable(q)||street(q.name)!==site.name)continue
    // Require support on the carriageway, not just a touch on a pavement.
    const n=Math.ceil(q.len/2.5),step=q.len/n
    for(let i=0;i<n;i++){
      const d=(i+.5)*step,u=q.a.x+d*q.dx,v=q.a.z+d*q.dz
      const covers=offset=>inside(u-q.dz*offset,v+q.dx*offset,ring)
      const centre=covers(0)
      const both=site.closed===true&&centre
      if(!centre&&!covers(q.width*.65)&&!covers(-q.width*.65))continue
      const closed=both&&(q.lanes===1||covers(q.width*.55)&&covers(-q.width*.55))
      add(q,q.s+i*step,q.s+(i+1)*step,0,closed,'w'+site.id)
    }
  }
}

// N follows the oriented measured line. Only identify an unambiguous,
// closely aligned surface street. A 2D measurement cannot identify a deck.
function closure(row,add) {
  const line=row?.line
  if(!valid(line)||!Number.isSafeInteger(row.id))return
  let budget=2500
  for(let i=1;i<line.length;i++){
    const [x,z]=line[i-1],[u,v]=line[i],length=Math.hypot(u-x,v-z)
    if(length<.1)continue
    budget-=length
    if(budget<0)break
    const n=Math.ceil(length/3),step=length/n,dx=(u-x)/length,dz=(v-z)/length
    for(let j=0;j<n;j++){
      const a=x+(j+.5)*step*dx,b=z+(j+.5)*step*dz
      let best,score=Infinity,other=Infinity
      for(const q of nearbySegments(a,b,8)){
        const orientation=dx*q.dx+dz*q.dz
        if(Math.abs(orientation)<.92||(q.one&&orientation<0))continue
        const d=Math.min(q.len,Math.max(0,(a-q.a.x)*q.dx+(b-q.a.z)*q.dz))
        const dist=Math.hypot(a-q.a.x-d*q.dx,b-q.a.z-d*q.dz)
        const rank=dist+12*(1-Math.abs(orientation))
        if(rank>=score){
          if(best?.q.id!==q.id)other=Math.min(other,rank)
          continue
        }
        if(best?.q.id!==q.id)other=score
        score=rank
        best={q,d,dist,dir:Math.sign(orientation)}
      }
      if(!best||!usable(best.q)||score+1.5>=other||best.dist>Math.min(4.5,best.q.width+.5))continue
      const {q,d,dir}=best
      add(q,q.s+Math.max(0,d-step/2),q.s+Math.min(q.len,d+step/2),dir,true,'n'+row.id)
    }
  }
}

export function matchWorksites(sites=[],closures=[]) {
  const parts=new Map(),byRoad=new Map(),spans=[]
  function add(q,a,b,dir,closed,key){
    const id=q.id+':'+key+':'+dir+':'+closed
    if(!parts.has(id))parts.set(id,[])
    parts.get(id).push({a,b,id:q.id,dir,closed,key})
  }
  for(const site of sites.slice(0,256))construction(site,add)
  for(const row of closures.slice(0,128))closure(row,add)
  for(const pieces of parts.values()){
    const runs=[]
    for(const p of pieces.sort((x,y)=>x.a-y.a)){
      const prev=runs.at(-1)
      if(prev&&prev.b+1.5>=p.a)prev.b=Math.max(prev.b,p.b)
      else runs.push(p)
    }
    for(const p of runs){
      if(p.b-p.a<(p.dir?15:7))continue
      if(!byRoad.has(p.id))byRoad.set(p.id,[])
      byRoad.get(p.id).push(p)
      spans.push(p)
    }
  }
  if(!spans.length)return null
  // Paint closures last on the plan. Roadside signs use reverse order.
  spans.sort((a,b)=>Number(a.closed)-Number(b.closed))
  const distinct=test=>new Set(spans.filter(test).map(p=>p.key)).size
  function ahead(s,dir,p,range){
    if(p.dir&&dir!==p.dir)return Infinity
    let d=dir>0?p.a-s:s-p.b
    if(d+p.b-p.a<=0){
      const route=axis(s)
      if(!route.loop)return Infinity
      d+=route.size
    }
    return d<range?d:Infinity
  }
  const spansAt=s=>byRoad.get(axis(s).id)
  return {
    spans,count:distinct(p=>p.key[0]==='w'),closures:distinct(p=>p.closed),
    closed(s,dir,range){
      return spansAt(s)?.some(p=>p.closed&&ahead(s,dir,p,range)<range)??false
    },
    // Never cut an edge. A car already inside the zone can still leave,
    // a cul-de-sac remains reachable, and no global graph is mutated.
    delay(s,dir,length){
      const local=spansAt(s)
      if(!local||!length)return 0
      let cost=0
      for(const p of local) {
        const d=ahead(s,dir,p,length)
        if(!Number.isFinite(d))continue
        const metres=Math.min(length,d+p.b-p.a)-Math.max(0,d)
        if(metres>.05)cost=Math.max(cost,p.closed?120+metres*.3:Math.min(18,metres*.16))
      }
      return cost
    },
    speed(s,dir,desired){
      const local=spansAt(s)
      if(!local)return desired
      for(const p of local){
        const d=ahead(s,dir,p,220)
        const cap=p.closed?2.8:5.55
        desired=Math.min(desired,Math.sqrt(cap*cap+4.4*Math.max(0,d-6)))
      }
      return desired
    },
    paint(ctx,scale){
      ctx.save()
      ctx.lineCap='round'
      ctx.lineWidth=4/scale
      for(const p of spans){
        ctx.strokeStyle=p.closed?'#ff5257':'#ffb849'
        const n=Math.ceil((p.b-p.a)/6)
        ctx.beginPath()
        for(let i=0;i<=n;i++){
          const {x,z}=road(p.a+(p.b-p.a)*i/n)
          if(!i)ctx.moveTo(x,z)
          else ctx.lineTo(x,z)
        }
        ctx.stroke()
      }
      ctx.restore()
    }
  }
}

export function createWorksites({
  request=(...args)=>fetch(...args),clock=Date.now,
  online=()=>typeof location!=='undefined'&&/^https?:$/.test(location.protocol)&&navigator.onLine!==false
}={}){
  let pending,next=0,data,source,changes=0,updates,expires=0,active,signature=''
  function refresh(enabled,closures){
    if(!enabled||!online()){
      pending?.abort()
      pending=data=source=updates=active=undefined
      next=expires=0
      signature=''
      return null
    }
    const now=clock()
    if(!pending&&now>=next){
      const controller=pending=new AbortController()
      const timer=setTimeout(()=>controller.abort(),15000)
      next=now+120000
      request('/api/worksites',{signal:controller.signal,cache:'no-store',headers:{Accept:'application/json'}})
        .then(r=>r.ok?r.json():null).catch(()=>null).then(value=>{
          if(pending!==controller)return
          const t=clock()
          data=Array.isArray(value?.sites)&&value.sites.length<=256&&Number.isFinite(value.at)&&value.at<=t+minute&&
            Number.isFinite(value.until)&&value.until<=value.at+10*minute&&value.until>t?value:null
          if(data)next=Math.min(next,data.until)
        }).finally(()=>{
          clearTimeout(timer)
          if(pending===controller)pending=undefined
        })
    }
    if(source!==data||updates!==closures||now>=expires||now<changes){
      source=data
      updates=closures
      changes=now
      const rows=Array.isArray(closures)?closures.slice(0,128).filter(c=>Number.isFinite(c?.at)&&c.at<=now+minute&&c.at+5*minute>now):[]
      const valid=source&&source.until>now&&source.at<=now+minute
      expires=Math.min(valid?source.until:Infinity,...rows.map(c=>c.at+5*minute))
      const sites=valid?source.sites:[]
      const key=JSON.stringify([sites,rows.map(r=>[r.id,r.line])])
      if(key!==signature){
        signature=key
        active=matchWorksites(sites,rows)
      }
    }
    return active??null
  }
  return {refresh}
}
