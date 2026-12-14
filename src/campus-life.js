// INSA student spaces by the tramway, and the campus convention centre.
import { studio, arc, concrete, chalk, zinc, glass, frame, shadow, gravel } from './campus-kit.js'

// Two parallel wings with a second rounded volume above the east half of
// the court. Note that the skylight is on the *upper* of the two curves.
export function mde(batch,far) {
  const {box,prism,block}=studio(batch,far,3164.2,-2932.4)
  const n=far?6:14
  const low=prism([[22.29,7.23],[22.29,34.03],[34.45,46.13],
    ...arc(43.86,46.18,9.61,-89,90,n),[53.47,.05],[22.29,.05]],165,174.89,concrete)
  const upper=prism([[22.29,10.03],[22.29,34.03],
    ...arc(32.01,22.03,12,0,180,n)],174.89,177.94,shadow)
  const north=box(3.43,.04,53.42,10,165,178.09,0xb6b1a7)
  const south=box(.08,34.06,34.38,46.02,165,177.98,concrete,gravel)
  box(38.33,2.52,41.28,5.23,178.09,179.58,zinc)
  if(far)return
  for(const [w,slots] of [[north[2],[13.43,19.37,22.29,30.98]],
    [south[0],[5.23,8.52,17.92,21.81,24.99,27.34]],[north[0],[6.71,12.34,17.86]],
    [south[2],[14.27,19.84,25.41,31.01]]]){
    const n=Math.round(w.w/4.08)
    w.lights(.11,w.w-.11,169.29,173.55,2*n)
    for(const x of slots) {
      w.panel(x-.59,174.25,x+.59,176.88,.059,frame)
      w.trim(x+.61,175.49,.12,.075,2.93,.19,zinc)
      w.trim(x,174.25,.12,1.35,.13,.29,shadow)
    }
    for(let i=1;i<n;i++)w.trim(i*w.w/n,175.63,.023,.043,4.54,.067,concrete)
    w.trim(w.w/2,177.94,.04,w.w+.18,.23,.22,zinc)
  }
  north[2].lights(1.09,9.52,174.33,176.88,5,.091)
  north[2].doors(24.57,169.32,.19,4.09,3.35)
  north[2].trim(24.57,173.09,.73,5.78,.24,1.62,shadow)
  north[3].lights(.04,9.84,169.33,172.89,6)
  north[3].lights(.04,9.84,175.01,176.8,6)
  low[0].lights(.14,low[0].w-.14,169.46,174.05,16)
  low[0].doors(14.86,169.36,.18,4.81,3.54)
  low[0].trim(14.86,173.29,.94,8.94,.37,2.01,concrete)
  low[0].trim(14.86,174.17,.12,4.94,1.31,.41,frame)
  low[0].sign('MDE',14.86,174.2,2.6,1.15,.36)
  for(const [x,z] of [[10.31,2.36],[16.77,2.36],[21.03,2.36],[42.28,40.31],[48.17,44.08]]) {
    const y=z>10?175.07:178.27
    block(x,y,z,1.47,.38,1.47,zinc,0,0,'drum')
    block(x,y+.22,z,1.11,.07,1.11,glass,0,0,'drum')
  }
  block(16.34,178.05,35.63,5.27,.26,2.21,zinc,0,0,'drum')
  block(16.34,178.21,35.63,4.93,.18,1.93,glass,0,0,'drum')
  for (const w of low.slice(3,-2)){
    w.lights(.028,w.w-.028,169.52,173.85,Math.ceil(w.w/2.25))
    w.trim(w.w/2,174.53,.39,w.w+.24,.58,1.18,chalk)
  }
  for(const w of upper.slice(2,-1)){
    w.trim(w.w/2,177.92,.025,w.w+.08,.16,.29,zinc)
    w.panel(.31,175.7,w.w-.31,177.37,.031,frame)
  }
  south[0].doors(17.2,169.47,.12,3.8,3.01)
  south[0].trim(17.2,173.25,.16,4.59,1.22,.42,frame)
  south[0].sign('MDE',17.2,173.26,2.46,1.07,.39)
  block(31.03,178.18,21.95,4.86,.66,4.86,zinc,0,0,'drum')
  block(31.03,178.57,21.95,4.37,.15,4.37,glass,0,0,'drum')
  for(const t of [-1,0,1])block(31.03+t,178.68,21.95,.083,.086,3.89,chalk)
}

// The upper refectory spans a recessed ground floor with an exposed stair
// against the south wall. A low curved annexe extends either side of it.
export function galilee(batch,far) {
  const {box,prism,block,wall}=studio(batch,far,3059.8,-2594.9)
  const base=box(17.04,10.64,69.23,44.08,165,174.37,glass)
  const curve=prism([[.03,19.96],[8.06,38.89],[3.79,40.76],[8.49,46.61],[14.65,50.06],
    [25.12,51.83],[30.21,51.27],[36.51,48.73],[43.99,42.71],[43.72,10.72],[30.06,9.82],
    [27.31,1.18],[24.34,.04],[20.16,.04],[9.67,4.02],[13.74,14.4]],165,173.68,shadow)
  const upper=box(3.32,6.77,70.44,45.76,174.02,179.6,0xc0beba,gravel)
  const terrace=prism([[4.13,40.86],[8.49,46.61],[14.65,50.06],[25.12,51.83],
    [30.21,51.27],[36.51,48.73],[43.99,42.71]],173.66,174.96,concrete,gravel)
  const stair=wall(29.13,54.95,39.17,48.35)
  for(let i=0;i<5;i++){
    const x=stair.w*(i+.5)/5
    stair.pier(x,stair.w/5,2.15,168.84,170.43+i*1.1)
  }
  box(54.65,14.72,68.89,23.58,179.6,181.42,zinc)
  for (const x of [3.51,20.11,36.64,52.73,69.94]) {
    for(const z of [7.03,45.35])box(x-.18,z-.18,x+.18,z+.18,168.12,174.07,concrete)
  }
  if(far)return
  for(const w of [upper[1],upper[3]]){
    w.lights(.25,8.35,175.04,178.23,5)
    w.lights(29.76,38.51,175.04,178.23,5)
    w.lights(15.09,21.6,176.2,177.17,4)
    w.trim(w.w/2,179.5,.04,w.w+.13,.29,.26,chalk)
  }
  const s=upper[0],n=upper[2]
  s.lights(.41,66.58,175.47,177.96,32)
  for(let i=0;i<8;i++)s.trim(1.11+i*8.95,176.86,.06,.36,4.91,.37,chalk)
  n.lights(.41,15.77,175,178.46,6)
  n.lights(18.86,34.61,176.56,177.51,7)
  n.lights(37.88,66.32,176.56,177.51,13)
  n.trim(33.81,174.86,.26,6.82,1.31,.54,frame)
  n.sign('GALILÉE',33.81,174.86,5.39,.94,.55)
  base[2].doors(33.41,169.12,.17,4.24,3.46)
  for(const w of curve.slice(3,8)){
    w.trim(w.w/2,173.54,.12,w.w+.17,.52,.33,chalk)
    w.lights(.07,w.w-.07,170.21,172.88,Math.ceil(w.w/2.47))
  }
  for(const w of curve.slice(10,15)){
    w.lights(.09,w.w-.09,169.54,172.67,Math.ceil(w.w/1.82))
    w.trim(w.w/2,173.36,.1,w.w+.14,.51,.34,concrete)
    for(let j=0;j<3;j++)w.trim(w.w/2,170.84+j*.34,.13,w.w,.083,.086,zinc)
  }
  for(const w of terrace.slice(0,-2)){
    w.trim(w.w/2,175.61,0,w.w+.13,.097,.14,zinc)
    for(let i=0;i<4;i++)w.trim(i*w.w/4,175.26,0,.088,.73,.11,frame)
  }
  for(const d of [-1.04,1.04])stair.brace(0,169.61,stair.w,175.26,d,1.21,.22,concrete)
  for(let i=0;i<26;i++)stair.trim(stair.w*(i+.5)/26,169.34+i*.22,0,stair.w/26+.03,.25,1.97,zinc)
  for(const x of [30.59,43.81])for(const z of [13,20,27,34])
    block(x,179.84,z,2.38,.58,2.37,concrete)
}

// Espace Double Mixte. The western glass canopy is a long inclined
// plane. A taller portal interrupts its grid halfway along the façade.
export function doubleMixte(batch,far) {
  const {face,box,block,wall}=studio(batch,far,2976.8,-2570.3)
  const dark=0x5c6e7c,sky=0x50687d
  const body=box(14.62,.08,72.46,81.97,165,184.09,0xb8b3a8,gravel)
  box(.42,8.94,14.69,73.43,166,171.36,frame)
  const a=wall(.42,8.94,.42,73.43),b=wall(14.62,8.94,14.62,73.43)
  face(a.point(0,171.36),a.point(a.w,171.36),b.point(b.w,184.04),b.point(0,184.04),sky)
  for(const t of [0,a.w])face(a.point(t,171.36),b.point(t,171.36),b.point(t,184.04),null,dark)
  const portal=box(.09,37.14,8.96,45.16,166,174.56,glass,frame)[1]
  const central=wall(14.58,41.01,72.58,41.01)
  const ridges=[central,wall(17.94,.05,17.94,81.99),wall(69.09,.05,69.09,81.99),
    wall(36.15,.05,36.15,7.39),wall(54.34,.05,54.34,7.39),
    wall(36.15,74.62,36.15,81.99),wall(54.34,74.62,54.34,81.99)]
  for(const w of ridges){
    for(const d of [-3.23,3.23])face(w.point(0,184.02,d),w.point(w.w,184.02,d),
      w.point(w.w,187.15),w.point(0,187.15),0x90867b)
    for(const t of [0,w.w])face(w.point(t,184.02,-3.23),w.point(t,184.02,3.23),w.point(t,187.15),null,dark)
  }
  for(const z of [20.42,61.57])box(72.46,z-1.5,75.2,z+1.5,166,180.11,shadow)
  if(far)return
  const beam=0xa9bac5
  for(let i=0;i<=14;i++){
    const t=i/14
    block(.42+t*14.2,171.42+t*12.68,41.185,.115,.129,a.w,beam)
  }
  for(let i=0;i<=64;i++){
    const z=8.94+i*a.w/64
    wall(.42,z,14.62,z).brace(0,171.41,14.2,184.09,0,.129,.124,beam)
  }
  portal.lights(.07,7.93,169.24,173.49,7)
  portal.doors(4.01,169.15,.14,4.47,2.94)
  portal.trim(4.01,173.65,.16,8.21,1.61,.51,frame)
  portal.sign('DOUBLE MIXTE',4.01,173.64,7.84,1.1,.43)
  const diamond=wall(11.18,37.83,11.18,44.19)
  for (const end of [0,6.36]) {
    for(const top of [180.26,187.15]){
      diamond.brace(end,183.71,3.18,top,0,.25,.23,beam)
      diamond.brace(end,183.71,3.18,top,-3.38,.25,.23,beam)
    }
    block(12.88,183.71,37.83+end,3.52,.25,.25,beam)
    const brace=wall(.09,end?45.16:37.14,11.18,41.01)
    brace.brace(0,174.52,brace.w,180.26,0,.18,.16,dark)
  }
  block(12.88,187.15,41.01,3.51,.25,.25,beam)
  diamond.trim(3.18,183.76,0,.13,6.84,.12,beam)
  // Triangulated steel frames in front of the upper exhibition halls.
  for(const w of [body[0],body[2]]) {
    for(let i=0;i<4;i++) {
      const x=1.61+18.19*i
      w.trim(x,177.1,.41,3.35,15.82,.91,shadow)
      for (const sign of [-1,1]) {
        w.brace(x,187.16,x+sign*2.83,184.31,1.04,.21,.23,beam)
        w.brace(x+sign*2.83,184.31,x,181.33,1.04,.21,.23,beam)
      }
      for(let j=0;j<4;j++) {
        const y=174.24+2.36*j
        w.brace(x-1.42,y,x+1.42,y+2.41,.94,.12,.17,beam)
        w.brace(x+1.42,y,x-1.42,y+2.41,.94,.12,.17,beam)
      }
      if(i===3)continue
      w.trim(x+9.09,178.13,.14,13.93,7.59,.48,0x899198)
      w.trim(x+9.09,178.13,.41,13.93,.24,.14,zinc)
      w.trim(x+9.09,172.47,.29,14.09,2.44,.64,shadow)
      w.trim(x+9.09,171.28,.41,4.59,4.97,.66,gravel)
      w.panel(x+7.13,169.04,x+11.05,173.47,.76,0x69767e)
      for(let j=0;j<11;j++)w.trim(x+9.09,169.36+.36*j,.78,3.93,.06,.073,shadow)
      w.trim(x+9.09,173.69,.67,5.06,.22,1.12,concrete)
      w.trim(x+9.09,174.01,.71,2.52,.38,.17,frame)
    }
  }
  const east=body[3]
  for(const x of [20.4,61.55]){
    for(const side of [-1,1]){
      east.brace(x+side*1.52,176.05,x+side*15.3,169.5,1.32,.37,2.31,zinc)
      east.brace(x+side*1.52,177.04,x+side*15.3,170.49,2.43,.069,.092,frame)
      for(let i=0;i<13;i++)east.trim(x+side*(1.71+i*1.1),176.47-i*.521,2.42,.087,1.12,.086,frame)
    }
  }
  for(const x of [26.11,37.71,49.58,61.36])for(const z of [14.03,29.24,52.86,67.59])
    block(x,184.41,z,1.34,.73,1.34,shadow,0,0,'drum')
}
