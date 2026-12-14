// The INSA amphitheatres. IGN69 elevations and structural spacing from the
// 2018 CityGML (69266AE26) and the 2023 survey. The low corners on the
// diagonal make the Gaston Berger roof a ruled surface, not a pyramid.
import { studio, concrete, chalk, frame, shadow, zinc, gravel } from './campus-kit.js'

// x, z, height at centre, two slopes, saddle coefficient. Laura Bassi
// (formerly Lespinasse) and Marc Seguin have the opposite entrance layout.
const halls={
  berger:[2988.3,-2742.5,177.29,-.03953,.03942,.03960],
  bassi:[3128.8,-2737.7,178.01,.06451,-.02210,.03971],
  seguin:[3272.1,-2731.5,178.13,.03831,-.04734,.03973]
}
export function saddleHall(batch,far,hall) {
  const [x0,z0,y0,u,v,twist]=halls[hall]
  const {at, face, box, sides, wall, solid} = studio(batch,far,x0,z0)
  // Fit to the central 20.6 m square of laser returns, leaving out the
  // edge beams. A separate lip follows the four straight lines of the eaves.
  const height=(x,z)=>y0+twist*x*z+u*x+v*z-.0006*(x*x+z*z)
  const roof=(x,z,d=0)=>at(x,height(x,z)+d,z)
  const r=11.46, n=far?4:12, step=2*r/n
  for(let i=0;i<n;i++)for(let j=0;j<n;j++) {
    const a=step*i-r,b=step*j-r,x=a+step,z=b+step
    // Alternate the diagonals so the saddle remains smooth near its centre.
    const points=[roof(a,b),roof(a,z),roof(x,z),roof(x,b)]
    if((i<n/2)!==(j<n/2))points.push(points.shift())
    face(...points,0x535664)
    if (!far)face(roof(a,b,-.24),roof(x,b,-.24),roof(x,z,-.24),roof(a,z,-.24),concrete)
  }
  const perimeter=sides(-r,-r,r,r)
  const walls=sides(-10.74,-10.78,10.76,10.74)
  solid([[-10.74,-10.78],[10.76,-10.78],[10.76,10.74],[-10.74,10.74]],166,y0)
  for (let i=0;i<4;i++) {
    const e=perimeter[i], w=walls[i], d=r-10.74
    const ends=[[-r,r],[-r,-r],[r,-r],[r,r]]
    const a=height(...ends[i]),b=height(...ends[(i+3)%4])
    const y=x=>a+(b-a)*x/e.w
    face(e.point(0,a-.64),e.point(e.w,b-.64),e.point(e.w,b+.13),e.point(0,a+.13),chalk)
    // The soffit slopes into the wall. A small overlap prevents light
    // leaking through either high corner as the viewpoint approaches it.
    const top=x=>y(x+d)-.09+(x/e.w-.5)*(a-b)*.06
    face(w.point(0,166),w.point(w.w,166),w.point(w.w,top(w.w)),w.point(0,top(0)),concrete)
    if(far)continue
    e.brace(0,a+.05,e.w,b+.05,0,.19,.3,zinc)
    e.brace(0,a-.43,e.w,b-.43,-.14,.47,.44,chalk)
    for(let j=1;j<12;j++) {
      const t=j*w.w/12
      w.brace(t,169.18,t,top(t)-.44,.005,.026,.032,0xbeb9ac)
    }
    // Small groups of staggered openings are cast into the concrete.
    const holes=(i<2)===(hall==='berger') ? [[1.87,172.88],[3.07,172.88]] :
      [[1.12,172.93],[2.28,172.93],[3.66,172.15],[4.71,172.93],
        [5.92,172.32],[6.02,170.94],[4.83,171.42]]
    for (const [t,datum] of holes) {
      const y=datum+y0-177.29
      const x=i%2?t:w.w-t
      w.trim(x,y,.026,.59,.98,.14,shadow)
      w.panel(x-.21,y-.39,x+.21,y+.37,.101,frame)
      w.trim(x,y-.45,.10,.65,.085,.24,chalk)
    }
  }
  // Projecting service doors and the two external concrete stays.
  const low=y0-8
  const entrance=(w)=>{if(!far)w.doors(w.w/2,low,.061,w.w-.82,2.52)}
  if(hall==='berger'){
    entrance(box(-.71,-12.87,4.29,-10.74,166,172.12,concrete,zinc)[2])
    entrance(box(10.73,-3.9,12.81,.61,166,172.33,concrete,zinc)[3])
  }else{
    entrance(box(-4.13,10.72,.92,12.96,166,low+2.99,concrete,zinc)[0])
    entrance(box(-12.72,-.63,-10.71,4.34,166,low+2.88,concrete,zinc)[1])
    if(hall==='seguin')entrance(box(2.15,-14.31,5.41,-10.71,166,low+2.62,concrete,zinc)[2])
  }
  for(const s of [-1,1]) {
    const foot=hall==='bassi' && s<0 ? 13.72 : 15.48
    const p=wall(10.56*s,-10.56*s,foot*s,-foot*s)
    // Two short segments follow the height of the stay down to its footing.
    const tip=height(10.9*s,-10.9*s)
    p.pier(p.w*.25,p.w/2,.56,(tip+168.84)/2-.39,tip)
    p.pier(p.w*.75,p.w/2,.56,168.21,(tip+168.84)/2+.36)
    p.pier(p.w,.94,1.06,168.02,169.32)
    if(far)continue
    p.brace(0,height(10.9*s,-10.9*s)-.26,p.w,168.84,0,.48,.56,concrete)
    p.brace(0,169.86,p.w*.69,169.92,0,.27,.39,concrete)
    p.trim(p.w,168.67,0,.94,1.3,1.06,shadow)
  }
  if(far)return
  const side=hall==='berger'?0:2
  if(hall!=='seguin')walls[side].doors(7.21,low,.09,1.61,2.21)
  walls[side+1].trim(4.44,low+1,.12,3.45,1.3,.27,shadow)
  for(let i=1;i<12;i++){
    const u=-r+i*step
    for(const [x,z,a,b] of [[u,-r,u,r],[-r,u,r,u]]) {
      const rib=wall(x,z,a,b)
      rib.brace(0,height(x,z)+.045,rib.w,height(a,b)+.045,0,.071,.11,0x696b74)
    }
  }
}

export function rotonde(batch,far) {
  const {at, face, box, block, wall, solid} = studio(batch,far,3145.3,-2894.35)
  const p=(angle,r)=>[-.16+Math.sin(angle)*r,-.15+Math.cos(angle)*r]
  const vertex=(angle,r,h)=>{const [x,z]=p(angle,r);return at(x,h,z)}
  const facet=(a,b,r)=>wall(...p(a,r),...p(b,r))
  const panel=0xbeb9ac
  // The round plan has three independent roof levels: auditorium, the
  // outward-rising fan above it, and a taller stage against the north arc.
  const step=Math.PI/12
  solid(Array.from({length:24},(_,i)=>p((i-.5)*step,21.82)),166,174.11)
  for(let i=0;i<24;i++) {
    const a=(i-.5)*step,b=a+step,w=facet(a,b,21.82)
    w.panel(0,166,w.w,174.11,0,panel)
    face(at(-.16,174.11,-.15),w.point(0,174.11),w.point(w.w,174.11),null,gravel)
    if(far)continue
    const eave=facet(a,b,22.17)
    eave.trim(eave.w/2,173.7,0,eave.w+.12,1.38,.86,concrete)
    eave.trim(eave.w/2,174.38,0,eave.w+.14,.12,.94,zinc)
    w.trim(0,171.06,.032,.24,4.13,.53,shadow)
    w.trim(0,171.23,.316,.172,3.75,.13,chalk)
    w.trim(w.w/2,172.78,.094,w.w,.41,.19,frame)
    if(i===0) {
      w.lights(.16,w.w-.16,169.04,172.71,4,.02)
      w.doors(w.w/2,169.11,.16,3.4,3.01)
    }else{
      for(let j=1;j<8;j++) w.trim(j*w.w/8,171.01,.016,.027,3.1,.049,shadow)
    }
  }
  const n=far?12:36
  for(let i=0;i<n;i++) {
    const span=4*Math.PI/3
    const a=span*(i/n-.5), b=span*((i+1)/n-.5)
    const w=facet(a,b,12.38)
    w.panel(0,174.1,w.w,177.51,0,shadow)
    face(at(-.16,175.41,-.15),w.point(0,177.51),w.point(w.w,177.51),null,i%2?zinc:0x97a2ad)
    if(!far) {
      const spoke=wall(...p(a,.16),...p(a,12.38))
      spoke.brace(0,175.48,spoke.w,177.56,0,.073,.093,0x8493a3)
      w.trim(w.w/2,177.46,0,w.w+.05,.15,.23,concrete)
    }
  }
  for(const s of [-1,1]) {
    const a=s*2*Math.PI/3
    face(vertex(a,0,174.1),vertex(a,12.38,174.1),vertex(a,12.38,177.51),vertex(a,0,175.41),shadow)
  }
  const stage=[[-.16,-3.13]]
  for(let i=0;i<10;i++) {
    const a=Math.PI*(.75+i/20),b=a+Math.PI/20
    const w=facet(a,b,24.38)
    stage.push(p(a,24.38))
    w.panel(0,166,w.w,178.42,0,concrete)
    face(at(-.16,178.42,-3.13),w.point(0,178.42),w.point(w.w,178.42),null,gravel)
    if(!far) {
      w.trim(w.w/2,178.61,.02,w.w+.08,.51,.29,concrete)
      w.trim(w.w/2,175.77,.57,w.w+.24,3.24,1.42,panel)
      w.trim(w.w/2,177.71,.19,w.w+.1,.82,.39,frame)
      w.lights(.06,w.w-.06,169.06,174.11,3)
      w.trim(.05,171.28,.32,.28,5.86,.97,shadow)
    }
  }
  stage.push(p(Math.PI*1.25,24.38))
  solid(stage,166,178.42)
  for(const s of [-1,1]) {
    const a=Math.PI+s*Math.PI/4
    const end=wall(-.16,-3.13,...p(a,24.38))
    end.panel(0,166,end.w,178.42,0,concrete)
    const door=wall(17.68*s,-13.18,20.33*s,-15.72)
    door.pier(door.w/2,door.w,3.26,168.28,173.04)
    door.trim(door.w/2,170.66,0,door.w,4.75,3.26,frame)
    door.trim(door.w/2,173.12,0,door.w+.16,.23,3.36,zinc)
  }
  const sign=wall(4.02,-25.94,-4.32,-25.94)
  sign.trim(4.17,175.68,-.08,8.29,1.92,.38,chalk)
  sign.sign('LA ROTONDE',4.17,175.68,6.99,1.18,.127,frame)
  box(-4.37,-7.35,3.29,-2.81,174.11,176.86,shadow,gravel)
  if(far) {
    box(-12.4,-15.27,-8.16,-11.01,178.42,179.81,zinc)
    return
  }
  // Rows of roof lights on the outer ring. The rear sector is occupied by
  // the raised theatre and its ventilation plant.
  for (const [r,degrees] of [[14.99,[-114,-102,-82,-70,24,39,68,82,96,116]],
    [18.2,[-103,-84,-66,22,37]]]) {
    for(const d of degrees) {
      const a=d*Math.PI/180, [x,z]=p(a,r)
      block(x,174.24,z,1.79,.24,1.67,zinc,-a)
      block(x,174.42,z,1.62,.14,1.51,chalk,-a)
    }
  }
  block(-10.28,179.1,-13.14,4.82,1.42,2.07,zinc,.75)
  for(const x of [-3.28,3.28])block(x,178.78,-16.3,1.56,.74,1.56,shadow,0,0,'drum')
  for(const z of [-19.88,-10.66])block(-2.01,178.74,z,16.72,.69,.58,zinc)
  block(5.9,178.74,-13.8,.72,.69,12.61,zinc)
}
