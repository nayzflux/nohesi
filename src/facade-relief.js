import { balconyRelief } from './facade-balconies.js'
import { supportedSpans } from './storefronts.js'
import { inBuilding } from './placement.js'
import { roadCandidates, volume, obstructs } from './clearance.js'

const median=values=>values.sort((a,b)=>a-b)[values.length>>1]
const tone=(hex,a,b=0)=>{
  const channel=shift=>Math.max(0,Math.min(255,Math.round((hex>>shift&255)*a+b)))
  return channel(16)<<16|channel(8)<<8|channel(0)
}

// Stonework uses the same profile as opening-relief. Every dimension is
// in wall coordinates (u from the left, y above the datum).
export function dressElevation(batch,wall,front) {
  const {left,right,base,top,dx,dz,plane,record:{scan},bands}=wall
  // Use the photograph's exterior. On a courtyard or an alcove the
  // nearest road may lie behind the wall, through another building.
  const side=scan.side??front?.side
  const length=right-left,height=top-base,mid=(left+right)*.5
  if(height<3 || length<2.8 || height>95 || length>138 || !side)return
  if(!front && (!scan.recent || length<5 || bands.length<2))return
  const x=mid*dx-plane*dz,z=mid*dz+plane*dx
  const real=wall.recess??0
  if(real && Math.sign(real)!==side)return
  // Check outside the *old* roof projection. A measured recess moves
  // the wall, not the roof, and must not hide an entire frontage.
  const test=.58+Math.abs(real)
  const covered=(u,y)=>inBuilding(x+dx*u-dz*test*side,z+dz*u+dx*test*side,base+y,.055,.36)
  const blockedLow=covered(0,2.55)
  let cutoff=-Infinity
  if(blockedLow) {
    // A one-storey annexe or glazed awning in front of the shop should
    // hide the ground floor only. Locate its eave to within 15 cm.
    let lo=2.55,hi=height-.43
    if(hi<=lo || covered(0,hi))return
    for(let i=0;i<8&&hi-lo>.15;i++){
      const y=(hi+lo)/2
      if(covered(0,y))lo=y
      else hi=y
    }
    cutoff=hi+.03
  }
  const traditional=scan.style<=1,glass=scan.style===4
  const yaw=Math.atan2(dz,dx)
  const stone=scan.trim,light=tone(stone,1.04,6),shade=tone(stone,.91,-4)
  const dark=tone(scan.plinth,.68,5),iron=traditional?0x34363a:0x414951
  const street=Math.max(0,(front?.q.y??wall.street??base)-base)
  const full=!wall.triangles || supportedSpans(wall,base,top-.001,length-.03).length>0
  const support=(u,y,w,h)=>{
    if(y-h*.5<0 || y+h*.5>height || u-w*.5<0 || u+w*.5>length)return false
    return full || supportedSpans(wall,base+y-h*.5,base+y+h*.5,w-.02)
      .some(([a,b])=>left+u-w*.5>=a-.01 && left+u+w*.5<=b+.01)
  }
  // One broad-phase lookup for all the details on this elevation.
  // Keep the exact street height and tunnel prism even on upper floors.
  const roads=roadCandidates([[x-dx*length*.5-1.6,base-1,z-dz*length*.5-1.6],
    [x+dx*length*.5+1.6,top+1,z+dz*length*.5+1.6],
    [x-dx*length*.5+1.6,base-1,z-dz*length*.5+1.6],
    [x+dx*length*.5-1.6,top+1,z+dz*length*.5-1.6]],.28,-.38,6.05)
  const draw=batch.decoration??batch.prop
  function place(u,y,offset,w,h,d,c,near=true,shape='box',roll=0) {
    if(w<.01 || d<.01 || h<.01 || y-h*.5<cutoff)return false
    const px=x+dx*(u-length*.5)-dz*offset*side
    const pz=z+dz*(u-length*.5)+dx*offset*side
    if(roads.length && obstructs(volume(px,base+y,pz,w,h,d,yaw,0,roll),.28,-.38,6.05,roads))return false
    draw(px,base+y,pz,w,h,d,c,yaw,near && batch.decoration?'joinery':shape,0,roll)
    return true
  }
  // Embed into a slightly non-planar survey triangle without dark cracks.
  function ledge(u,y,w,h,d,col,near=true){
    if(support(u,y,w,h))place(u,y,d*.5-.042,w,h,d+.084,col,near)
  }
  function cornice(u,y,w,h,d,col){
    ledge(u,y,w,h,d,col,false)
    if(traditional) {
      ledge(u,y+h*.54,w+.03,.07,d+.055,light)
      ledge(u,y-h*.74,w-.04,.055,d*.58,shade)
    }
  }
  const ceiling=Math.max(...bands.flat().map(q=>q.y+q.h))
  const cap=height-.21
  if(ceiling<cap-.18 && !glass)cornice(length/2,cap,length-.18,.18,.20,stone)
  const slabs=scan.slabs?.map(q=>({...q,y:q.y+scan.base-base}))
  const onBalcony=balconyRelief(slabs,bands,traditional,stone,iron,support,place)
  const courses=scan.members.filter(m=>m.ledge)
  for(const a of courses){
    const y=a.at+scan.base-base
    if(slabs?.some(s=>Math.abs(s.y-y)<.22))continue
    if(y<street+.4 || y>cap-.2 || bands.some(r=>r.some(q=>y>q.y-.08&&y<q.y+q.h+.08)))continue
    for(const [a0,b0] of supportedSpans(wall,base+y-.14,base+y+.17,1.06)){
      cornice((a0+b0)*.5-left,y,b0-a0-.14,a.w,a.d,stone)
    }
  }
  const upper=bands.filter(r=>median(r.map(q=>q.y))>street+4.24 && r.length>=2)
  if(upper.length>=2) {
    const start=Math.max(cutoff,Math.min(...upper.flat().map(q=>q.y))-.36),end=height-.48
    for(const a of scan.members){
      if(a.ledge || end-start<3.6 || !support(a.at,(start+end)*.5,a.w,end-start)
        || upper.some(r=>r.some(b=>Math.abs(a.at-b.x)<(a.w+b.w)*.5+.09)))continue
      ledge(a.at,(start+end)*.5,a.w,end-start,a.d,stone,false)
      if(traditional && a.w>.46 && end-start>1.3) {
        for(const sign of [-1,1]){
          ledge(a.at+sign*(a.w*.5-.064),(start+end)*.5,.063,end-start-.73,a.d+.033,light)
          ledge(a.at+sign*a.w*.31,end-.38,.14,.21,a.d+.081,light)
        }
        ledge(a.at,end-.47,a.w-.04,.081,a.d+.045,shade)
      }
      for(const [y,s] of [[start+.18,1],[end-.18,-1]]){
        ledge(a.at,y,a.w+.14,.26,a.d+.09,light)
        ledge(a.at,y+s*.215,a.w+.085,.085,a.d+.055,stone)
        ledge(a.at,y-s*.13,a.w+.21,.098,a.d+.14,stone)
      }
    }
  }
  const threshold=street+.18
  // Keep the plinth strictly on masonry. A single block across the full
  // wall would bridge every recessed doorway on a sloping street.
  const low=bands.flat().filter(q=>q.y<threshold+.25 && q.y+q.h>threshold-.15).sort((a,b)=>a.x-b.x)
  let begin=.09
  for(const q of low) {
    const end=q.x-q.w*.5-.11
    if(end-begin>.16)ledge((begin+end)*.5,threshold,end-begin,.28,.078,scan.plinth,false)
    begin=Math.max(begin,q.x+q.w*.5+.11)
  }
  if(length-.09-begin>.16)
    ledge((length-.09+begin)*.5,threshold,length-.09-begin,.28,.078,scan.plinth,false)
  for(const row of bands){
    for(let i=0;i<row.length;i++){
      const q=row[i],u=q.x,y=q.y,w=q.w,h=q.h,kind=q.code&3
      if(y+h<street+.4 || y>48)continue
      const edge=Math.min(i?u-(row[i-1].x+row[i-1].w*.5):u,
        i+1<row.length?row[i+1].x-row[i+1].w*.5-u:length-u)-w*.5
      const rim=Math.min(edge*(row.length>1?.47:.88),kind?.165:traditional?.125:.062)
      const porch=(q.depth>>4)&7
      const inferred=!!(q.code&128)
      const finish=kind?light:stone
      const arch=Math.min((q.shape&15)*.1,w*.53,h*.46)
      const covered=onBalcony(q)
      const balcony=porch>=3 && !covered && !inferred && !kind && y>street+2.5
      const sill=Math.min(.215,Math.max(0,rim)*1.3)
      if(!glass && y>street+.35 && !balcony && !covered){
        ledge(u,y-.065,w+2*sill,.121,porch?Math.min(.29,.105+.058*porch):.155,light)
      }
      if(balcony && edge>.16 && support(u,y-.063,w+sill*2,.15)){
        const d=Math.min(.88,.16+porch*.105)
        if(!place(u,y-.063,d*.5-.055,w+sill*2,.146,d+.11,stone,false))continue
        place(u,y+.88,d-.06,w+sill*2,.061,.075,iron,false)
        place(u,y+.08,d-.06,w+sill*2,.046,.048,iron)
        const n=Math.max(3,Math.round((w+sill*2)/.17))
        for(let j=0;j<=n;j++)
          place(u+(w+sill*2-.06)*(j/n-.5),y+.48,d-.06,.032,.8,.034,iron)
        for(const s of [-1,1]){
          place(u+s*(w*.5+sill-.04),y+.88,d*.48,.06,.058,d,iron)
          if(traditional)place(u+s*w*.32,y-.25,d*.22,.128,.3,d*.55,shade)
        }
      }
      if(rim<.032 || glass || !support(u,y+h*.5,w+rim*2,h))continue
      const d=kind?.147:traditional?.082:.057
      if(arch>.08) {
        const a=w*.5+rim*.5, b=arch+rim*.5
        const n=kind?10:6
        for(let j=0;j<n;j++){
          const p=Math.PI*j/n,r=Math.PI*(j+1)/n
          const du=a*(Math.cos(r)-Math.cos(p)),dy=b*(Math.sin(r)-Math.sin(p))
          const at=u+a*Math.cos(p)+du*.5, on=y+h-arch+b*Math.sin(p)+dy*.5
          if(support(at,on,Math.abs(du)+rim,Math.abs(dy)+rim))
            place(at,on,d*.5-.05,Math.hypot(du,dy)+.024,rim,d+.1,j%2?stone:light,true,'box',Math.atan2(dy,du))
        }
        if(traditional) {
          ledge(u,y+h+.07,rim*1.6,.234,d+.04,light)
          if(kind && h>3.25 && rim>.09)for(const sign of [-1,1]){
            const at=u+(w+rim)*.5*sign
            ledge(at,y+h-arch-.041,rim+.17,.128,d+.073,light)
            ledge(at,y+h-arch-.155,rim+.08,.087,d+.032,shade)
          }
        }
      } else {
        ledge(u,y+h+rim*.46,w+rim*2,rim,d,finish)
        if((q.shape&64) && traditional && h>1.3)
          ledge(u,y+h+.17,w+rim*2+.15,.092,.225,light)
      }
      if(kind || traditional && h>1.25 || q.depth>0){
        for(const sign of [-1,1]){
          const at=u+(w+rim)*.5*sign
          ledge(at,y+(h-arch)*.5,rim,h-arch,d,finish)
          if(kind)ledge(at,y+.215,rim+.053,.405,d+.04,shade)
        }
      }
      if(kind && y<street+.56){
        const bottom=Math.max(.08,y-street)
        ledge(u,street+bottom*.45,w+rim*2,bottom,.19,dark)
      }
    }
  }
}
