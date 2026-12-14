// Campus LyonTech La Doua. The I-Factory site is an open construction site
// in the 2023 survey. The exposed frame, upper storey and setbacks follow
// Z Architecture's 2025 elevations and the 24 m concrete uprights (Vicat).
import * as T from 'three'
import { texture } from './graphics.js'
import { studio, concrete, chalk, zinc, glass, frame, gravel } from './campus-kit.js'

function iFactory(batch, far) {
  const { box, block, sides } = studio(batch,far,3141.7,-2627.1)
  const metal = 0x38434d, timber = 0xab784b
  const slabs = [168.76,174.78,178.79,182.8,186.81]
  const walls=box(2.07,.62,56.31,28.63,165,186.94,glass,zinc)
  const perimeter=sides(.36,.34,58,30.29)
  box(0,.02,58.3,30.61,186.73,187.04,metal,0xcac1ae)
  const crown=box(18.5,.65,53.74,28.55,187.04,191.84,metal,0x959b9c)
  if (far) {
    for (const w of perimeter) {
      const n = w.w>40 ? 13 : 7
      for(let i=0;i<n;i++) {
        const d=w.w/n, x=d*i
        w.pier(x,.57,.585,166.165,192.995)
        w.panel(x,167,x+.59,192.93,.26,concrete)
        batch.face(w.point(x,170.12,.29),w.point(x+.56,170.12,.29),
          w.point(x+d+.56,190.45,.29),w.point(x+d,190.45,.29),concrete)
      }
    }
    return
  }
  block(39.3,192.18,13.4,6.6,.75,2.1,concrete)
  block(34.5,192.02,13.4,3.8,.47,.97,zinc)
  for(const w of [crown[0],crown[2]]) {
    w.lights(.41,w.w-.41,187.15,191.52,32,.02,frame)
    w.trim(w.w/2,189.84,.086,w.w,.09,.12,metal)
  }
  for(const w of [crown[1],crown[3]]) {
    w.lights(3,w.w-3,187.16,190.38,14)
    for (let i=0;i<5;i++) w.trim(3+i*5.45,188.66,.08,.19,3.26,.17,timber)
  }
  for(let i=0;i<4;i++) {
    const w=perimeter[i], wall=walls[i], n=i%2 ? 7 : 13
    const step=w.w/n
    // Each asymmetric Y ends at the next upright. The corners are shared
    // by the adjacent faces, giving 2*(13+7) = 40 columns and 40 braces.
    for(let j=0;j<n;j++) {
      const x=j*step
      w.trim(x,179.58,0,.54,26.83,.56,chalk)
      w.brace(x,170.36,x+step,190.03,0,.462,.548,0xece7de)
      w.trim(x,169.15,0,.57,.6,.585,0xd1cdc4)
    }
    for(let level=0;level<4;level++) {
      const y=slabs[level], top=slabs[level+1]
      const count=3*n
      wall.lights(.07,wall.w-.07,y+.13,top-.26,count,.02,metal)
      for(let j=1;j<count;j++) {
        const u=j*wall.w/count
        wall.trim(u,(y+top)/2,.098,j%3===0?.12:.062,top-y,.18,j%3===0 ? timber : metal)
      }
      wall.trim(wall.w/2,top-.48,.08,wall.w,.71,.18,metal)
      const depth=i===2?.51:2.08
      w.trim(w.w/2,top-.138,-depth/2,w.w,.219,depth,level===3?metal:0x92745c)
      w.trim(w.w/2,top-.06,-.07,w.w,.15,.19,zinc)
      if(i!==2 || level===3) {
        w.trim(w.w/2,top+1.06,-.07,w.w,.063,.065,metal)
        w.trim(w.w/2,top+.51,-.07,w.w,.043,.055,metal)
        for(let j=0;j<2*n;j++)w.trim(j*step/2,top+.48,-.075,.046,1.08,.055,metal)
      }
    }
  }
  // Facing the tram tracks on avenue Jean Capelle.
  walls[2].sign('I-FACTORY',26.97,171.76,39.89,4.87,.235,0xf6f1e7)
  const entry=walls[1]
  entry.trim(14,173.33,1.09,7.44,.32,2.24,metal)
  entry.lights(10.3,17.69,168.4,173.16,4,.26)
  entry.doors(14,169.19,.3,4.04,3.24)
  // Seating and planters on the open west end of the roof terrace.
  for(const z of [6.45,14.4,22.35]) for(const x of [14.05,6.04]) {
    block(x,187.37,z,1.34,.69,.66,0xa65838)
    block(x,187.77,z,2.45,.14,1.4,0xc48e65)
    for(const side of [-1,1])block(x,187.27,z+side*1.12,2.42,.46,.49,timber)
  }
}

// The 2022 Irène Joliot-Curie laboratory is wrapped in narrow upright fins.
// The density of the white blades changes over a staggered hexagonal motif.
// A perforated screen on a second plane preserves the dark reveal behind
// the fins without modelling every strip as a separate prism.
let lattice
function screen() {
  const map = texture(512, 512, c => {
    c.fillStyle = '#fff'
    for (let x=0;x<512;x+=32)c.fillRect(x,0,14,512)
    c.strokeStyle = '#fff'
    c.lineWidth = 9
    c.lineJoin = 'round'
    for(let j=-1;j<3;j++)for(let i=-1;i<4;i++) {
      const x=i*256+(j%2)*128, y=j*256
      c.beginPath()
      for(const [u,v] of [[-128,-85],[0,-171],[128,-85],[128,85],[0,171],[-128,85],[-128,-85]])
        c.lineTo(x+u,y+v)
      c.stroke()
    }
  })
  map.wrapS=map.wrapT=T.RepeatWrapping
  return new T.MeshLambertMaterial({ map, vertexColors:true, alphaTest:.445, side:T.DoubleSide })
}

function inl(batch,far) {
  const { box, block } = studio(batch,far,2669.3,-2838.4)
  const base=box(.16,.05,23.7,85.11,165,173.58,concrete)
  const walls=box(1.47,-.25,25.39,85.02,173.38,189.07,far?0x9ca7a9:glass,gravel)
  box(9.12,8.52,18.05,70.54,189.07,191.48,0xb6b8b6,zinc)
  box(23.69,31.72,33.32,82.64,165,173.86,0x735447,0xb9b6b0)
  if (far) return
  for (const [j,w] of walls.entries()) {
    const count=Math.round(w.w/1.49)
    for(let i=0;i<4;i++){
      const level=173.58+i*3.822
      w.lights(.05,w.w-.05,level,level+3.45,count,.02)
      w.trim(w.w/2,level+.36,.055,w.w,.72,.15,0x78838b)
    }
    const repeat=Math.round(w.w/4.08)
    w.panel(0,173.74,w.w,189.17,.23,0xf6f4f0,lattice??=screen(),repeat,4)
    const n=repeat*4
    for(let i=0;i<=n;i++) {
      w.trim(i*w.w/n,181.44,.195,.065,15.46,.13,concrete)
    }
    w.trim(w.w/2,173.51,.072,w.w,.31,.44,chalk)
    w.trim(w.w/2,189.09,.075,w.w,.17,.44,zinc)
    const g=base[j]
    if (j===0||j===1) {
      const start = j===1 ? 31.7 : .89
      const n = Math.round((g.w-start)/1.28)
      for(let i=0;i<n;i++) {
        const x=start+(g.w-start)*(i+.5)/n
        g.panel(x-.32,169.28,x+.32,172.88,.036,0x394b59)
        g.trim(x-.32,171.08,.061,.072,3.68,.112,0xa4a4a2)
      }
    }
    if (j!==0) {
      const end=j===1 ? 31.55 : j===3 ? 10.1 : g.w
      g.lights(.12,end,168.71,172.93,Math.ceil(end/2.26))
      for(let i=1.27;i<end;i+=6.38)g.trim(i,171.08,.13,.33,5.03,.32,concrete)
    }
  }
  base[1].doors(17.25,168.7,.14,3.42,3.02)
  base[1].trim(17.25,172.29,.27,9.11,1.17,.23,frame)
  base[1].sign('IRÈNE JOLIOT-CURIE',17.25,172.29,8.6,.83,.4)
  base[1].trim(17.25,173.03,.31,9.21,.17,.74,zinc)
  for(let i=0;i<10;i++)for(const z of [79.7,81.01]) {
    block(11.55+i*1.29,189.21,z,1.23,.38,1.23,chalk)
    block(11.55+i*1.29,189.49,z,.96,.216,.96,frame,0,0,'drum')
  }
}

export { inl, iFactory }
