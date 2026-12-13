// Coordinates are in metres. Work along complete routes, before assigning
// anything to a streaming tile. Cross streets keep their common control point.
// Tight curves get more cross sections. There is no global resampling grid.
const dot = (a,b) => a.dx*b.dx+a.dz*b.dz
const cross = (a,b) => a.dx*b.dz-a.dz*b.dx

function measure(q) {
  const x=q.b.x-q.a.x,z=q.b.z-q.a.z
  q.len=Math.hypot(x,z)
  q.dx=x/q.len
  q.dz=z/q.len
  q.yaw=Math.atan2(x,-z)
}

function clean(segments,anchor) {
  // Very short reversals sometimes occur between two coincident surveys
  // of a straight road. Never bypass an arm of a fork or a level change.
  for(let i=1;i<segments.length-1;i++) {
    const a=segments[i-1],b=segments[i],c=segments[i+1]
    if(b.len>1.3 || dot(a,b)>-.3 || dot(c,b)>-.3 || dot(a,c)<.88 ||
        anchor(b.a)||anchor(b.b)||a.order!==b.order||b.order!==c.order)continue
    if(Math.hypot(b.b.x-a.a.x,b.b.z-a.a.z)<.55)continue
    a.b=b.b
    measure(a)
    segments.splice(i--,1)
  }
}

function fair(segments,anchor) {
  // A bounded corner cut reduces survey jitter but keeps narrow, winding
  // streets inside their measured right of way. Simultaneous displacements
  // make the fit independent of the direction in which a route was packed.
  const shifts=[]
  for(let i=1;i<segments.length;i++) {
    const p=segments[i-1],q=segments[i],a=q.a
    const cos=dot(p,q)
    if(cos>.99984 || anchor(a) || p.order!==q.order)continue
    const k=Math.min(.215*Math.min(p.len,q.len),
      (cos<.5?.96:q.fast?.6:.47)/Math.sqrt(2-2*cos))
    shifts.push([a,(q.dx-p.dx)*k,(q.dz-p.dz)*k])
  }
  for(const [a,dx,dz] of shifts){a.x+=dx;a.z+=dz}
  for(const q of segments)measure(q)
}

function tangent(p,q,straight) {
  const along=1+dot(p,q)
  if(along<.34)return straight
  const x=p.dx+q.dx,z=p.dz+q.dz
  const len=Math.hypot(x,z)
  return {dx:x/len,dz:z/len}
}

// An interpolating cubic in the ground plane. Derivatives are shared across
// knots, with shorter handles next to a short survey interval. The vertical
// profile is solved separately, after the final arc lengths are known.
export function align(segments,samples,start,loop,anchor) {
  clean(segments,anchor)
  fair(segments,anchor)
  const out=[]
  let s=start
  samples.length=0
  samples.push(segments[0].a)
  function add(q) {
    q.s=s
    s+=q.len
    out.push(q)
    samples.push(q.b)
  }
  for(let i=0;i<segments.length;i++) {
    const q=segments[i],{a,b,len}=q
    const p=segments[i-1]??(loop?segments.at(-1):q)
    const n=segments[i+1]??(loop?segments[0]:q)
    if(len<.48 || dot(p,q)>.99989 && dot(q,n)>.99989){add(q);continue}
    const left=anchor(a)&&dot(p,q)<.77?q:tangent(p,q,q)
    const right=anchor(b)&&dot(q,n)<.77?q:tangent(q,n,q)
    const u=cross(q,left),v=cross(q,right)
    const handle=(a,t)=>Math.min(len,.82*a+.53*len,.92/Math.max(.001,Math.abs(t)))
    const l=handle(p.len,u),r=handle(n.len,v)
    const deviation=Math.max(Math.abs(u*l-v*r)/8,Math.abs(u*l+v*r)/17)
    const curvature=Math.max(Math.abs(u-v),.73*Math.abs(u+v))
    const count=Math.min(12,Math.floor(len/.32),
      Math.ceil(Math.max(Math.sqrt(deviation/.062),curvature/.19,1)))
    if(count<=1){add(q);continue}
    let last=a
    for(let j=1;j<=count;j++) {
      const t=j/count,k=1-t,w=t*t*(3-2*t)
      const point=j===count?b:{
        x:a.x+(b.x-a.x)*w+l*left.dx*t*k*k-r*right.dx*t*t*k,
        z:a.z+(b.z-a.z)*w+l*left.dz*t*k*k-r*right.dz*t*t*k,
        y:a.y+(b.y-a.y)*t
      }
      if(point!==b && q.order)point.layer=q.order
      const part={...q,a:last,b:point}
      measure(part)
      add(part)
      last=point
    }
  }
  segments.length=0
  for(const q of out)segments.push(q)
  return s
}
