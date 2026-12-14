// The southern approaches to Lyon 1. Rounded curtain walls and planted
// courtyards are visible from avenue Gaston Berger and boulevard du Onze.
import { studio, arc, concrete, chalk, zinc, glass, frame, shadow, gravel } from './campus-kit.js'

export function atrium(batch,far){
  const {prism,box,block}=studio(batch,far,2473,-2411.5)
  const outline=[[0,18.55],[37.81,35.65],[38.42,6.01],[28.03,1.58],
    [23.68,.17],[18.17,.23],[14.67,.88],[10.49,3.04],[6.55,6.46],[3.58,10.81]]
  const g=prism(outline,165,181.85,0x909597,gravel)
  box(25.15,7.44,28.22,21.7,181.85,182.74,zinc)
  if(far)return
  for(const [j,w] of g.entries()){
    const n=Math.max(2,Math.round(w.w/2.48))
    for(let i=0;i<3;i++){
      const y=171.93+3.26*i
      w.lights(.023,w.w-.023,y,y+3.05,n*2)
      for(let k=0;k<n;k++)w.trim((k+.25)*w.w/n,y+1.54,.097,w.w/n*.43,3.12,.19,shadow)
    }
    if(j!==1)w.lights(.08,w.w-.08,168.16,171.77,n)
    w.trim(w.w/2,181.69,.062,w.w+.09,.26,.38,concrete)
  }
  for(let i=1;i<4;i++)g[1].trim(i*7.2,175.13,.14,2.4,13.43,.44,concrete)
  g[0].doors(18.5,168.7,.17,3.8,2.51)
  g[0].trim(18.5,171.53,.14,6.94,.76,.32,frame)
  g[0].sign('ATRIUM',18.5,171.53,4.87,.71,.326)
  for(const [x,z] of [[21.62,9.25],[18.46,12],[24.46,12],[21.5,14.4]])
    block(x,182,z,2.11,.38,2.15,chalk)
}

export function condorcet(batch,far){
  const {at, face, box, prism, block, wall}=studio(batch,far,2608.4,-2388.5)
  const outline=[[0,2.02],[3.71,3.81],[2,7.79],[39.24,23.5],[39.05,.14],[4.28,.14],[4.28,2.03]]
  const sides=prism(outline,165,175.66,0x908e87)
  box(8.63,5.83,27.67,9.24,175.66,176.88,shadow,gravel)
  box(30.42,9.52,37.83,12.41,175.66,178.94,zinc)
  const a=at(9.42,176.9,9.35),b=at(29.54,176.91,9.35),c=at(25.77,176.42,17.74)
  face(a,c,b,null,glass)
  if(far)return
  for(let i=0;i<20;i++) {
    const t=i/20
    const rib=wall(9.42+t*20.12,9.35,25.77,17.74)
    rib.brace(0,176.95,rib.w,176.45,0,.063,.078,zinc)
  }
  block(16,177.05,6.02,16.38,.26,.23,concrete)
  for (const w of [sides[2],sides[3],sides[4]]){
    for (const y of [169.71,172.27,174.77])w.trim(w.w/2,y,.04,w.w,.083,.15,frame)
    for(let x=2;x<w.w;x+=4)w.trim(x,172.37,.04,.055,6.24,.15,concrete)
  }
  sides[3].lights(2.22,8.52,170.23,171.88,4,.119)
  sides[2].lights(16.08,34.65,173.08,174.59,12,.119)
  const entrance=sides[4]
  entrance.lights(15,26,168.94,174.05,8,.13)
  entrance.doors(20,168.78,.23,3.72)
  entrance.sign('CONDORCET',20,173.21,6.74,1.04,.21)
}

// Capsule plan of Quai 43. The ribbon of glass tips out to meet the
// overhanging metal edge of the roof. Both ends are open below the offices.
export function quai43(batch,far){
  const {box,prism,face,block,wall}=studio(batch,far,2924.9,-2557.3)
  const loop=r=>[...arc(7.11,127.25,r,-90,90,far?5:12),...arc(7.11,7.13,r,90,270,far?5:12)]
  const low=box(.64,7.18,13.57,127.18,165,174.42,glass)
  const sides=prism(loop(7.21),173.88,178.68,0xaaa79f)
  const rim=prism(loop(9.71),181.66,182.11,chalk,gravel)
  const small=loop(7.21), big=loop(9.71)
  for(let i=0;i<small.length;i++) {
    const j=(i+1)%small.length
    const w=wall(...small[i],...small[j]), r=wall(...big[i],...big[j])
    face(w.point(0,178.63),w.point(w.w,178.63),r.point(r.w,181.71),r.point(0,181.71),glass)
    if (far)continue
    const n=Math.ceil(w.w/3.15)
    for(let k=0;k<n;k++) {
      const t=k/n, s=t+.54/n
      const a=w.point(w.w*t,178.6,.035), b=w.point(w.w*s,178.6,.035)
      const c=r.point(r.w*s,181.71,.035),d=r.point(r.w*t,181.71,.035)
      face(a,b,c,d,shadow)
    }
    rim[i].trim(r.w/2,181.97,.031,r.w+.055,.087,.12,zinc)
    const g=sides[i]
    if(g.w<20)continue
    g.trim(g.w/2,174.42,.045,g.w,.46,.21,concrete)
    for(let x=6.01;x<g.w-6;x+=3.07){
      const h=x>=46&&x<56?3.5:1.75
      g.panel(x-1.11,178.03-h,x+1.11,178.03,.024,glass)
      g.trim(x+1.55,176.17,.021,.051,4.37,.085,concrete)
    }
    for(const y of [175.22,177.32,178.53])g.trim(g.w/2,y,.054,g.w,.074,.11,shadow)
  }
  if(far)return
  for(const w of [low[1],low[3]]) {
    w.lights(.12,w.w-.12,169,173.81,66)
    for(let j=0;j<20;j++)w.trim(j*6,171.45,.19,.39,5.25,.67,frame)
    w.doors(62.87,169.23,.09,4,3.12)
    w.trim(62.87,173.01,.22,10.38,1.25,.42,frame)
    w.sign('QUAI 43',62.87,173.03,7.72,1.24,.44)
  }
  for(const w of [low[0],low[2]]){
    for(const t of [3.2,9.7]) {
      w.trim(t,171,.72,.72,5.93,1.44,shadow)
      w.corbel(t,171.89,174.06,5.92,.58,.67,concrete)
    }
  }
  for(const z of [14.2,44.9,119.7])block(7.16,182.3,z,5.07,.54,2.62,zinc)
}

export function mendel(batch,far){
  const {box, wall, block, face, at, prism}=studio(batch,far,2821.2,-2580.9)
  // The tall laboratory spans the rue Dubois wing and the northern half
  // of the Déambulatoire. The lower block to its east has an open patio.
  const large=box(18.61,-28.94,35.25,41.1,165,193.63,concrete,gravel)
  const south=box(18.67,41.1,35.31,88.18,165,182.08,concrete,gravel)
  const patio=prism([[35.25,-2],[35.25,10],[50.12,10],[50.12,28.66],[35.25,28.66],
    [35.25,36.56],[53.59,36.56],[53.59,26.99],[67.84,26.99],[67.84,4.05],[55.2,4.05],[55.2,-2]],
    165,173.67,shadow,gravel)
  box(35.24,10.01,50.12,28.66,165,170.27,shadow,0xb7af9c)
  box(.14,0,18.68,92.01,165,174.9,shadow)
  box(18.67,88.04,53.79,92.01,172.08,173.56,concrete)
  box(21.54,-28.76,33.48,-1.7,193.63,196.86,concrete,zinc)
  box(23.23,-27.31,28.26,-23.46,196.86,199.33,concrete,zinc)
  box(22.65,3.06,33.21,32.19,193.63,196.71,zinc,shadow)
  for(let i=0;i<5;i++){
    const z=3.47+17.39*i
    face(at(-2.39,176.62,z),at(-2.39,176.62,z+14.76),
      at(18.62,175.1,z+14.76),at(18.62,175.1,z),0x86685d)
    const west=wall(-2.39,z,-2.39,z+14.76)
    for (const t of [.18,14.58]){
      west.pier(t,.32,.31,167,176.53)
      west.trim(t,171.76,0,.32,9.54,.31,concrete)
    }
    if(!far) {
      west.trim(7.38,176.53,0,14.79,.32,.28,concrete)
      west.lights(.18,14.58,174.78,176.37,16,-2.59)
      for(const end of [0,14.76])west.corbel(end,176.54,175.08,-21.03,.24,.31,concrete)
    }
  }
  if(far)return
  for(const w of [large[1],large[3],south[1],south[3]]) {
    const n=Math.round(w.w/1.76)
    const levels=w.w>60?5:3
    const y0=levels===5?173.7:173.25
    const rise=(levels===5?193.1:181.76)-y0
    w.lights(.04,w.w-.04,169.11,y0-.45,n)
    for(let j=0;j<levels;j++) {
      const y=y0+rise*j/levels
      w.lights(.03,w.w-.03,y,y+rise/levels-.48,n)
      w.trim(w.w/2,y+.46,.071,w.w,.87,.15,shadow)
    }
    for(let i=0;i<n;i++)w.trim(i*w.w/n,y0+rise/2,.095,.141,rise,.23,0xa9a89f)
  }
  for(const [w,n] of [[large[0],5],[large[2],5],[south[0],3]]) {
    const y0=n===5?173.8:171.27, rise=n===5?3.85:3.49
    w.trim(w.w/2,y0+n*rise/2,.08,3.64,n*rise,.18,zinc)
    for(let i=0;i<n;i++)w.lights(7.19,9.49,y0+.62+i*rise,y0+2.86+i*rise,2,.19)
  }
  for(let i=0;i<12;i++) {
    const z=-20.42+i*4.44
    block(21.47,195.46,z,1.56,3.75,3.61,i%2?shadow:zinc)
    block(32.76,197.08,z,2.15,.88,3.06,concrete)
    block(32.76,197.65,z,1.78,.39,1.78,frame,0,0,'drum')
  }
  for(const x of [24.29,27.23,30.16])block(x,197.21,4.33,.72,.84,53.42,zinc)
  const southEnd=wall(.1,92,18.61,92)
  southEnd.lights(.06,18.43,168.49,174.21,28)
  southEnd.doors(9.29,169,.14,3.87)
  southEnd.sign('DÉAMBULATOIRE',9.29,173.04,9.34,.82,.16)
  for (const w of patio) {
    if(w.w>5)w.lights(.12,w.w-.12,169.55,173.14,Math.round(w.w/1.72))
    w.trim(w.w/2,173.53,.11,w.w+.1,.33,.23,chalk)
  }
}
