// The steelwork at Fourvière, in its measured frames. For the cabling,
// dishes, dressed stone and parapets we redraw the motifs of the oblique
// photos. Nothing here samples the original photographs in the browser.
import { tower, walk } from './map/fourviere.js'
import { tileId } from './lyon.js'

export const towerTile=tileId(...tower.origin)
export const walkTile=tileId(...walk.origin)
const tc=Math.cos(tower.angle),ts=Math.sin(tower.angle)
const [bx,bz]=walk.origin,[bc,bs]=walk.axis
const T=(x,y,z)=>[tower.origin[0]+x*tc-z*ts,y,tower.origin[1]+x*ts+z*tc]
const W=(x,y,z)=>[bx+x*bc-z*bs,y,bz+x*bs+z*bc]
const tau=2*Math.PI
const iron=0x5d5a50,lattice=0x797364,light=0xaf9e87,slate=0x444649
const cream=0xc4b39e,stone=0xaf9e8a,edge=0xd4c3a9,shadow=0x645d54
const oak=0xa98c6d,rail=0x404c50,steel=0x526962
const arch=(a,b,t)=>a+(b-a)*t
const mix=(p,q,t)=>p.map((a,i)=>arch(a,q[i],t))

function draw(batch,at,far) {
  function face(a,b,c,d,ink) {
    batch.face(at(...a),at(...b),at(...c),d?at(...d):null,ink)
  }
  function block(x0,x1,z0,z1,a,b,col,top=col){
    const p=[x0,a,z0],q=[x1,a,z0],r=[x1,a,z1],s=[x0,a,z1]
    const P=[x0,b,z0],Q=[x1,b,z0],R=[x1,b,z1],S=[x0,b,z1]
    face(p,P,Q,q,col)
    face(q,Q,R,r,col)
    face(r,R,S,s,col)
    face(s,S,P,p,col)
    face(P,S,R,Q,top)
    if(!far)face(p,q,r,s,col)
  }
  // Square steel section. At skyline distance two crossed ribbons keep
  // braces legible even when the structure is only 20 pixels tall.
  function beam(p,q,w,col){
    const x=q[0]-p[0],y=q[1]-p[1],z=q[2]-p[2]
    const h=Math.hypot(x,z),d=Math.hypot(h,y)
    if(d<.002)return
    const a=h?z/h:1,b=h?-x/h:0
    const A=[a,0,b],B=[b*y/d,h/d,-a*y/d]
    const point=(p,i,j)=>p.map((v,k)=>v+w*.5*(i*A[k]+j*B[k]))
    const sides=far?[[1,0],[0,1]]:[[1,1],[-1,1],[-1,-1],[1,-1]]
    for(let i=0;i<sides.length;i++){
      const [u,v]=sides[i],[s,t]=far?[-u,-v]:sides[(i+1)%4]
      face(point(p,u,v),point(q,u,v),point(q,s,t),point(p,s,t),col)
    }
  }
  function drum(a,b,r,R,col,n=far?6:12){
    const ring=(y,r,i)=>[r*Math.cos(tau*i/n),y,r*Math.sin(tau*i/n)]
    for(let j=0;j<n;j++){
      const p=ring(a,r,j),q=ring(a,r,j+1),P=ring(b,R,j),Q=ring(b,R,j+1)
      face(p,P,Q,q,col)
      if(!far)face([0,b,0],Q,P,null,col)
    }
  }
  return {face,block,beam,drum}
}

function rotated(side,x,y,z) {
  return side===0?[x,y,z]:side===1?[-z,y,x]:side===2?[-x,y,-z]:[z,y,-x]
}

export function fourviereTower(tile,batch,far=false) {
  if(tile.key!==towerTile)return
  const {face,block,beam,drum}=draw(batch,T,far)
  const {stages,apex}=tower
  const [terrace,hall,,,[mezzanine],,,,,[roof,r],[aerial,ra],,[cap],[spine]]=stages
  const slab=(r,l,h,col,top)=>block(-r,r,-r,r,l,h,col,top)
  const ledge=terrace[0]
  slab(7.98,278.6,ledge-4.5,cream)
  for(const i of [-1,1])for(const j of [-1,1]){
    const x=i*6.66,z=j*6.66
    block(x-2.55,x+2.55,z-2.55,z+2.55,278.6,ledge-4.48,stone)
  }
  slab(9.9,ledge-5.3,ledge-4.56,edge)
  slab(8.02,ledge-4.56,ledge-.9,shadow)
  slab(terrace[1],ledge-1.11,ledge,cream,shadow)
  slab(hall[1]-.14,ledge,hall[0]-.12,0x93908a)
  slab(hall[1]+.27,hall[0]-.32,hall[0]+.11,iron)
  const fence=(side,h,r,n)=>{
    const at=(x,y)=>rotated(side,x,y,r)
    for(const dy of [.56,1.08])beam(at(-r,h+dy),at(r,h+dy),.052,slate)
    for(let i=0;i<n;i++){
      const x=r*i*2/n-r
      beam(at(x,h-.04),at(x,h+1.12),.068,iron)
    }
  }
  if(!far) {
    for(const [y,w,h,col] of [[-5.6,9.52,.3,shadow],[-4.7,9.95,.18,0xcbbb9e],[-1.53,9.36,.42,iron],[-.18,10,.18,edge]])
      slab(w,ledge+y,ledge+y+h,col)
    for(let side=0;side<4;side++){
      const point=(x,y,z)=>rotated(side,x,y,z)
      const plane=(a,b,l,h,v,col)=>face(point(a,l,v),point(b,l,v),point(b,h,v),point(a,h,v),col)
      for(let j=0;j<10;j++){
        const y=286.54+j*.96
        plane(-4.11,4.11,y,y+.031,7.99,0x978674)
        for(const x of [-6.66,6.66])plane(x-2.54,x+2.54,y,y+.033,9.22,0x968677)
      }
      for(const x of [-6.66,6.66]) {
        plane(x-1.12,x+1.12,288.54,293.37,9.235,edge)
        plane(x-.96,x+.96,288.72,293.16,9.25,shadow)
        plane(x-.82,x+.82,288.76,293.05,9.269,0x57595a)
        for(let l=0;l<=4;l++)plane(x-.74+l*.37,x-.69+l*.37,288.82,293.08,9.28,cream)
        for(let l=0;l<7;l++)plane(x-.89,x+.89,291.34+l*.258,291.45+l*.258,9.31,stone)
        beam(point(x-1.13,288.5,9.25),point(x+1.13,288.5,9.25),.25,edge)
        for(const i of [-1,1])
          beam(point(x+i*1.94,285.2,9.21),point(x+i*1.94,295.94,9.21),.22,cream)
      }
      if(side===0||side===3){
        plane(-1.63,1.63,286.36,290.85,8.05,0x494941)
        for(const d of [-1.6,0,1.6])beam(point(d,286.36,8.1),point(d,290.89,8.1),.115,iron)
        beam(point(-1.83,290.92,8.1),point(1.83,290.92,8.1),.34,cream)
      }
      for(let i=0;i<8;i++){
        const x=i*1.32-5.28
        plane(x+.07,x+1.25,ledge+.85,hall[0]-.65,hall[1]-.12,0x4b5355)
        plane(x+.1,x+1.21,hall[0]-1.12,hall[0]-.7,hall[1]-.10,0x717e7a)
      }
      fence(side,ledge,terrace[1]-.25,11)
      fence(side,roof+.1,r+.02,6)
    }
    // Four feet continue down the corners of the service cabin.
    for(const x of [-1,1])for(const z of [-1,1]){
      beam([x*6.18,ledge,z*6.18],[x*hall[1],hall[0],z*hall[1]],.69,iron)
      block(6.18*x-.67,6.18*x+.67,6.18*z-.67,6.18*z+.67,ledge,ledge+.47,light)
    }
    // Open shaft, ladder and lift cage, visible through the main truss.
    for(let i=0;i<4;i++){
      const p=(u,y)=>rotated(i,u,y,.82)
      beam(p(-.82,hall[0]),p(-.82,roof),.17,slate)
      for(let y=hall[0]+1;y<roof;y+=2.6)beam(p(-.82,y),p(.82,y),.082,iron)
    }
  }
  const tiers=[...stages.slice(1,9),[(stages[8][0]+roof)/2,2.31],[roof,2.18]]
  for(let i=1;i<tiers.length;i++) {
    const [y,w]=tiers[i-1],[Y,W]=tiers[i]
    for(let side=0;side<4;side++) {
      const col=side%2?lattice:iron
      const a=rotated(side,-w,y,w),b=rotated(side,w,y,w)
      const c=rotated(side,W,Y,W),d=rotated(side,-W,Y,W)
      beam(a,d,w*(far?.081:.051)+.12,col)
      beam(d,c,far?.39:.245,col)
      beam(a,c,far?.37:.2,lattice)
      beam(b,d,far?.37:.2,lattice)
      if(!far) {
        beam(mix(a,b,.5),mix(d,c,.5),.126,iron)
        const m=mix(b,d,.5)
        for(const [p,q] of [[a,b],[d,c]])beam(mix(p,q,.32),mix(p,q,.68),.34,lattice)
        beam([m[0],m[1]-.23,m[2]],[m[0],m[1]+.23,m[2]],.39,light)
      }
    }
  }
  slab(3.92,mezzanine-.24,mezzanine+.06,lattice)
  slab(r+.14,roof-.37,roof+.1,iron,lattice)
  drum(roof+.1,aerial,2.04,1.88,lattice)
  drum(aerial-.16,aerial+.07,ra,ra,slate)
  drum(aerial+.07,stages[11][0],ra-.08,ra-.08,0x939187)
  drum(stages[11][0],stages[11][0]+.23,ra+.26,ra+.26,iron)
  drum(stages[11][0]+.23,cap,1.9,1.67,0x999890)
  drum(cap,spine,1.66,1.54,0xb5b0a4)
  drum(spine-.11,spine+.19,2.07,2.07,slate)
  drum(spine+.19,apex-.89,far?.91:.68,far?.81:.59,0xf6f1e4)
  drum(apex-.89,apex-.42,.74,.72,0xaba9a4)
  drum(apex-.42,apex,.63,.4,0xe9e5e2)
  if(!far) {
    for(let i=0;i<12;i++){
      const c=Math.cos(tau*i/12),s=Math.sin(tau*i/12)
      beam([c*2,roof,s*2],[c*2.7,aerial,s*2.7],.19,iron)
      beam([c*2.71,aerial,s*2.71],[c*2.71,stages[11][0],s*2.71],.072,slate)
      beam([c*1.72,cap,s*1.72],[c*1.72,spine,s*1.72],.18,cream)
    }
    for(let i=0;i<4;i++)fence(i,mezzanine+.06,3.8,5)
    drum(roof+.11,roof+.29,3.28,3.28,shadow)
  }

  // Distinct white radomes. The large paired lobes on the south face
  // are the strongest non-structural returns on the middle landing.
  function dish(y,angle,radius,offset,rack){
    const c=Math.cos(angle),s=Math.sin(angle)
    const p=(u,v,d)=>[c*(rack+d)-s*(u+offset),y+v,s*(rack+d)+c*(u+offset)]
    const n=far?7:12
    beam(p(0,0,-.8),p(0,0,.5),.23,iron)
    for(let j=0;j<n;j++){
      const q=(k,d,f=1)=>p(Math.cos(tau*k/n)*radius*f,Math.sin(tau*k/n)*radius*f,d)
      const a=q(j,.81),b=q(j+1,.81)
      face(p(0,0,.825),a,b,null,0xe7e6dc)
      if(!far){
        face(a,q(j,.52),q(j+1,.52),b,0xc8c6b8)
        face(p(0,0,0),q(j+1,.52),q(j,.52),null,0x89887d)
      }
    }
  }
  dish(mezzanine+1.23,1.35,1.28,-.43,5.62)
  dish(mezzanine+.93,1.86,.97,.45,4.46)
  dish(mezzanine+1.3,4.39,1.02,-.31,3.64)
  for(const [h,a,w,v] of [[330.74,.35,.86,3.46],[329.79,-.67,.66,3.29],[336.78,4.3,.57,3.06],
      [354.12,3.35,.96,2.99],[354.73,6,.86,2.86],[355.17,1.7,.76,2.72],
      [356,4.3,.77,2.5],[310,1.32,1,5.45],[314.9,4.68,.64,4.47]]) {
    if(!far || w>.85)dish(h,a,w,0,v)
  }
}

const deck=walk.deck
const abutA=deck.find(p=>p[0]>=-35)[0], abutB=deck.findLast(p=>p[0]<=38)[0]
const onSpan=u=>u>=abutA&&u<=abutB
const side=(p,j)=>[p[0],p[3],p[j]+(j===1?.1:-.1)]
const lift=(p,h)=>[p[0],p[1]+h,p[2]]

export function fourviereWalk(tile,batch,far=false) {
  if(tile.key!==walkTile)return
  const {face,block,beam}=draw(batch,W,far)
  const [x0,z0,x1,z1,l,h]=walk.pier
  block(x0,x1,z0,z1,l-.64,h,stone)
  block(x0-.23,x1+.23,z0-.31,z1+.31,h-.52,h+.02,cream)
  block(x0-.08,x1+.08,z0-.17,z1+.17,h+.02,h+.36,shadow)
  if(!far)for(let y=l+.42;y<h-.53;y+=.48)
    block(x0-.018,x1+.018,z0-.018,z1+.018,y,y+.036,0x897d6d)

  const boards=[0xbba68e,0xc0ad97,0xaf9982,0xb7a088,0xb9a58f]
  let plank=0
  for(let i=1;i<deck.length;i++) {
    const A=deck[i-1],B=deck[i]
    const span=onSpan((A[0]+B[0])*.5)
    const p=[A[0],A[3],A[1]],q=[A[0],A[3],A[2]]
    const r=[B[0],B[3],B[2]],s=[B[0],B[3],B[1]]
    const depth=span?.46:13.6
    // Close the soffit of the old tramway girder. The platform and timber
    // planks have one shared profile, including the semicircular lookout.
    if(span)face(lift(p,-depth),lift(s,-depth),lift(r,-depth),lift(q,-depth),rail)
    if(far || !span)face(p,q,r,s,span?oak:0xcebea7)
    else {
      const n=Math.max(1,Math.round((B[0]-A[0])/.19))
      for(let j=0;j<n;j++){
        const lo=j/n,hi=(j+1)/n,groove=hi-.046/n
        const a=mix(p,s,lo),b=mix(q,r,lo),c=mix(q,r,groove),d=mix(p,s,groove)
        face(a,b,c,d,boards[(plank*7+Math.floor(plank/3))%5])
        face(d,c,mix(q,r,hi),mix(p,s,hi),shadow)
        plank++
      }
    }
    for(const j of [1,2]) {
      const a=j===1?p:q,b=j===1?s:r
      face(a,b,lift(b,-depth),lift(a,-depth),span?steel:stone)
      const P=side(A,j),Q=side(B,j)
      if(!span)beam(lift(P,-.09),lift(Q,-.09),.23,cream)
      const length=Math.hypot(Q[0]-P[0],Q[2]-P[2])
      const n=Math.ceil(length/1.94)
      const hand=(a,b,h,w,col)=>beam(lift(a,h),lift(b,h),w,col)
      if(span || A[0]>=-44 && B[0]<=64) {
        hand(P,Q,1.065,far?.144:.086,oak)
        hand(P,Q,.085,.12,rail)
        if(!far){
          hand(P,Q,1.005,.046,rail)
          for(let k=1;k<7;k++)hand(P,Q,.115+k*.124,.016,0x788681)
          const post=(p)=>beam(lift(p,-.04),lift(p,1.05),.068,steel)
          for(let k=0;k<n;k++)if(length>.65||i%4===0)post(mix(P,Q,k/n))
          if(B[0]===64)post(Q)
        }
      }
    }
  }
  for(const u of [abutA,abutB]){
    const [,a,b,y]=deck.find(p=>p[0]===u)
    block(u-.052,u+.052,a,b,266.4,y-.008,stone)
    block(u-.17,u+.17,a-.07,b+.07,y-3.85,y-3.56,cream)
  }
  for(const j of [-1,1]) {
    const z=j*1.41
    const support=x=>[x,fourHeight(x)-.54,z]
    const post=x=>[x,h+.29,z]
    for(const [x,X] of [[abutA,x0],[x1,abutB]]) {
      const a=support(x),b=support(X),c=post(x),d=post(X)
      beam(a,b,.31,rail)
      beam(c,d,.26,steel)
      const n=10
      for(let i=0;i<n;i++){
        const l=i/n,m=(i+.5)/n,r=(i+1)/n
        const A=mix(a,b,l),B=mix(c,d,l),C=mix(a,b,r)
        beam(A,mix(c,d,m),far?.21:.137,steel)
        beam(mix(c,d,m),C,far?.21:.137,steel)
        if(!far){
          beam(A,B,.105,rail)
          if(j===1)beam(A,[A[0],A[1],-z],.15,rail)
        }
      }
    }
    beam(post(x0),post(x1),.31,rail)
    beam(support(x0),support(x1),.31,rail)
    for(const u of [x0,x1])beam(post(u),support(u),.27,steel)
  }
  if(!far)for(let i=0;i<5;i++){
    const u=-1+i*1.55
    beam([u,fourHeight(u)-.26,-4.41+Math.abs(i-2)*.44],[2.12,h+.34,-1.47],.155,steel)
  }
}

function fourHeight(u,v=0) {
  if(u<deck[0][0]||u>deck.at(-1)[0])return
  let i=1
  while(i<deck.length-1 && u>deck[i][0])i++
  const a=deck[i-1],b=deck[i],t=(u-a[0])/(b[0]-a[0])
  if(v<arch(a[1],b[1],t)||v>arch(a[2],b[2],t))return
  return arch(a[3],b[3],t)
}

export function quatreVentsSurface(x,z,h,level) {
  const dx=x-bx,dz=z-bz
  if(Math.abs(dx)>76||Math.abs(dz)>36)return h
  const u=dx*bc+dz*bs, v=dz*bc-dx*bs
  const y=fourHeight(u,v)
  if(y===undefined||onSpan(u)&&level<y-1.65)return h
  return Math.max(h,y)
}

export function quatreVentsPath(bridge,kind,points){
  if(!bridge||kind!=='footway'||!points?.length)return false
  for(let i=0;i<points.length;i+=2){
    const dx=points[i]*.1-bx,dz=points[i+1]*.1-bz
    if(Math.abs(dx)>38||Math.abs(dz)>17||!onSpan(dx*bc+dz*bs)||
       Math.abs(dz*bc-dx*bs)>1.65)return false
  }
  return true
}

function ring(at,x0,z0,x1,z1) {
  return [[x0,z0],[x1,z0],[x1,z1],[x0,z1]].flatMap(([x,z])=>{
    const [u,,v]=at(x,0,z)
    return [u*10,v*10]
  })
}

export function addFourviereSolids(tile,add) {
  if(tile.key===towerTile){
    add([ring(T,-7.98,-7.98,7.98,7.98)],278.6,tower.stages[0][0])
    for(const i of [-1,1])for(const j of [-1,1])
      add([ring(T,i*6.66-2.55,j*6.66-2.55,i*6.66+2.55,j*6.66+2.55)],278.6,296.5)
  }
  if(tile.key!==walkTile)return
  const [a,b,c,d,l,h]=walk.pier
  add([ring(W,a,b,c,d)],l-.65,h)
  for(let i=1;i<deck.length;i++){
    const A=deck[i-1],B=deck[i]
    if(onSpan((A[0]+B[0])/2))continue
    const poly=[[A[0],A[1]],[B[0],B[1]],[B[0],B[2]],[A[0],A[2]]].flatMap(([x,z])=>{
      const [u,,v]=W(x,0,z)
      return [u*10,v*10]
    })
    add([poly],266,Math.min(A[3],B[3])-.36)
  }
}

const parapets=[]
for(let i=1;i<deck.length;i++)for(const j of [1,2]) {
  const a=deck[i-1],b=deck[i]
  if(a[0]<-44||b[0]>64)continue
  const p=W(...side(a,j)),r=W(...side(b,j))
  const len=Math.hypot(r[0]-p[0],r[2]-p[2])
  parapets.push({p,r,len,dx:(r[0]-p[0])/len,dz:(r[2]-p[2])/len,
    height:1.115,foot:0,radius:.048})
}
const empty=[]
export const quatreVentsRails=tile=>tile?.key===walkTile?parapets:empty
