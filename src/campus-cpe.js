// CPE Lyon, 3 rue Victor Grignard. Local control point at the north-west
// corner of the south L. In the 2018 CityGML the two cadastral objects
// 69266AC2 and 69266AC8 include unrelated laboratories outside this site.
import { studio, chalk, concrete, shadow, glass, frame, zinc, gravel } from './campus-kit.js'

const bronze = 0x806d60, gold = 0xafa08b, pale = 0xcac9be, blue = 0x92d9ff
const parapet = 186.2

// Successive stations on the auditorium front and the smaller upper floor,
// taken from the two concentric survey rings at 181.93 and 185.41 m IGN69.
const arc = [[32.6,23.41],[36.1,28.7],[40.1,32.8],[44.7,36.2],[49.6,39],
  [54.9,41],[60.5,42.3],[66.2,42.8]]
const attic = [[38.9,22.3],[41.3,25.1],[45.5,29],[50.2,32.3],[52.1,33.4],
  [56.6,35.2],[61.4,36.3],[66.2,36.5]]

function auditorium({at,face,wall,box,far,solid}) {
  const centre = [65.6,22.23]
  for(const [outline,low,top] of [[arc,165,181.93],[attic,181.93,185.54]]) {
    const strip = [...outline,[66.2,22.23],[38.9,22.23]]
    solid(strip,low,top)
    for(let i=1;i<strip.length;i++){
      const a=strip[i-1], b=strip[i]
      const w=wall(...a,...b)
      if(i<=outline.length)face(at(centre[0],top,centre[1]),w.point(0,top),w.point(w.w,top),null,top>183?concrete:0xafaa9d)
      w.panel(0,low,w.w,top,0,top>183?glass:bronze)
      if (far || i>=outline.length) continue
      if (outline===attic) {
        w.lights(0,w.w,181.99,185.14,4)
        w.trim(w.w/2,185.39,.12,w.w+.1,.39,.39,concrete)
        w.trim(w.w/2,182.98,.036,w.w,.06,.12,frame)
        continue
      }
      w.lights(.014,w.w-.014,168.36,173.58,3)
      w.trim(w.w/2,173.67,.074,w.w+.12,.19,.33,0x514b44)
      for(const y of [173.92,177.43]) {
        w.lights(.35,w.w-.35,y+.42,y+2.94,3,.019,0x635444)
        // The brown copper-coloured brise-soleil sits clear of the glass.
        for(let j=0;j<20;j++)
          w.trim((j+.5)*w.w/20,y+1.79,.138,w.w/26,3.54,.174,j%3?bronze:0x897566)
        w.trim(w.w/2,y+3.46,.126,w.w+.04,.099,.212,gold)
      }
      w.trim(w.w/2,181.42,.155,w.w+.04,.97,.35,bronze)
      w.trim(w.w/2,181.92,.17,w.w+.04,.083,.46,gold)
      if (i===5) {
        w.sign('CPE',w.w/2,175.79,4.36,2.1,.29,blue)
        w.doors(w.w/2,169.39,.135,3.02,3.22)
      }
    }
  }
  const cheek=wall(38.9,22.3,32.6,23.41)
  cheek.panel(0,165,cheek.w,181.93,0,bronze)
  face(at(38.9,181.93,22.3),at(32.6,181.93,23.41),at(65.6,181.93,22.23),null,gravel)
  const east=box(66.2,22.24,73.68,38.52,165,185.6,concrete,gravel)
  if (far) return
  east[0].lights(.43,east[0].w-.4,169.2,173.46,4)
  for(const z of [174.74,178.56,182.19])east[3].lights(.36,15.92,z,z+2.24,10)
}

function cpe(batch,far) {
  const kit=studio(batch,far,2689.5,-2915.9)
  const {box,wall,block,face,at,solid}=kit
  function strip(side,logo=false) {
    if (far) return
    const n=Math.max(2,Math.round(side.w/3.62))
    side.panel(0,167,side.w,174,0.01,shadow)
    side.lights(.18,side.w-.18,169.54,172.6,n*2)
    for (let i=0;i<3;i++) {
      const y=174.04+i*3.61
      side.lights(.14,side.w-.14,y,y+1.85,n*2,.03)
      side.trim(side.w/2,y-.27,.27,side.w,.29,.88,chalk)
      side.trim(side.w/2,y-.94,.18,side.w,1.02,.52,concrete)
    }
    for (let j=0;j<=n;j++) {
      const u=j*side.w/n
      side.trim(u,178.06,.08,.113,15.09,.23,pale)
      if (j>0 && j<n && j%2===0) {
        side.trim(u,179.6,.47,.74,10.15,1.06,0x9d9480)
        side.trim(u,179.6,1.056,.28,10.2,.33,0x70695d)
      }
    }
    side.trim(side.w/2,184.84,.13,side.w,1.76,.34,0xafa99c)
    side.trim(side.w/2,186.02,.19,side.w+.12,.25,.49,concrete)
    if (logo) {
      side.trim(6.6,184.88,.45,6.52,1.76,.23,chalk)
      side.sign('CPE',6.6,184.9,5.37,1.82,.586,0x116698)
    }
  }
  function end(w,logo=false) {
    if (far) return
    const m=w.w/2
    w.panel(m-2.53,167,m+2.53,186.22,.024,0x6f655c)
    w.lights(m-2.26,m+2.26,168.62,186.11,4,.079)
    for(const z of [-2.57,2.57])w.trim(m+z,177.87,.42,.49,17.4,.91,0x93806a)
    for(const y of [173.86,177.56,181.29,184.78]) {
      for(const x of [m*.35,w.w-m*.35])w.trim(x,y,.035,m*.68,.12,.099,shadow)
    }
    if (logo) {
      w.trim(w.w-2.04,184.82,.13,4.25,2.43,.25,chalk)
      w.sign('CPE',w.w-2.04,184.81,3.9,1.88,.27,0x17618a)
    }
  }
  // Standing-seam vaulted service roofs with a recessed central channel.
  function vault(a,b,x,z) {
    const w=wall(a,b,x,z), h=w.w
    for(const side of [1,-1]) {
      const section=[]
      for(let j=0;j<=5;j++) {
        const f=j/5
        section.push([side*(.98+5.52*f),189.4-1.42*f*f])
      }
      section.push([side*6.5,185.68],[side*.98,185.68],[side*.98,189.4])
      for(let j=1;j<section.length;j++){
        const [d,y]=section[j-1], [D,Y]=section[j]
        const color=j<=5?0xcad3d7:zinc
        face(w.point(0,y,d),w.point(h,y,d),w.point(h,Y,D),w.point(0,Y,D),color)
        for(const t of [0,h])face(w.point(t,187.12,3*side),w.point(t,y,d),w.point(t,Y,D),null,zinc)
      }
    }
    if (!far)w.trim(h/2,188.38,0,h,.18,2.04,shadow)
  }
  const south=box(.02,.02,48.14,16.96,165,parapet,pale,gravel)
  const north=box(31.3,-22.79,73.69,-5.78,165,parapet,pale,gravel)
  box(.03,16.96,17.11,38.69,165,parapet,pale,gravel)
  box(31.3,-44.37,48.55,-22.79,165,parapet,pale,gravel)
  for (const w of [south[0],south[2],north[0],wall(73.69,-22.79,48.55,-22.79),
    wall(.02,.04,.02,38.69),wall(17.11,38.69,17.11,16.96),wall(48.55,-22.79,48.55,-44.37)])
    strip(w)
  strip(wall(31.3,-44.37,31.3,-5.78),true)
  end(wall(.03,38.69,17.11,38.69))
  end(wall(48.55,-44.37,31.3,-44.37),true)
  end(south[3])
  end(north[3])
  vault(2.11,8.48,46.11,8.48)
  vault(8.54,14.95,8.54,35.06)
  vault(33.37,-14.29,71.62,-14.29)
  vault(39.94,-40.81,39.94,-20.71)
  // Low connecting roofs, service courtyard and the elevated links to Curien.
  const link=box(38.05,-5.77,41.45,.02,172.95,185.16,glass,zinc)
  box(38.15,16.95,42.6,22.29,172.89,184.62,glass,zinc)
  box(17.13,16.96,38.56,19.96,165,174.77,pale,gravel)
  const apron=wall(17.1,24.23,38.56,19.96)
  solid([[17.1,24.23],[17.1,19.96],[38.56,19.96]],165,174.77)
  apron.panel(0,165,apron.w,174.77,0,pale)
  face(at(17.1,174.77,24.23),at(17.1,174.77,19.96),at(38.56,174.77,19.96),null,gravel)
  box(48.14,-5.78,73.63,22.29,165,171.57,0x877f71,0x858d65)
  box(42.59,16.95,48.15,22.29,165,171.72,shadow,0x888a72)
  box(52.15,-.34,60.09,7.88,171.56,175.04,pale,zinc)
  for(const z of [-14.04,31.92]) {
    const corridor=box(73.61,z-1.36,80.34,z+1.36,173.84,184.93,glass,zinc)
    if(!far)for(const w of [corridor[0],corridor[2]]) {
      for(let i=0;i<3;i++)w.lights(.03,6.65,174.12+i*3.56,177.12+i*3.56,5)
    }
  }
  const east=box(80.17,-34.85,94.93,38.1,165,186.12,concrete,gravel)
  auditorium(kit)
  if (far) return
  link[1].lights(0,5.75,173.41,184.86,4)
  const west=east[1]
  for (const w of [east[0],east[2]]) {
    for(let i=0;i<4;i++) {
      const y=171.12+i*3.61
      for (const x of [2.4,4.26,7.38,10.52,12.32]) {
        w.panel(x-.585,y,x+.585,y+1.85,.017,shadow)
        w.panel(x-.48,y+.08,x+.49,y+1.77,.029,glass)
        w.trim(x,y+.06,.117,1.28,.102,.28,chalk)
      }
      w.trim(7.38,y-.98,.075,14.74,.087,.16,zinc)
    }
  }
  for(const w of [east[3],west]) {
    for (let i=0;i<4;i++) {
      const y=170.79+i*3.7
      w.lights(3,w.w-3,y,y+3.56,38)
      w.trim(w.w/2,y+.91,.139,w.w-6,.128,.28,zinc)
    }
    for(let i=0;i<=19;i++) w.trim(3+i*(w.w-6)/19,178.1,.111,.094,14.82,.235,frame)
  }
  // The roof is lower at both ends. Two banks of ventilation modules
  // flank the central maintenance aisle between the elevated pipe runs.
  for(let i=0;i<11;i++){
    const z=-22.48+i*5.36
    for (const x of [84.25,90.68]){
      block(x,187.31,z,5.75,2.41,4.87,i%2?zinc:shadow)
      block(x,188.78,z,5.12,.61,1.91,pale)
    }
  }
  for(const x of [81.28,93.43]) {
    block(x,188.24,4.7,.58,.58,58.4,zinc)
    for(let i=0;i<6;i++) {
      const z=-24.25+i*11.51
      block(x,187.08,z,.31,1.93,.31,frame)
      block((x+87)/2,188.24,z,Math.abs(x-87),.47,.47,shadow)
    }
  }
}

export { cpe }
