// Lyon-Saint-Paul. The 2018 CityGML inventory supplies the entire shell
// (landmark 128), including the triangular courtyard and the dormer cheeks.
// Add stone relief on the surveyed planes. Retain the measured openings
// and fill gaps between them from the bay rhythm. Heights are IGN69 metres.
import { chalk, steel, glass, stone } from './railway-stations-kit.js'

const iron=0x30414d,cream=0xeee1c8,bronze=0x846b45,slate=0x61707a

function frontage({wall,beam,face,far,pane}){
  const front=wall(23.89,3.50,15.15,-4.65),middle=front.width/2
  const gable=(x,y,d)=>front.pt(middle+x,y,d)
  // The pediment is also the crest of the far model. Keep its cornice on
  // the same plane whatever the LOD of the measured building behind it.
  for(const s of [-1,1]){
    face(gable(0,196.78,.22),gable(6.14*s,193.85,.22),
      gable(6.14*s,193.61,.22),gable(0,196.54,.22),cream)
    if(!far)beam(gable(0,196.79,.11),gable(6.14*s,193.85,.11),.14,.42,stone)
  }
  if(far)return

  function arch(w,t,y,r,d,ink,n=10){
    const point=i=>w.pt(t-r*Math.cos(i*Math.PI/n),y+r*Math.sin(i*Math.PI/n),d)
    for(let i=0;i<n;i++)beam(point(i),point(i+1),.115,.17,ink)
  }
  function bay(w,t,base,centre,existing,upper,upper2){
    const r=1.28
    // Rusticated ground floor, fanlight, tall piano nobile and attic.
    for(const s of [-1,1]){
      if(!existing)w.trim(t+r*s,(179.1+base)*.5,.1,.17,179.1-base,.18,cream)
      w.trim(t+r*s,179.05,.185,.33,.23,.26,stone)
      w.trim(t+r*s,base+.24,.13,.33,.48,.26,stone)
    }
    if(!existing)arch(w,t,179.1,r,.1,cream)
    w.trim(t,180.42,.16,.34,.44,.28,stone)
    if(!centre&&!existing){
      w.panel(t-1.17,t+1.17,base+.48,179.07,.16,glass,'panes')
      w.trim(t,base+.43,.13,2.52,.16,.25,cream)
    }else if(centre){
      w.panel(t-1.19,t+1.19,174.78,179.05,.14,glass,'panes')
      w.trim(t,176.33,.19,2.35,.075,.09,bronze)
      w.trim(t,177.95,.19,2.4,.15,.09,iron)
    }
    const anchor=w.pt(t,179.07,.17)
    const light=!existing&&pane(anchor)
    for(let k=0;k<8;k++){
      const end=i=>w.pt(t+1.2*Math.cos(Math.PI*i/8),179.07+1.2*Math.sin(Math.PI*i/8),.17)
      if(!existing)face(anchor,end(k),end(k+1),null,0x354858,light)
      if(k%2===0)beam(w.pt(t,179.07,.18),end(k),.055,.052,bronze)
    }
    w.trim(t,179.05,.185,2.42,.11,.08,bronze)
    for(const [low,high,provided] of [[182.69,186.03,upper],[187.53,189.66,upper2]]){
      if(provided)continue
      w.panel(t-.63,t+.63,low,high,.105,glass,'panes',.5)
      w.trim(t,low-.04,.135,1.63,.14,.24,cream)
      w.trim(t,high+.11,.13,1.64,.13,.23,cream)
      for(const s of [-1,1])w.trim(t+s*.71,(low+high)*.5,.125,.12,high-low,.21,cream)
    }
    const lintel=upper||t
    for(const s of [-1,1])beam(w.pt(lintel,186.72,.19),w.pt(lintel+1.01*s,186.3,.19),.14,.36,cream)
    w.trim(lintel,186.69,.2,.29,.31,.41,stone)
  }
  // Widths and offsets come from the photomesh openings. Some are already
  // articulated by landmark 128. Preserve their recessed frames and sills.
  for(const [w,bays,base] of [
    [wall(29.03,9.66,23.21,4.23),[[2.48],[6.05,true,0,true]],175.04],
    [front,[[2.23,true,2.34],[5.72,true,5.82,true],[9.31,true,9.31,true]],174.99],
    [wall(14.47,-3.93,8.54,-9.46),[[1.74,false,0,true],[5.28,false,5.28,true]],174.62]
  ]){
    for(const y of w===front?[186.95,191.2]:[181.88,186.95,191.2,192.26]){
      w.trim(w.width/2,y,.1,w.width+.24,.19,.39,cream)
      if(y>191)w.trim(w.width/2,y+.15,.18,w.width+.32,.1,.44,stone)
    }
    for(const [t,existing,upper,upper2] of bays){
      bay(w,t,base,w===front,existing,upper,upper2)
      if(w===front)continue
      w.panel(t-.57,t+.57,192.52,194.01,.105,glass,'panes',.5)
      arch(w,t,193.88,.67,.12,cream,7)
      w.trim(t,192.49,.18,1.55,.14,.36,cream)
    }
    for(const t of [.22,w.width-.22]){
      w.trim(t,186.49,.08,.49,9.22,.25,stone)
      w.trim(t,191.04,.13,.78,.26,.33,cream)
      for(let j=0;j<12;j++)w.trim(t,175.27+j*.51,.105,.63,.477,.27,stone)
    }
  }
  // Wrought-iron balcony and inscribed fascia below the three main bays.
  front.trim(middle,182.06,.5,10.7,.32,1.2,cream)
  front.trim(middle,181.43,.27,11.44,.82,.59,stone)
  front.label(7,middle,181.42,8.83,.63,.588,iron)
  for(const s of [-1,1]){
    front.trim(middle,182.74+.45*s,1.03,10.39,.075,.085,iron)
    beam(gable(5.15*s,183.19,1.03),gable(5.15*s,183.19,.1),.07,.075,iron)
    front.trim(middle+5.25*s,181.41,.63,1.08,.51,.1,0x9e1949)
    front.label(5,middle+5.25*s,181.41,.99,.43,.69)
  }
  for(let i=-25;i<=25;i++)front.trim(middle+i*.207,182.73,1.03,i%5?.033:.076,.95,.055,iron)
  for(let i=-3;i<=3;i++)beam(gable(i*1.68,181.9,.94),gable(i*1.68,181.56,.54),.18,.19,cream)
  for(let i=0;i<24;i++){
    const p=k=>gable(1.14*Math.cos(k*Math.PI/12),193.99+1.14*Math.sin(k*Math.PI/12),.23)
    beam(p(i),p(i+1),.155,.24,i%6?stone:cream)
  }
  front.time(middle,193.99,2.21,.34,true)

  // Side elevations and dormer lights face the road up to the drop-off,
  // Montée Saint-Barthélemy and the train platforms respectively.
  for(const [w,count,first,pitch] of [
    [wall(8.54,-9.46,-8.96,-9.45),4,2.9,3.91],
    [wall(2.25,30.98,29.03,9.66),9,2.625,3.625],
    [wall(0,0,0,24.89),7,2.365,3.36],
    [wall(-8.96,-9.45,-8.96,0),2,2.815,3.81]
  ]){
    for(const y of [181.9,192.25])w.trim(w.width/2,y,.15,w.width,.25,.42,cream)
    for(let i=0;i<count;i++){
      if(count===7&&i===1)continue
      const t=first+i*pitch
      w.panel(t-.55,t+.55,192.56,194,.11,glass,'panes',.5)
      w.trim(t,192.54,.1,1.27,.13,.31,cream)
    }
    if(count===7){
      w.trim(12.45,181.04,.28,9.83,.88,.36,iron)
      w.label(7,12.45,181.04,8.9,.68,.49)
    }
  }
}

// The OSM stair already supplies the central flight and the two handrails.
// Continue its five treads to the other doors without drawing a second
// surface over it. Taper the risers toward the uphill street and continue
// the downhill return to meet the lower pavement.
function entrance({wall,face,solid,far}){
  const {pt,trim}=wall(23.89,3.50,15.15,-4.65)
  const west=.59,east=11.39
  const plan=(u,d)=>{
    const [x,,z]=pt(u,0,d)
    return [x,z]
  }
  // The landing and the return to the lower street rise above wheel
  // height. Keep the public plaza in front of the bottom step accessible.
  solid(172.82,174.855,plan(west,0),plan(east,0),plan(east,1.42),plan(west,1.42))
  solid(172.82,174.79,plan(8.7,1.42),plan(11.57,1.42),plan(11.57,4.27),plan(8.7,4.27))
  if(far)return
  const pad=(l,r,b,d,y,Y=y)=>{
    face(pt(l,Y,b),pt(r,y,b),pt(r,y,d),pt(l,Y,d),0xbdb6a4)
    face(pt(l,Y,d),pt(r,y,d),pt(r,172.82,d),pt(l,172.82,d),0x9c9384)
  }
  pad(west,east,0,1.42,174.855)
  for(let i=0;i<5;i++){
    const b=1.42+i*.562,d=b+.562,y=174.54-.1775*i
    const l=6.245-.009*i,r=8.723-.009*i
    const upper=174.76-.091*i
    pad(west,l,b,d,y,upper)
    pad(r,east,i?b+.04:b,d+.04,y)
    face(pt(r,y,b),pt(r,y,d+.04),pt(r,172.82,d+.04),pt(r,172.82,b),0x9b9385)
    for(const x of [west,east]){
      const top=(x===west?upper:y)+.22
      trim(x,(top+172.84)*.5,b+.31,.39,top-172.84,.566,stone)
      trim(x,top+.033,b+.31,.43,.09,.566,cream)
    }
  }
  for(let i=0;i<5;i++){
    const b=4.27+i*.32,y=173.66-.163*i
    pad(8.7,east,b,b+.32,y)
    face(pt(8.7,y,b),pt(8.7,y,b+.32),pt(8.7,172.82,b+.32),pt(8.7,172.82,b),0x9b9385)
    face(pt(east,y,b),pt(east,y,b+.32),pt(east,172.82,b+.32),pt(east,172.82,b),0x9b9385)
  }
  for(const x of [west,east])trim(x,173.98,.72,.39,2.24,1.49,stone)
}

// Cross sections of the four original track centrelines in station metres,
// from the buffers towards Gorge-de-Loup. Last column is the ridge of the
// glass and zinc shelter visible in the 25 cm survey. The other three long
// high strips at 177.9 m are parked trains, not additional shelters.
const sections=[
  [-10,3.9,11.2,14.6,22.6],[-15,3.9,11.32,14.75,22.84],
  [-24,4.1,11.65,15.17,23.44,19.1],[-36,4.37,12.07,15.71,24.32,19.42],
  [-48,5.03,12.45,16.16,25.26,20.13],[-56,5.72,12.74,16.6,25.84,20.88],
  [-64,6.58,14.21,17.65,26.41,21.88],[-72,7.82,15.65,19.16,27.94,23.05],
  [-80,9.48,17,21.18,29.61,24.77],[-88,11.54,18.75,23.2,31.23,26.8],
  [-96,13.66,21.26,25.21,33.72,29.11],[-104,15.94,23.69,27.24,36.47,31.8],
  [-112,18.76,26.43,30.42,39.13,34.63],[-119,21.23,29.29,33.18,41.53,37.14],
  [-130,25.98,33.86,37.91,46.59],[-140,31,38.94,42.71,51.25]
]

function islands({face,beam,far,box,block,boards}){
  const top=175.18
  for(let i=1;i<sections.length;i++){
    const [x,a,b,c,d,z]=sections[i-1],[X,A,B,C,D,Z]=sections[i]
    for(const [l,r,L,R] of [[a,b,A,B],[c,d,C,D]]){
      const inset=1.82
      const p=[x,top,l+inset],q=[x,top,r-inset],P=[X,top,L+inset],Q=[X,top,R-inset]
      face(p,q,Q,P,0xb7aea1)
      for(const [v,V,s] of [[p,P,1],[q,Q,-1]]){
        face(v,V,[X,174,V[2]],[x,174,v[2]],0x928779)
        if(!far)beam([x,top+.011,v[2]+s*.31],[X,top+.011,V[2]+s*.31],.034,.23,0xffe6a1)
      }
      if(i===1||i===sections.length-1){
        const [u,v]=i===1?[p,q]:[P,Q]
        face(u,v,[v[0],174,v[2]],[u[0],174,u[2]],0x928779)
      }
    }
    if(z===undefined||Z===undefined)continue
    for(const s of [-1,1]){
      const edge=[x,178.92,z+s*2.7],end=[X,178.92,Z+s*2.7]
      face(edge,end,[X,179.58,Z],[x,179.58,z],slate,'roof',Math.abs(X-x)*.18,1)
      beam(edge,end,.15,.16,steel)
    }
    beam([x,179.57,z],[X,179.57,Z],.11,.22,chalk)
  }
  for(let i=2;i<=13;i++){
    const [x,a,b,,,z]=sections[i]
    block(x,176.92,z,.18,3.66,.18,steel)
    box(x-.1,z-.1,x+.1,z+.1,175.13,178.75)
    block(x,175.35,z,.38,.35,.38,slate)
    block(x,178.78,z,.15,.16,5.45,steel)
    for(const s of [-1,1]){
      beam([x,179.54,z],[x,178.88,z+s*2.74],.12,.15,steel)
      beam([x,177.93,z],[x,178.79,z+s*1.9],.12,.12,steel)
    }
    if(!far&&(i===4||i===10))boards(x-3,z+.42,177.65,7)
    // Low benches remain on the islands and away from the mapped gauges.
    if(i%3===0)for(const v of [(a+b)*.5,z]){
      block(x+2,175.66,v,2.37,.13,.78,0xb07c49)
      for(const s of [-1,1])block(x+2+s*.84,175.39,v,.13,.46,.59,steel)
      block(x+2,175.93,v,2.37,.35,.087,0xb07c49)
      box(x+.81,v-.39,x+3.19,v+.39,top,176.1)
    }
  }
}

export function saintPaul(kit){
  frontage(kit)
  entrance(kit)
  islands(kit)
}
