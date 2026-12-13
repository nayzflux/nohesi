import { nearest, nearbySegments, width as roadWidth } from './road.js'
import { landHeight, ground, walkHeight } from './terrain.js'
import { reserve } from './clearance.js'

const mix=(a,b,t)=>a+(b-a)*t
const clamp=(v,b)=>Math.max(-b,Math.min(v,b))

// At a level crossing the embedded track and the tram use the same height as
// the carriageway. Beneath an elevated road, keep the lower track independent.
export function trackHeight(x,z) {
  const h=ground(x,z)
  const p=nearest(x,z,-1,14,-1,undefined,q=>!q.tunnel && Math.abs(q.a.y-h)<2.1)
  if (p && p.distance<=roadWidth(p.s)+.38) return p.y+.012
  return walkHeight(x,z,h)+.035
}

function controls(points,levels,spacing) {
  const line=[]
  for(let i=0;i<points.length-2;i+=2){
    const x=points[i]/10,z=points[i+1]/10
    const dx=points[i+2]/10-x,dz=points[i+3]/10-z
    const len=Math.hypot(dx,dz)
    if(len<.05)continue
    const n=Math.ceil(len/spacing)
    for(let j=0;j<n;j++){
      const t=j/n
      line.push({x:x+dx*t,z:z+dz*t,dx:dx/len,dz:dz/len,
        y:levels && mix(levels[i/2],levels[i/2+1],t)/10})
    }
  }
  if(!line.length)return []
  line.push({...line.at(-1),x:points.at(-2)/10,z:points.at(-1)/10,y:levels?.at(-1)/10})
  for(let i=0;i<line.length;i++){
    const a=line[Math.max(0,i-1)],b=line[i]
    const norm=Math.max(1.04,1+a.dx*b.dx+a.dz*b.dz)
    b.nx=-(a.dz+b.dz)/norm
    b.nz=(a.dx+b.dx)/norm
  }
  return line
}

function routePoint(r,d,h=0){
  return [r.x+r.nx*d,r.y+h+r.slope*d,r.z+r.nz*d]
}

export function paths(tile,batch) {
  for (const [kind,w,bridge,p,levels] of tile.paths) {
    const rail=kind==='rail'||kind==='tram'
    const bank=kind==='bankCycle'||kind==='bankWalk'
    const cycle=kind==='cycleway'||kind==='bankCycle'
    const stairs=kind==='steps'
    const wall=kind==='retaining_wall'||kind==='quay'
    const width=w/10 || (rail?2.75:cycle?2.7:kind==='pedestrian'||bank?4:stairs?2.45:1.75)
    const half=width/2
    const line=controls(p,levels,stairs?3.2:rail||bank||wall?4:5.5)
    let prev,travel=0
    for(const node of line) {
      const {x,z,nx,nz}=node
      const natural=ground(x,z)
      let y=levels?node.y:rail?trackHeight(x,z):walkHeight(x,z,natural)
      if(!bridge && bank) y=Math.max(162.85,natural)
      if(wall)y=natural
      node.y=y+(bridge?.045:rail?0:bank?.069:.026)
      node.slope=0
      if(!rail && !stairs && !bridge && !wall) {
        const a=landHeight(x-nx*half,z-nz*half),b=landHeight(x+nx*half,z+nz*half)
        node.slope=clamp((b-a)/width,.034)
      }
      if(!prev){prev=node;continue}
      const dx=x-prev.x,dz=z-prev.z
      const length=Math.hypot(dx,dz)
      if (length<.05){prev=node;continue}
      const yaw=Math.atan2(dx,-dz)
      const midX=x-dx/2, midZ=z-dz/2
      const roads=nearbySegments(midX,midZ,half+length/2+12)
      const clear=roads.length?reserve(batch,{roads,margin:.1,bottom:rail?.045:-.32,top:4.15}):batch
      const A=(u,h)=>routePoint(prev,u,h),B=(u,h)=>routePoint(node,u,h)
      const pt=(t,u,h)=>A(u,h).map((v,k)=>mix(v,B(u,h)[k],t))
      function band(l,r,low,high,tint) {
        clear.face(A(l,low),A(r,high),B(r,high),B(l,low),tint)
      }
      if(wall){
        band(-.09,.09,-2.1,.29,0x958778)
        band(-.09,.14,.29,.29,0xd4c4a8)
      } else if (stairs) {
        const n=Math.max(1,Math.min(Math.ceil(length/.18),Math.round(Math.abs(node.y-prev.y)/.164)))
        for(let i=0;i<n;i++){
          const t=(i+.5)/n
          const height=Math.min(.38,Math.abs(node.y-prev.y)/n)+.13
          clear.prop(...pt(t,0,.056-height/2),width,height,length/n+.025,0xbdb6a4,yaw)
        }
      } else {
        const tint=rail?(kind==='tram'?0x7d8964:0x716e67):cycle?0xa66050:bank?0xd4bd94:bridge?0xb7af9f:0xd9ccb7
        // At crossings a green tram bed gives way to asphalt. Keep only the
        // two rails, flush with the road paint, not a step or a full slab.
        if(rail) reserve(batch,{roads,margin:.04,bottom:-.42,top:4.15})
          .face(A(-half),A(half),B(half),B(-half),tint)
        else band(-half,half,0,0,tint)
        if(rail) {
          for(const d of [-.72,.72]) {
            band(d-.085,d+.085,.007,.007,0x363c40)
            band(d-.04,d+.04,.017,.017,0x929696)
          }
          if (kind==='rail')for(let d=Math.ceil(travel/.84)*.84-travel;d<length;d+=.84) {
            clear.prop(...pt(d/length,0,-.055),2.37,.11,.21,0x665747,yaw)
          }
        }
        if(bank || cycle) {
          for(const side of [-1,1]) band(half*side,(half-.082)*side,.012,.012,0xf2e5c7)
          if(cycle)for(let d=Math.ceil(travel/4)*4-travel;d<length-.24;d+=4){
            const t=d/length,r=Math.min(1,(d+1.23)/length)
            clear.face(pt(t,-.042,.016),pt(t,.042,.016),pt(r,.042,.016),pt(r,-.042,.016),0xf3ebcd)
          }
        }
        if(bridge || bank || Math.abs(node.y-prev.y)>.25){
          for(const side of [-1,1]){
            const u=side*half,a=A(u),b=B(u)
            const low=p=>bridge?p[1]-.52:Math.min(p[1]-.05,landHeight(p[0],p[2])-.27)
            clear.face(a,b,[b[0],low(b),b[2]],[a[0],low(a),a[2]],bank?0xa99177:0x998e7f)
          }
          if(bridge)band(-half,half,-.52,-.52,0x72695f)
        }
      }
      if(stairs||bridge||bank) for(const side of [-1,1]) {
        const u=(half-.075)*side
        const adjacent=pt(.5,u+side*.84,0)
        if(!bridge && !stairs && (cycle||adjacent[1]-ground(adjacent[0],adjacent[2])<.76))continue
        for(const y of [.5,1.04])band(u-.037,u+.037,y,y+.07,0x526265)
        for(let d=Math.ceil(travel/2.1)*2.1-travel;d<length;d+=2.1){
          clear.prop(...pt(d/length,u,.49),.079,1.2,.079,0x54676b,yaw)
        }
      }
      travel+=length
      prev=node
    }
  }
}
