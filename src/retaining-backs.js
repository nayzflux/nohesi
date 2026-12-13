// At an abutment the deck edge stops at the bridge joint, but the skirt of
// the embankment is cut away over the lower carriageway. Close the exposed
// bank along the lower sidewalk, only under the approach to the bridge.
import { nearbySegments, network } from './road.js'
import { frame, sample, surfaceY } from './surface.js'
import { tileId } from './lyon.js'
import { reserve } from './clearance.js'

const ends=new Map()
for(const {segments} of network)for(let i=1;i<segments.length;i++) {
  const prev=segments[i-1],next=segments[i]
  if(!!prev.bridge===!!next.bridge||prev.tunnel||next.tunnel)continue
  const p=next.a
  const key=tileId(p.x,p.z)
  if(!ends.has(key))ends.set(key,[])
  ends.get(key).push({p,segments,i,dir:prev.bridge?1:-1})
}

function shoulder(q,side,end,recess=0) {
  const p=end?q.b:q.a,f=frame(q)
  const walk=f.walk[side<0?0:1][end]
  const lateral=side*((end?f.wb:f.wa)+Math.max(.36,walk-.05)+recess)
  const x=p.x+(end?f.nbx:f.nax)*lateral,z=p.z+(end?f.nbz:f.naz)*lateral
  return [x,surfaceY(q,x,z),z]
}

function approach({segments,i,dir}) {
  const deck=[]
  // Follow the shoulder around bends. Only the last few metres of the
  // bridge bear on the bank, leaving the span between abutments open.
  for(const d of [dir,-dir]) {
    let reach=d===dir?24:6
    for(let j=d===1?i:i-1;segments[j]&&reach>0;j+=d) {
      const q=segments[j]
      if(q.tunnel||!!q.bridge!==(d!==dir))break
      deck.push({q,d,reach})
      reach-=q.len
    }
  }
  return deck
}

function height(deck,x,z) {
  for(const {q,d,reach} of deck) {
    const s=sample(q,x,z)
    if(!s.inside||(d===1?s.t:1-s.t)*q.len>reach)continue
    const [a,b]=frame(q).walk[s.c<0?0:1]
    if(Math.abs(s.c)<=s.half+a+(b-a)*s.t)return s.y
  }
}

// A clip against a crossing street can leave a triangle instead of a whole
// panel. Split at its middle vertex so contact and rendering can interpolate
// both the sill and the cap of exactly the same remaining wall.
function panel(walls,q,side,a,b,c,d,bank=false) {
  function add(p,r,lo,hi) {
    const dx=r[0]-p[0],dz=r[2]-p[2],len=Math.hypot(dx,dz)
    if(len<.001)return
    const a={x:p[0],z:p[2],y:Math.min(p[1],lo),cap:Math.max(p[1],lo)}
    const b={x:r[0],z:r[2],y:Math.min(r[1],hi),cap:Math.max(r[1],hi)}
    if(Math.max(a.cap-a.y,b.cap-b.y)<.001)return
    walls.push({a,b,q,side,dx:dx/len,dz:dz/len,len,abutment:!bank,bank})
  }
  if(d)return add(a,b,d[1],c[1])
  const along=v=>v[0]*q.dx+v[2]*q.dz
  const [l,m,r]=[a,b,c].sort((p,r)=>along(p)-along(r))
  const length=along(r)-along(l)
  if(length<.001)return
  const y=l[1]+(r[1]-l[1])*(along(m)-along(l))/length
  add(l,m,l[1],y)
  add(m,r,y,r[1])
}

// Gailleton / Perrache: the DEM jumps between three different decks in
// the same cell. Use a continuous crest along each lower pavement. Knots
// are (chainage in metres, elevation NGF) interpolated from the shoulders
// clear of the viaduct, with the cap lowered beneath the actual beams.
// The narrowing median ends BEFORE the two pavements start to overlap.
const banks=[
  {id:6982,side:1,levels:[
    [130,163.7],[145,165.1],[165,166.1],[177,166.45],[190,167.45],[205,167.8],
    [225,167.9],[240,168.25],[248,168.95],[254,168.85],[259,168.34],[263,168.06],
    [278,167.55],[291,166.95],[299,167.05]
  ]},
  {id:6982,side:-1,median:true,levels:[
    [178,.14],[188,.95],[218,.95],[224,.14]
  ]},
  {id:6978,side:-1,median:true,levels:[
    [210,.14],[217,.86],[245,.86],[256,.14]
  ]},
  {id:6978,side:1,levels:[
    [146,165.35],[158,166.1],[174,167.5],[193,168.55],
    [217,168.9],[230,168.6],[238,167.25],[245,166.92],[270,166.7],[302,166.25],[313,166]
  ]}
]
const sections=new Map()
for(const bank of banks) {
  const {id,levels}=bank
  const road=network[id]
  for(const q of road.segments) {
    if(q.bridge||q.tunnel||q.s+q.len<=road.start+levels[0][0]||q.s>=road.start+levels.at(-1)[0])continue
    const key=tileId((q.a.x+q.b.x)/2,(q.a.z+q.b.z)/2)
    if(!sections.has(key))sections.set(key,[])
    sections.get(key).push({q,bank})
  }
}

export function bankWalls(key,walls) {
  for(const {q,bank:{side,levels,median}} of sections.get(key)??[]) {
    const start=q.s-network[q.id].start
    const a=shoulder(q,side,0,.065),b=shoulder(q,side,1,.065)
    const clear=reserve({face:(a,b,c,d)=>panel(walls,q,side,a,b,c,d,true)},
      {margin:.31,bottom:.01,top:4.28,tunnelTop:6.1})
    for(let i=1;i<levels.length;i++) {
      const [s0,h0]=levels[i-1],[s1,h1]=levels[i]
      const left=Math.max(start,s0),right=Math.min(start+q.len,s1)
      if(right<=left)continue
      const section=s=>{
        const t=(s-start)/q.len
        const [x,y,z]=a.map((v,k)=>v+(b[k]-v)*t)
        const crest=h0+(h1-h0)*(s-s0)/(s1-s0)
        return [[x,y-2.2,z],[x,median?y+crest:Math.max(y+.13,crest),z]]
      }
      const [lo,hi]=section(left),[end,top]=section(right)
      clear.face(lo,end,top,hi)
    }
  }
}

export function abutmentWalls(key,walls) {
  if(!ends.has(key))return
  for(const end of ends.get(key)) {
    const {p,dir}=end,deck=approach(end),upper=deck[0].q
    for(const q of nearbySegments(p.x,p.z,24)) {
      if(q.bridge||q.tunnel||Math.min(q.a.y,q.b.y)>p.y-1.6)continue
      const dot=dir*(upper.dz*q.dx-upper.dx*q.dz)
      if(Math.abs(dot)<.18)continue
      const side=Math.sign(dot)
      if(banks.some(b=>b.id===q.id&&b.side===side&&q.s-network[q.id].start<b.levels.at(-1)[0]&&
        q.s+q.len-network[q.id].start>b.levels[0][0]))continue
      // Only consider the bank facing the solid end of the ramp.
      const lateral=side*((p.z-q.a.z)*q.dx-(p.x-q.a.x)*q.dz)
      if(lateral< -1||lateral>q.width+7)continue
      const a=shoulder(q,side,0),b=shoulder(q,side,1)
      const clear=reserve({face:(a,b,c,d)=>panel(walls,q,side,a,b,c,d)},
        {margin:.31,bottom:.01,top:4.28,tunnelTop:6.1})
      const steps=Math.ceil(q.len/1.2)
      const point=t=>a.map((v,k)=>v+(b[k]-v)*t)
      for(let j=0;j<steps;j++) {
        const [x,y,z]=point((j+.5)/steps)
        const top=height(deck,x,z)
        if(!top||top-y<1.6||top-y>10)continue
        const l=point(j/steps),r=point((j+1)/steps)
        const cap=v=>[v[0],(height(deck,v[0],v[2])??top)-.035,v[2]]
        const low=v=>[v[0],v[1]-.36,v[2]]
        clear.face(low(l),low(r),cap(r),cap(l))
      }
    }
  }
}
