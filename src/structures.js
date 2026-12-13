import * as T from 'three'
import { nearbySegments } from './road.js'
import { reserve, volume, obstructs } from './clearance.js'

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
    for (let d=Math.ceil(q.s/42)*42-q.s;d<len;d+=42) {
      const [x,y,z]=at(d)
      const low=landHeight(x,z)-.85
      const h=y-low-.95
      if (h<2.1 || obstructs(volume(x,low+h/2,z,width*1.6,h,2.1,q.yaw),.54,.02,4.8,streets)) continue
      const tone=0xa39381
      batch.prop(x,low+h/2,z,width*.96,h,1.66,tone,q.yaw)
      for (const side of [-1,1]) {
        batch.prop(...at(d,side*width*.48,low+h/2-y),1.68,h,1.66,tone,q.yaw,'drum')
      }
      batch.prop(x,y-1.22,z,width*1.65,.71,2.15,0xb7ac9a,q.yaw)
      batch.prop(x,low+.77,z,width*1.14,1.55,2.08,0x897d72,q.yaw)
    }
    return
  }

  // At shallow urban underpasses there is less room for a vaulted lining.
  // Compute clearance at both ends so the roof follows the upper deck.
  const ceiling = p => {
    let h=5.9
    for(const other of nearbySegments(p.x,p.z,17)) {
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
  const panel=(low,high,tint)=>clear.face(low(a),low(b),high(b),high(a),tint)
  panel(p=>roof(p,-.66,0),p=>roof(p,.66,0),0x444249)
  for(const side of [-1,1]){
    // Twin tubes sometimes converge to a thin median. Share the free
    // space between opposing carriageways instead of extruding a fixed
    // 23 cm shoulder into the other traffic envelope and cutting it off.
    const clearance=p=>{
      const [x,y,z]=section(p,side,0)
      let gap=.23
      for(const other of streets){
        if(!other.tunnel || dx*other.dx+dz*other.dz>-.84)continue
        const u=x-other.a.x,v=z-other.a.z
        const d=u*other.dx+v*other.dz
        if(d<-.5||d>other.len+.5||Math.abs(other.a.y+other.grade*d-y)>1.3)continue
        const lateral=(v*other.dx-u*other.dz)*side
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
    panel(p=>roof(p,side*.66,.04),edge,0x645d54)
    panel(edge,p=>wall(p,(p===a?ha:hb)*.75),0x897e70)
    panel(p=>wall(p,-.42),p=>wall(p,.68),0x7d7771)
    panel(p=>wall(p,.68),p=>wall(p,1.21),0xb8ab96)
    panel(p=>wall(p,1.21),p=>wall(p,1.43),0xe48839)
    panel(p=>wall(p,1.43),p=>wall(p,1.5),0xf7dda8)
    panel(p=>wall(p,1.5),p=>wall(p,(p===a?ha:hb)*.75),0xc9bdab)
    panel(p=>wall(p,(p===a?ha:hb)*.75),p=>roof(p,side*.91,-.48),0x958b7e)
    panel(p=>roof(p,side*.91,-.48),p=>roof(p,side*.66,0),0x675e57)
    panel(p=>wall(p,.16),p=>wall(p,.16,.32),0xafa690)
    panel(p=>wall(p,.16,.32),p=>wall(p,-.08,.32),0x7f7c74)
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
      if(shoulder<.09)continue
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
  for(const p of [a,b]) {
    const next=nearbySegments(p.x,p.z,.12).some(other=>other!==q && other.tunnel &&
      Math.min(Math.abs(other.a.y-p.y),Math.abs(other.b.y-p.y))<1)
    if(next)continue
    const h=p===a?ha:hb
    const w=p.half??width
    // Close the end above the sloping shoulders. The opening itself
    // follows the roof, with no rectangular wall across the portal.
    for(const side of [-1,1]){
      const head=(s,h,extra=0)=>section(p,side*s,h,side*extra)
      clear.face(head(.66,h),head(.91,h-.48),head(1,h*.75,.23),head(1,h+.08,1.08),0xaa9b88)
      clear.face(head(1,h*.75,.23),head(1,-.38,.23),head(1,-.38,1.06),head(1,h+.08,1.08),0x968675)
    }
    clear.prop(p.x,p.y+h+.34,p.z,w*2+2.35,.76,.76,0xa09381,q.yaw)
    clear.prop(p.x,p.y+h+.82,p.z,w*2+2.53,.22,.93,0xc0ad93,q.yaw)
    for(const side of [-1,1]) {
      clear.prop(...section(p,side,h/2,.67*side),1.05,h+1,.88,0xb4a38d,q.yaw)
      clear.prop(...section(p,side,1.22,.15*side),.08,.23,.91,0xf5c15f,q.yaw)
    }
  }
}
