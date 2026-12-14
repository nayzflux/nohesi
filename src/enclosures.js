import { drawWalkPanels, walkPanels } from './walk-contact.js'
import { fittingPanels, hasFittingPanels } from './fittings.js'
import { quatreVentsRails } from './fourviere.js'
import { gardenPanels, isGardenMasonry } from './gardens.js'
import { replacedSportsWall } from './sports.js'
import { isLugdunumFence } from './lugdunum.js'
import { squareContact } from './squares.js'
import { isRhonePoolFence } from './rhone-pool.js'
import { decodeSurveyWalls, drawSurveyWall, hasSurveyWalls } from './survey-walls.js'
import records from './map/enclosures.js'
import wallHeights from './map/wall-heights.js'
import { unpack, size } from './lyon.js'
import { terrain, landHeight, walkHeight } from './terrain.js'
import { nearbySegments } from './road.js'
import { clip } from './polygons.js'
import { prism } from './clearance.js'
import { inBuilding } from './placement.js'
import { clamp, playerHalfWidth, playerHalfLength } from './physics.js'

// Same order as lyon_enclosures.py. Half widths in metres.
const widths = [.145, .18, .135, .37, .052, .13, .065, .38]
const cached = new WeakMap()
const empty = []

// OSM artwork "Statue équestre de Louis XIV". Align the plinth with the
// kerbs of the raised parvis, not the centre of the wider Place Bellecour.
export const leCheval={x:-113.4,z:-4.1,yaw:.378}
const podium=(x,z)=>Math.abs(x-leCheval.x)<16 && Math.abs(z-leCheval.z)<16

// Preserve both pieces when a driveway passes through the middle. Include the
// cap and foundations in the road envelope. The fourth coordinate tracks how
// far along this wall each cut is, including the intersection on a slope.
export function openSpans(a, b, height, radius, roads, foot=-.42, measured=false) {
  const corner = (p, h, t) => [p[0], p[1]+h, p[2], t]
  const face = [corner(a,foot,0),corner(b,foot,1),corner(b,height+.15,1),corner(a,height+.15,0)]
  const blocked = []
  for (const q of roads) {
    // Narrow a theoretical verge only along a confirmed parallel face,
    // never through the mouth of an entrance, a tunnel or a bridge.
    const parallel=measured&&!q.fast&&!q.bridge&&!q.tunnel&&
      Math.abs((b[0]-a[0])*q.dx+(b[2]-a[2])*q.dz)>.94*Math.hypot(b[0]-a[0],b[2]-a[2])
    const cut = prism(face,q,radius+(parallel?.135:.28),-.35,q.tunnel ? 6.1 : 4.25)
    if (!cut) continue
    const t = cut.map(v=>v[3])
    blocked.push([Math.min(...t),Math.max(...t)])
  }
  const spans = []
  let from = 0
  for (const [lo,hi] of blocked.sort((a,b)=>a[0]-b[0])) {
    if (lo>from) spans.push([from,lo])
    from = Math.max(from,hi)
  }
  if (from<1) spans.push([from,1])
  return spans
}

// Decoded once per loaded tile. Rendering and collisions use the same cuts.
// Long OSM edges stop at 24 m before encoding. Sample the relief more finely
// here so garden walls follow the ground on the slopes of the Croix-Rousse.
// Along a cut bank, the ground under the outer face can be a metre
// below the centreline. Fit the plinth to both faces before reserving
// the road volume, including the low point between the end posts.
function foundation(a,b,dx,dz,len,radius) {
  let foot=-.23
  const n=Math.ceil(len/.55)
  for(let i=0;i<=n;i++) {
    const t=i/n
    const x=a[0]+(b[0]-a[0])*t, z=a[2]+(b[2]-a[2])*t
    const low=Math.min(landHeight(x-dz*radius,z+dx*radius),landHeight(x+dz*radius,z-dx*radius))
    foot=Math.min(foot,low-a[1]-(b[1]-a[1])*t-.14)
  }
  return foot
}

function* survey(tile,result) {
  let processed=0
  for(const panel of fittingPanels(tile.key,walkHeight)) {
    result.push(panel)
    if(++processed%40===0)yield
  }
  for (const panel of decodeSurveyWalls(tile.key)) {
    if(replacedSportsWall(panel))continue
    result.push(panel)
    if(++processed%80===0)yield
  }
  if(!records[tile.key])return
  const measured=wallHeights[tile.key]
  for (const [index,record] of unpack(records[tile.key]).entries()) {
    const [style,h,u,v] = record
    const radius=widths[style]
    const variation=Math.abs(u*17+v*7)%4
    let x=tile.x0+u/10, z=tile.z0+v/10
    // The four L-shaped edges of the podium (OSM 387504425/426/429/430)
    // have no tagged height. Draw their stone copings at sitting height.
    const nominal=style===0 && podium(x,z) ? .48 : h/10
    let a=[x,walkHeight(x,z),z]
    for (let i=4; i<record.length; i+=2) {
      const dx=record[i]/10, dz=record[i+1]/10
      const length=Math.hypot(dx,dz)
      const n=Math.ceil(length/3.6)
      const roads=nearbySegments(x+dx/2,z+dz/2,length/2+17)
      for (let k=1; k<=n; k++) {
        if (++processed%32===0)yield
        const X=x+dx*k/n, Z=z+dz*k/n
        const b=[X,walkHeight(X,Z),Z]
        const start=a
        a=b
        if (Math.abs(b[1]-start[1])>length/n*.68+.2) continue
        const cap=measured?.[index+'/'+(i/2-2)+'/'+(k-1)]
        const da=cap?.[0]/20-start[1],db=cap?.[1]/20-b[1]
        const raised=cap && Math.min(da,db)>nominal && Math.max(da,db)<10 &&
          Math.abs(cap[1]-cap[0])/20<length/n*.58+.45
        // Keep the measured coping in NGF, even above a locally recut
        // verge. Sink the shorter end of the base into the terrain.
        const height=raised?Math.max(da,db):nominal
        const p0=raised?[start[0],cap[0]/20-height,start[2]]:start
        const p1=raised?[X,cap[1]/20-height,Z]:b
        const at=t=>p0.map((c,m)=>c+(p1[m]-c)*t)
        const foot=foundation(p0,p1,dx/length,dz/length,length/n,radius)
        if(foot< -2.6)continue
        for (const [lo,hi] of openSpans(p0,p1,height,radius,roads,foot,raised)) {
          const len=length*(hi-lo)/n
          if (len<.32) continue
          const p=at(lo), r=at(hi)
          const [mx,y,mz]=at((lo+hi)/2)
          if(isRhonePoolFence(mx,mz,style))continue
          if(isLugdunumFence(mx,mz,style)||isGardenMasonry(mx,mz,style))continue
          if (inBuilding(mx,mz,y,radius*.7,height)) continue
          result.push({p,r,style,height,raised,radius,len,foot,variation,dx:dx/length,dz:dz/length,
            start:lo>0||k===1,end:hi<1||k===n&&i===record.length-2})
        }
      }
      x+=dx
      z+=dz
    }
  }
}

// Stream the neighbourhood in batches. If the car reaches a new sector
// mid-build (e.g. after a teleport), finish the same job for collision.
function* read(tile) {
  if (!tile || (!records[tile.key]&&!hasSurveyWalls(tile.key)&&!hasFittingPanels(tile.key)))return empty
  let job=cached.get(tile)
  if(!job) {
    const panels=[]
    job={panels,steps:survey(tile,panels)}
    cached.set(tile,job)
  }
  while(job.steps && !job.steps.next().done)yield
  job.steps=null
  return job.panels
}

export function enclosures(tile) {
  const job=tile && cached.get(tile)
  if(job && !job.steps)return job.panels
  if(!tile || (!records[tile.key]&&!hasSurveyWalls(tile.key)&&!hasFittingPanels(tile.key)))return empty
  const iter=read(tile)
  let step=iter.next()
  while(!step.done)step=iter.next()
  return step.value
}

const cream=[0xc9b697,0xd4c4ae,0xc0ad98,0xcebb9d]
const stone=[0xa69985,0xb7a890,0xc2b39f,0xb09e83]
const privet=[0x627742,0x596f37,0x647634,0x617c40]
const metal=0x46534e

function panel(w,batch) {
  const {p,r,style,height:h,radius:half,len,foot,variation:v,dx,dz}=w
  const yaw=Math.atan2(dx,-dz)
  const at=(t,u,y)=>[p[0]+t*len*dx-dz*u,p[1]+t*(r[1]-p[1])+y,p[2]+t*len*dz+dx*u]
  const strip=(u,l,d,k,color)=>batch.face(at(0,u,l),at(0,d,k),at(1,d,k),at(1,u,l),color)
  const band=(l,k,width,tint)=>{
    for (const side of [-width,width]) strip(side,l,side,k,tint)
  }
  const end=(t,h,width,tint)=>batch.face(at(t,-width,foot),at(t,width,foot),at(t,width,h),at(t,-width,h),tint)
  function post(t,width,bottom,top,color) {
    batch.prop(...at(t,0,(bottom+top)/2),width,top-bottom,width,color,yaw)
  }
  if (style===7) {
    // Chamfered hedge, with the fresh growth on top catching the sky.
    for(const side of [-1,1]){
      strip(side*half,foot,side*half,h*.76,privet[v])
      strip(side*half,h*.76,side*half*.66,h,0x74884a)
    }
    strip(-half*.66,h,half*.66,h,0x849953)
    for (const t of [0,1]) {
      end(t,h*.76,half,privet[v])
      batch.face(at(t,-half,h*.76),at(t,half,h*.76),at(t,half*.66,h),at(t,-half*.66,h),0x738742)
    }
    return
  }
  if (style>=4) {
    const wood=style===6, iron=style===5
    const sill=iron ? Math.min(h*.35,.46) : .03
    const shade=wood?0x967256:iron?0x374242:metal
    if(iron || foot<-.5) {
      band(foot,sill,half,stone[v])
      strip(-half,sill,half,sill,0xc8bba4)
      if(w.start)end(0,sill,half,stone[v])
      if(w.end)end(1,sill,half,stone[v])
    }
    for (const y of [sill+.095,h-.11]) strip(0,y-.026,0,y+.026,shade)
    const n=Math.ceil(len/(wood?.145:iron?.155:.28))
    const d=(wood?.058:iron?.012:.009)/len
    for(let i=0;i<n;i++) {
      const t=(i+.5)/n
      const a=Math.max(0,t-d), b=Math.min(1,t+d)
      const top=h-(wood && i%3===0?.025:0)
      batch.face(at(a,0,sill),at(b,0,sill),at(b,0,top),at(a,0,top),wood && i%2?0xa57d5a:shade)
    }
    post(0,.075,foot,h+.035,shade)
    if(w.end)post(1,.075,foot,h+.035,shade)
    return
  }
  const body=style===0?cream[v]:style===2?0xae7358:stone[v]
  const cap=style===2?0x935e48:0xd9ccb5
  const base=Math.min(h*.28,.23)
  band(foot,base,half,0x958975)
  band(base,h-.09,half,body)
  band(h-.09,h,half+.028,0xb5a58f)
  strip(-half-.028,h,half+.028,h,cap)
  for(const t of [0,1]) {
    const terminal=t?w.end:w.start
    if(!terminal&&!w.raised)continue
    end(t,h,half,body)
    if(!terminal || style===3 || len<.75) continue
    post(t,half*2+.055,foot,h+.04,body)
    post(t,half*2+.128,h+.04,h+.12,cap)
  }
}

// Mapped kerbs 387504421–424 enclose the parvis. The stairs descend
// along the east edge. Clip each paving band to the same triangles as
// the ground, keeping the changes of relief beneath the monument.
function parvis(batch) {
  const {x,z,yaw}=leCheval
  const c=Math.cos(yaw),s=Math.sin(yaw)
  const corner=(u,v)=>[x+c*u-s*v,z+s*u+c*v]
  function pave(u,v,w,d,tint) {
    const border=[corner(u,v),corner(w,v),corner(w,d),corner(u,d)]
    const xs=border.map(p=>p[0]),zs=border.map(p=>p[1])
    const left=Math.floor(Math.min(...xs)/2)*2,right=Math.max(...xs)
    const top=Math.floor(Math.min(...zs)/2)*2,bottom=Math.max(...zs)
    for(let i=left;i<right;i+=2)for(let j=top;j<bottom;j+=2){
      const A=[i,j],B=[i+2,j],C=[i+2,j+2],D=[i,j+2]
      for(const tri of [[A,B,C],[A,C,D]]){
        const cut=clip(tri,border)
        if(!cut)continue
        const points=cut.map(([a,b])=>[a,landHeight(a,b)+.025,b])
        for(let k=1;k+1<points.length;k++)batch.face(points[0],points[k+1],points[k],null,tint)
      }
    }
  }
  const edge=0xb2967e
  pave(-11.56,-11.75,8.24,-11.38,edge)
  pave(-11.56,11.94,8.24,12.31,edge)
  pave(-11.56,-11.38,-11.19,11.94,edge)
  pave(7.87,-11.38,8.24,11.94,edge)
  for(let i=0;i<8;i++)for(let j=0;j<10;j++)
    pave(-11.19+i*2.3825,-11.38+j*2.332,-11.19+(i+1)*2.3825,-11.38+(j+1)*2.332,
      [0xd6c2ab,0xdac6af,0xd9c7af,0xd6c4ac][(i*7+j*3+i*j)%4])
}

export function* enclosureSteps(tile,batch) {
  drawWalkPanels(tile,batch)
  if(tile.key===-1000)parvis(batch)
  let n=0
  const panels=yield* read(tile)
  for(const w of panels) {
    if(w.survey)drawSurveyWall(w,batch)
    else panel(w,batch)
    if(++n%40===0)yield
  }
}

// SAT against a finite panel, including both sides and its end posts. Test
// clearance at the point along the slope nearest the car, not at tile height.
export function enclosureContact(car,w) {
  const {p,dx,dz,len,height,radius,foot}=w
  const x=car.x-p[0],z=car.z-p[2]
  const along=x*dx+z*dz, across=z*dx-x*dz
  if(Math.abs(across)>radius+3 || along< -3 || along>len+3)return
  const y=p[1]+(w.r[1]-p[1])*clamp(along/len,0,1)
  const base=foot+((w.footEnd??foot)-foot)*clamp(along/len,0,1)
  if(car.y+.12>y+height || car.y+1.12<y+base)return
  const c=Math.cos(car.yaw),s=Math.sin(car.yaw)
  const u=x-dx*len/2,v=z-dz*len/2
  let depth=Infinity,nx,nz
  for(const [a,b] of [[-dz,dx],[dx,dz],[c,s],[s,-c]]) {
    const d=u*a+v*b
    const overlap=playerHalfWidth*Math.abs(a*c+b*s)+playerHalfLength*Math.abs(a*s-b*c)
      +len*.5*Math.abs(dx*a+dz*b)+radius*Math.abs(dx*b-dz*a)-Math.abs(d)
    if(overlap<=0)return
    if(overlap<depth) {
      depth=overlap
      const sign=d<0?-1:1
      nx=a*sign
      nz=b*sign
    }
  }
  return {nx,nz,depth,arm:clamp(v*c-u*s,-playerHalfLength,playerHalfLength)}
}

export function hitEnclosures(car,strike) {
  // At most 12 m between a stored midpoint and either endpoint, plus the
  // car's diagonal. A collision can happen in the neighbouring tile.
  let best=squareContact(car)
  for(let i=Math.floor((car.x-16)/size);i<=Math.floor((car.x+16)/size);i++)
    for(let j=Math.floor((car.z-16)/size);j<=Math.floor((car.z+16)/size);j++) {
      const tile=terrain(i*size,j*size)
      for(const set of [enclosures(tile),gardenPanels(tile),quatreVentsRails(tile),walkPanels(tile)])for(const w of set) {
        const hit=enclosureContact(car,w)
        if(hit && (!best || hit.depth>best.depth))best=hit
      }
    }
  if(!best)return
  car.x+=best.nx*best.depth
  car.z+=best.nz*best.depth
  strike(best.nx,best.nz,best.arm,.09)
}

// Test the actual seat footprint so a bench can stand flush against a wall
// without its back or its ends crossing a railing.
export function blockedByFence(x,z,y,yaw,width,depth,height) {
  const c=Math.cos(yaw), s=Math.sin(yaw)
  const reach=16
  for(let i=Math.floor((x-reach)/size);i<=Math.floor((x+reach)/size);i++)
    for(let j=Math.floor((z-reach)/size);j<=Math.floor((z+reach)/size);j++){
      for(const w of enclosures(terrain(i*size,j*size))){
        const {p,dx,dz,len,radius}=w
        const u=x-p[0],v=z-p[2]
        const d=u*dx+v*dz
        if(d< -1.5 || d>len+1.5)continue
        const level=p[1]+(w.r[1]-p[1])*clamp(d/len,0,1)
        const low=w.foot+((w.footEnd??w.foot)-w.foot)*clamp(d/len,0,1)
        if(level+w.height<y || level+low>y+height)continue
        const along=Math.abs(dx*c+dz*s),across=Math.abs(dx*s-dz*c)
        if(Math.abs(v*dx-u*dz)>radius+.055+(across*width+along*depth)/2)continue
        if(Math.abs(d-len/2)<len/2+.055+(along*width+across*depth)/2)return true
      }
    }
  return false
}
