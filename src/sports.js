// The Gerland, Astroballe and Georges-Préveral stadiums. Plan and vertical
// sections from scripts/geo/sports.py. Metres in the respective local frame,
// IGN69 heights throughout. Terrain, streets and paths keep their own grades.
import * as T from 'three'
import { texture } from './graphics.js'
import { litPane } from './window-light.js'
import { footprintKey } from './facades.js'
import { gerland, astroballe, velodrome, retired, straight } from './map/sports.js'
import { stadiumGate, trackHeight } from './sports-ground.js'

export function sportsFootprint(tile,rings) {
  return retired[tile.key]?.includes(footprintKey(rings))??false
}

// The PCRS represents individual risers and stair cheeks as isolated
// walls across the two banks. Retire only those in the continuous outer
// rail we model. Infield, access ramps and the park perimeter stay intact.
export function replacedSportsWall({p,r}) {
  const {x,z,yaw}=velodrome
  if(Math.abs(p[0]-x)>70||Math.abs(p[2]-z)>90)return false
  const c=Math.cos(yaw),s=Math.sin(yaw)
  const radius=([a,,b])=>{
    const u=(a-x)*c+(b-z)*s+.4,v=(b-z)*c-(a-x)*s-.95
    return Math.hypot(u,Math.max(0,Math.abs(v)-straight))
  }
  const inner=Math.min(radius(p),radius(r))
  return inner>32&&inner<37.4
}

const cream=0xe7ded0, stone=0xcbbeaa, chalk=0xf5f2e7, shadow=0x8e8f89, cement=0xbcbab1
const frame=0x34404a, glass=0x3e5967, steel=0x889399, zinc=0xbac2c5, coal=0x2d3034
const crimson=0xaf2536, claret=0x802130, white=0xfffdfa, jade=0x097c5d
const signs=['MATMUT STADIUM','LYON • GERLAND','LOU RUGBY','TRIBUNE JEAN JAURÈS','TRIBUNE JEAN BOUIN',
  'VIRAGE NORD','VIRAGE SUD','ASTROBALLE','VILLEURBANNE','ENTRÉE PRINCIPALE','ASVEL','PORTE 5','PORTE 6',
  'VÉLODROME GEORGES PRÉVERAL','LYON',...Array.from({length:12},(_,i)=>'BLOC '+String.fromCharCode(65+i))]
let letters,outer,seatMaterial
// One six-seat repeat. Keep the profile of each riser and step in the
// mesh, and let mipmaps remove the gaps between seats as the car recedes.
function seatStrip() {
  const map=texture(192,48,c=>{
    for(let i=0;i<6;i++) {
      const x=i*32
      c.fillStyle='#504c4e'
      c.fillRect(x,0,32,48)
      c.fillStyle='#9f999b'
      c.fillRect(x+2,5,28,40)
      c.fillStyle=i%3?'#fbfaf8':'#ece9e6'
      c.beginPath()
      c.roundRect(x+2,2,28,38,5)
      c.fill()
      c.fillStyle='#c2b9ba'
      c.fillRect(x+4,33,24,3)
      c.fillStyle='#fff'
      c.fillRect(x+6,3,20,2)
    }
  })
  map.wrapS=T.RepeatWrapping
  return new T.MeshLambertMaterial({side:T.DoubleSide,vertexColors:true,map})
}
function atlas() {
  const map=texture(1024,signs.length*96,c=>{
    c.font='900 84px Arial'
    c.fillStyle='#fff'
    c.textAlign='center'
    c.textBaseline='middle'
    for(const [i,title] of signs.entries()){
      c.save()
      c.translate(512,(i+.5)*96+2)
      c.scale(994/c.measureText(title).width,1)
      c.fillText(title,0,0)
      c.restore()
    }
  })
  return new T.MeshLambertMaterial({side:T.DoubleSide,vertexColors:true,map,alphaTest:.38})
}

const sides=[-1,1]
const pi=Math.PI
const atHeight=([x,z],h)=>[x,h,z]
const rect=(l,t,r,b)=>[[l,t],[l,b],[r,b],[r,t]]
const blend=(a,b,t)=>a.map((x,i)=>x+t*(b[i]-x))
const arc=(x,z,r,a,b,n)=>Array.from({length:n+1},(_,i)=>{
  const t=a+(b-a)*i/n
  return [x+r*Math.cos(t),z+r*Math.sin(t)]
})
const pairs=(p,f)=>{for(let i=1;i<p.length;i++)f(p[i-1],p[i],i-1)}

function local(site,batch,far,mirrorX=1,mirrorZ=1) {
  const {x,z,yaw}=site,c=Math.cos(yaw),s=Math.sin(yaw)
  const point=([a,h,b])=>[x+c*a*mirrorX-s*b*mirrorZ,h,z+s*a*mirrorX+c*b*mirrorZ]
  const angle=t=>yaw+Math.atan2(mirrorZ*Math.sin(t),mirrorX*Math.cos(t))
  const collision=!!batch.solid
  if(!far&&!outer) {
    outer=new T.MeshLambertMaterial({side:T.DoubleSide,vertexColors:true,flatShading:true})
    outer.userData.wall=true
  }
  function solid(points,low,top) {
    if(!collision)return
    const ring=points.flatMap(([a,b])=>{
      const [u,,v]=point([a,0,b])
      return [u*10,v*10]
    })
    batch.solid([ring],low,top)
  }
  function face(a,b,d,e,tint,material,uv) {
    if(!collision)batch.face(point(a),point(b),point(d),e&&point(e),tint,material??(far?undefined:outer),1,1,uv)
  }
  function panel(a,b,low,top,tint,material) {
    face(atHeight(a,low),atHeight(b,low),atHeight(b,top),atHeight(a,top),tint,material)
  }
  // Only the outward glass surface receives light. Reveals, bars, pull
  // handles, structural spandrels and opaque service doors remain solid.
  function pane(a,b,low,top,tint=glass,kind='hall') {
    const centre=point(atHeight(blend(a,b,.5),(low+top)/2))
    panel(a,b,low,top,tint,litPane(centre,kind))
  }
  function cap(p,h,tint) {
    if(!collision)face(...p.map(v=>atHeight(v,h)),tint)
  }
  function block(l,t,r,b,low,top,tint,roof=tint,collide=true) {
    const p=rect(l,t,r,b)
    if(collision) {
      if(collide)solid(p,low,top)
      return
    }
    pairs([...p,p[0]],(a,b)=>panel(a,b,low,top,tint))
    cap(p,top,roof)
    if(!far&&low>163.5)cap(p,low,tint)
  }
  function prop(a,h,b,w,height,d,tint,heading=0,roll=0,shape='box') {
    if(!far)batch.prop(...point([a,h,b]),w,height,d,tint,angle(heading),shape,0,roll)
  }
  function beam(a,b,w,tint,d=w) {
    if(far)return
    const [u,h,v]=blend(a,b,.5)
    const [dx,dy,dz]=a.map((x,i)=>b[i]-x)
    prop(u,h,v,Math.hypot(dx,dy,dz),w,d,tint,Math.atan2(dz,dx),Math.atan2(dy,Math.hypot(dx,dz)))
  }
  function label(text,a,b,low,top,tint=white) {
    if(far||typeof document==='undefined')return
    const i=signs.indexOf(text)
    const t=1-i/signs.length,base=t-1/signs.length
    const l=mirrorX===mirrorZ?0:1,r=1-l
    face(atHeight(a,low),atHeight(b,low),atHeight(b,top),atHeight(a,top),tint,
      letters??=atlas(),[l,base,r,base,r,t,l,t])
  }
  return {far,collision,face,solid,panel,cap,block,prop,beam,label,pane}
}

// A tier is a wedge, not a closed building extending to the canopy.
// Even the near seats share a small number of strips. The transverse
// aisles, stair treads and row edges break the coloured panels into bays.
function tier(g,front,back,low,high,tint,skirt,rows,bays) {
  const {face,panel,solid,far,collision,beam}=g
  if(collision){
    solid([front[0],front[1],back[1],back[0]],skirt,high)
    return
  }
  panel(...back,skirt,high,cement)
  panel(...front,skirt,low,coal)
  for(const i of [0,1])face(atHeight(front[i],skirt),atHeight(back[i],skirt),
    atHeight(back[i],high),atHeight(front[i],low),cement)
  const edges=t=>[0,1].map(i=>blend(front[i],back[i],t))
  const n=far?1:rows
  const seats=!far && rows>10 && typeof document!=='undefined'
  const [a,b]=edges(.5)
  const repeat=Math.round(Math.hypot(a[0]-b[0],a[1]-b[1])/.53)/6
  const uv=seats?[0,0,repeat,0,repeat,1,0,1]:undefined
  for(let i=0;i<n;i++) {
    const a=edges(i/n),b=edges((i+1)/n)
    const y=low+(high-low)*i/n,top=low+(high-low)*(i+1)/n
    const colour=tint[i%tint.length]
    const material=seats?(seatMaterial??=seatStrip()):undefined
    face(atHeight(a[0],y),atHeight(a[1],y),atHeight(b[1],far?top:y),atHeight(b[0],far?top:y),colour,material,uv)
    if(!far)face(atHeight(b[0],y),atHeight(b[1],y),atHeight(b[1],top),atHeight(b[0],top),
      tint[(i+1)%tint.length],material,uv)
  }
  if(far)return
  for(let j=0;j<=bays;j++) {
    const point=(t,h)=>atHeight(blend(...edges(t),j/bays),h)
    beam(point(0,low+.09),point(1,high+.09),.21,cream,1.12)
  }
}


// The four Garnier portals have two superposed openings. The lower goes
// through the bank, the upper spans 12 m. Model the spandrel as voussoirs
// instead of a box across the passage at car height.
function gate(g) {
  const {face,panel,solid,block,beam,prop,far,collision}=g
  const {centre,inside,outside,top,bottom,half}=stadiumGate
  const lo=76.1,hi=78.8
  for(const s of sides) {
    const v=centre+s*7.54
    block(lo,v-1.52,hi,v+1.52,top,184.4,stone,cream)
    const ends=[centre+s*half,centre+s*6.02]
    block(inside,Math.min(...ends),outside,Math.max(...ends),160.4,bottom,stone)
    // At the springing, a car cannot use the last metre of the arch.
    // Two recessed short returns merge smoothly into the sides of the bank.
    const jamb=centre+s*5.57
    block(inside,jamb-.45,outside,jamb+.45,160.41,165.86,stone)
    for(let i=0;i<3;i++)prop(outside+.04,164.07+i*.73,v,.14,.12,2.77,cream)
    if(!far) {
      prop(77.45,184.55,v,3.04,.34,3.41,cream)
      prop(77.45,183.9,v,2.95,.35,3.26,cream)
      prop(77.45,184.82,v,1.58,.22,1.6,stone)
      prop(77.45,187.32,v,.18,4.92,.18,steel)
      prop(77.45,189.18,v+s*.97,.06,1.19,1.94,crimson)
      prop(78.9,173.82,v,.28,.51,3.2,cream)
      prop(78.89,169.07,v,.33,.32,3.2,cream)
      prop(78.97,179.75,v,.37,4.98,1.91,cement)
      prop(79.18,179.75,v,.1,4.57,1.53,cream)
    }
  }
  block(lo,centre-6.02,hi,centre+6.02,181.1,182.56,stone,cream)
  // The slab itself is driveable at the upper elevation. The lower
  // roadway has 4.8 m vertical clearance under the crown of the arch.
  block(inside,centre-half,outside,centre+half,bottom,top,cream,cement,false)
  for(const x of [inside+.1,outside-.1])solid(rect(x-.1,centre-half,x+.1,centre+half),top,170.08)
  if(collision)return
  const arch=(spring,rise,cap,back,front)=>{
    const n=far?6:14
    const edge=(i,r,x)=>[x,spring+(rise+r)*Math.sin(i*pi/n),centre+(6.02+r)*Math.cos(i*pi/n)]
    for(let i=0;i<n;i++) {
      const a=edge(i,0,front),b=edge(i+1,0,front),l=edge(i,0,back),r=edge(i+1,0,back)
      for(const [p,q] of [[a,b],[l,r]])face(p,q,[q[0],cap,q[2]],[p[0],cap,p[2]],stone)
      face(l,r,b,a,cement)
      if(!far)beam(a,b,.38,cream,.33)
    }
  }
  arch(174.22,6,181.1,lo,hi)
  arch(163.8,4.2,bottom,inside,outside)
  if(!far){
    prop(77.44,182.6,centre,3.02,.37,12.25,cream)
    prop(78.9,181.5,centre,.32,.94,12.1,cream)
    g.label('LYON • GERLAND',[79.075,centre+4.4],[79.075,centre-4.4],181.1,181.88,frame)
    for(const x of [inside+.1,outside-.1]){
      for(let i=-8;i<=8;i++)prop(x,169.46,centre+i*1.08,.08,1.1,.08,frame)
      prop(x,170.01,centre,.12,.1,half*2,frame)
    }
    // Open arcade behind the high portal. A red banner on the bridge.
    for(const x of [71,75.2])for(const v of [62.5,74])prop(x,170.86,v,.42,4.28,.42,cream)
    block(outside-.05,62.35,outside+.22,74.05,168.51,169.95,claret)
    g.label('LOU RUGBY',[outside+.25,71.88],[outside+.25,64.52],168.64,169.81)
  }
}

function sideStand(g,west) {
  const {far,collision,face,block,prop,beam,panel,label}=g
  const y=x=>(west?181.25:181.35)-(x-44)*.0765
  tier(g,[[42.35,-61],[42.35,61]],[[66.9,-61],[66.9,61]],163.05,172.6,
    [claret,crimson],160,28,12)
  for(const z of [-60.9,60.9])g.solid(rect(51.5,z-.6,53.35,z+.6),161.2,197.1)
  // Hospitality boxes at the rear of the stand; the space outside is
  // an open gallery. The lateral roof slopes away from the pitch.
  block(66.94,-61.7,73.05,61.7,160.05,177.43,glass,zinc)
  for(let i=-11;i<=11;i++)g.solid(rect(76.97,i*5-.24,77.49,i*5+.24),168.81,177.99)
  for(const s of sides)for(const d of sides){
    const v=s*25.39+d*3
    g.solid(rect(79.4,v-.2,79.8,v+.2),168.4,172.8)
  }
  if(collision)return
  for(const [x,a] of [[43.4,45.1],[45.1,76.4],[76.4,78.3]]) {
    const top=(u,v)=>[u,y(u),v]
    face(top(x,-62.8),top(a,-62.8),top(a,62.8),top(x,62.8),x===45.1?white:chalk)
    for(const v of [-62.8,62.8])
      face(top(x,v),top(a,v),[a,y(a)-.64,v],[x,y(x)-.64,v],cream)
  }
  for(const x of [43.4,78.3])panel([x,-62.8],[x,62.8],y(x)-.67,y(x),cream)
  block(73.04,-55,77.7,55,167.9,168.52,stone,cream)
  for(const v of [-60.9,60.9]){
    block(51.5,v-.6,53.35,v+.6,161.2,197.1,zinc)
    if(far)block(50.7,v-2.25,54.1,v+2.25,196,205,cream)
    else {
      const sign=Math.sign(v),heading=-sign*.81
      // Shared truss supports rise another 16 m above it. The four tilted
      // light panels appear diamond-shaped in plan on the orthophoto.
      const flood=(a,b,h)=>[52.32+a*Math.cos(heading)-b*Math.sin(heading),
          h,v+a*Math.sin(heading)+b*Math.cos(heading)]
      prop(...flood(-.9,0,200.58),.48,9.09,4.29,frame,heading)
      for(let m=-2;m<=2;m++)for(let row=0;row<10;row++)
        prop(...flood(-1.22,m*.82,196.78+row*.858),.23,.7,.69,row%2?white:0xfff0d7,heading)
      for(const s of sides){
        beam(flood(0,s*.41,190),flood(-.66,s*1.95,204.95),.16,zinc)
        beam(flood(-.66,s*1.95,196.2),flood(1.7,0,198.24),.21,cream)
        beam([52.36,180.7,v],[52.36+s*1.8,188.4,v],.24,chalk)
      }
    }
  }
  // Twin longitudinal triangular lattice girders in fourteen equal bays.
  if(far)block(50.38,-62.36,54.31,62.36,187.95,188.54,zinc,white)
  if(far)return
  for(const sign of sides)for(let i=0;i<7;i++){
    const a=sign*i*8.74,b=a+sign*8.74
    for(const x of [50.52,54.14]){
      const foot=x<52?51.96:52.77
      beam([x,188.4,a],[foot,180.54,a],.18,cream)
      beam([foot,180.54,a],[x,188.4,b],.25,white)
      prop(x,188.44,(a+b)*.5,.28,.46,8.8,chalk)
    }
    beam([50.44,188.35,a],[54.14,188.35,b],.23,white)
    beam([54.14,188.35,a],[50.44,188.35,b],.23,white)
    prop(52.33,188.44,a,3.8,.22,.21,zinc)
  }
  for(let i=-12;i<=12;i++){
    const z=i*5
    beam([43.45,180.48,z],[78.07,177.65,z],.41,cement,.29)
    prop(66.77,175.07,z,.29,5.08,.24,zinc)
    prop(73.14,173.22,z,.23,8.74,.23,cream)
    if(Math.abs(i)<12)prop(77.23,173.4,z,.51,9.19,.47,cream)
  }
  for(const h of [172.45,176.86]) {
    prop(66.71,h,0,.54,.39,123.74,cream)
    prop(73.36,h,0,.76,.53,123.74,cream)
  }
  for(let i=-30;i<=30;i++)prop(66.84,175,i*2,.15,4.42,.09,frame)
  // The pitch-facing lounge has a 2 m glazing rhythm crossed by the
  // 5 m roof supports. Split at both, leaving the full section of each.
  for(let i=-12;i<12;i++){
    const start=i*5
    let a=start+.14
    for(let b=start+(i%2?1:2);b<start+5;b+=2) {
      g.pane([66.854,a],[66.854,b-.06],172.68,176.63)
      a=b+.06
    }
    g.pane([66.854,a],[66.854,start+4.86],172.68,176.63)
    g.pane([73.14,start+.14],[73.14,start+4.86],172.99,176.56)
  }
  // The mezzanine has two external staircase pairs rising to its doors.
  for(const s of sides) {
    const middle=s*25.39
    for(const d of sides) {
      const start=middle+d*14.77,end=middle+d*3.4
      beam([79.03,168.6,start],[79.03,172.65,end],.52,cement,2.72)
      for(let j=0;j<20;j++){
        const z=start+j*(end-start)/20,a=z+(end-start)/20,y=168.96+j*.201
        face([77.68,y,z],[80.38,y,z],[80.38,y,a],[77.68,y,a],cream)
        panel([77.68,z],[80.38,z],y-.21,y,stone)
      }
      for(const x of [77.78,80.3]) {
        beam([x,169.9,start],[x,173.96,end],.11,frame)
        for(let i=0;i<=6;i++)prop(x,169.38+i*.675,start+(end-start)*i/6,.081,1.1,.081,frame)
      }
    }
    block(74.86,middle-3.4,80.47,middle+3.4,172.42,172.94,cement,cream)
    for(const d of sides)prop(79.6,170.6,middle+d*3,.37,4.4,.37,cement)
    prop(80.31,173.92,middle,.103,.106,6.83,frame)
    for(let i=-3;i<=3;i++)prop(80.31,173.44,middle+i,.075,1.03,.075,frame)
  }
  for(const z of [-50,0,50]){
    prop(73.56,171.06,z,.98,4.21,8.1,frame)
    prop(74.19,172.72,z,.32,.67,7.99,claret)
    for(let i=0;i<4;i++){
      const v=z+i*1.95-2.925
      g.pane([74.15,v-.905],[74.15,v+.905],169,171.88)
      prop(74.28,170.16,v+.79,.14,.67,.06,cream)
    }
  }
  prop(77.62,175.77,0,.48,2.28,30.7,coal)
  label(west?'TRIBUNE JEAN JAURÈS':'TRIBUNE JEAN BOUIN',[77.9,14.4],[77.9,-14.4],174.94,176.59)
  prop(43.86,180.28,0,1.08,.95,125.58,zinc)
  for(let i=-20;i<=20;i++)prop(43.26,180.14,i*3,.26,.61,1.29,white)
}


// The end roofs span the space between six inclined tension frames. The
// three inner vaults rise progressively to 190.3 m. At either edge a short
// half-bay returns to the corner posts. The rear edge bows out in plan.
function canopy(g,north) {
  const {face,beam,far}=g
  // [front x, rear x, rear z, seam altitude]. Centreline reflection also
  // keeps the two halves on one edge in the simplified silhouette.
  const stations=[[-53,-61.5,104,184.4],[-45,-55.4,105.5,184],[-26.8,-33.5,111.7,186.5],
    [-8.9,-11.2,115.5,187.95],[8.9,11.2,115.5,187.95],[26.8,33.5,111.7,186.5],
    [45,55.4,105.5,184],[53,61.5,104,184.4]]
  const section=(i,r,t)=>{
    const [x,a,z,h]=blend(stations[i],stations[i+1],r)
    const rise=[.51,2.52,2.39,2.39,2.39,2.52,.51][i]*4*r*(1-r)
    return [x+t*(a-x),h+rise,75.4+t*(z-75.4)+(north?-.29:.72)]
  }
  for(let i=0;i<7;i++){
    const n=far?2:8
    for(let j=0;j<n;j++){
      const a=section(i,j/n,0),b=section(i,(j+1)/n,0)
      const l=section(i,j/n,1),r=section(i,(j+1)/n,1)
      face(a,b,r,l,(i===0||i===6)?chalk:white)
      if(!far){
        beam(a,b,.31,chalk)
        beam(l,r,.39,chalk)
        if(j===0||j===4)beam(a,l,.14,zinc)
        const chord=([x,,z],v)=>[x,184.39-.00175*x*x,z+v]
        beam(chord(a,-.52),chord(b,-.52),.26,zinc)
        beam(a,chord(a,-.52),.088,zinc)
      }
    }
  }
  if(far)return
  for(let i=1;i<7;i++){
    const [u,v,z,y]=stations[i],a=[u,y,75.42],b=[v,y,z]
    const apex=[v*.97,y+5.11,z+1.12],heel=[v*1.03,169,z+3.45]
    beam(a,b,.27,steel)
    beam(b,apex,.31,cream)
    beam(heel,b,.67,cream)
    beam(heel,[u*1.07,182,z-6.73],.52,cement)
    beam(apex,blend(a,b,.52),.13,steel)
    beam(apex,[v*1.03,169,z+5.8],.12,steel)
    for(let j=0;j<7;j++){
      const p=blend(a,b,j/7),q=blend(a,b,(j+1)/7)
      const l=[p[0],p[1]-.65,p[2]],r=[q[0],q[1]-.65,q[2]]
      beam(l,r,.12,frame)
      beam(j%2?p:l,j%2?r:q,.087,zinc)
    }
  }
}

function endStand(g,north) {
  const {far,collision,face,solid,panel,block,beam,prop,label}=g
  const edge=(width,z,bow,t)=>[width*t,z-bow*t*t]
  const n=far&&!collision?4:12
  for(let i=0;i<n;i++) {
    const ts=[2*i/n-1,2*(i+1)/n-1]
    const row=(w,z,bow)=>ts.map(t=>edge(w,z,bow,t))
    const lower=row(45.4,76,.29)
    tier(g,lower,row(52.4,95.26,4.7),163.79,171.06,[claret,crimson],160.7,20,1)
    tier(g,row(52.63,95.84,4.85),row(58.6,112.5,8.48),173.24,182.4,
      [coal,0x44464b],169,19,1)
    if(!far) {
      const [x,z]=edge(58.6,112.5,8.48,(ts[0]+ts[1])*.5)
      const shade=i%3===0?0x9f1730:0xc52c39
      const yaw=-.28*(ts[0]+ts[1])*.5
      prop(x,176,z+.42,8.6,8.88,.8,i%2?stone:cement,yaw)
      prop(x,176.33,z+.96,5.87,6.85,.45,shade,yaw)
      prop(x,178.79,z+1.26,4.93,.27,.15,white,yaw)
      prop(x,175.79,z+1.26,2.35,3.98,.15,coal,yaw)
      const front=(u,v)=>[x+u*Math.cos(yaw)-v*Math.sin(yaw),z+u*Math.sin(yaw)+v*Math.cos(yaw)]
      prop(x,179.91,z+.99,5.87,1.26,.52,shade,yaw)
      label('BLOC '+String.fromCharCode(65+i),front(-2.01,1.3),front(2.01,1.3),179.43,180.38)
      beam([x,169,z+6],[x,172.45,z+.68],.58,cement,5.5)
      for(let j=0;j<16;j++){
        const v=z+6-j*.33,y=169.4+j*.215
        face([x-2.74,y,v],[x+2.74,y,v],[x+2.74,y,v-.33],[x-2.74,y,v-.33],cream)
        panel([x-2.74,v],[x+2.74,v],y-.22,y,stone)
      }
      for(const sign of sides) {
        beam([x+sign*2.7,170.1,z+6],[x+sign*2.7,173.55,z+.68],.12,frame)
        for(let j=0;j<5;j++)prop(x+sign*2.7,169.67+j*.856,z+5.98-j*1.32,.08,.91,.08,frame)
      }
    }
  }
  // Beyond the covered stand, the original oval is an open, pillared
  // promenade cutting across the top of a grass berm. Leave the bays open.
  const sweep=far&&!collision?16:44
  const a=arc(0,77,77.3,0,pi,sweep),b=arc(0,77,70.7,0,pi,sweep)
  for(let i=0;i<sweep;i++){
    const ring=[a[i],a[i+1],b[i+1],b[i]]
    solid(ring,172.5,173.89)
    if(!collision) {
      g.cap(ring,173.03,cement)
      panel(a[i],a[i+1],172.48,173.9,cream)
      panel(b[i],b[i+1],172.48,173.08,cream)
      if(!far){
        g.cap(ring,172.48,stone)
        beam(atHeight(a[i],173.9),atHeight(a[i+1],173.9),.17,white)
        beam(atHeight(a[i],168.97),atHeight(a[i+1],168.97),.33,cream)
      }
    }
    const [x,z]=a[i]
    if(i>0)block(x-.34,z-.34,x+.34,z+.34,166.41,172.48,cream)
    if(!far) {
      const [l,r]=b[i]
      prop(l,170.72,r,.4,4.05,.4,stone)
      prop(x,172.23,z,.98,.48,.98,stone)
    }
  }
  for(const s of sides)for(const x of [51,60])solid(rect(s*x-.24,80.76,s*x+.24,81.24),163,177.45)
  if(collision)return
  canopy(g,north)
  prop(0,183.17,75.6,27.75,2.1,.38,coal)
  label(north?'VIRAGE NORD':'VIRAGE SUD',[10,75.38],[-10,75.38],182.36,183.92)
  // End screens on a pair of steel stanchions, facing the pitch.
  for(const s of sides){
    for(const x of [51,60])prop(s*x,170.12,81,.48,14.53,.48,frame)
    prop(s*55.5,178.54,81,12.76,6.79,.52,coal,-s*.39)
    prop(s*55.34,178.54,80.61,11.96,5.96,.21,claret,-s*.39)
    const display=t=>[s*55.28+t*Math.cos(.39),80.46-s*t*Math.sin(.39)]
    label('LOU RUGBY',display(4.95),display(-4.95),177.43,179.58)
  }
}

function field(g,z) {
  const {block,prop,beam}=g
  for(const side of sides) {
    const x=side*2.8+.1
    block(x-.24,z-.24,x+.24,z+.24,161.38,164.19,crimson)
    prop(x,169.65,z,.145,11.4,.145,white)
    for(let i=0;i<3;i++)prop(x,163.62-i*.45,z,.493,.063,.493,white)
  }
  prop(.1,165.17,z,5.74,.146,.146,white)
  for(const s of sides)for(const v of [10,28,50,60]){
    const x=34.42*s
    const a=.6+Math.sign(z)*v
    prop(x,162.64,a,.052,1.57,.052,white)
    prop(x+.22*s,163.25,a,.41,.27,.05,crimson)
  }
  beam([-38,162.58,z*1.085],[38,162.58,z*1.085],.91,frame,.15)
}


// The arena's cruciform roof overhangs its west pavement. The two
// service galleries south and north of the bowl are at pavement level
// here (182.1 m). Do not extrude their whole OSM outline to 196 m.
function arena(batch,far) {
  const g=local(astroballe,batch,far)
  const {face,panel,solid,block,beam,prop,collision,label}=g
  const roof=0x5c6367,fascia=0x42494d,concrete=0xc9c5b9
  const central=(x,z)=>[x,196.42-.00156*(x*x+z*z),z]
  const strip=(p,q,ink)=>{
    face(p,q,[q[0],192.55,q[2]],[p[0],192.55,p[2]],ink)
    beam(p,q,.18,zinc)
  }
  block(-19.99,-23.7,19.99,24.5,174.8,193.8,concrete,fascia)
  block(-26.2,-16.3,-20,17.1,175.3,192.34,glass,roof)
  block(19.99,-16.3,28.46,17.1,175.3,192.34,concrete,roof)
  block(-11,-60.72,9.86,-36.78,174.8,184.83,concrete,chalk)
  block(-11.11,-36.71,10.96,-23.69,175.06,194.44,cement,roof)
  block(-10.56,24.5,11.38,34.65,178.31,194.57,glass,roof)
  // Low gatehouse south of the west colonnade.
  block(-27.35,39.12,-2.62,50.9,175.61,186.83,cement,roof)
  block(-31.5,39.12,-27.35,50.9,185.64,186.83,cement,roof)
  for(const s of sides)for(const d of sides) {
    const x=s*13.4,z=d*19.31+.35
    const points=arc(x,z,11.4,0,pi/2,far&&!collision?4:9)
      .map(([u,v])=>[x+s*(u-x),z+d*(v-z)])
    solid([...points,[x,z]],174.6,190.54)
    if(collision)continue
    pairs(points,(a,b,i)=>{
      panel(a,b,175,190.46,i%2?stone:concrete)
      face(atHeight(a,190.46),atHeight(b,190.46),[x,190.46,z],null,roof)
      beam(atHeight(a,190.48),atHeight(b,190.48),.25,zinc)
      if(!far) {
        const outer=p=>[x+(p[0]-x)*1.007,z+(p[1]-z)*1.007]
        for(const h of [185.37,188.4])
          g.pane(outer(blend(a,b,.06)),outer(blend(a,b,.94)),h-.275,h+.275)
      }
      if(i%2===1)beam(atHeight(a,176),atHeight(a,190.4),.18,cream)
    })
  }
  if(collision)return
  const n=far?2:8
  for(let i=0;i<n;i++)for(let j=0;j<n;j++){
    const u=i*40/n-20,v=j*40/n-19.8
    face(central(u,v),central(u+40/n,v),central(u+40/n,v+40/n),central(u,v+40/n),roof)
  }
  for(const s of sides) {
    const ends=s<0?-36.95:38.62
    const X=(x,t)=>[s*x,195.55+.32*(x-20)/12,.2+t*(20-(x-20)*.267)]
    const Z=(z,t)=>[t*(20-9*Math.abs((z-.2-s*20)/(ends-.2-s*20))),195.62,z]
    for(let i=0;i<n;i++){
      const a=i*2/n-1,b=a+2/n
      const p=central(s*20,20*a+.2),q=central(s*20,20*b+.2)
      const r=central(20*a,.2+s*20),t=central(20*b,.2+s*20)
      face(p,q,X(32.1,b),X(32.1,a),0x6d7579)
      face(r,t,Z(ends,b),Z(ends,a),0x646b6e)
      strip(X(32.1,a),X(32.1,b),fascia)
      strip(Z(ends,a),Z(ends,b),fascia)
      beam(p,X(32.1,a),.075,zinc)
      beam(r,Z(ends,a),.075,steel)
    }
    for(const d of sides){
      const corner=central(20*s,.2+20*d)
      strip(corner,X(32.1,d),fascia)
      strip(central(20*d,.2+20*s),Z(ends,d),fascia)
      panel([s*20,.2+d*20],[s*32.1,.2+d*16.77],185.77,192.53,concrete)
    }
    // Deep soffit. The western walking link passes under this projection.
    const inset=s<0?26.2:28.46
    g.cap(rect(s*inset,-16.35,s*32.1,16.9),192.53,cement)
    if(far)continue
    for(let i=-5;i<=5;i++){
      prop(s*inset,186.75,.2+i*3.1,.35,11.65,.32,concrete)
      beam([s*inset,189,.2+i*3.1],[s*31.86,192.4,.2+i*3.1],.36,zinc)
      if(i!==5) {
        const x=s*(inset+.15),z=.2+i*3.1
        g.pane([x,z+.18],[x,z+2.92],185.31,188.81)
        if(s<0)g.pane([x,z+.18],[x,z+2.92],189.26,191.72)
      }
    }
    for(let i=-22;i<=22;i++)prop(s*32.15,194.11,.2+i*.74,.17,2.84,.086,steel)
    for(const y of [185.1,189.02,191.95])prop(s*(inset+.08),y,.2,.79,.34,32.78,cream)
  }
  if(far)return
  // Piedmont curtain facing the main road, signage readable from both
  // ends of the passage and from the elevated carriageway to the west.
  for(let j=0;j<6;j++){
    const v=-12.45+j*5.04
    prop(-26.44,183.17,v,.41,3.97,4.35,frame)
    for(const d of sides){
      g.pane([-26.716,v+d*.98-.925],[-26.716,v+d*.98+.925],181.61,184.61)
      prop(-26.79,182.74,v+d*.2,.1,.76,.072,cream)
    }
  }
  prop(-29.25,185.72,.1,6.12,.48,30.5,cement)
  prop(-32.36,193.99,.1,.5,2.26,27.29,jade)
  label('ASTROBALLE',[-32.64,-12.78],[-32.64,4.65],193,195)
  label('VILLEURBANNE',[-32.64,5.34],[-32.64,12.76],193.54,194.52)
  prop(-32.36,185.61,0,.4,1.13,30.52,coal)
  for(const d of sides){
    label(d<0?'PORTE 5':'PORTE 6',[-32.59,d*11.32-2.25],[-32.59,d*11.32+2.25],185.18,186.05)
  }
  for(let i=0;i<5;i++){
    const x=-9.28+i*4.29
    prop(x,183.15,-60.76,.41,3.76,.33,cream)
    prop(x,188.76,34.69,.46,11.63,.37,concrete)
  }
  label('ENTRÉE PRINCIPALE',[-32.59,-6.76],[-32.59,6.76],185.19,186.04)
  prop(-30.12,185.55,44.9,3.1,1.4,7.9,coal)
  label('ASVEL',[-31.72,41.61],[-31.72,48.12],184.94,186.1)
  for(let j=0;j<7;j++){
    const x=-25.77+3.49*j
    for(const z of [50.99,39.03])g.pane([x-1.545,z],[x+1.545,z],181.405,185.195)
  }
  // South curtain, split above and below the projecting nameplate.
  for(let i=0;i<4;i++) {
    const x=-9.28+i*4.29
    for(const [lo,hi] of [[183.05,187.54],[190.45,193.95]])
      g.pane([x+.255,34.77],[x+4.035,34.77],lo,hi)
  }
  prop(0,189,34.84,16,2.68,.45,coal)
  label('ASTROBALLE',[-7.51,35.09],[7.51,35.09],188.07,189.92)
  // Service doors beneath the opposite eave, and the low addition that
  // carries through to the north entrance ramp on Avenue Marcel-Cerdan.
  for(let i=0;i<5;i++){
    const z=(i-2)*6.2+.2
    prop(28.56,183.3,z,.29,3.63,4.72,frame)
    if(i===2){
      for(let j=0;j<12;j++)prop(28.74,181.85+j*.27,z,.12,.24,4.46,steel)
    }else{
      for(const d of sides) {
        g.pane([28.79,z+d*1.08-1.01],[28.79,z+d*1.08+1.01],181.65,184.89)
        prop(28.87,183.09,z+d*.19,.11,.68,.064,cream)
      }
    }
    prop(29.35,185.19,z,1.84,.18,4.89,zinc)
  }
  prop(32.33,193.95,.2,.39,2.02,15.92,coal)
  label('VILLEURBANNE',[32.57,7.44],[32.57,-7.04],193.29,194.64)
  for(const s of sides) {
    const x=s<0?-11.07:9.94
    prop(x,183.36,-48.69,.2,1.94,23.61,frame)
    for(let i=0;i<14;i++){
      const z=-59.61+i*1.68,u=x+.18*s
      g.pane([u,z-.77],[u,z+.77],182.565,184.175,i%3?glass:0x627889,'office')
    }
    prop(x,184.69,-48.71,.56,.27,24.07,cream)
  }
}


// Georges-Préveral. The ground already retains the real banking. Place
// the edge rail on top of it, following the transition to the bends rather
// than drawing a second track through the terrain.
function velodromeModel(batch,far) {
  const g=local(velodrome,batch,far)
  const {panel,beam,block,solid,prop,collision,label}=g
  const p=(u,v)=>[u-.4,v+.95]
  for(const s of sides) {
    tier(g,[p(s*41,-27.5),p(s*41,27.5)],[p(s*49.1,-27.5),p(s*49.1,27.5)],
      168.98,171.46,[cement,stone],166.72,10,5)
    if(!far){
      for(const d of sides)
        beam(atHeight(p(s*41,d*27.5),170.02),atHeight(p(s*49.1,d*27.5),172.6),.084,frame)
      beam(atHeight(p(s*49,-27.5),172.57),atHeight(p(s*49,27.5),172.57),.085,frame)
      for(let j=-10;j<=10;j++)prop(s*49-.4,171.91,.95+j*2.75,.064,1.42,.067,steel)
    }
    const v=s*33+.95,x=-.35
    block(x-.24,v-.24,x+.24,v+.24,165.92,167.75,cement)
    if(far) {
      block(x-.12,v-.12,x+.12,v+.12,167.75,190.06,steel)
      block(x-1.6,v-1.56,x+1.6,v+1.56,187.74,189.91,shadow)
    } else {
      prop(x,177.94,v,.38,21.5,.38,steel,0,0,'taper')
      prop(x,188.4,v,3.56,.31,3.56,frame,0,0,'drum')
      prop(x,189.98,v,4.14,.21,4.14,zinc,0,0,'drum')
      for(let i=0;i<12;i++){
        const a=i*pi/6
        prop(x+1.84*Math.sin(a),189.1,v-1.84*Math.cos(a),.75,1.55,.29,frame,a)
        prop(x+2*Math.sin(a),189.1,v-2*Math.cos(a),.66,1.35,.17,white,a)
      }
    }
    if(far&&!collision)continue
    const sweep=28
    const arcEdge=arc(-.4,.95+s*straight,36.03,0,s*pi,sweep)
    const edge=[-straight,-35,-30,-24,24,30,35,straight].map(v=>p(s*36.03,v))
    for(const plan of [edge,arcEdge])pairs(plan,(a,b)=>{
      const A=trackHeight(...a)+.15,B=trackHeight(...b)+.15
      if(collision) {
        const d=Math.hypot(a[0]-b[0],a[1]-b[1])
        const shift=(p,r)=>[p[0]+r*(b[1]-a[1])/d,p[1]-r*(b[0]-a[0])/d]
        solid([shift(a,.11),shift(b,.11),shift(b,-.11),shift(a,-.11)],165.8,Math.max(A,B)+1.08)
        return
      }
      g.face(atHeight(a,165.8),atHeight(b,165.8),atHeight(b,B),atHeight(a,A),cement)
      for(const r of [0,.5,1.06])beam(atHeight(a,A+r),atHeight(b,B+r),r?.074:.19,r?frame:cream)
      const n=Math.ceil(Math.hypot(b[0]-a[0],b[1]-a[1])/2.55)
      for(let j=0;j<n;j++){
        const [u,v]=blend(a,b,j/n)
        prop(u,A+(B-A)*j/n+.49,v,.09,1.19,.093,frame)
      }
    })
  }
  if(far)return
  // Two small courts on the south infield and the paired handball goals.
  for(const s of sides)for(const d of sides){
    const u=s*7.5-.4,v=23.45+d*12.7
    prop(u,168.45,v,.118,3.71,.12,frame)
    prop(u,170.08,v-d*.35,.129,.15,.82,frame)
    prop(u,170.24,v-d*.75,1.78,1.06,.078,white)
    prop(u,169.91,v-d*1.03,.47,.061,.51,crimson)
  }
  for(const v of [-30.06,8.45]){
    prop(-.4,168.82,v,3.06,.11,.11,chalk)
    for(const s of sides) {
      const u=-.4+1.5*s
      prop(u,167.69,v,.113,2.25,.114,crimson)
      for(let j=0;j<5;j++)prop(u,166.97+j*.39,v,.12,.19,.12,white)
    }
  }
  panel([-35.96,17],[-35.96,6],169.05,170.19,frame)
  label('VÉLODROME GEORGES PRÉVERAL',[-35.92,16.9],[-35.92,6.1],169.31,169.91)
}


// Gerland spans several owner tiles. Splitting at the field's south end
// also keeps every collision inside the radius queried by placement.js.
export function sports(tile,batch,far=false) {
  switch(tile.key){
    case -985:
      for(const s of sides) {
        sideStand(local(gerland,batch,far,s),s<0)
        for(const d of sides)gate(local(gerland,batch,far,s,d))
      }
      endStand(local(gerland,batch,far,1,-1),true)
      for(const z of [-49.4,50.6])field(local(gerland,batch,far),z)
      break
    case -984:
      endStand(local(gerland,batch,far),false)
      break
    case 22996:
      arena(batch,far)
      break
    case 6988:
      velodromeModel(batch,far)
      break
  }
}

export function addSportsSolids(tile,add) {
  sports(tile,{solid:add},true)
}
