import { pan } from './roof-material.js'
import { polygon } from './map-mesh.js'
import { clip, paint, edge, level, curtain, inside, lerp } from './roof-shapes.js'

// Each branch is either a separating line (step or valley) or the measured
// planes of one convex section. Keep the exact original rings throughout.
// Decoder for scripts/roof-multi.py, planar gradients in units of 1/1024.
export function sectioned({rings,top,base,tint,edgeColour},{bytes,u16},at,angle,rgb) {
  // The wall never grows past its original upper bound. If a survey puts
  // the entire cover slightly higher, close that last part as a gable.
  const measured=u16(at+2)*.1, eave=Math.min(top,measured)
  if (Math.abs(u16(at)-(top-base)*10)>.55 || eave<base+2 || measured>top+.5) return null
  let stamp=2166136261
  for (const ring of rings) {
    stamp=Math.imul(stamp^ring.length,16777619)
    for (const v of ring) stamp=Math.imul(stamp^(v&65535),16777619)
  }
  if (stamp!==(u16(at+4)|u16(at+6)<<16)) return null
  at+=8
  const lines=new Map(), origin=edge(rings[0],0)
  const signed=i=>u16(i)<<16>>16
  function read() {
    const count=bytes[at++]
    if (count) {
      const sheets=[]
      for (let i=0;i<count;i++) {
        const a=signed(at)/1024, b=signed(at+2)/1024, h=signed(at+4)/50-eave
        const colour=rgb(u16(at+6)), slope=Math.hypot(a,b)
        const draw=pan(colour,bytes[at+8],slope>.085 ? Math.atan2(-a,b) : angle,slope)
        sheets.push({height:p=>(p.x-origin.x)*a+(p.y-origin.y)*b+h,draw,colour})
        at+=9
      }
      return {sheets}
    }
    const turn=u16(at), offset=signed(at+2)
    at+=4
    const theta=turn*Math.PI/32768, x=Math.cos(theta), z=Math.sin(theta)
    const side=p=>(p.x-origin.x)*x+(p.y-origin.y)*z-offset*.01
    const branch={x,z,side}
    // An identical divider can recur on opposite sides of a crossing.
    lines.set((turn&32767)+(turn>=32768?-offset:offset)*32768,branch)
    branch.left=read()
    branch.right=read()
    return branch
  }
  const root=read()
  return {
    eave,
    sectioned:true,
    draw(batch) {
      function roof(points,node) {
        if (points.length<3) return
        if (node.sheets) return paint(batch,points,node.sheets,eave)
        roof(clip(points,node.side),node.left)
        roof(clip(points,p=>-node.side(p)),node.right)
      }
      polygon(rings,(a,b,c)=>roof([a,b,c],root))
      function wall(a,b,node,colour) {
        if (node.sheets) return curtain(batch,a,b,level,node.sheets,eave,colour)
        const u=node.side(a), v=node.side(b)
        if (u>1e-7 && v< -1e-7 || v>1e-7 && u< -1e-7) {
          const p=lerp(a,b,u/(u-v))
          wall(a,p,u<0?node.left:node.right,colour)
          wall(p,b,v<0?node.left:node.right,colour)
        } else {
          const right=Math.abs(u)+Math.abs(v)<1e-7 ?
            inside(rings,(a.x+b.x)*.5+node.x*.001,(a.y+b.y)*.5+node.z*.001) : u+v>0
          wall(a,b,right?node.right:node.left,colour)
        }
      }
      let slot=0
      for (const ring of rings) for (let i=0;i<ring.length;i+=2) {
        wall(edge(ring,i),edge(ring,(i+2)%ring.length),root,edgeColour?.(slot)??tint)
        slot++
      }
      const locate=p=>{
        if (!inside(rings,p.x,p.y)) return
        let node=root
        while (!node.sheets) node=node.side(p)<0?node.left:node.right
        return node.sheets
      }
      for (const line of lines.values()) {
        const {x,z,side}=line
        const dist=side(origin)
        const start={x:origin.x-dist*x,y:origin.y-dist*z}
        const point=(t,k=0)=>({x:start.x-t*z+k*x,y:start.y+t*x+k*z})
        const cuts=[]
        function meet(p) { cuts.push((p.y-start.y)*x-(p.x-start.x)*z) }
        for (const ring of rings) for (let i=0;i<ring.length;i+=2) {
          const a=edge(ring,i), b=edge(ring,(i+2)%ring.length)
          const u=side(a),v=side(b)
          if (Math.abs(u)<1e-7) meet(a)
          if (u>1e-7 && v< -1e-7 || v>1e-7 && u< -1e-7) meet(lerp(a,b,u/(u-v)))
        }
        // Split each line at crossings and wells before joining neighbouring
        // height functions. Never extrude a riser outside the building.
        for (const other of lines.values()) {
          const cross=other.z*x-other.x*z
          if (Math.abs(cross)>1e-8) cuts.push(-other.side(start)/cross)
        }
        cuts.sort((a,b)=>a-b)
        for (let i=1;i<cuts.length;i++) {
          const a=cuts[i-1], b=cuts[i]
          if (b-a<1e-6) continue
          const t=(a+b)*.5
          const left=locate(point(t,-.0001)), right=locate(point(t,.0001))
          if (left && right && left!==right) curtain(batch,point(a),point(b),left,right,eave,tint)
        }
      }
    }
  }
}
