import * as T from 'three'
import { grounds, sites, tables, location } from './map/campus-grounds.js'
import heights from './map/campus-grounds-heights.js'
import { tileId } from './lyon.js'
import { landHeight } from './terrain.js'

const steel=0x516565, metal=0x99a6a4, ivory=0xeeeede, blue=0x32708f, green=0x36554d
const pi=Math.PI
const half=pi/2

// A LiDAR canopy at the edge can seed a procedural trunk several metres
// inside a playing field. Only test generated woodland, never OSM trunks.
export function insideCourt(x,z) {
  if(x<2100||x>3990||z< -3270||z> -2300)return false
  return grounds.some(g=>{
    if(g.kind!=='tennis'&&g.kind!=='football'&&g.kind!=='rugby'&&g.kind!=='basketball')return false
    const dx=x-g.x,dz=z-g.z,c=Math.cos(g.yaw),s=Math.sin(g.yaw)
    return Math.abs(dx*c+dz*s)<g.w/2 && Math.abs(dz*c-dx*s)<g.l/2
  })
}

// One mipmapped mesh pattern shared by the ball stops, goal bags and nets.
// The individual strands blend into a slight tint as the camera recedes.
let gauze
function netMaterial() {
  if(gauze)return gauze
  let map=null
  if(typeof document!=='undefined') {
    const canvas=document.createElement('canvas')
    canvas.width=canvas.height=32
    const c=canvas.getContext('2d')
    c.fillStyle='#fff'
    c.fillRect(0,0,2,32)
    c.fillRect(0,0,32,2)
    map=new T.CanvasTexture(canvas)
    map.wrapS=map.wrapT=T.RepeatWrapping
  }
  gauze=new T.MeshLambertMaterial({map,vertexColors:true,transparent:true,
    depthWrite:false,side:T.DoubleSide,flatShading:true})
  gauze.forceSinglePass=true
  return gauze
}

function local({x,z,yaw},u,v,turn=0) {
  const c=Math.cos(yaw),s=Math.sin(yaw)
  return {x:x+u*c-v*s,z:z+u*s+v*c,yaw:yaw+turn}
}

// A gate or corner can lie across a 240 m boundary from the pitch centre.
// Assign each panel and fixture to its own tile in both physical and visible
// layouts. Look up terrain only when building that tile.
let owners
function plans() {
  const map=new Map()
  function add(p,draw,...args) {
    const key=tileId(p.x,p.z)
    if(!map.has(key))map.set(key,[])
    map.get(key).push({p,draw,args})
  }
  function row(g,u,v,length,turn,height) {
    const n=Math.ceil(length/(height>3?4.9:3.18))
    for(let i=0;i<n;i++) {
      const a=local(g,u,v,turn)
      add(local(a,((i+.5)/n-.5)*length,0),panel,length/n,height,i===n-1)
    }
  }
  for(const g of grounds) {
    const {w,l,a,b,name,kind}=g
    const soccer=kind==='football', rugby=kind==='rugby', dirt=kind==='dirt'
    const tennis=kind==='tennis'
    if(soccer||rugby||dirt||kind==='basketball')for(const s of [-1,1]) {
      if(soccer||dirt) {
        add(local(g,0,s*b/2,s===1?0:pi),goal,7.32,2.44)
        const side=dirt?36.8:a/2+.24
        for(const v of [-b/4,b/4])add(local(g,s*side,v,-s*half),goal,6,2.05)
      } else if(rugby)add(local(g,0,s*b/2),uprights)
      else add(local(g,0,s*12.23,s===1?0:pi),basket)
    }
    if(tennis||kind==='beach') {
      for(let j=0;j<a;j++)add(local(g,(j-(a-1)/2)*b,0),net,tennis)
    }
    if(kind==='pelota')add(local(g,0,-l/2+.23),fronton)
    if(kind==='longJump')for(const s of [-1,1])add(local(g,5.75,s*28),equipment)

    // Recorded outside boundaries of Coubertin are already in enclosures.
    // Leave the common walk accessible. At the southern court the hall
    // forms the eastern boundary, so only three sides need netting.
    if(tennis&&name!=='coubertin') {
      const back=name==='garden'?1.9:.3
      const x=name==='south'?.8:.2
      for(const s of [-1,1])row(g,x*.5,s*(l/2-(s>0?back:.25)),w-x,0,3.05)
      const len=(l-back-.25)/2-1.6
      for(const s of [-1,1]) {
        if(s===1&&name==='south')continue
        for(const t of [-1,1])row(g,s*w/2+(s<0?x:0),t*(1.6+len/2)+(.25-back)/2,len,half,3.05)
      }
    }
    if(soccer||rugby) {
      const reach=l/2-(name==='sapin'&&rugby?1.35:.46)
      const edge=w/2-(name==='sapin'&&rugby?1.25:.55)
      for(const s of [-1,1]) {
        row(g,0,s*reach,2*edge,0,rugby?4.5:5.4)
        // Gaps in the touchline barrier at midfield and either corner.
        for(const t of [-1,1])row(g,s*edge,t*(reach/2+.15),reach-4.1,half,1.22)
      }
    }
    if(dirt)for(const s of [-1,1])row(g,0,s*58.2,24,0,5.8)
  }
  for(const {frame,lights=[]} of sites)for(const [u,v,h,angle,sides] of lights) {
    add(location(frame,u,v,angle),lamp,h,sides)
  }
  for(const [x,z,kind] of tables)add({x,z,yaw:-17.8*pi/180},table,kind)
  // Public art. OSM identifies each piece, local CRAIG returns anchor the
  // centres and heights. Small details, colour and seasonal paint inferred.
  add({x:3313.94,z:-2723.01,yaw:-.31},cone)
  // Keep the plinth 30 cm to the side of the measured apex for the
  // wider game cycle lane and the adjacent diagonal footpath.
  add({x:3474.33,z:-2773.49,yaw:-.31},obelisk)
  add({x:3198.23,z:-2840.96,yaw:-.31},rhino)
  add({x:3518.5,z:-2825.39,yaw:.72},passage)
  // Ganivet, three distinct axes in the garden of Sophie Germain.
  for(const [x,z,u,v,h] of [[3239.43,-2775.19,3242.29,-2772.8,8.18],
    [3242.77,-2771.2,3240.93,-2767.99,6.21],[3241.82,-2767.08,3244.42,-2765.48,4.2]]) {
    add({x:(x+u)/2,z:(z+v)/2,yaw:Math.atan2(v-z,u-x)},arch,Math.hypot(u-x,v-z),h)
  }
  return map
}

// A single description is replayed with one of two sinks. Equipment never
// renders a solid wall between the rugby posts or underneath an empty hoop.
function emit(tile,batch,add,baked) {
  if(tile.x0>4027||tile.x0<1850||tile.z0> -2358||tile.z0< -3530)return
  owners??=plans()
  const records=owners.get(tile.key)
  if(!records)return
  let k=0
  for(const {p,draw,args} of records) {
    const {x,z,yaw}=p,c=Math.cos(yaw),s=Math.sin(yaw)
    const y=baked?0:landHeight(x,z)
    const at=(u,h,v)=>[x+c*u-s*v,y+h,z+s*u+c*v]
    const grade=(u,v=0)=>baked?0:landHeight(x+c*u-s*v,z+s*u+c*v)-y
    const solid=(u,v,w,d,h,base=-.32)=>{
      if(!add)return
      const ring=[]
      for(const [i,j] of [[-1,-1],[1,-1],[1,1],[-1,1]]) {
        const [X,,Z]=at(u+i*w/2,0,v+j*d/2)
        ring.push(X*10,Z*10)
      }
      if(baked)add([ring],160+baked[k++]/10,160+baked[k++]/10)
      else add([ring],y+base,y+h)
    }
    const box=(u,h,v,w,t,d,ink,shape='box',pitch=0,roll=0,turn=0)=>{
      batch.prop(...at(u,h,v),w,t,d,ink,yaw+turn,shape,pitch,roll)
    }
    const mesh=(a,b,c,d,ink,w,h)=>{
      batch.face(at(...a),at(...b),at(...c),at(...d),ink,netMaterial(),w*6,h*6)
    }
    const face=(a,b,c,d,ink)=>batch.face(at(...a),at(...b),at(...c),d?at(...d):null,ink)
    draw({grade,solid,box,mesh,face,visible:!!batch},...args)
  }
}

export function drawCampusGrounds(tile,batch) { emit(tile,batch) }
// Collision can be queried one or two sectors ahead of rendering. Use
// the precomputed vertical intervals to avoid constructing the terrain
// and clipping nearby roads on the physics thread. XY stays procedural.
export function addCampusGroundSolids(tile,add,survey=false) {
  emit(tile,null,add,survey?null:heights[tile.key])
}

function panel({grade,solid,box,mesh,visible},length,h,last) {
  const r=length/2, a=grade(-r), b=grade(r)
  const mid=(b+a)/2, slope=Math.atan2(b-a,length)
  const high=h>=3
  solid(0,0,length,.11,Math.max(a,b)+h,Math.min(a,b)-.25)
  if(!visible)return
  const post=(u,v)=>box(u,v+h/2-.07,0,.088,h+.19,.088,green)
  post(-r,a)
  if(last)post(r,b)
  box(0,mid+h,0,Math.hypot(length,b-a),.058,.064,green,'box',0,slope)
  if(high)box(0,mid+1.01,0,Math.hypot(length,b-a),.04,.046,steel,'box',0,slope)
  mesh([-r,a-.09,0],[r,b-.09,0],[r,b+h,0],[-r,a+h,0],green,length,h)
}

function goal({grade,solid,box,mesh,visible},width,h) {
  const r=width/2
  const a=grade(-r), b=grade(r)
  for(const s of [-1,1])solid(s*r,.04,.14,.18,h+.08)
  solid(0,1.42,width,.12,h-.48)
  if(!visible)return
  for(const s of [-1,1]) {
    const u=s*r, y=s<0?a:b, foot=grade(u,1.42)
    box(u,(y+h)/2-.12,0,.125,h-y+.24,.125,ivory,'drum')
    box(u,(foot+h-.48)/2-.1,1.42,.066,h-foot-.28,.066,metal)
    box(u,h-.24,.71,.065,.067,1.51,ivory,'box',.326)
    mesh([u,y,0],[u,foot,1.42],[u,h-.48,1.42],[u,h,0],ivory,1.42,h)
  }
  box(0,h,0,width+.1,.125,.125,ivory)
  mesh([-r,grade(-r,1.42),1.42],[r,grade(r,1.42),1.42],[r,h-.48,1.42],[-r,h-.48,1.42],ivory,width,h)
  mesh([-r,h,0],[r,h,0],[r,h-.48,1.42],[-r,h-.48,1.42],ivory,width,1.51)
}

function uprights({grade,solid,box,visible}) {
  for(const u of [-2.8,2.8]) {
    const foot=grade(u)
    solid(u,0,.38,.38,10.15)
    if(!visible)continue
    box(u,foot+4.98,0,.15,10.3,.15,ivory,'drum')
    box(u,foot+.88,0,.37,1.81,.37,blue)
    box(u,foot+1.64,0,.38,.09,.38,ivory)
  }
  solid(0,0,5.6,.12,3.1,2.94)
  if(visible)box(0,3,0,5.6,.115,.115,ivory)
}

function net({grade,solid,box,mesh,visible},tennis) {
  const r=tennis?6.4:5, h=tennis?1.07:2.43
  const sag=tennis?.15:.06
  solid(0,0,r*2,.074,h,tennis?-.08:h-1.09)
  for(const s of [-1,1]) {
    const x=r*s, foot=grade(x)
    solid(x,0,.13,.13,h+.06)
    if(!visible)continue
    box(x,foot+h/2-.06,0,.094,h+.25,.094,tennis?green:blue,'drum')
    const center=h-sag, edge=h+foot
    const top=(center+edge)/2
    const angle=Math.atan2((edge-center)*s,r)
    mesh([0,tennis?.04:center-1,0],[x,tennis?foot+.04:edge-1,0],[x,edge,0],[0,center,0],steel,r,1)
    box(x/2,top,0,r+.01,.058,.044,ivory,'box',0,angle)
    if(!tennis)box(x/2,top-1,0,r,.051,.041,ivory,'box',0,angle)
  }
}

function basket({solid,box,visible}) {
  solid(0,0,.17,.17,3.63)
  if(!visible)return
  box(0,1.69,0,.135,3.74,.135,steel)
  box(0,3.38,-.31,.1,.11,.68,steel)
  box(0,3.53,-.63,1.8,1.05,.075,ivory)
  for(const u of [-.3,.3])box(u,3.31,-.68,.041,.44,.03,blue)
  for(const y of [3.09,3.53])box(0,y,-.68,.63,.039,.03,blue)
  box(0,3.05,-.76,.12,.048,.22,0xde5529)
  for(let i=0;i<10;i++) {
    const a=2*pi*i/10, u=.226*Math.sin(a),v=-1.071+.226*Math.cos(a)
    box(u,3.05,v,.155,.037,.036,0xe95226,'box',0,0,-a)
    if(!(i%2))box(u*.87,2.88,-1.071+(v+1.071)*.87,.016,.34,.016,ivory)
  }
}

function fronton({solid,box,visible}) {
  solid(0,0,17.8,.26,4.6)
  if(!visible)return
  box(0,2.19,0,17.8,4.82,.26,0x84806b)
  box(0,4.6,0,17.88,.12,.31,0xcacaba)
  for(const y of [.65,4.36])box(0,y,.145,17.67,.074,.022,ivory)
}

function equipment({solid,box,visible}) {
  solid(0,0,2.12,3.62,1.3)
  if(!visible)return
  box(0,.52,0,2.12,1.26,3.62,metal)
  box(0,1.22,0,2.19,.18,3.68,ivory)
}

function lamp({solid,box,visible},height,sides=1) {
  solid(0,0,.61,.61,height)
  if(!visible)return
  const tall=height>25, count=tall?5:3
  box(0,.08,0,.66,.54,.66,0xaaa593)
  box(0,height/2-.35,0,tall?.5:.36,height-.44,tall?.5:.36,metal,'taper')
  for(const y of [.4,1.3,height-1.46])box(0,y,0,.43,.105,.43,steel,'drum')
  for(const y of [height-.25,height-.85]) {
    box(0,y,0,count*.64,.112,.12,steel)
    for(let i=0;i<sides;i++)for(let j=0;j<count;j++) {
      const u=(j-(count-1)/2)*.64, s=i?-1:1
      box(u,y,.19*s,.56,.48,.23,steel,'box',s*.43)
      box(u,y-.052,.308*s,.49,.41,.031,0xe1dfc8,'box',s*.43)
    }
  }
}

function table({solid,box,visible},kind) {
  const ping=kind==='ping', wood=kind==='wood', ink=wood?0xa5744b:0xc2bca9
  solid(0,0,ping?2.74:2,ping?1.52:1.75,ping?.92:.78)
  if(!visible)return
  for(const u of [-.62,.62]) {
    box(u,.26,0,.15,.93,ping?1.24:.5,wood?steel:metal)
    if(!ping)box(u,.32,0,.13,.14,1.73,wood?steel:metal)
  }
  if(ping) {
    box(0,.7,0,2.74,.12,1.52,blue)
    box(0,.84,0,.04,.16,1.6,steel)
    for(const z of [-.73,0,.73])box(0,.763,z,2.74,.01,.025,ivory)
  } else {
    for(const z of [-.75,.75])box(0,.435,z,2,.092,.31,ink)
    if(wood)for(let i=-2;i<=2;i++)box(0,.725,i*.172,2,.09,.155,ink)
    else box(0,.715,0,2,.119,.84,ink)
  }
}

// Oversize orange marker on the Marie-Curie forecourt. Open at the top,
// with inset bands and a weighted base, 5.5 m from the survey.
function cone({solid,box,face,visible}) {
  solid(0,0,2.79,2.79,.4)
  solid(0,0,1.67,1.67,5.51)
  if(!visible)return
  const orange=0xf15a1b
  box(0,.01,0,2.79,.29,2.79,0xc94718)
  box(0,.205,0,2.7,.16,2.7,orange)
  const rings=[[.28,1.18,orange],[.38,1.09,orange],[.47,.986,orange],
    [1.71,.818,ivory],[2.67,.685,orange],[3.58,.56,ivory],
    [4.51,.428,orange],[5.41,.295,orange],[5.52,.288,orange],
    [5.52,.211,0xb24112],[5.03,.236,0x552a1d]]
  const rim=(i,j)=>[Math.cos(j*pi/8)*rings[i][1],rings[i][0],Math.sin(j*pi/8)*rings[i][1]]
  for(let i=0;i<rings.length-1;i++)for(let j=0;j<16;j++) {
    face(rim(i,j),rim(i+1,j),rim(i+1,j+1),rim(i,j+1),rings[i][2])
    if(i===rings.length-2)face(rim(i+1,j),rim(i+1,j+1),[0,5.03,0],null,0x56291b)
  }
}

function obelisk({solid,box,face,visible}) {
  solid(0,0,.99,.99,13)
  if(!visible)return
  box(0,.09,0,1.05,.44,1.05,0xb9b7a9)
  box(0,.39,0,.91,.21,.91,0x818076)
  const corners=[[-1,-1],[-1,1],[1,1],[1,-1]]
  const end=(n,r,h)=>[r*corners[n%4][0],h,r*corners[n%4][1]]
  for(let i=0;i<4;i++) {
    face(end(i,.392,.47),end(i+1,.392,.47),end(i+1,.085,12.76),end(i,.085,12.76),0x6d7773)
    face(end(i,.085,12.76),end(i+1,.085,12.76),[0,13,0],null,0xb3b6a8)
  }
}

function arch({solid,box,visible},width,h) {
  // Inverse cosh, sampled at uniform arc length to keep the size of the
  // individual stones constant from the feet to the crown.
  const radius=width/2
  let low=.1,high=width
  for(let i=0;i<18;i++) {
    const a=(low+high)/2
    if(a*(Math.cosh(radius/a)-1)>h)low=a
    else high=a
  }
  const arc=high*Math.sinh(radius/high), steps=Math.ceil(2*arc/.395)
  const node=i=>{
    const s=arc*(2*i/steps-1)
    return [high*Math.asinh(s/high),h+high-Math.hypot(s,high)-.16]
  }
  for(let i=0;i<steps;i++) {
    const [u,y]=node(i),[v,z]=node(i+1)
    const x=(u+v)/2
    if(!visible)solid(x,0,Math.abs(u-v)+.29,.82,Math.max(y,z)+.16,Math.min(y,z)-.16)
    else {
      const length=Math.hypot(v-u,z-y), turn=Math.atan2(z-y,v-u)
      box(x,(y+z)/2,0,length+.025,.273,.747,0x78766c,'box',0,turn)
      box(x,(y+z)/2,0,length-.013,.319,.791,i%3?0xbcb7a6:0xb1af9e,'box',0,turn)
    }
  }
}

function passage({solid,box,visible}) {
  // Folded metal fins seen from the pedestrian route southeast of INSA.
  for(const [u,v,width,turn] of [[-.83,0,2.05,0],[1,.54,2.23,.53],[.83,-.64,2.04,-.7]]) {
    const n=Math.ceil(width/.28)
    for(let i=0;i<n;i++) {
      const t=width*((i+.5)/n-.5)
      solid(u+Math.cos(turn)*t,v+Math.sin(turn)*t,.3,.28,2.75)
    }
    if(visible)box(u,1.23,v,width,3,.145,0x806253,'box',0,0,turn)
  }
}

// The statue on the Humanités lawn is frequently repainted by students.
// Use a single red finish with a low-poly faceted silhouette.
function rhino({solid,box,visible}) {
  const red=0xc3342e
  solid(-.05,0,1.92,.74,1.25)
  if(!visible)return
  box(0,-.04,0,2.35,.24,1.16,0x969689)
  for(const s of [-1,1])for(const t of [-1,1]) {
    box(s*.45,.314,t*.208,.248,.57,.239,red,'taper',0,s*.14)
    box(s*.475,.138,t*.215,.28,.16,.254,0xa42f2a,'drum')
  }
  box(-.1,.725,0,1.58,1.04,.89,red,'crown')
  box(.34,.89,0,.93,.9,.875,red,'crown')
  box(.745,.734,0,.88,.71,.67,red,'crown',0,-.38)
  box(1.002,.551,0,.511,.414,.511,red,'crown')
  box(1.123,.849,0,.245,.512,.239,red,'spire',0,-.44)
  box(.95,.918,0,.178,.317,.183,red,'spire',0,-.32)
  for(const s of [-1,1]) {
    box(.63,1.08,s*.189,.133,.252,.094,red,'spire',s*.51,.33)
    box(.84,.799,s*.268,.054,.06,.045,0x542a24,'crown')
  }
}
