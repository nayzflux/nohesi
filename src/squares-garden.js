import * as T from 'three'
import survey from './map/squares-garden.js'
import { landHeight } from './terrain.js'
import { tileId } from './lyon.js'

const {chairs,walk,gate,beds}=survey
const stone=0xceb997,steel=0x788385,bronze=0xad7e46,graphite=0x405152
const height=(x,z)=>landHeight(x,z,false)

// Local x runs along the approach. Derive axes from surveyed paths so
// moving a path moves its deck, supports and collision shapes together.
function frame(x,z,yaw) {
  const c=Math.cos(yaw),s=Math.sin(yaw)
  const at=(u,v)=>[x+c*u-s*v,z+s*u+c*v]
  const p=(u,v,h)=>{
    const [a,b]=at(u,v)
    return [a,height(a,b)+h,b]
  }
  function place(batch) {
    return (u,v,y,w,h,d,tint,turn=0,pitch=0,roll=0)=>{
      batch.prop(...p(u,v,y),w,h,d,tint,yaw+turn,'box',pitch,roll)
    }
  }
  function collision(w,d,top) {
    const hull=[[-w,-d],[w,-d],[w,d],[-w,d]].map(([u,v])=>
      [(u*c-v*s)*50,(u*s+v*c)*50])
    return {center:[x,0,z],foot:hull,hull,top}
  }
  return {x,z,yaw,at,p,place,collision}
}

function along(i) {
  const [x,z]=walk[i],[a,b]=walk[i+1]
  return frame(x,z,Math.atan2(b-z,a-x))
}

const entrance=along(gate)
const seats=chairs.map(q=>frame(...q))
const leaves=[-1,1].map(side=>frame(...entrance.at(.87,side*1.86),entrance.yaw+side*.12))
// A low footbridge, interpreted on a straight reach of the curved path.
// A flush deck avoids introducing a separate road/contact elevation.
const reach=along(gate+2)
const span=5.8
const bridge=frame(...reach.at(4,0),reach.yaw)
const rails=[-1,1].map(side=>frame(...bridge.at(0,side*1.52),bridge.yaw))
const sign=frame(...entrance.at(-.04,-3.04),entrance.yaw+Math.PI/2)

export const gardenObstacles=[
  ...seats.map(q=>q.collision(.59,.59,.96)),
  ...leaves.map(q=>q.collision(1.95,.17,2.38)),
  ...rails.map(q=>q.collision(span,.12,1.08)),
  sign.collision(1.72,.16,2.4)
]

const gateKey=tileId(entrance.x,entrance.z)
const viewKey=tileId(seats[0].x,seats[0].z)
let gravel
function finishes() {
  if(gravel)return gravel
  gravel=new T.MeshLambertMaterial({vertexColors:true,side:T.DoubleSide})
  gravel.onBeforeCompile=shader=>{
    shader.vertexShader='varying vec2 gardens;\n'+shader.vertexShader.replace(
      '#include <begin_vertex>','#include <begin_vertex>\n gardens=position.xz;')
    shader.fragmentShader='varying vec2 gardens;\n'+shader.fragmentShader.replace(
      '#include <color_fragment>',`
      #include <color_fragment>
      vec2 p=mat2(.958,-.287,.287,.958)*gardens;
      bool terra=diffuseColor.g<.35;
      vec2 uv=terra?p*.45:p*vec2(1.75,2.65);
      uv.x+=.5*mod(floor(uv.y),2.);
      vec2 edge=abs(fract(uv)-.5);
      float fade=1.-smoothstep(.02,.2,length(fwidth(p)));
      float joints=terra?0.:smoothstep(.462,.499,max(edge.x,edge.y))*.24;
      vec2 cell=mod(floor(uv),47.);
      float slab=fract(sin(dot(cell,vec2(5.71,7.17)))*743.);
      float grain=fract(41.47*fract(dot(floor(gardens*38.),vec2(.0433,.00873))));
      diffuseColor.rgb*=1.+(terra?.04:.12)*(slab-.5)-joints*fade
        +(terra?.33:.14)*(grain-.5)*(1.-smoothstep(.004,.045,length(fwidth(p))));`)
  }
  return gravel
}

const placeNames=['MONT-BLANC','MONTRÉAL','LUGDUNUM','LYON','ABBÉ LARUE','FOURVIÈRE']
const plaques=new Map()
function lettering(lines) {
  if(typeof document==='undefined')return
  const key=lines===placeNames?'chairs':'entry'
  if(plaques.has(key))return plaques.get(key)
  const canvas=document.createElement('canvas')
  canvas.width=512
  const atlas=key==='chairs'
  canvas.height=atlas?256*8:256
  const ctx=canvas.getContext('2d')
  ctx.textAlign='center'
  ctx.textBaseline='middle'
  ctx.fillStyle=atlas?'#e1d6be':'#243638'
  ctx.fillRect(0,0,512,canvas.height)
  ctx.strokeStyle=ctx.fillStyle=atlas?'#454949':'#ffe6b0'
  ctx.lineWidth=3
  if(!atlas)ctx.strokeRect(10,10,492,236)
  for(let i=0;i<lines.length;i++) {
    if(atlas)ctx.strokeRect(10,i*256+10,492,236)
    ctx.font=atlas?'bold 49px Georgia':i===1?'bold 57px Georgia':'36px Georgia'
    ctx.fillText(lines[i],256,(i+.5)*256/(atlas?1:lines.length),455)
  }
  const map=new T.CanvasTexture(canvas)
  map.colorSpace=T.SRGBColorSpace
  const mat=new T.MeshLambertMaterial({map,side:T.DoubleSide})
  plaques.set(key,mat)
  return mat
}

function portal(batch) {
  const box=entrance.place(batch)
  // Two openwork stainless-steel leaves folded against the planting.
  for(const [i,leaf] of leaves.entries()) {
    const beam=leaf.place(batch)
    const side=i?1:-1
    box(0,side*1.76,1.12,.17,2.47,.17,graphite)
    box(0,side*1.76,2.36,.21,.08,.21,steel)
    for(const v of [-.88,.88])beam(v,0,1.22,.066,2.32,.066,steel)
    for(const h of [.11,.43,2.35])beam(0,0,h,1.8,.065,.067,steel)
    for(let k=-6;k<=6;k++)beam(k*.13,0,1.22,.025,2.23,.035,k%3?steel:graphite)
    for(let k=-2;k<=2;k++)beam(0,0,1.39+k*.21,1.8,.024,.036,steel)
    // Arc of a globe, brass ticks at the two sister cities.
    for(let k=0;k<22;k++) {
      const a=2*Math.PI*k/22
      beam(Math.cos(a)*.67,0,1.39+.67*Math.sin(a),.21,.045,.086,graphite,0,0,a+Math.PI/2)
    }
    beam(-.34,0,1.51,.115,.115,.12,bronze)
    beam(.38,0,1.54,.115,.115,.12,bronze)
    beam(.02,0,1.525,.72,.035,.086,bronze,0,0,.045)
  }
  const panel=sign.place(batch)
  panel(0,0,1.15,1.74,2.42,.09,graphite)
  for(let i=-5;i<=5;i++)panel(.15*i,.06,1.13,.027,2.3,.04,steel)
  const label=lettering(['JARDIN','des CURIOSITÉS','LYON · MONTRÉAL'])
  if(label) {
    const p=(u,h)=>sign.p(u,.09,h)
    batch.face(p(-.79,1.07),p(.79,1.07),p(.79,1.86),p(-.79,1.86),0xffffff,label)
  }
}

function crossing(batch,drape) {
  const outline=(lo,hi)=>[bridge.at(lo,-1.54),bridge.at(hi,-1.54),bridge.at(hi,1.54),bridge.at(lo,1.54)]
  for(let i=0;i<28;i++) {
    const u=span*(i/28-.5)
    drape(outline(u,u+span/28-.008),batch,undefined,i%3?0x9b7958:0xad8b69)
  }
  for(const rail of rails) {
    const beam=rail.place(batch)
    for(let k=0;k<=8;k++) {
      const u=(k/8-.5)*span
      beam(u,0,.51,.074,1.14,.074,graphite)
      if(!k)continue
      const step=span/8,mid=u-step/2
      const slope=Math.atan2(rail.p(u,0,0)[1]-rail.p(u-step,0,0)[1],step)
      beam(mid,0,.14,step+.009,.069,.085,graphite,0,0,slope)
      beam(mid,0,1.02,step+.01,.079,.095,steel,0,0,slope)
      for(const s of [-1,1]) {
        const rise=.8*s+Math.tan(slope)*step
        beam(mid,0,.58,Math.hypot(step,rise),.034,.036,graphite,0,0,Math.atan2(rise,step))
      }
    }
  }
}

// Six distinct viewing directions. Tiny place names stand in for the
// much longer original poems etched into Michel Goulet's metal seats.
function chair(batch,seat,i) {
  const box=seat.place(batch)
  const y=height(seat.x,seat.z)+.49
  const at=(u,v,h)=>{
    const [x,z]=seat.at(u,v)
    return [x,y+h,z]
  }
  function bar(u,v,h,w,H,d,tint,angle=0) {
    batch.prop(...at(u,v,h),w,H,d,tint,seat.yaw+angle)
  }
  const tint=i%2?0x8c9191:0x767d80
  for(const side of [-1,1]) {
    const v=side*.205
    for(const u of [-.19,.19]) {
      const base=seat.p(u,v,0)[1]
      const leg=y-base+.09
      bar(u,v,-leg/2,.035,leg,.035,tint)
      box(u,v,.02,.082,.07,.07,graphite)
    }
    bar(0,v,-.205,.38,.025,.027,graphite)
    bar(-.19,v,.237,.035,.53,.035,tint)
  }
  bar(0,0,0,.46,.046,.48,tint)
  bar(.22,0,-.013,.024,.07,.48,graphite)
  for(let j=0;j<8;j++) {
    const v=(j-3.5)*.056
    const u=-.256+v*v*1.18
    const a=-Math.atan(v*2.36)
    bar(u,v,.46,.026,.092,.063,tint,a)
    bar(u,v,.34,.026,.039,.063,graphite,a)
  }
  const label=lettering(placeNames)
  if(label) {
    const p=(u,v)=>at(u,v,.025)
    const lo=1-(i+1)/8,hi=1-i/8
    batch.face(p(.09,.18),p(.09,-.18),p(-.09,-.18),p(-.09,.18),0xffffff,label,
      1,1,[0,lo,1,lo,1,hi,0,hi])
  }
}

function shrubs(tile,batch) {
  // Low ornamental shrubs are flexible, with no additional car collider.
  // Leave the surveyed gate, lamp posts and seating clear.
  for(const [i,[x,z,h]] of beds.entries()) {
    if(tileId(x,z)!==tile.key)continue
    if(gardenObstacles.some(({center:[a,,b]})=>Math.hypot(a-x,b-z)<1.02))continue
    if(tile.points.some(([kind,X,Z])=>
      (X/10-x)**2+(Z/10-z)**2 < (kind==='bench'?1.72:1.04)**2))continue
    if(Math.hypot(x-bridge.x,z-bridge.z)<4)continue
    const y=height(x,z)
    const r=1.35+.17*Math.sin(i*28)
    const tones=[0x697d42,0x82934e,0x61723c,0x526636,0x768945]
    batch.prop(x,y+h*.32,z,r,1.44*h,r*.87,tones[i%5],i,'foliage')
  }
}

export function drawGarden(tile,batch,drape) {
  if(tile.key!==gateKey&&tile.key!==viewKey)return
  if(tile.key===gateKey) {
    drape(survey.apron,batch,finishes(),stone)
    portal(batch)
  }
  if(tile.key===viewKey) {
    drape(survey.gravel,batch,finishes(),0xc2825c)
    drape(survey.platform,batch,finishes(),stone)
    crossing(batch,drape)
  }
  shrubs(tile,batch)
  seats.forEach((seat,i)=>{
    if(tile.key===tileId(seat.x,seat.z))chair(batch,seat,i)
  })
}
