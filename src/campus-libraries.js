// Bibliothèque universitaire Sciences (20 avenue Gaston Berger). Roof and
// stair outline from 69266AC4, profiles and blade counts from the 2023 scan.
import { studio, concrete, chalk, shadow, glass, frame, zinc, gravel } from './campus-kit.js'

function science(batch, far, stair) {
  const { wall, box, block, at, face, solid } = studio(batch,far,2842.7,-2707.9)
  if (stair) {
    // The smoke-glass stairwell has its own footprint on the next tile.
    const corners = [[35,24.84],[41.95,24.84],[43.15,40.5],[34.8,38.8]]
    solid(corners,166,193.06)
    face(...corners.map(([x,z])=>at(x,193.06,z)),gravel)
    for (let i=0;i<4;i++) {
      const w = wall(...corners[(i+1)%4],...corners[i])
      w.panel(0,166,w.w,193.06,0,0x354953)
      if (far) continue
      const n = Math.round(w.w/.39)
      for (let j=0;j<n;j++)
        w.trim((j+.5)*w.w/n,181.6,.062,.047,22.94,.118,0x758890)
      for (let j=0;j<6;j++) {
        const y = 173.68 + j*3.18
        w.trim(w.w/2,y,.075,w.w,.083,.15,frame)
        if (i===1) {
          w.brace(2,y,10.96,y+3.16,.025,.19,.035,0x728190)
          w.trim(1,y,.02,2,.15,.035,0x687d81)
        }
      }
      if (i===1) w.sign('BU',2.68,191.45,2.52,1.52,.17)
      if (!i) w.panel(.04,170,w.w-.04,193.06,.124,0x42545b)
    }
    box(30.65,34.65,35.18,37.05,172.94,191.68,glass,zinc)
    return
  }
  const base = box(0,0,30.75,55.12,166,179.6,frame)
  const walls = box(-3.29,-3.14,33.85,58.17,179.54,192.05,glass,gravel)
  box(-4.06,-3.97,34.62,58.98,191.16,192.67,concrete,gravel)
  box(-4,-3.91,34.58,58.91,179.4,179.97,concrete,concrete,0xa59985)
  box(11.9,19.41,21.21,29.72,192.67,195.33,concrete,zinc)
  box(12.8,48.36,18.42,52.4,192.67,194.91,concrete,zinc)
  if (far) return
  block(12.8,193.8,50.38,4,2.27,4,concrete,0,0,'drum')
  for (let i=0;i<4;i++) {
    const w=walls[i], ground=base[i]
    const n=i%2 ? 36 : 22
    const step=(w.w+1.49)/n
    const bayCount=i%2 ? 28 : 16
    ground.lights(0,ground.w,169,179.4,bayCount)
    for (let j=0;j<=bayCount;j+=2) {
      const t=j*ground.w/bayCount
      ground.trim(t,174,.023,.34,10.85,.45,concrete)
      if (j%4===0) ground.corbel(t,176.8,179.53,3.8,.53,.58,concrete)
    }
    ground.trim(ground.w/2,173.55,.14,ground.w,.32,.5,zinc)
    ground.trim(ground.w/2,177.62,.038,ground.w,.12,.12,frame)
    w.lights(0,w.w,179.95,191.2,n,.02,frame)
    for (const y of [183.31,187.31]) w.trim(w.w/2,y,.13,w.w,.23,.26,shadow)
    for (let j=0;j<=n;j++) w.trim(j*step-.745,185.6,.327,.144,11.38,.998,concrete)
    // Merge contiguous runs into one prism per blade. The deep south
    // sunshades return at both corners. Tall openings interrupt the finer
    // east/west banks where there are no horizontal slats in the scan.
    const runs=[
      [[0,n]],
      [[0,5,true],[6,13,true],[15,21,true],[22,29,true],[30,n]],
      [[0,1],[n-1,n]],
      [[0,5],[6,21,true],[22,30,true],[31,n,true]]
    ]
    if (i===2)w.trim(w.w/2,185.8,.34,w.w-2*step+1.49,.53,.42,concrete)
    for(const [start,end,dense] of runs[i]) {
      const mid=(start+end)*step/2-.745, rows=dense?14:4
      const bands = dense ? [191.02] : [190.95,187.03,183.17]
      for (const top of bands) for (let r=0;r<rows;r++) {
        const y=top-r*(dense?.588:.48)
        w.trim(mid,y,.51,step*(end-start)-.12,dense?.085:.174,dense?.415:.583,dense?0xd4cbbc:0xf2e5d0)
      }
    }
  }
  // Bring the corners back to the glass box under the eaves.
  for (const x of [-3.61,34.18]) for (const z of [-3.5,58.53])
    block(x,185.55,z,.76,11.2,.78,concrete)
  const portal = wall(30.85,31.8,30.85,16.9)
  portal.panel(0,170,14.9,179.45,0,0x273c44)
  portal.lights(1,13.8,170.1,178.88,8)
  portal.trim(7.46,173.39,1.6,15.1,.42,3.54,concrete)
  portal.doors(7.05,173.54,.18,3.88,2.81)
  portal.sign('BU',7.05,177.2,2.34,1.43,.25)
}

// Marie Curie (31 avenue Jean Capelle) is a different library. Terracotta
// screens wrap three walls, leaving the north-facing ribbon windows open.
function marieCurie(batch,far) {
  const { box, block, at, face, wall } = studio(batch,far,3314.5,-2768.3)
  const brick=0xb36243, tile=0xd38c68
  const base=box(.16,.05,45.46,37.93,165,172.99,glass)
  box(.16,37.93,23.45,42.38,165,172.6,brick)
  const wings=[
    box(-.92,0,46.36,12.12,172.76,181.47,concrete,gravel),
    box(-.92,12.12,30.35,22.57,172.76,181.48,concrete,gravel),
    box(-.92,22.57,46.36,36.73,172.76,181.48,concrete,gravel)
  ]
  box(30.35,12.13,45.42,22.56,172.99,176.86,brick,gravel)
  const screens=box(-1.04,36.73,37.9,37.11,172.85,181.5,brick)
  const corner=box(37.9,36.73,46.36,42.28,172.85,181.5,brick,gravel)
  box(8.01,12.05,22.88,22.31,181.48,185.98,concrete,zinc)
  box(30.28,11.98,30.62,22.57,181.48,186.15,chalk)
  box(30.32,22.31,46.36,22.65,181.48,186.15,chalk)
  box(45.46,12.12,46.36,22.57,172.82,181.48,brick,gravel)
  if (far) return
  // The circular skylight rises towards the south. The roof survey puts
  // the top edge at 184.3 m and the lower lip at 182.7 m.
  const point=(angle,bottom) => {
    const u=Math.cos(angle),v=Math.sin(angle)
    return at(34.15+3.26*u,bottom ? 176.85 : 183.51+.79*v,17.42+3.26*v)
  }
  for(let i=0;i<20;i++) {
    const a=i*Math.PI/10, b=a+Math.PI/10
    face(point(a,true),point(b,true),point(b),point(a),concrete)
    face(at(34.15,183.51,17.42),point(b),point(a),null,glass)
  }
  for (const p of [-1.72,0,1.72]) {
    const w=wall(34.15+p,17.42,34.15+p,20.68)
    const r=Math.sqrt(3.26**2-p**2)
    w.brace(-r,183.57-.242*r,r,183.57+.242*r,0,.12,.12,chalk)
    block(34.15,183.57+p*.242,17.42+p,2*r,.12,.12,chalk)
  }
  const north=wings[0][2]
  for (const y of [173.38,177.36]) north.lights(.28,north.w-.28,y,y+2.35,44)
  base[2].lights(6.6,39.8,169.55,171.82,32)
  base[0].lights(23.51,45.35,169.03,172.62,17)
  const facades=[screens[0],...wings.map(w=>w[1]),wings[0][3],wings[2][3]]
  for (const w of facades) {
    w.panel(0,172.9,w.w,181.47,.016,0x714737)
    const n=Math.ceil(w.w/2.1)
    for(let i=0;i<=n;i++)w.trim(i*w.w/n,177.2,.07,.07,8.52,.16,brick)
    for(let i=0;i<31;i++)w.trim(w.w/2,173.04+.273*i,.178,w.w,.145,.263,i%4?tile:0xc88161)
    w.trim(w.w/2,172.66,.08,w.w,.61,.26,frame)
  }
  const front=base[0]
  for(const w of [corner[0],corner[3]]) {
    for(let i=1;i<Math.round(w.w/1.49);i++)w.trim(i*1.49,177.12,.01,.028,8.52,.04,0x854633)
  }
  front.doors(31.48,168.94,.11,4.24,2.95)
  front.trim(32.16,172.48,.16,26.49,.78,.42,frame)
  front.sign('INSA DE LYON',27,172.5,6.6,.69,.41)
  front.sign('BIBLIOTHÈQUE MARIE CURIE',38.22,172.5,13.53,.81,.41)
  for(const w of [base[1],base[3]]) {
    w.lights(.16,w.w-.16,168.81,172.13,23)
    w.trim(w.w*.5,172.43,.57,w.w,.8,1.64,frame)
    w.sign('BIBLIOTHÈQUE MARIE CURIE',13.5,172.45,14.11,.82,1.42)
    w.sign('INSA DE LYON',24.5,172.45,6.85,.73,1.42)
  }
}

export { science, marieCurie }
