import { obstructs } from './clearance.js'
import { fitting } from './roof-material.js'

// A low folded ridge straddling a measured convex edge. Its sides sink into
// both roof planes and it stops at the ends of the edge, including hips.
export function ridge(batch,a,b,tint) {
  const x=b[0]-a[0], z=b[2]-a[2], n=Math.hypot(x,z)
  if (n<.45) return
  const dx=-.135*z/n, dz=.135*x/n
  const fold = (p,sign) => [
    [p[0]-dx+sign*x,p[1]-.12+sign*(b[1]-a[1]),p[2]-dz+sign*z],
    [p[0],p[1]+.085,p[2]],
    [p[0]+dx+sign*x,p[1]-.12+sign*(b[1]-a[1]),p[2]+dz+sign*z]
  ]
  // Taper the lower edges inward where an arris meets a building corner.
  const p=fold(a,.13/n), q=fold(b,-.13/n)
  if (obstructs({corners:[p[0],q[0],q[2],p[2]],rise:.21},.32,-.4,6.1)) return
  const light = tint + (((0xffffff-tint) >> 3) & 0x1f1f1f)
  batch.face(p[0],p[1],q[1],q[0],light)
  batch.face(q[2],q[1],p[1],p[2],tint)
  batch.face(...p,null,tint)
  batch.face(...q,null,tint)
}

function band(batch,a,b,colour) {
  for (let i=0;i<4;i++) {
    const j=(i+1)%4
    fitting(batch,a[i],a[j],b[j],b[i],colour)
  }
}

// A detected light follows its supporting roof. Stacks rise vertically and
// have horizontal coping. Require every corner and the centre to be carried
// by the actual near mesh, after rounding to the packed decimetre frame.
export function adorn(batch,{x,z,w,d,h,angle,kind},support,tint) {
  const cos=Math.cos(angle), sin=Math.sin(angle)
  const u=w*.5, v=d*.5
  const corners=[[-u,-v],[u,-v],[u,v],[-u,v]].map(([a,b])=>{
    const px=x+a*cos-b*sin, pz=z+a*sin+b*cos
    return [px,support(px,pz),pz]
  })
  const centre=support(x,z)
  if (!Number.isFinite(centre) || corners.some(p=>!Number.isFinite(p[1]))) return
  const low=Math.min(...corners.map(p=>p[1])), high=Math.max(...corners.map(p=>p[1]))
  if (high-low>1.8 || Math.abs(corners.reduce((s,p)=>s+p[1],0)*.25-centre)>.075) return
  if (kind!==2 && high>centre+h-.17) return
  const top=kind===2 ? high+.12 : centre+h
  const middle=(top+low)/2
  if (obstructs({corners:corners.map(p=>[p[0],middle,p[2]]),rise:(top-low)/2+.11},.32,-.4,6.1)) return
  const ring=(scale,dy,flat=false)=>corners.map(p=>[
    x+(p[0]-x)*scale,(flat?top:centre+(p[1]-centre)*scale)+dy,z+(p[2]-z)*scale
  ])
  const foot=ring(1,-.065)
  if (kind===2) {
    const rim=ring(1,.082), pane=ring(.82,.10)
    band(batch,foot,rim,0x4f5659)
    band(batch,rim,pane,0xc0c0af)
    fitting(batch,...pane,0x364958)
  } else {
    // Broad returns above a pitched roof include the stone apron and a
    // bank of flues. A low, wide projection over a terrace is usually a
    // sheet-metal cabinet. Use the actual supporting slope to distinguish.
    const clay=(tint>>16)>(tint&255)+20
    const bank=kind===1 && high-low>.14*Math.min(w,d) && h>1.15 && Math.min(w,d)<1.85
    const unit=kind===1 && !bank
    if (unit) {
      const cap=ring(1,-.19,true), lip=ring(1,-.07,true), inset=ring(.9,0,true)
      band(batch,foot,cap,0x9d9c93)
      band(batch,cap,lip,0x495253)
      band(batch,lip,inset,0xc5c5b9)
      fitting(batch,...inset,0x9fa7a7)
      return
    }
    // Fit the stylised coping and outlets inside the measured height. The
    // number of outlets is inferred from breadth, not resolved in the laser.
    const outlets=h>1.15 && top-high>.59
    const drop=outlets?Math.min(.33,h*.15):0
    const shaft=ring(.71,.09), shoulder=ring(.71,-drop-.105,true)
    const cap=ring(.84,-drop,true)
    const body=bank?0xbba38c:clay?0xb37c61:0xbcab95
    band(batch,foot,shaft,0x837a72)
    band(batch,shaft,shoulder,body)
    band(batch,shoulder,cap,0xdac5ac)
    fitting(batch,...cap,outlets?0x8c7970:0x473b32)
    if (outlets) {
      const n=Math.max(1,Math.min(3,Math.floor(Math.max(w,d)/.74)))
      const width=Math.min(.35,Math.min(w,d)*.51)
      for (let i=0;i<n;i++) {
        const k=((i+.5)/n-.5)*.69
        const u=w>=d?w*k:0, v=w<d?d*k:0
        const vent=(side,y)=>[[-1,-1],[1,-1],[1,1],[-1,1]].map(([a,b])=>{
          const dx=u+a*side*.5, dz=v+b*side*.5
          return [x+cos*dx-sin*dz,y,z+sin*dx+cos*dz]
        })
        const mouth=vent(width*.85,top)
        band(batch,vent(width,top-drop),mouth,clay?0x8e5840:0x8d8377)
        fitting(batch,...mouth,0x473b32)
      }
    }
  }
}
