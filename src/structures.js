import * as T from 'three'
import { nearbySegments, network, walkWidth } from './road.js'
import { bridgePiers } from './bridge-piers.js'
import { reserve, volume, obstructs } from './clearance.js'
import { partners, surfaceY } from './surface.js'

export const lamp = new T.MeshBasicMaterial({ color:0xfff1cb, side:T.DoubleSide })
lamp.color.multiplyScalar(2.4)

export function structure(q, batch, landHeight) {
  const {a,b,dx,dz,width,len,grade}=q
  const streets = nearbySegments((a.x+b.x)/2,(a.z+b.z)/2,len/2+width+14)
  const clear=reserve(batch,{roads:streets,margin:-.12,bottom:.095,top:q.tunnel?2.45:3.85})
  const at=(d,o=0,y=0)=>[a.x+dx*d-dz*o,a.y+grade*d+y,a.z+dz*d+dx*o]
  const section=(n,f,h,extra=0)=>{
    const u=f*(n.half??width)+extra
    return [n.x+(n.nx??-dz)*u,n.y+h,n.z+(n.nz??dx)*u]
  }

  if(q.bridge) {
    // A solid soffit and shallow edge beams, with supports reaching the
    // river bed or terrain instead of a fixed-height column in mid-air.
    const bottom=p=>section(p,-1,-.84)
    const top=p=>section(p,1,-.84)
    clear.face(bottom(a),top(a),top(b),bottom(b),0x6e6964)
    for (const side of [-.76,.76]) {
      clear.face(section(a,side,-.84),section(b,side,-.84),
        section(b,side,-1.23),section(a,side,-1.23),0x776a5d)
    }
    bridgePiers(q,batch,landHeight,streets)
    return
  }

  // At shallow urban underpasses there is less room for a vaulted lining.
  // Compute clearance at both ends so the roof follows the upper deck.
  const ceiling = p => {
    let h=5.9
    const near=nearbySegments(p.x,p.z,17)
    // A descending ramp can reach the haunch halfway along a segment.
    // Carry its clearance to both shared endpoints to avoid a split roof.
    for(const tube of near){
      if(!tube.tunnel||tube.bridge||tube.a!==p&&tube.b!==p)continue
      const x=(tube.a.x+tube.b.x)/2,z=(tube.a.z+tube.b.z)/2
      for(const ramp of near){
        if(!ramp.tunnel||ramp===tube)continue
        const u=x-ramp.a.x,v=z-ramp.a.z
        const t=Math.max(0,Math.min(ramp.len,u*ramp.dx+v*ramp.dz))
        const rise=ramp.a.y+t*ramp.grade-(tube.a.y+tube.b.y)/2
        if(rise<2.35||rise>5.5)continue
        if(Math.hypot(u-t*ramp.dx,v-t*ramp.dz)<ramp.width+tube.width+.5)h=Math.min(h,rise-.68)
      }
    }
    for(const other of near) {
      if(other===q)continue
      const x=p.x-other.a.x,z=p.z-other.a.z
      const d=Math.min(other.len,Math.max(0,x*other.dx+z*other.dz))
      const y=other.a.y+d*other.grade-p.y
      if (y<3.12 || y>6.9) continue
      if ((x-other.dx*d)**2+(z-other.dz*d)**2 < (other.width+7)**2) h=Math.min(h,y-.64)
    }
    return Math.max(3.08,h)
  }
  // A low tunnel soffit is often only 3.1–3.8 m above its lane.
  // Removing the full 3.85 m road envelope also removed that ceiling.
  // The lining protects the cross traffic below while retaining the roof.
  const ha=ceiling(a),hb=ceiling(b)
  const roof=(p,f,offset)=>section(p,f,(p===a?ha:hb)+offset)
  const mix=(p,r,t)=>p.map((v,i)=>v+(r[i]-v)*t)
  // Outer bevels and portal trim can project past the wall line. Carve
  // those against adjacent tubes, excluding vertical crossings.
  const peers=streets.filter(r=>{
    if(r===q||r.a===b||r.b===a)return false
    const u=(r.a.x+r.b.x)/2-a.x,v=(r.a.z+r.b.z)/2-a.z
    const d=Math.min(len,Math.max(0,u*dx+v*dz))
    const t=Math.min(r.len,Math.max(0,(a.x+dx*d-r.a.x)*r.dx+(a.z+dz*d-r.a.z)*r.dz))
    return Math.abs(a.y+grade*d-r.a.y-r.grade*t)<2.4
  })
  const exterior=reserve(clear,{roads:peers,margin:.04,bottom:-.5,top:6.9})
  const panel=(low,high,tint,from=0,to=1,out=clear)=>{
    const l=low(a),r=low(b),u=high(a),v=high(b)
    out.face(mix(l,r,from),mix(l,r,to),mix(u,v,to),mix(u,v,from),tint)
  }

  // Subtract a merging bore from the wall *in plan*, before extruding
  // its bands. A 3D clearance cut alone leaves the top half of a wall
  // hanging across a branch. Clip against the taper and the grade so
  // genuinely stacked streets retain their own linings.
  function wallSpans(left,right){
    const cuts=[]
    for(const r of streets){
      if(r===q)continue
      const project=([x,y,z],margin,rise)=>{
        const u=x-r.a.x,v=z-r.a.z,t=u*r.dx+v*r.dz
        const d=v*r.dx-u*r.dz
        const w0=r.a.half??r.width,w1=r.b.half??r.width
        const w=w0+(w1-w0)*t/r.len
        const h=y-r.a.y-r.grade*t
        return [t,r.len-t,w+margin+d,w+margin-d,rise-h,rise+h]
      }
      const cut=(margin,rise)=>{
        const l=project(left,margin,rise),h=project(right,margin,rise)
        let from=0,to=1
        for(let i=0;i<l.length;i++){
          if(l[i]<=1e-6 && h[i]<=1e-6)return
          if(l[i]<0)from=Math.max(from,l[i]/(l[i]-h[i]))
          if(h[i]<0)to=Math.min(to,l[i]/(l[i]-h[i]))
        }
        if(to>from)cuts.push([from,to])
      }
      // Clear the driving lane even on a grade. Only open the shoulder
      // between parallel tubes when the two carriageways actually meet.
      cut(-.1,2.4)
      const bearing=dx*r.dx+dz*r.dz
      if(r.tunnel && bearing>-.84)cut(.23,bearing>.9?1.25:2.4)
    }
    const spans=[]
    let cursor=0
    for(const [from,to] of cuts.sort((l,r)=>l[0]-r[0])){
      if(from>cursor)spans.push([cursor,from])
      cursor=Math.max(cursor,to)
    }
    if(cursor<1)spans.push([cursor,1])
    return spans
  }
  const cut=cutaway(q)
  if(!cut)panel(p=>roof(p,-.66,0),p=>roof(p,.66,0),0x444249)
  for(const side of [-1,1]){
    // Twin tubes sometimes converge to a thin median. Share the free
    // space between opposing carriageways instead of extruding a fixed
    // 23 cm shoulder into the other traffic envelope and cutting it off.
    const clearance=p=>{
      const [x,y,z]=section(p,side,0)
      let gap=.23
      for(const other of streets){
        if(!other.tunnel || other===q)continue
        const bearing=dx*other.dx+dz*other.dz
        if(bearing>-.84 && bearing<.9)continue
        const u=x-other.a.x,v=z-other.a.z
        const d=u*other.dx+v*other.dz
        if(d<-.5||d>other.len+.5)continue
        const dy=Math.abs(other.a.y+other.grade*d-y)
        if(bearing>0 ? dy<1.25||dy>4.5 : dy>1.3)continue
        const lateral=(v*other.dx-u*other.dz)*side*(bearing>0?-1:1)
        const w0=other.a.half??other.width, w1=other.b.half??other.width
        if(lateral>0)gap=Math.min(gap,(lateral-w0-(w1-w0)*d/other.len)*.5-.035)
      }
      return Math.max(-.09,gap)
    }
    const ga=clearance(a),gb=clearance(b)
    const wall=(p,h,inset=0)=>section(p,side,h,side*((p===a?ga:gb)-inset))
    // Solid shoulder above the haunch. Project through the lip to
    // cover the space between neighbouring tubes and their end columns.
    const edge=p=>section(p,side,(p===a?ha:hb)+.08,side*1.08)
    const crown=p=>roof(p,side*.66,0)
    const haunch=p=>roof(p,side*.91,-.48)
    const spring=p=>wall(p,(p===a?ha:hb)*.75)
    const spans=wallSpans(wall(a,0),wall(b,0))
    // The ceiling continues across a merge. Share the actual crown seam
    // with the centre panel, and cap the open ends of the bevelled lining.
    if(cut){
      const top=p=>Math.max(.18,cut.mouth.y-p.y+.12)
      for(const [from,to] of spans){
        panel(p=>wall(p,-.5),p=>wall(p,top(p)-.12),0xaca394,from,to)
        panel(p=>wall(p,top(p)-.12),p=>wall(p,top(p)),0xd1c4ae,from,to)
        panel(p=>wall(p,top(p)),p=>wall(p,top(p),-.35),0x968675,from,to)
      }
      continue
    }
    panel(crown,edge,0x645d54)
    for(const [from,to] of spans){
      const strip=(low,high,tint)=>panel(low,high,tint,from,to)
      panel(edge,spring,0x897e70,from,to,exterior)
      strip(p=>wall(p,-.42),p=>wall(p,.68),0x7d7771)
      strip(p=>wall(p,.68),p=>wall(p,1.21),0xb8ab96)
      strip(p=>wall(p,1.21),p=>wall(p,1.43),0xe48839)
      strip(p=>wall(p,1.43),p=>wall(p,1.5),0xf7dda8)
      strip(p=>wall(p,1.5),spring,0xc9bdab)
      strip(spring,haunch,0x958b7e)
      strip(haunch,crown,0x675e57)
      // In merging lanes the asphalt is blended between profiles. Fit
      // the kerb to the same surface rather than to the raw axis grade.
      const kerb=t=>{
        const out=mix(wall(a,0),wall(b,0),t)
        const inside=mix(wall(a,0,ga+.09),wall(b,0,gb+.09),t)
        const y=surfaceY(q,inside[0],inside[2])
        const level=Math.min(out[1]+.5,Math.max(out[1]-.35,y))+.16
        out[1]=inside[1]=level
        return [out,inside,[inside[0],level-.32,inside[2]]]
      }
      const pieces=partners(q).length ? Math.max(1,Math.ceil(len*(to-from)/1.8)) : 1
      let start=kerb(from)
      for(let i=1;i<=pieces;i++){
        const end=kerb(from+(to-from)*i/pieces)
        clear.face(start[0],end[0],end[1],start[1],0xafa690)
        clear.face(start[1],end[1],end[2],start[2],0x7f7c74)
        start=end
      }
      for(const t of [from,to])if(t>0 && t<1){
        const cut=profile=>mix(profile(a),profile(b),t)
        exterior.face(cut(crown),cut(haunch),cut(spring),cut(edge),0x897e70)
      }
    }
    const fixture=(d,u,rise)=>{
      const h=ha+(hb-ha)*d/len
      const w=(a.half??width)+((b.half??width)-(a.half??width))*d/len
      return at(d,side*(w*.56+u),h+rise)
    }
    clear.face(fixture(0,-.2,-.08),fixture(0,.2,-.08),fixture(len,.2,-.08),fixture(len,-.2,-.08),0x282b2d)
    for(let d=Math.floor(q.s/9)*9-q.s;d<len;d+=9){
      if(d>=0) {
        batch.tubes ??= []
        batch.tubes.push(...fixture(d,0,-.21))
      }
      const from=Math.max(d,0),to=Math.min(d+3,len)
      if(to>from)clear.face(fixture(from,-.134,-.14),fixture(from,.134,-.14),
        fixture(to,.134,-.14),fixture(to,-.134,-.14),0xffffff,lamp)
    }
    for(let d=Math.ceil(q.s/9)*9-q.s;d<len;d+=9){
      const shoulder=ga+(gb-ga)*d/len
      if(shoulder<.09 || !spans.some(([lo,hi])=>lo*len<=d && hi*len>=d))continue
      const offset=side*((a.half??width)+((b.half??width)-(a.half??width))*d/len+shoulder-.23)
      const h=(ha+(hb-ha)*d/len)*.74
      clear.prop(...at(d,offset+.17*side,h/2),.08,h,.095,0x776f69,q.yaw)
      clear.prop(...at(d,offset+.115*side,.48),.07,.145,.32,0xfae39e,q.yaw)
      if(side===1 && Math.round(q.s+d)%90===0) {
        clear.prop(...at(d,offset+.07,1.31),.28,1.92,.93,0x9c4334,q.yaw)
        clear.prop(...at(d,offset-.085,1.54),.05,.72,.63,0xcae2da,q.yaw)
        clear.prop(...at(d,offset-.115,2.52),.06,.35,1.22,0x328366,q.yaw)
      }
    }
  }
  if(cut)return
  for(const p of [a,b]) {
    const next=nearbySegments(p.x,p.z,.12).some(other=>other!==q && other.tunnel && !cutaway(other) &&
      Math.min(Math.abs(other.a.y-p.y),Math.abs(other.b.y-p.y))<1)
    if(next)continue
    const h=p===a?ha:hb
    const w=p.half??width
    // Keep a lintel above its own approach even where the open lane
    // is encoded by a different way terminating at this portal.
    const adjacent=peers.filter(r=>Math.abs(dx*r.dx+dz*r.dz)<.85||
      [r.a,r.b].every(v=>Math.hypot(v.x-p.x,v.z-p.z)>.15))
    const hood=reserve(clear,{roads:adjacent,margin:.04,bottom:-.5,top:6.9})
    // At a skewed mouth the end column may sit several metres behind
    // the retaining face of the upper road. Sweep a short return along
    // the departing sidewalk, but only where an elevated bank exists.
    const outward=p===a?-1:1
    const approaches=streets.filter(r=>!r.tunnel&&!r.bridge&&
      [r.a,r.b].some(v=>Math.hypot(v.x-p.x,v.z-p.z)<.15 && Math.abs(v.y-p.y)<.45))
    function returnWall(side){
      const [x,,z]=section(p,side,0,.79*side)
      let best
      for(const r of approaches){
        const dir=Math.hypot(r.a.x-p.x,r.a.z-p.z)<.15?1:-1
        const u=r.dx*dir,v=r.dz*dir
        if(outward*(dx*u+dz*v)<.58)continue
        const along=(x-p.x)*u+(z-p.z)*v
        const flank=side*outward
        const across=((z-p.z)*u-(x-p.x)*v)*flank
        if(across<r.width-.1 || along<-.25)continue
        const end=dir===1?r.b:r.a
        const reach=Math.min(7,r.len)
        if(reach-along<.75)continue
        const widthAtEnd=(end.half??r.width)+Math.min(2,walkWidth(r,dir*flank,dir===1?1:0))
        const dist=Math.max(r.width+.28,widthAtEnd)
        const X=p.x+u*reach-v*flank*dist,Z=p.z+v*reach+u*flank*dist
        const floor=p.y+dir*reach*r.grade
        for(const deck of streets){
          if(deck===r||deck===q||deck.tunnel||deck.bridge||Math.abs(u*deck.dx+v*deck.dz)<.8)continue
          const du=X-deck.a.x,dv=Z-deck.a.z,t=du*deck.dx+dv*deck.dz
          if(t<0||t>deck.len)continue
          const gap=(du*v-dv*u)*flank
          const top=deck.a.y+deck.grade*t
          if(top-floor<1.65||top-floor>h+1||Math.abs(du*deck.dz-dv*deck.dx)>deck.width+.9)continue
          if(gap+t*(deck.dz*u-deck.dx*v)*flank<-.2)continue
          if(!best||top<best.top)best={X,Z,floor,top}
        }
      }
      if(!best)return
      const {X,Z,floor,top}=best
      const base=p.y-.4,cap=Math.min(p.y+h+.08,top+.65)
      const band=(l,r,s,t,ink)=>exterior.face([x,l,z],[X,r,Z],[X,t,Z],[x,s,z],ink)
      band(base,floor-.4,p.y+.37,floor+.37,0x776e62)
      band(p.y+.37,floor+.37,cap-.18,top-.18,0xaca394)
      band(cap-.18,top-.18,cap,top,0x968675)
    }
    // Close the end above the sloping shoulders. The opening itself
    // follows the roof, with no rectangular wall across the portal.
    for(const side of [-1,1]){
      returnWall(side)
      const head=(s,h,extra=0)=>section(p,side*s,h,side*extra)
      exterior.face(head(.66,h),head(.91,h-.48),head(1,h*.75,.23),head(1,h+.08,1.08),0xaa9b88)
      exterior.face(head(1,h*.75,.23),head(1,-.38,.23),head(1,-.38,1.08),head(1,h+.08,1.08),0x968675)
      // Close the grid cut at the portal behind the column. Never extend
      // this cheek into the opening of a neighbouring carriageway.
      exterior.face(head(1,h+.08,1.08),head(1,-.38,1.08),head(1,-.38,2.95),head(1,h*.78,2.95),0x968675)
    }
    // Clip individual faces: rejecting an entire lintel box because
    // one corner intersects another level leaves daylight above the arch.
    function lintel(radius,low,high,depth,ink){
      const corn=(u,v,t)=>[p.x+dx*t-dz*u,p.y+v,p.z+dz*t+dx*u]
      const rect=t=>[corn(-radius,low,t),corn(radius,low,t),corn(radius,high,t),corn(-radius,high,t)]
      const front=rect(-depth),back=rect(depth)
      hood.face(...front,ink)
      hood.face(...back,ink)
      for(let i=0;i<4;i++){
        const j=(i+1)%4
        hood.face(front[i],front[j],back[j],back[i],ink)
      }
    }
    lintel(w+1.175,h-.04,h+.72,.38,0xa09381)
    lintel(w+1.265,h+.71,h+.93,.465,0xc0ad93)
    for(const side of [-1,1]) {
      // Keep the reflector on the face of the actual column and remove
      // both together if the approach needs its space.
      const centre=section(p,side,h/2,.67*side)
      if(obstructs(volume(...centre,1.05,h+1,.88,q.yaw),-.12,.095,2.45,streets))continue
      batch.prop(...centre,1.05,h+1,.88,0xb4a38d,q.yaw)
      const u=(.525+.012)*side
      clear.prop(centre[0]+dz*u,p.y+1.22,centre[2]-dx*u,.025,.23,.80,0xf5c15f,q.yaw)
    }
  }
}

// The survey's tunnel flag sometimes starts at the top of an open cut.
// A roof cannot stand there when an adjacent street still shares the ramp.
// Require the *same* surface road to cross the ramp first at grade and
// then overhead. This excludes real underground forks and parallel tubes.
const cutaways=new WeakMap()
export function cutaway(q){
  const way=network[q.id]
  if(!way)return
  if(!cutaways.has(way)){
    const open=new Map(),list=way.segments
    cutaways.set(way,open)
    for(let i=0;i<list.length;i++)for(const dir of [-1,1]){
      const first=list[i]
      if(!first.tunnel||first.bridge||list[i-dir]?.tunnel)continue
      const mouth=dir>0?first.a:first.b
      if(nearbySegments(mouth.x,mouth.z,.12).some(r=>r!==first&&r.tunnel&&
        Math.min(Math.abs(r.a.y-mouth.y),Math.abs(r.b.y-mouth.y))<1))continue
      const ramp=[],shared=new Set()
      let length=0
      for(let j=i;list[j]?.tunnel&&!list[j].bridge&&length<45;j+=dir){
        const r=list[j],end=dir>0?r.b:r.a
        ramp.push(r)
        length+=r.len
        if(!list[j+dir]?.tunnel)break
        let buried=false
        const width=r.preMarginWidth??r.width
        for(const deck of nearbySegments(end.x,end.z,width+10)){
          if(deck.tunnel||deck.bridge||deck.id===q.id||Math.abs(r.dx*deck.dx+r.dz*deck.dz)<.84)continue
          const x=end.x-deck.a.x,z=end.z-deck.a.z
          const t=Math.max(0,Math.min(deck.len,x*deck.dx+z*deck.dz))
          const d=Math.hypot(x-deck.dx*t,z-deck.dz*t)
          if(d>(end.preMarginHalf??end.half??width)+(deck.preMarginWidth??deck.width)-.35)continue
          const rise=deck.a.y+t*deck.grade-end.y
          if(Math.abs(rise)<1.9)shared.add(deck.id)
          if(rise>3.2&&rise<7.5&&shared.has(deck.id))buried=true
        }
        if(!buried)continue
        for(const item of ramp)open.set(item,{mouth})
        break
      }
    }
  }
  return cutaways.get(way).get(q)
}
