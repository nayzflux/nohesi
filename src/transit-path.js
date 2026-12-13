import { clamp } from './physics.js'

// SYTRAL supplies a directed polyline for each variant. Its zero is the
// projection of the newest GPS fix. Negative chainage runs back along it.
function at(path,s) {
  let lo=0, hi=path.length/3-1
  while(lo+1<hi){
    const mid=(lo+hi)>>1
    if(path[mid*3]<s*10)lo=mid
    else hi=mid
  }
  const i=lo*3
  const t=(s*10-path[i])/(path[i+3]-path[i])
  return {x:(path[i+1]+(path[i+4]-path[i+1])*t)/10,
    z:(path[i+2]+(path[i+5]-path[i+2])*t)/10}
}

function previousFix(path,v,distance){
  let best=Infinity, start=0
  for(let i=3;i<path.length;i+=3){
    const x=path[i-2]/10,z=path[i-1]/10
    const dx=path[i+1]/10-x,dz=path[i+2]/10-z
    const t=clamp(((v.fromX-x)*dx+(v.fromZ-z)*dz)/(dx*dx+dz*dz||1),0,1)
    const s=(path[i-3]+t*(path[i]-path[i-3]))/10
    if(s>0 || s < -Math.min(v.tram?1350:900,2*distance+48))continue
    const cost=(x+dx*t-v.fromX)**2+(z+dz*t-v.fromZ)**2+.015*(s+distance)**2
    if(cost<best){best=cost;start=s}
  }
  return best<36**2?-start:0
}

const dist=(a,b)=>Math.hypot(a.x-b.x,a.z-b.z)
const tangent=(a,b)=>Math.atan2(b.x-a.x,a.z-b.z)
const mix=(a,b,t)=>a+(b-a)*t

// Generate a short local track only for vehicles near a camera or player.
// The rail/road matcher runs here, never once per image. Smooth coordinates
// before taking the tangent so a noisy azimuth cannot spin a moving vehicle.
export function movement(v,fit){
  let path=v.trace?.path
  const dx=v.x-v.fromX,dz=v.z-v.fromZ,distance=Math.hypot(dx,dz)
  let length=distance<2?0:path?previousFix(path,v,distance):distance
  if(length<1){
    // Off-line diversions and truncated variants must not immobilise
    // a vehicle or turn it backwards to reach the new GPS fix.
    if(distance>5){path=null;length=distance}
    else length=0
  }
  const heading=length?Math.atan2(dx,-dz):(v.bearing||0)*Math.PI/180
  function raw(s){
    if(path){
      const p=at(path,s)
      return {...p,yaw:tangent(at(path,s-3),at(path,s+3))}
    }
    return {x:v.x+Math.sin(heading)*s,z:v.z-Math.cos(heading)*s,yaw:heading}
  }
  // Sample past both ends for a stable heading even while stopped.
  const behind=Math.ceil(length/2)+(v.tram?18:5)
  const knots=[],radius=v.tram?3:5
  for(let i=-behind-radius;i<=7+radius;i++){
    const p=raw(i*2)
    knots.push(fit(p,!!path))
  }
  // A road crossing over the track is not a ramp. Reject isolated
  // altitude changes between neighbouring 2 m probes in both directions.
  const limit=v.tram ? .16 : .30
  for(let i=1;i<knots.length;i++){
    const a=knots[i-1],b=knots[i]
    b.forward=clamp(b.y,(a.forward??a.y)-limit,(a.forward??a.y)+limit)
  }
  for(let i=knots.length-2;i>=0;i--){
    const a=knots[i+1],b=knots[i]
    b.backward=clamp(b.y,(a.backward??a.y)-limit,(a.backward??a.y)+limit)
  }
  for(const p of knots)p.y=((p.forward??p.y)+(p.backward??p.y))*.5
  const points=[]
  for(let i=radius;i<knots.length-radius;i++){
    const p={x:0,y:0,z:0}
    for(let j=-radius;j<=radius;j++){
      const a=knots[i+j],w=(radius+1-Math.abs(j))/(radius+1)**2
      p.x+=a.x*w
      p.z+=a.z*w
      p.y+=a.y*w
    }
    points.push(p)
  }
  // Preserve the last visible pose across a new fix or a change of
  // variant. Apply the correction to all three sections of a tram.
  if(v.previous && length){
    const offset=Math.min(length,32)
    const origin=point(-length)
    const a=v.previous
    if(dist(a,origin)<Math.min(14,offset*.45)&&Math.abs(a.y-origin.y)<3){
      for(const [i,p] of points.entries()){
        const w=clamp(1-(2*(i-behind)+length)/offset,0,1)
        p.x+=(a.x-origin.x)*w
        p.y+=(a.y-origin.y)*w
        p.z+=(a.z-origin.z)*w
      }
    }
  }
  function point(s){
    const u=clamp(behind+s/2,0,points.length-1)
    const k=Math.min(points.length-2,Math.floor(u)),f=u-k
    const a=points[k],b=points[k+1]
    return {x:mix(a.x,b.x,f),y:mix(a.y,b.y,f),z:mix(a.z,b.z,f)}
  }
  const end=point(0)
  return {point,length,end,heading,duration:(v.duration??15000)/1000}
}

export function vehiclePose(motion,t){
  const {point,length,heading}=motion
  const s=(t-1)*length
  const a=point(s-1.6),b=point(s+1.6)
  const span=dist(a,b)
  return {...point(s),yaw:span>.1?tangent(a,b):heading,pitch:Math.atan2(b.y-a.y,Math.max(span,.1)),
    speed:t<1?length/motion.duration:0,s}
}
