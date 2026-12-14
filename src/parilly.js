// Château d’eau de Bron, Parc de Parilly. Survey dimensions and bearings are
// in the game frame, x east, z south, y in IGN69 metres. The two open levels
// sit *between* the projecting piers, not behind a painted cylinder.
import { footprintKey } from './facades.js'
import { landHeight, stride } from './terrain.js'
import { clip } from './polygons.js'
import survey from './map/parilly.js'

const {x,z,base,lower,sill,upper,cap,rim,dome,radius,count,annex}=survey
const rad=Math.PI/180, start=survey.phase*rad, step=2*Math.PI/count
const stone=0xd6d0c3, light=0xe4ded1, shade=0xbeb9af, dark=0x938f86
const verdigris=0x899789, zinc=0x878a85, steel=0x51585a, glass=0x3e4a4e
const core=4.8, door=start+6.5*step

export function isParillyFootprint(tile,rings) {
  return tile.key===survey.tile && footprintKey(rings)===survey.handle
}

function frame(angle) {
  const c=Math.cos(angle),s=Math.sin(angle)
  return (r,t=0)=>[x+c*r-s*t,z+s*r+c*t]
}
const at=(p,y)=>[p[0],y,p[1]]
const circle=(r,n)=>Array.from({length:n},(_,i)=>frame(start+2*Math.PI*i/n)(r))
const rect=(p,r,R,w,t=0)=>[p(r,t-w),p(R,t-w),p(R,t+w),p(r,t+w)]
const fin=p=>[p(14.20,-.34),p(14.9,-.10),p(14.9,.10),p(14.20,.34)]
const pier=p=>rect(p,13.61,14.23,1.02)
const alcove=rect(frame(door),7.8,13.68,1.46)

// Keep the gaps open below the first tank, apart from the small annex.
export function addParillySolids(tile,add) {
  if(tile.key!==survey.tile)return
  const solid=(ring,lo,hi)=>add([ring.flatMap(([a,b])=>[a*10,b*10])],lo,hi)
  solid(circle(core,count),base-1,dome)
  solid(circle(radius,2*count),lower-.24,sill)
  solid(circle(radius,2*count),upper-.24,rim)
  solid(alcove,base-1,annex)
  for(let i=0;i<count;i++) {
    const p=frame(start+i*step)
    solid(pier(p),base-1,cap)
    solid(fin(p),base-1,cap)
  }
}

function prism(batch,ring,low,high,tint,top=tint) {
  for(let i=0;i<4;i++) {
    const a=ring[i],b=ring[(i+1)%4]
    batch.face(at(a,low),at(a,high),at(b,high),at(b,low),tint)
  }
  batch.face(...ring.map(p=>at(p,low)),tint)
  batch.face(...ring.map(p=>at(p,high)).reverse(),top)
}

// Profiles run from the underside up to the roof. Each entry describes
// radius, elevation and the colour of the surface leading to the next ring.
function turn(batch,n,profile) {
  let prev
  for(let k=0;k<profile.length;k++) {
    const [r,h]=profile[k]
    const ring=r?circle(r,n).map(p=>at(p,h)):null
    if(k) for(let j=0;j<n;j++) {
      const t=(j+1)%n,col=profile[k-1][2]
      if(!ring)batch.face(prev[j],[x,h,z],prev[t],null,col)
      else batch.face(prev[j],ring[j],ring[t],prev[t],col)
    }
    prev=ring
  }
}

function tanks(batch,far) {
  const n=far?count*2:count*4
  turn(batch,far?count:2*count,[[core,base-1,shade],[core,rim,shade]])
  // Flat bearings at each arcade, the lower crown and parapet, then the
  // second tank with a flared copper-green perimeter at the eaves.
  const bowl=(h)=>far?[[core-.1,h-.2,dark],[radius,h,stone]]:
    [[core-.1,h-.2,dark],[13.62,h-.2,shade],[14.2,h,light],
     [14.2,h+.18,shade],[radius,h+.25,stone]]
  turn(batch,n,[
    ...bowl(lower),[radius,sill-.22,light],[14.23,sill-.16,light],
    [14.23,sill,shade],[13.65,sill,dark],[13.65,sill-1.48,shade],
    [core-.1,sill+.04,shade]
  ])
  turn(batch,n,[
    ...bowl(upper),[radius,rim-2.36,shade],[15.4,rim-.2,verdigris],
    [15.4,rim,verdigris],[13.65,rim-.42,dark],[13.6,rim-.74,0x94897c],
    ...(far?[]:[[11.25,rim-.22,0x94897c],[9.25,rim,0x94897c],[7.25,rim-.22,0x94897c]]),
    [5,rim-.53,shade]
  ])
  // Small raised lantern and its shallow dome, above the annular roof.
  turn(batch,far?count:2*count,[
    [5.15,rim-.68,shade],[5.15,dome-1.42,steel],
    [5.42,dome-1.32,zinc],[5.42,dome-1.16,zinc],
    [4.6,dome-1.11,zinc],[3.25,dome-.58,zinc],
    [1.5,dome-.05,0x9ca19b],[0,dome]
  ])
}

function details(batch,i,a) {
  const p=frame(a),m=frame(a+step/2)
  const box=(f,r,R,w,low,high,col,top)=>prism(batch,rect(f,r,R,w),low,high,col,top)
  // Scuppers centered between piers and a thin formwork joint directly
  // above each support. The lower tank rim is inset behind the fins.
  box(m,14,14.48,.21,sill-2.18,sill-1.92,dark,light)
  box(m,14.46,14.54,.15,sill-2.14,sill-2.03,steel)
  box(p,14.02,14.16,.045,cap,rim-2.35,shade)
  box(p,13.54,14.3,1.09,base-.5,base+.34,shade,light)
  // In the shade the stair shaft and the radial beams give the open
  // levels depth. Their sections are inferred, unlike the exterior ribs.
  for(const [low,high] of [[base,lower],[sill,upper]]) {
    box(p,4.7,13.74,.19,high-.72,high-.22,shade)
    if(i%2===0)box(m,4.69,4.83,.31,low+2,high-1.5,glass)
  }
  box(p,5.08,5.26,.072,rim-.42,dome-1.31,steel)
  const next=frame(a+step)
  const rail=[p(5.36),p(5.44),next(5.44),next(5.36)]
  prism(batch,rail,dome-.44,dome-.38,steel)
  box(p,5.34,5.45,.042,dome-1.27,dome-.41,steel)
  if(i%4===0) {
    box(m,5.05,5.23,.54,rim+.52,dome-1.53,glass)
    box(m,5.22,5.28,.035,rim+.51,dome-1.51,light)
    // Roof skylights on the circular ridge, offset from the columns.
    const hatch=frame(a-step/2)
    box(hatch,8.35,10.19,.94,rim-.15,rim+.35,zinc,i===0?light:zinc)
    if(i)box(hatch,9,9.52,.25,rim+.31,rim+1.09,light,steel)
  }
}

// Clip to the actual diagonal of every supporting terrain triangle. Even
// the gentle slope in the park can swallow a simple strip near the gate.
function paving(batch,border,tint) {
  const xs=border.map(p=>p[0]),zs=border.map(p=>p[1])
  const first=a=>Math.floor(Math.min(...a)/stride)*stride
  for(let i=first(xs);i<Math.max(...xs);i+=stride) {
    for(let j=first(zs);j<Math.max(...zs);j+=stride) {
      const a=[i,j],b=[i+stride,j],c=[i+stride,j+stride],d=[i,j+stride]
      for(const tri of [[a,b,c],[a,c,d]]) {
        const cut=clip(tri,border)
        if(!cut)continue
        const v=cut.map(([X,Z])=>[X,landHeight(X,Z,false)+.03,Z])
        for(let k=1;k+1<v.length;k++)batch.face(v[0],v[k+1],v[k],null,tint)
      }
    }
  }
}

function setting(batch) {
  const panel=frame(door)
  prism(batch,rect(panel,13.67,13.82,1.14),base-.25,annex-.35,0xc0c6c3)
  prism(batch,rect(panel,13.81,13.87,.05),base,annex-.35,steel)
  prism(batch,rect(panel,7.78,13.84,1.5),annex-.14,annex,zinc)
  const aerial=frame(-39.4*rad)
  prism(batch,rect(aerial,5.05,5.51,.22),rim-.54,dome+.24,steel)
  prism(batch,rect(aerial,5.34,5.42,.04),dome+.2,dome+1.62,light)

  // A pale service walk leads to the existing circular OSM enclosure.
  // Don't rebuild the wire fence or cover the public paths beyond it.
  const path=frame(start-2.5*step)
  paving(batch,rect(path,4,30.35,1.23),0xc4b296)
  prism(batch,rect(path,4.52,4.87,1.07),base-.2,base+2.74,steel)
  for(const side of [-.5,.5])
    prism(batch,rect(path,4.84,4.92,.47,side),base+.04,base+2.63,zinc)

  const colours=[0x697b45,0x829552,0x627947,0x778749]
  for(const [i,[u,v,h]] of survey.plants.entries()) {
    const X=x+u*.1,Z=z+v*.1,H=h*.1,y=landHeight(X,Z,false)
    const w=.43+.19*H,tint=colours[i%4]
    const ring=(j,r,e)=>[X+Math.cos(i+j*2*Math.PI/5)*r*w,y+e*H,Z+Math.sin(i+j*2*Math.PI/5)*r*w]
    for(let j=0;j<5;j++) {
      const a=ring(j,1,.54),b=ring(j+1,1,.54)
      batch.face(ring(j,.56,-.17),a,b,ring(j+1,.56,-.17),tint)
      batch.face(a,[X,y+H,Z],b,null,colours[(i+1)%4])
    }
  }
}

export function drawParilly(tile,batch,far=false) {
  if(tile.key!==survey.tile)return
  tanks(batch,far)
  for(let i=0;i<count;i++) {
    const angle=start+i*step,p=frame(angle)
    prism(batch,pier(p),base-.55,cap,stone,light)
    prism(batch,fin(p),base-.56,cap+.02,light)
    if(!far)details(batch,i,angle)
  }
  prism(batch,alcove,base-.5,annex-.1,shade)
  if(!far)setting(batch)
}
