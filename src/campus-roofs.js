// The open solar canopy, twin stacks, and folded roof of Jean Capelle.
import { studio, localPlan, arc, concrete, chalk, zinc, glass, frame, shadow, gravel } from './campus-kit.js'

const canopyX=2991, canopyZ=-2636
const canopyPlan=[-17.66,-14.67,17.69,13.55]

// Unlike the other buildings the open hall has no footprint at ground
// level. Keep scenery out of its roof without blocking the passage below.
export function campusOccupied(x,z,margin=0){
  if(Math.abs(x-canopyX)>24+margin || Math.abs(z-canopyZ)>24+margin)return false
  const [u,v]=localPlan(x-canopyX,z-canopyZ)
  const [left,top,right,bottom]=canopyPlan
  const du=Math.max(left-u,0,u-right), dv=Math.max(top-v,0,v-bottom)
  return du*du+dv*dv<=margin*margin
}

export function canopy(batch,far){
  const {box,block}=studio(batch,far,canopyX,canopyZ)
  // The mapped object is a roof. Only the columns reach the car, even
  // though the 2018 CityGML runs all four eaves straight to the ground.
  box(...canopyPlan,177.04,177.59,concrete,0xb6b9b8)
  function column(x,z) {
    box(x-.17,z-.17,x+.17,z+.17,166,177.16,shadow)
    if(!far)block(x,169.51,z,.53,1.42,.53,concrete)
  }
  // The posts lie at the module boundaries along the perimeter. The
  // central strip below the translucent roof is a through passage.
  for(const z of [-14.42,13.3])for(let i=0;i<4;i++)column(-10.52+7.04*i,z)
  for(const x of [-17.43,17.46])for(let i=0;i<3;i++)column(x,-7.615+7.05*i)
  if(far)return
  // Twenty modules. The pale translucent sections separate the banks
  // of photovoltaic cells, as surveyed from above.
  const clear=[2,3,7,10,11,13,16,17]
  for(let i=0;i<5;i++){
    const x=-14.04+i*7.04
    if(i>0)block(x-3.52,176.86,-.56,.26,.61,28.28,zinc)
    for(let j=0;j<4;j++){
      const z=-11.14+j*7.05
      const skylight=clear.includes(5*j+i)
      block(x,177.67,z,6.91,.15,6.92,skylight?0xc2c5bd:0x394857)
      for(let k=1;k<7;k++){
        if(!skylight)block(x+k-3.5,177.765,z,.045,.04,6.86,zinc)
        block(x,177.77,z+k-3.5,6.89,.048,.045,skylight?chalk:zinc)
      }
    }
  }
  for(let j=0;j<3;j++)block(0,176.68,-7.615+7.05*j,35.35,.72,.28,frame)
}

export function chaufferie(batch,far){
  const {box,block,prism,at,face}=studio(batch,far,3244.8,-2675.8)
  const ivory=0xd6d0bc, coal=0x46525b, red=0x925044
  const turbine=box(42.25,.04,68.58,24.49,165,194.65,coal,gravel)
  const low=box(2.24,10.93,42.25,26.86,165,181.85,ivory)
  box(32,.1,42.25,10.93,165,173.37,zinc)
  const shed=box(2.24,26.86,63.44,38.09,165,184.79,ivory,0xe3dece)
  // The metal roof steps down in two pitches to meet the low shed.
  const ramp=[[44.86,24.49,193.29],[49.61,24.49,193.29],[49.61,30.03,193.29],
    [44.86,30.03,193.29]]
  const slope=[[49.61,24.49,191.78],[57.38,24.49,187.31],[57.38,35.07,187.31],
    [55.11,35.07,188.62],[49.61,30.03,191.78]]
  for(const pts of [ramp,slope]) {
    const edge=(i,lower=false)=>{
      const [x,z,y]=pts[i%pts.length]
      return at(x,lower?184.79:y,z)
    }
    for(let i=0;i<pts.length;i++){
      face(edge(i,true),edge(i+1,true),edge(i+1),edge(i),coal)
      if(i>0 && i<pts.length-1)face(edge(0),edge(i),edge(i+1),null,red)
    }
  }
  box(57.38,24.49,63.45,35.07,184.79,187.31,coal,red)
  box(32,10.93,42.25,17.71,181.85,184.51,coal,red)
  box(19.02,26.86,22.17,37.73,184.79,187.74,zinc,ivory)
  for(const z of [7.71,16.04]) {
    const sides=prism(arc(69.95,z,1.06,0,360,far?6:12).slice(0,-1),166,206.09,zinc,frame)
    if(!far)for(const y of [187,192.05,197.12,202.19,205.83])
      for(const w of sides)w.trim(w.w/2,y,.052,w.w+.063,.135,.17,shadow)
  }
  prism(arc(40.03,14.1,1.44,0,360,far?6:12).slice(0,-1),181.85,198.94,0x89979b,coal)
  if(far)return
  // Rows of four-sided glazed roof monitors on the western wing.
  for(let i=0;i<7;i++)for(let j=0;j<3;j++){
    if(i>4 && j<2)continue
    const x=5.03+5.23*i,z=13.58+5.23*j
    const corners=[[-2.58,-2.58],[-2.58,2.58],[2.58,2.58],[2.58,-2.58]]
    for(let k=0;k<4;k++){
      const p=corners[k],q=corners[(k+1)%4]
      face(at(x+p[0],181.86,z+p[1]),at(x+q[0],181.86,z+q[1]),
        at(x,184.65,z),null,k%2?glass:concrete)
    }
  }
  for (const w of turbine) {
    const n=Math.round(w.w/5.23)
    w.lights(.11,w.w-.11,171.08,191.49,n*3,.02,coal)
    for(let i=0;i<=n;i++)w.trim(i*w.w/n,181.91,.4,1.08,25.89,1.52,0x827d72)
    w.trim(w.w/2,192.99,.186,w.w+.23,2.71,.59,0x989389)
    for(let i=1;i<7;i++)w.trim(w.w/2,171+i*2.85,.074,w.w,.083,.16,coal)
  }
  for(const w of [low[1],low[2],shed[0],shed[1]]){
    w.panel(.13,169,w.w-.13,173.41,.016,coal)
    const n=Math.max(2,Math.round(w.w/11))
    for(let i=0;i<=n;i++)w.trim(i*w.w/n,174.59,.18,.51,12,.51,shadow)
    for(let x=1;x<w.w;x+=1.09)w.trim(x,177.52,.013,.047,8.05,.057,0xaba99e)
  }
  block(34.84,183,20.33,10.72,2.38,2.66,zinc)
  for(const x of [11.91,23.03,34.15,45.27]) {
    block(x,185.44,38.67,1.97,2.68,3.87,ivory)
    block(x,186.88,38.67,2.09,.24,3.94,shadow)
    block(x,180.09,39.46,1.91,8.52,2.15,concrete)
  }
  for(const z of [7.71,16.04]) {
    for(const y of [187,192.05,197.12,202.19]){
      block(68.87,y,z,3.14,.32,2.29,coal)
      if(y<194.65)continue
      block(67.72,y-2.54,z,.22,5.32,.22,zinc)
      block(68.61,y-2.54,z,5.41,.22,.21,zinc,0,1.23)
    }
  }
}

export function capelle(batch,far){
  const {box,face,at,wall}=studio(batch,far,3677.9,-2855.5)
  const ivory=0xdecda9
  const lobby=box(-14.59,-19.09,14.24,16.91,165,173.51,concrete,gravel)
  // The measured 20.33 m south face includes the outer tips of the relief.
  const relief=box(-10.74,16.9,10.49,19.6,165,176.02,shadow,gravel)[0]
  box(-4.52,-19.08,4.14,-17.35,173.51,178.97,ivory,gravel)
  // Inward bends at the sides and raised corners, sampled on the two
  // eaves and on the central valley of the red concrete shell.
  const stations=[[-17.42,14.05,183.27,181.47],[-9,12.95,181.97,181.04],
    [1.71,12.05,180.19,180.56],[8.46,12.94,180.38,180.29],[15.6,13.98,181.65,180.09]]
  for (const sign of [-1,1]){
    const point=(k,i)=> {
      const [z,w,h,c]=stations[k],v=i/4
      return at(sign*v*w,c+(h-c)*Math.pow(v,1.37),z)
    }
    for(let k=0;k<4;k++) {
      for(let i=0;i<4;i++)face(point(k,i),point(k+1,i),point(k+1,i+1),point(k,i+1),
        i%2?0x975e53:0x996357)
      const [z,w,h]=stations[k],[v,b,y]=stations[k+1]
      face(at(sign*w,173.48,z),at(sign*b,173.48,v),point(k+1,4),point(k,4),ivory)
      const edge=wall(sign*w,z,sign*b,v)
      edge.brace(0,h,edge.w,y,0,.33,.32,concrete)
    }
    for(const k of [0,4]) {
      const [z,w]=stations[k]
      const end=wall(0,z,sign*w,z)
      for(let j=0;j<4;j++) {
        const x=w*j/4,u=w*(j+1)/4,a=point(k,j),b=point(k,j+1)
        face(end.point(x,173.51),end.point(u,173.51),b,a,ivory)
        end.brace(x,a[1],u,b[1],0,.46,.43,concrete)
      }
    }
  }
  if(far)return
  for(const w of lobby){
    w.lights(.12,w.w-.12,169.81,173.05,Math.floor(w.w/1.94))
    for(let j=0;j<w.w;j+=6.93)w.trim(j,171.38,.13,.36,4.2,.34,concrete)
  }
  lobby[2].doors(7.84,169.78,.18,4.51,2.97)
  lobby[2].trim(7.84,173.36,.63,8.2,.28,1.58,zinc)
  // South wall, between the deep side reveals. Alternate angular folds
  // and recessed joints to catch the light even from the tramway.
  const folds=[0,.94,2.48,3.26,4.98,5.57,6.63,7.89,8.74,9.42,11.29,14.07,15.46,17.79,18.43,20.19,21.23]
  for(let j=0;j<folds.length-1;j++){
    const t=folds[j],end=folds[j+1],x=t+(end-t)*.39
    const y=172.89+Math.sin(j*.68)*.83
    const a=relief.point(t+.018,169.46,.11),b=relief.point(end-.018,169.46,.11)
    const c=relief.point(end-.018,175.79,.11),d=relief.point(t+.018,175.79,.11)
    const m=relief.point(x,y,j%3===0?.73:.45)
    face(a,b,m,null,0x948a79)
    face(b,c,m,null,0xb5ab97)
    face(c,d,m,null,0xd7cbb2)
    face(d,a,m,null,0xc0b297)
    if(j%2===0)relief.brace(t,169.83,x,175.58,.31,.16,.51,0xbeb39b)
  }
  relief.trim(10.61,175.91,.21,21.43,.22,.52,concrete)
}
