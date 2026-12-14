import inventory from './map/campus-links.js'
import { studio, localPlan, concrete, chalk, zinc, glass, frame, shadow, gravel } from './campus-kit.js'

// Each envelope is registered by the same generator as the visible roof.
// In particular, do not extrude an entire gallery down to street level.
const steel=0x65727a, pale=0xced3d1, sky=0x93afba

export function campusLinks(tile,batch,far=false) {
  for(const item of inventory[tile.key]??[])draw(item,batch,far)
}

export function addCampusLinkSolids(tile,add) {
  campusLinks(tile,{solid:add,face(){}},true)
}

// Nine sectors cover the largest object (the Grignard walkway spans
// two). Test local coordinates rather than the rotated bounding rectangle.
export function campusLinkOccupied(x,z,margin=0) {
  if(x<2100 || x>4060 || z< -3310 || z> -2310)return false
  const key=Math.floor(x/240)*1000+Math.floor(z/240)
  for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++){
    const list=inventory[key+1000*i+j]
    if(!list)continue
    for(const [,type,X,Z,W,D] of list) {
      if(!margin && (type==='cycles' || type==='upper' || type==='fold'))continue
      const [u,v]=localPlan(x-X/100,z-Z/100)
      const du=Math.max(-u,0,u-W/100), dv=Math.max(-v,0,v-D/100)
      if(du*du+dv*dv>margin*margin)continue
      if(type==='grignard' && u<86-margin && v>2.7+margin)continue
      if(type==='sapinEast' && u<9.8-margin && v>5.3+margin)continue
      return true
    }
  }
  return false
}

function draw([id,type,X,Z,W,D,H,vertices],batch,far) {
  const kit=studio(batch,far,X/100,Z/100)
  const {box,prism,block,solid,wall}=kit
  const w=W/100,d=D/100,h=H/100
  function post(x,z,top,size=.18,colour=steel) {
    const a=size/2
    if(batch.solid) {
      solid([[x-a,z-a],[x-a,z+a],[x+a,z+a],[x+a,z-a]],165,top)
    } else if(far) {
      wall(x-a,z,x+a,z).panel(0,165,size,top,0,colour)
      wall(x,z-a,x,z+a).panel(0,165,size,top,0,colour)
    } else {
      block(x,(165+top)/2,z,size,top-165,size,colour)
      block(x,top-.12,z,size+.15,.24,size+.15,shadow)
    }
  }
  if(type==='grignard')return grignard(kit,post)
  if(type==='bench')return dugout(kit,w,d,h)
  if(type==='cabinet'){
    box(0,0,w,d,165,h,steel,concrete)
    return
  }
  if(type==='steps') {
    // The survey falls by one step every 31 cm outside Archimède.
    const side=wall(0,0,w,0)
    const top=172.32, low=169.43
    for(let i=0;i<17;i++){
      const start=i*w/17,end=start+w/17
      const y=top-(top-low)*i/17
      if(batch.solid)solid([[start,0],[start,d],[end,d],[end,0]],y-.34,y+.64)
      block((start+end)/2,y-.087,d/2,w/17+.01,.185,d,concrete)
    }
    if(far)kit.face(kit.at(0,top,0),kit.at(0,top,d),kit.at(w,low,d),kit.at(w,low,0),concrete)
    for(const z of [.12,d-.12]) {
      side.brace(0,top-.24,w,low-.24,z,.27,.25,shadow)
      side.brace(0,top+.95,w,low+.95,z,.083,.086,steel)
      for(let j=0;j<=5;j++)side.trim(j*w/5,top+.36-(top-low)*j/5,z,.063,1.22,.075,steel)
    }
    return
  }
  if(type==='landing') {
    box(0,0,w,d,165,h,shadow,concrete)
    for(const z of [.09,d-.09]){
      block(w/2,h+.89,z,w,.071,.061,steel)
      for(const x of [.13,w-.13])block(x,h+.44,z,.063,.94,.06,steel)
    }
    return
  }
  if(type==='shelter'){
    const points=[]
    for(let i=0;i<vertices.length;i+=2){
      const x=vertices[i]/100,z=vertices[i+1]/100
      points.push([x,z])
      post(x*.88+w*.06,z*.88+d*.06,h-.12,.13,steel)
    }
    prism(points,h-.16,h,zinc,gravel)
    return
  }
  if(type==='marquee')return marquee(kit,post,w,d)
  if(type==='jacquard')return jacquard(kit,post,w,d,h)
  // Give the low end of the ramp 20 cm to clear the adjoining kerb.
  if(type==='ramp')return ramp(kit,post,w-.2,d)
  if(type==='deck'){
    box(0,0,w,d,h-.57,h,concrete,gravel)
    for(const x of [.33,w-.33])for(const z of [.6,d-.33])post(x,z,h-.47,.54,concrete)
    block(.15,174.72,d/2,.27,1.31,d,concrete)
    block(w/2,174.72,d-.15,w,1.31,.27,concrete)
    block(w-.15,174.72,1.9,.27,1.31,3.8,concrete)
    return
  }
  if(type==='sapinWest' || type==='sapinEast'){
    if(type==='sapinWest'){
      const roof=prism([[0,.35],[0,d],[w,3.38],[w,0]],h-.21,h,steel,0x899988)
      for(let i=0;i<8;i++){
        const x=11.4+i*3.48
        post(x,2.1,h-.14,.13,zinc)
        block(x,h-.25,1.96,.14,.22,3.16,concrete)
      }
      if(!far)roof[1].trim(roof[1].w/2,h-.07,.014,roof[1].w,.12,.08,concrete)
    }else{
      prism([[0,.02],[0,5.25],[9.84,5.25],[10,d],[13.17,d],[13.17,5.1],
        [w,5.1],[w,1.8],[13.17,1.8],[13.17,0],[9.95,0],[9.95,1.85],[3,1.85],[3,.02]],
        h-.22,h,steel,0x899988)
      for(let i=0;i<6;i++) {
        const z=5.96+i*3.84
        post(11.57,z,h-.14,.13,zinc)
        block(11.57,h-.27,z,3.18,.21,.14,concrete)
      }
    }
    return
  }
  if(type==='astree' || type==='rotunda' || type==='iut' || type==='direction'){
    if(type==='iut'){
      prism([[0,0],[0,2.78],[20.33,2.7],[20.33,d],[22.14,d],[22.14,2.65],
        [w,2.65],[w,0]],h-.18,h,zinc,steel)
      for(const x of [3.42,8.15,12.88,17.61,21.42]){
        post(x,1.32,h-.14,.14,0x82735e)
        block(x,h-.23,1.32,.19,.16,2.6,concrete)
      }
    }else if(type==='direction'){
      prism([[0,.04],[.18,4.28],[13.62,4.28],[21.06,4.91],[w,d],[w,0]],
        h-.36,h,concrete,gravel)
      for(let j=0;j<5;j++) {
        const x=2.65+5.05*j, z=3.46+.085*Math.max(0,x-13)
        post(x,z,h-.26,.31,concrete)
        block(x,h-.47,z/2,.38,.28,z+.69,concrete)
      }
      block(2.88,h+.09,2.16,5.62,.26,4.12,0xc1bba8)
    }else{
      box(0,0,w,d,h-.41,h,concrete,gravel)
      const long=w>d
      for(const end of [.65,long?d-.65:w-.65]){
        const n=long?3:2
        for(let i=0;i<n;i++){
          const x=(i+.5)*(long?w:d)/n
          post(long?x:end,long?end:x,h-.32,.23,concrete)
        }
      }
      for(let j=1;j<5;j++){
        if(long)block(w*j/5,h-.47,d/2,.16,.19,d,concrete)
        else block(w/2,h-.47,d*j/5,w,.19,.16,concrete)
      }
    }
    return
  }
  if(type==='glass' || type==='cycles') {
    if(id===39777607) {
      shelter(kit,post,0,2.56,d,h,true)
      shelter(kit,post,4.58,w,d,h,true)
    }else shelter(kit,post,0,w,d,h,type==='cycles')
    return
  }
  if(type==='themis') {
    // Over the doors the wide sun screens stop short of the lower canopy.
    const e=box(0,0,w,1.67,h-.33,h,concrete,zinc)
    box(0,0,w,d,169.68,169.98,shadow,gravel)
    for(const x of [.31,w-.31]){
      post(x,1.34,h-.26,.23,concrete)
      block(x,169.77,1.37,.26,.56,2.72,concrete)
    }
    if(!far) {
      e[0].trim(w/2,h-.04,.08,w+.17,.24,.25,chalk)
      const rear=wall(0,.27,w,.27)
      rear.lights(.11,w-.11,170.16,h-.34,Math.round(w/1.26))
      rear.panel(.11,166.4,w-.11,169.67,.022,frame)
      rear.doors(w/2,167.29,.17,Math.min(w-.74,3.8),2.37)
      for(let j=1;j<w;j+=1.02)rear.trim(j,171.99,.23,.076,3.89,.16,zinc)
    }
    return
  }
  if(type==='bridge'){
    const sides=box(0,0,w,d,173.54,h,concrete,gravel)
    if(!far)for(const edge of [sides[2],sides[1],sides[3]]) {
      for(let j=0;j<3;j++){
        const y=174.21+3.69*j
        edge.lights(.036,edge.w-.036,y,y+2.67,Math.ceil(edge.w/1.49))
        edge.trim(edge.w/2,y-.34,.06,edge.w,.52,.19,zinc)
      }
    }
    return
  }
  const outline=vertices?Array.from({length:vertices.length/2},(_,i)=>
    [vertices[2*i]/100,vertices[2*i+1]/100]):[[0,0],[0,d],[w,d],[w,0]]
  annex(kit,post,id,type,outline,h,w,d)
}

// The first 104 m carry two glazed storeys. From the 17th bay a second,
// lower strip fans out to the east and continues alone as far as Astrée.
function grignard({box,prism,block,wall,far},post) {
  const bays=20,step=104.38/bays
  const front=box(.015,-.09,104.39,2.69,173.37,182.74,0xcac1b2,gravel)[0]
  box(0,0,104.39,2.76,182.74,183.36,0xbdb7a5,zinc)
  prism([[86.86,2.68],[86.86,5.91],[137.59,5.96],[137.59,2.38],[123.9,2.38],
    [123.9,.85],[115.49,.85],[115.49,2.73],[104.37,2.73],[104.37,2.68]],
    173.24,173.65,shadow,gravel)
  for(let i=0;i<=bays;i++) {
    const x=.21+i*(104.38-.42)/bays
    post(x,2.53,173.49,.32,0xc6beb1)
    if(!far) {
      block(x,173.24,1.39,.45,.37,2.77,concrete)
      front.trim(x,178.32,.107,.24,9.85,.29,concrete)
    }
  }
  for(let i=0;i<10;i++)post(88.14+5.23*i,5.24,173.36,.27,concrete)
  if(far)return
  const arcade=wall(0,.14,104.39,.14)
  arcade.panel(0,166,104.39,173.44,0,0xbfb8aa)
  arcade.panel(0,166,104.39,170.49,.018,steel)
  for(let i=0;i<bays;i++) {
    const x=i*step
    if(i===2 || i===10 || i===17) {
      arcade.doors(x+step/2,170.11,.032,3.83,2.77)
      arcade.trim(x+step/2,172.99,.16,4.28,.25,.35,0x437a83)
    }else{
      arcade.lights(x+.14,x+step-.14,170.54,172.89,3)
      arcade.trim(x+step/2,170.53,.022,step-.12,.105,.17,shadow)
    }
    arcade.trim(x+.08,171.34,.04,.18,4.22,.19,concrete)
    for (const y of [174.57,178.69]){
      front.lights(x+.095,x+step-.095,y,y+3.16,3,.037)
      for(let j=0;j<3;j++){
        const left=x+.2+j*(step-.19)/3
        front.panel(left,y+2.03,left+1.47,y+3.11,.079,
          (i+j)%5?0x879597:0x777e81)
        front.trim(left+.735,y+2.03,.095,1.51,.092,.15,pale)
      }
    }
    if(i===10 || i===11)front.trim(x+step/2,178.48,.13,step-.41,.42,.29,zinc)
  }
  for(const [y,rise] of [[173.67,.55],[174.4,.21],[178.21,.63],[182.37,.57],[183.27,.23]])
    front.trim(52.21,y,.11,104.49,rise,.36,concrete)
  for (let j=0;j<10;j++)block(88.14+5.23*j,173.2,4.32,.31,.16,3.24,zinc)
}

// Low sedum roof in the Jacquard courtyard. Make the lightwell out of
// four separate strips so the opening survives both LODs and collisions.
function jacquard({box,block,far},post,w,d,h) {
  const west=box(0,0,2.63,d,173.1,185.02,concrete,gravel)
  const green=0x938e6c, y=h-.44
  box(2.63,0,w,6.54,y,h,zinc,green)
  box(2.63,6.54,4.41,11.38,y,h,zinc,green)
  box(10.21,6.54,w,11.38,y,h,zinc,green)
  box(2.63,11.38,w,d,y,h,zinc,green)
  for(const x of [2.41,10.48,17.52])for(const z of [.48,6.31,11.59,14.61])post(x,z,h-.28,.25,concrete)
  if(far)return
  for(const [x,z,width,depth] of [[4.39,8.94,.18,4.94],[10.23,8.94,.18,4.94],
    [7.31,6.51,5.91,.18],[7.31,11.39,5.91,.18],[10.29,d-.11,15.46,.22]]) {
    block(x,h+.16,z,width,.35,depth,concrete)
  }
  for(let j=0;j<3;j++) {
    const y=174.16+3.67*j
    for(const edge of [west[0],west[3]])edge.lights(.11,edge.w-.11,y,y+2.97,Math.ceil(edge.w/1.49))
  }
  block(1.44,185.58,d/2,1.07,1.18,d-.3,zinc)
}

// The pale field shelter has four fabric bays. Its two longitudinal
// ridges are 1.4 metres above the flared eaves, with a shallower valley.
function marquee({at,face,wall,block,far,solid},post,w,d) {
  const profile=[[0,171.14],[1.2,171.11],[4.62,172.6],[7.03,172.34],
    [9.47,172.6],[d-1.22,171.11],[d,171.14]]
  const rows=far?profile.filter((_,i)=>!(i===1 || i===5)):profile
  const n=far?2:4
  for(let i=0;i<4;i++){
    const start=i*w/4,end=(i+1)*w/4
    const point=(k,j)=>{
      const [z,y]=rows[k],s=j/n
      return at(start+(end-start)*s,y-.45*(2*s-1)**2,z)
    }
    for(let k=0;k<rows.length-1;k++) {
      for(let j=0;j<n;j++)
        face(point(k,j),point(k+1,j),point(k+1,j+1),point(k,j+1),
          (i+k)%2?0xede8d9:0xe1dfd4)
      const [z,y]=rows[k], [u,v]=rows[k+1]
      if(!far){
        wall(start,z,start,u).brace(0,y-.48,u-z,v-.48,0,.11,.14,steel)
        if(i===3)wall(end,z,end,u).brace(0,y-.48,u-z,v-.48,0,.11,.14,steel)
      }
    }
    solid([[start,0],[start,d],[end,d],[end,0]],170.58,172.64)
  }
  for(let i=0;i<5;i++){
    const x=i*w/4
    for(const a of [-1,1]){
      const z=a<0?1.18:d-1.18
      post(x,z,170.69,.13,zinc)
      wall(x,z,x,z-1.62*a).brace(0,169.5,1.62,171.22,0,.11,.12,zinc)
      if(i===0)block(w/2,170.67,z,w,.16,.13,zinc)
    }
  }
}

// Surveyed 17.45% service ramp on the south side of Double Mixte.
function ramp({at,face,solid,wall,far},post,w,d) {
  const high=174.16,low=169.28,depth=.43
  const end=(x,z,dh=0)=>at(x,high+(low-high)*x/w+dh,z)
  face(end(0,0),end(0,d),end(w,d),end(w,0),gravel)
  face(end(w,0),end(w,d),end(w,d,-depth),end(w,0,-depth),concrete)
  if(!far)face(end(0,0,-depth),end(w,0,-depth),end(w,d,-depth),end(0,d,-depth),shadow)
  for(const z of [0,d]){
    const p=wall(0,z,w,z)
    face(end(0,z,-depth),end(w,z,-depth),end(w,z,1.26),end(0,z,1.26),concrete)
    p.brace(0,high+.61,w,low+.61,z===0?.12:-.12,1.26,.27,0xd1c9b8)
    p.brace(0,high+1.28,w,low+1.28,z===0?.12:-.12,.1,.29,zinc)
  }
  for(let j=0;j<14;j++){
    const x=w*j/14, u=w*(j+1)/14
    solid([[x,0],[x,d],[u,d],[u,0]],end(u,0)[1]-depth,end(x,0)[1]+1.31)
  }
  for(const x of [8.74,18.55])for(const z of [.34,d-.34])post(x,z,end(x,0)[1]-.33,.48,concrete)
}
// The silver dugouts sit along the west touchline of the two pitches.
// Faceted rear panels curve up over the seats. The east side stays open.
function dugout({wall,face,at,solid,block,far},w,d,h){
  const path=[[0,h-1.86],[0,h-.84],[.19*w,h-.33],[.48*w,h-.08],[w,h]]
  for(let i=1;i<path.length;i++){
    const [x,y]=path[i-1],[u,v]=path[i]
    face(at(x,y,0),at(x,y,d),at(u,v,d),at(u,v,0),i===1?steel:sky)
    for(const z of [.04,d/2,d-.04]){
      if(x===u)block(x,(y+v)/2,z,.082,v-y,.082,zinc)
      else wall(x,z,u,z).brace(0,y,u-x,v,0,.083,.083,pale)
    }
  }
  solid([[0,0],[0,d],[w,d],[w,0]],165,h)
  if(far)return
  for(const z of [0,d])for(let i=2;i<path.length;i++) {
    const [x,y]=path[i-1],[u,v]=path[i]
    face(at(0,h-1.86,z),at(x,y,z),at(u,v,z),null,0x6a8591)
  }
  block(w/2,h-.07,d/2,.12,.13,d,concrete)
  block(w,h,d/2,.12,.14,d,chalk)
  for(const z of [.16,d/2,d-.16])block(.59,h-1.88,z,.09,1.46,.095,steel)
  for(let i=0;i<7;i++)block(.58,h-1.14,(i+.5)*d/7,.47,.12,d/7-.05,0x456183)
}

// Narrow infill on the dormitories, stair towers, repeated triangular
// returns of the gym and bracketed canopies. Keep the actual plan for
// oblique elevations. A drum would erase the cutouts in the CEI 2 stair.
function annex({prism,block,far},post,id,type,outline,h,w,d) {
  if(type==='awning' || type==='porch' || type==='fold'){
    const roof=Math.max(h,id===170000722?172.94:0)
    const fold=type==='fold', rise=fold?.51:type==='porch'?.34:.24
    const sides=prism(outline,roof-rise,roof,concrete,fold?gravel:zinc)
    if(far)return
    for(const edge of sides){
      edge.trim(edge.w/2,roof-.049,.018,edge.w+.028,.098,.067,pale)
      if(!fold && edge.w>3.01)
        edge.trim(edge.w/2,roof-rise-.06,-.34,edge.w,.14,.12,steel)
    }
    return
  }
  if(type==='stair' || type==='tower' || type==='upper' || type==='spiral'){
    const round=type==='spiral' || type==='tower', balcony=type==='stair'
    // At the residence above the Double Mixte service road, start one
    // storey higher to clear the virtual lane below the cantilever.
    const levels=id===170046170?6:balcony?Math.max(4,Math.round((h-172)/3.03)):type==='upper'?
      Math.max(1,Math.round((h-174)/3.64)):round && h>180?4:1
    const base=round?165:balcony?h-3.03*levels:Math.max(172.9,h-3.67*levels)
    const sides=prism(outline,base,h,balcony?0xaca694:round?steel:concrete,gravel)
    if(far)return
    const low=round?(h>180?169.33:167.83):base
    const step=(h-low)/levels
    for(const edge of sides) {
      if(edge.w<.38)continue
      edge.trim(edge.w/2,h-.055,.02,edge.w+.02,.13,.16,zinc)
      for(let i=0;i<levels;i++) {
        const floor=low+i*step
        if(round){
          edge.panel(.03,floor+.24,edge.w-.03,floor+step-.15,.025,glass)
          edge.trim(edge.w/2,floor+.21,.053,edge.w+.025,.096,.14,zinc)
          edge.trim(.035,floor+step/2,.045,.073,step,.11,pale)
        }else if(balcony && edge.w>1.3) {
          edge.panel(.14,floor+.13,edge.w-.14,floor+step-.2,.015,frame)
          edge.trim(edge.w/2,floor+.1,.061,edge.w+.09,.23,.22,concrete)
          edge.trim(edge.w/2,floor+.68,.09,edge.w-.06,.83,.069,0x82919c)
          edge.trim(edge.w/2,floor+1.16,.09,edge.w-.06,.061,.092,zinc)
          edge.trim(.112,floor+step/2,.095,.135,step,.24,concrete)
        }else if(edge.w>=1.55 && step>1.86) {
          edge.lights(.12,edge.w-.12,floor+.78,floor+step-.3,Math.max(1,Math.round(edge.w/1.53)))
        }
      }
    }
    return
  }
  // Freestanding service huts. A recessed door and external louvres
  // distinguish them from annexes with windows on every face.
  const sides=prism(outline,165,h,0xcbbb9e,gravel)
  if(far)return
  const front=sides.reduce((a,b)=>a.w<b.w?b:a)
  const t=front.w/2
  front.panel(t-.78,h-3.01,t+.78,h-.35,.015,steel)
  for(let i=0;i<6;i++)front.trim(t,h-.47-i*.086,.036,1.26,.051,.067,frame)
  block(w/2,h+.048,d/2,.74,.18,.39,zinc)
}

// Slender steel frame, shallow translucent roof panels. The two parallel
// bicycle shelters by IUT administration leave their middle aisle open.
function shelter({box,block,far},post,l,r,d,h,bikes) {
  const width=r-l
  box(l,0,r,d,h-.135,h,zinc,sky)
  const count=Math.max(1,Math.round(d/4.5))
  for(let j=0;j<=count;j++) {
    const z=.23+j*(d-.46)/count
    for(const x of [l+.18,r-.18])post(x,z,h-.11,.118,steel)
    block((l+r)/2,h-.19,z,width,.14,.14,steel)
  }
  if(far)return
  const cols=Math.ceil(width/1.34),rows=Math.ceil(d/1.31)
  for(let i=0;i<=cols;i++)block(l+i*width/cols,h+.022,d/2,.063,.078,d+.075,chalk)
  for(let j=0;j<=rows;j++)block((l+r)/2,h+.014,j*d/rows,width+.078,.057,.063,pale)
  if(bikes) {
    block(r-.17,h-1.08,d/2,.062,.088,d-.38,zinc)
    for(let i=0;i<count;i++){
      const z=.23+i*(d-.46)/count
      block(r-.17,h-.74,z+.43,.082,.85,.063,steel)
    }
  }
}
