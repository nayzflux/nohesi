import { paintYield } from './roadpaint.js'
import { paintStop } from './ortho.js'
import { decal } from './map-mesh.js'
import { texture } from './graphics.js'
import { road, width, nearest, segmentAt, wrap } from './road.js'
import { surfaceY } from './surface.js'

// One alpha-tested sheet. The long axis of each stencil runs along its lane.
export const paint = decal.clone()
paint.alphaTest = .45
paint.map = texture(1024,512,ctx=>{
  ctx.fillStyle = '#f5efdd'
  ctx.font = '900 156px Arial'
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.scale(1,2.4)
  ctx.fillText('BUS',256,108,446)
  ctx.fillText('STOP',768,108,455)
})

// Map signs to their own approach, never to a crossing road or a deck below.
export function priorities(tile,batch,crossings) {
  const seen=[]
  for(const [kind,X,Z,extra,,,,,signpost] of tile.points) {
    if(kind!=='give_way' && (kind!=='stop'||extra))continue
    const p=nearest(X/10,Z/10,-1,9,-1,undefined,q=>!q.fast&&!q.tunnel&&!q.bridge)
    if(!p || p.distance>width(p.s)+2.5)continue
    const q=p.segment
    const directed=signpost?.dir && Math.cos(q.yaw-signpost.heading)*signpost.dir>.94
    const dir=q.one?1:directed?signpost.dir:p.offset>=0?1:-1
    if(kind==='give_way' && paintYield(p,dir,batch,crossings))continue
    if(kind==='stop' && paintStop(p,dir,batch,crossings))continue
    const s=wrap(p.s-dir*.8)
    if(segmentAt(s).id!==q.id || seen.some(t=>Math.abs(t-s)<3))continue
    const centre=road(s)
    if(nearest(centre.x,centre.z,-1,12,-1,centre.y,r=>r.fast||r.tunnel||r.bridge,1))continue
    if(Math.abs(wrap(s-dir*.45)-s)<.44)continue
    if(crossings.some(c=>Math.hypot(c.centre.x-centre.x,c.centre.z-centre.z)<2.1))continue
    const w=width(s)-.22, lo=q.one?-w:.06
    if(w-lo<1.6)continue
    seen.push(s)
    const at=(d,u)=>{
      const t=s+d*dir, a=road(t,u*dir)
      return [a.x,surfaceY(segmentAt(t),a.x,a.z)+.018,a.z]
    }
    const stop=kind==='stop'
    const n=stop?1:Math.round((w-lo)/.83)
    for(let i=0;i<n;i++) {
      const a=lo+i*(w-lo)/n, b=a+(w-lo)/n*(stop?1:.55)
      batch.face(at(-.45,a),at(-.45,b),at(0,b),at(0,a),0xf4efdc,decal)
    }
    if(!stop || w-lo<2.35 || Math.abs(wrap(s-dir*4)-s)<3.99 || segmentAt(s-dir*4).id!==q.id)continue
    const other=road(s-dir*4)
    if(Math.cos(other.yaw-centre.yaw)<.99 || width(s-dir*4)<w ||
      crossings.some(c=>Math.hypot(c.centre.x-other.x,c.centre.z-other.z)<4))continue
    const mid=w-1.15
    for(let i=0;i<3;i++) {
      const d=-3.9+i
      batch.face(at(d,mid-1),at(d,mid+1),at(d+1,mid+1),at(d+1,mid-1),
        0xffffff,paint,1,1,[.5,i/3,1,i/3,1,(i+1)/3,.5,(i+1)/3])
    }
  }
}
