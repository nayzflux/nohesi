import { roadTiles } from './road.js'
import { tileId } from './lyon.js'
import { prism } from './clearance.js'
import { frame, surfaceY } from './surface.js'
import { clearIntervals, streetNeighbours } from './pavement.js'

// Each panel is both a visible piece and a finite collision segment. Keep
// it separate from the baked deck so a hit never invalidates the ground.
const rails = new WeakMap()
const empty = []
export function guardPanels(q) {
  if (q.tunnel || !(q.fast || q.bridge)) return empty
  if (rails.has(q)) return rails.get(q)
  const {a,b} = q, f = frame(q)
  const {others} = streetNeighbours(q)
  const key = tileId((a.x+b.x)/2,(a.z+b.z)/2)
  const result = []
  for (const side of [-1,1]) {
    const [wa,wb] = f.walk[side<0 ? 0 : 1]
    const walk = !q.fast && Math.max(wa,wb)>=.2
    const u = side*(f.wa+(walk ? wa-.08 : 0))
    const v = side*(f.wb+(walk ? wb-.08 : 0))
    const start = [a.x+f.nax*u,a.y,a.z+f.naz*u]
    const end = [b.x+f.nbx*v,b.y,b.z+f.nbz*v]
    const dx=end[0]-start[0], dz=end[2]-start[2]
    const length=Math.hypot(dx,dz)
    if(length<.01 || dx*q.dx+dz*q.dz<=0)continue
    const at = t => {
      const x=start[0]+t*dx, z=start[2]+t*dz
      return [x,surfaceY(q,x,z),z]
    }
    // Clip the actual outer edge, including the footway on a bridge.
    for (const [from,to] of clearIntervals(start,end,others,q.fast?.34:.17)) {
      const span=(to-from)*length
      if(span<.065)continue
      const count=Math.ceil(span/4.5)
      let p=at(from)
      for(let i=1;i<=count;i++) {
        const r=at(from+(to-from)*i/count)
        const id='guard:'+q.s+':'+result.length
        // A slip lane may pass below the rail at an oblique angle. Never
        // leave a solid (even invisible) panel in its clearance envelope.
        const raise=([x,y,z])=>[x,y+(q.fast?.89:walk?1.18:1.04),z]
        const face=[p,r,raise(r),raise(p)]
        if (!others.some(j=>prism(face,j,.025,.13,j.tunnel?6.1:4.2))) {
          result.push({id,key,p,r,side,walk,fast:q.fast,len:span/count,
            from:from+(to-from)*(i-1)/count,to:from+(to-from)*i/count,
            dx:dx/length,dz:dz/length,yaw:Math.atan2(dx,-dz)})
        }
        p=r
      }
    }
  }
  rails.set(q,result)
  return result
}

export function drawGuards(key,batch,broken) {
  for(const q of roadTiles.get(key)??[])for(const rail of guardPanels(q)) {
    if(broken.has(rail.id))continue
    const {p,r,dx,dz,side,yaw,fast,walk,len}=rail
    // Adjacent panels meet on the same mitre, including the metal lip.
    const f=frame(q)
    const at=(a,w,h)=>{
      const t=a===p?rail.from:a===r?rail.to:null
      const nx=t===null?-dz:f.nax+(f.nbx-f.nax)*t
      const nz=t===null?dx:f.naz+(f.nbz-f.naz)*t
      return [a[0]+side*nx*w,a[1]+h,a[2]+side*nz*w]
    }
    const edge=(u,v,h,k,tint)=>batch.face(at(p,u,h),at(p,v,k),at(r,v,k),at(r,u,h),tint)
    const mid=p.map((n,k)=>(n+r[k])/2)
    if(fast) {
      edge(0,.1,0,.29,0xa29d94)
      edge(.1,.07,.29,.59,0x897f74)
      edge(.07,.01,.59,.665,0xabb2b9)
      edge(.01,.09,.665,.74,0x75818c)
      edge(.09,.01,.74,.815,0xc4cbd0)
      edge(.01,.04,.815,.89,0x89949e)
      edge(.04,.21,.89,.89,0xe4e0ce)
      if(len>.4)batch.prop(...at(mid,.17,.48),.14,.91,.16,0x756f68,yaw)
      if(len>1 && Math.floor((q.s+q.len/2)/4)%4===0)
        batch.prop(...at(mid,0,.72),.04,.105,.23,side<0?0xff9949:0xe9f3ea,yaw)
    } else if(walk) {
      edge(0,0,.07,.33,0xada595)
      for(const h of [.53,.82,1.09])edge(0,0,h,h+.085,0x4b6061)
      const posts=Math.ceil(len/2)
      for(let i=0;i<posts;i++)batch.prop(...at(p.map((n,k)=>n+(r[k]-n)*(i+.5)/posts),0,.65),.09,1.06,.12,0x556b6b,yaw)
    } else {
      edge(0,.14,0,1.04,0xb7b4ab)
      edge(.14,.28,1.04,1.04,0xe0dccf)
    }
  }
}
