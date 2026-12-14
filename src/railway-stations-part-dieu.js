// AREP, Gare de Lyon Part-Dieu, June 2024, pp. 3, 7, 13. Steel frames
// at 14.40 m. The curved west eave, skylights, six platform canopies and
// east patio follow the 2023 survey in scripts/geo/railway_stations.py.
import { chalk, steel, glass } from './railway-stations-kit.js'

const zinc=0xb9c1c6, granite=0x9a958e, red=0xb22346
// [local z, left eave, left glass line]. The canopy extends above the
// forecourt and its ramp. Keep uprights on the station side of the ramp.
const span=[
  [-24.8,-33.5,-23.9],[-18,-34.2,-24.4],[-3.6,-34.9,-25.1],[10.8,-34.8,-25.1],
  [25.2,-33.7,-24.2],[39.6,-32.1,-22.9],[54,-29.3,-20.4],[68.4,-26.6,-18.1],
  [82.8,-23.9,-15.8],[97.2,-21.2,-13.5],[111.6,-18.3,-11.2],[126,-15.7,-9.6],
  [140.4,-12.9,-7.8],[154.8,-9.7,-5.7],[169.2,-7.2,-4],[180,-5.4,-3.3]
]
const roof=(row,t)=>{
  const [v,start]=row
  const end=2.16+Math.max(0,v-115)*.027
  const x=start+(end-start)*t
  const crown=Math.min(1,Math.max(0,v/156))
  const centre=-13.6+17*crown*crown
  return [x,181.88-.00505*(x-centre)**2,v]
}

function west({wall,face,beam,block,far,solid}){
  const n=far?4:8
  for(let i=0;i<span.length;i++){
    const row=span[i],next=span[i+1], [z,,x]=row
    for(let k=0;k<n;k++){
      const a=roof(row,k/n),b=roof(row,(k+1)/n)
      if(next){
        const c=roof(next,(k+1)/n),d=roof(next,k/n)
        if(far || !i || i>=11){
          face(a,b,c,d,0xc7ced1)
        }else{
          const mix=(u,v,t)=>u.map((p,j)=>p+t*(v[j]-p))
          const l=mix(a,d,.42),r=mix(b,c,.42),L=mix(a,d,.61),R=mix(b,c,.61)
          face(a,b,r,l,0xc7ced1)
          face(l,r,R,L,glass,'roof',1)
          face(L,R,c,d,0xc7ced1)
        }
        if(!k || k===n-1){
          const [p,q]=k?[b,c]:[a,d]
          face(p,q,[q[0],q[1]-.65,q[2]],[p[0],p[1]-.65,p[2]],chalk)
        }
      }
      if(!i||!next)face(a,b,[b[0],b[1]-.73,z],[a[0],a[1]-.73,z],chalk)
      if(!far)beam([a[0],a[1]-.3,z],[b[0],b[1]-.3,z],.78,.32,chalk)
    }
    if(!next)break
    const [Z,,X]=next
    solid(166.4,180.8,[x,z],[X,Z],[roof(next,1)[0],Z],[roof(row,1)[0],z])
    const w=wall(x,z,X,Z),width=w.width
    w.panel(0,width,163,168.12,0,granite)
    w.panel(0,width,168.12,180.8,0,glass,'panes',2,3)
    const lx=roof(row,1),rx=roof(next,1)
    face([lx[0],171,z],[rx[0],171,Z],rx,lx,glass,'panes',2,2)
    w.trim(0,174.07,.15,.41,13.85,.56,chalk)
    w.trim(width/2,172.5,.15,width,.38,.38,chalk)
    if(far)continue
    for(const y of [168.33,176.63,180.52])w.trim(width/2,y,.14,width,.13,.28,zinc)
    for(let j=1;j<4;j++)w.trim(j*width/4,174.46,.11,.15,12.4,.22,steel)
    if(i===2||i===3||i===4||i===10) {
      w.entry(width*.5,168.2,6.65,.42)
      w.trim(width/2,172.42,1.52,width,.35,3.35,zinc)
      if(i!==10){
        w.trim(width/2,167.52,.62,width-.06,1.34,1.26,granite)
        for(let j=0;j<6;j++)w.trim(width/2,167.35-j*.17,1.4+j*.30,width-.06,1.34,.31,granite)
      }
    }
    if(i===3 || i===10){
      w.trim(width/2,174.26,.47,width-.2,1.98,.24,0x263346)
      w.label(i===3?0:6,width/2,174.26,width-.78,1.69,.61)
    }
    if(i===1){
      w.trim(width/2,174.46,.45,4.24,2.38,.22,red)
      w.label(5,width/2,174.46,3.82,1.76,.58)
    }
    if(i===6)w.label(2,width/2,174,13.8,.85,.39)
  }
  for(const row of [span[0],span.at(-1)]){
    const [z,,x]=row, end=roof(row,1)[0]
    const w=z<0?wall(end,z,x,z):wall(x,z,end,z)
    w.panel(0,w.width,166.3,180.7,0,glass,'panes',Math.ceil(w.width/5),3)
    w.trim(w.width/2,172.4,.13,w.width,.29,.45,zinc)
  }
  // Connect the lower marquee back into the steel frames. Keep the
  // forecourt clear beneath its cantilever and along the ramp.
  block(-22.38,175.32,74.55,16.04,.59,48.5,granite)
  for(let i=6;i<=9;i++){
    const [z,,x]=span[i]
    beam([x,175.78,z],[-30.36,175.78,z],.41,.4,steel)
    beam([x,173.21,z],[x-4.1,175.21,z],.23,.3,chalk)
  }
}

function canopies({far,face,beam,block,boards}){
  // At either end the tracks fan out. Follow their actual shifts, rather
  // than drawing six straight rectangles over strongly curving rails.
  const rows=[
    [-112,[15.03,31.64,48.2,64.61,81.16,98.56]],[-80,[12.7,29.95,47.31,64.19,81.12,98.64]],
    [-64,[12.06,29.11,46.91,64.02,81.1,98.66]],[-32,[11.31,28.55,46.16,63.66,81.03,98.67]],
    [0,[11.14,28.49,46.09,63.56,80.87,98.81]],[90,[11.12,28.55,46.06,63.74,81.19,99.4]],
    [132,[11.35,29.28,46.78,64.47,82,100.19]],[172,[12.8,30.57,48.14,65.77,83.4,101.26]]
  ]
  for(let i=0;i<6;i++)for(let j=1;j<rows.length;j++){
    const [z,A]=rows[j-1],[Z,B]=rows[j],x=A[i],X=B[i]
    const h=i===5?177.8:177.06,t=i===5?3.45:2.99
    const base=173.66
    face([x-t,h,z],[x+t,h,z],[X+t,h,Z],[X-t,h,Z],i===5?chalk:0xb4afa4)
    if(far)continue
    if(z>=-32&&Z<=132&&i<5){
      for(const s of [-1,1]){
        face([x+1.42*s,h+.04,z],[X+1.42*s,h+.04,Z],[X,h+1.21,Z],[x,h+1.21,z],
          0x819199,'roof',(Z-z)/6)
      }
    }
    const half=z< -64?3.16:3.47, end=Z< -64?3.16:3.47
    for(const s of [-1,1]){
      beam([x+s*t,h-.07,z],[X+s*t,h-.07,Z],.31,.16,steel)
      beam([x+s*(half-.29),base,z],[X+s*(end-.29),base,Z],.04,.18,0xefddb2)
      face([x+s*half,base,z],[X+s*end,base,Z],[X+s*end,base-1.3,Z],[x+s*half,base-1.3,z],granite)
    }
    face([x-half,base,z],[x+half,base,z],[X+end,base,Z],[X-end,base,Z],0xa7a39c)
    const n=Math.ceil((Z-z)/15)
    if(z===0||z===-64||z===90)boards(x+.42*(X-x),z+.42*(Z-z),h-1.07,0)
    for(let k=0;k<n;k++){
      const u=x+(X-x)*k/n,v=z+(Z-z)*k/n
      block(u,(h+base)/2-.21,v,.23,h-base+.64,.32,steel)
      block(u,h-.28,v,t*2,.24,.21,steel)
    }
  }
  for(const z of [-96,-55,-1,53,107,161]){
    block(55.99,181.1,z,105.15,.22,.35,steel)
    for(const x of [3.65,108.33])block(x,176.18,z,.36,9.79,.44,steel)
    if(!far)for(let i=0;i<12;i++)
      block(7.7+8.59*i,180.42,z,.1,1.39,.11,steel)
  }
}

function east({far,wall,face,beam,block,solid,box}){
  // Two convex, slab-sided wings flank the Villette entrance. The upper
  // storeys bridge over the glazed passage, leaving a separate lower hall.
  const wing=[[12.7,158.96],[33,157.83],[47,156.1],[54.8,153.4],[59.8,149.11],[60,143.74]]
  for(const sign of [-1,1]) {
    for(let i=1;i<wing.length;i++){
      const [a,x]=wing[i-1],[b,X]=wing[i]
      const z=sign*a,Z=sign*b,h=186.48
      const w=sign<0?wall(x,z,X,Z):wall(X,Z,x,z)
      const n=Math.ceil(w.width/5.5)
      w.panel(0,w.width,165.4,171.23,0,glass,'panes',n)
      w.panel(0,w.width,171.23,h,0,0x82919a,'panes',n,4)
      for(let j=0;j<=4;j++)w.trim(w.width/2,171.24+3.74*j,.13,w.width+.08,.89,.34,0xd1c3ac)
      if(!far)for(let j=0;j<n;j++)
        w.trim(j*w.width/n,178.79,.14,.18,15.11,.26,0xdbceb6)
      const inside=143.55
      solid(165.4,h,[x,z],[X,Z],[inside,Z],[inside,z])
      face([x,h,z],[X,h,Z],[inside,h,Z],[inside,h,z],zinc)
    }
    const inner=wall(143.55,sign*12.7,143.55,sign*60)
    inner.panel(0,inner.width,165.4,186.48,0,glass,'panes',8,5)
    const cheek=wall(143.55,sign*12.7,158.96,sign*12.7)
    cheek.panel(0,cheek.width,166.3,186.48,0,glass,'panes',3,5)
    block(146.58,187.54,sign*34,4.71,2.73,34.36,0x8c9192)
  }
  const gate=wall(157.4,12.7,157.4,-12.7)
  box(143.55,-12.7,157.4,12.7,165.2,180.23)
  box(108.34,-18.1,143.55,16.58,165.45,173.08)
  box(110.47,-49.9,131.32,-18.1,165.64,173.62)
  gate.panel(0,25.4,165.2,180.23,0,glass,'panes',5,4)
  gate.panel(0,25.4,180.23,186.48,-4.4,0x82919a,'panes',5,2)
  gate.trim(12.7,175.1,.42,25.25,2.03,.31,0x273446)
  gate.label(0,10.33,175.13,17.1,1.83,.6)
  gate.trim(22.78,175.1,.59,4.28,1.97,.28,red)
  gate.label(5,22.78,175.1,3.8,1.67,.75)
  gate.time(12.7,178.29,3.66,.47)
  for(const t of [4.23,12.7,21.17])gate.entry(t,167.19,7.36,.18)
  for(const y of [171.65,180.13])gate.trim(12.7,y,.66,25.8,.48,2.05,chalk)
  face([143.55,186.48,-12.7],[153,186.48,-12.7],[153,186.48,12.7],[143.55,186.48,12.7],zinc)
  face([153,180.23,-12.7],[157.4,180.23,-12.7],[157.4,180.23,12.7],[153,180.23,12.7],zinc)
  // Fabric roof over the Villette patio. Each of the 6 x 5 cushions peaks
  // independently. Include the tall curved skylight along the rail side.
  const cols=far?1:5,rows=far?1:6
  for(let i=0;i<cols;i++)for(let j=0;j<rows;j++){
    const x=116.1+27.45*i/cols,X=116.1+27.45*(i+1)/cols
    const z=-18.1+34.68*j/rows,Z=-18.1+34.68*(j+1)/rows
    const p=[[x,173.08,z],[x,173.08,Z],[X,173.08,Z],[X,173.08,z]]
    for(let k=0;k<4;k++)face(p[k],p[(k+1)%4],[(x+X)/2,175.21,(z+Z)/2],null,chalk)
    if(!far)for(const e of [1,3])beam(p[0],p[e],.11,.15,steel)
  }
  for(const [a,b] of [[108.34,112.12],[116.1,112.12]])
    face([a,173.08,-18.1],[a,173.08,16.58],[b,175.82,16.58],[b,175.82,-18.1],glass,'roof',6)
  for(const w of [wall(143.55,-18.1,108.34,-18.1),wall(108.34,16.58,143.55,16.58),
    wall(108.34,-18.1,108.34,16.58)])w.panel(0,w.width,165.45,173.08,0,glass,'panes',6,2)
  const north=wall(131.32,-49.9,110.47,-49.9)
  for(const w of [north,wall(131.32,-18.1,131.32,-49.9),wall(110.47,-49.9,110.47,-18.1)])
    w.panel(0,w.width,165.64,173.62,0,glass,'panes',Math.round(w.width/4),2)
  face([110.47,173.62,-49.9],[131.32,173.62,-49.9],[131.32,173.62,-18.1],[110.47,173.62,-18.1],zinc)
}

export function villetteSouth({face,wall,block,far,box}){
  const fronts=[[138.9,16.58,32.15],[134.39,32.15,61.64],[126.1,61.64,74.8],
    [134.39,74.8,155.21],[125.43,155.21,173.21]]
  const left=108.61
  for(const [i,[x,z,Z]] of fronts.entries()) {
    box(left,z,x,Z,165.23,171.47)
    const w=wall(x,Z,x,z)
    const n=Math.round(w.width/4.6)
    w.panel(0,w.width,165.23,171.47,0,glass,'panes',n)
    w.trim(w.width/2,171.36,.26,w.width,.43,.89,chalk)
    const X=fronts[i+1]?.[0]??left
    wall(x,Z,X,Z).panel(0,Math.abs(X-x),165.23,171.47,0,glass,'panes',2)
    face([left,171.47,z],[x,171.47,z],[x,171.47,Z],[left,171.47,Z],0x9da6ac)
    if(far)continue
    if(w.width>23){
      w.entry(9.7,167.14,6.48,.21)
      w.trim(w.width/2,170.54,.59,16.4,.91,.26,0x213246)
      w.label(3,w.width/2,170.58,14.83,.74,.74)
    }
    for(let j=0;j<=n;j++)w.trim(j*w.width/n,169.27,.14,.16,4.43,.22,chalk)
    block(121.71,171.56,(z+Z)/2,7.54,.14,Z-z,zinc)
  }
  wall(left,16.58,left,173.21).panel(0,156.63,166,171.47,0,granite)
}

export function beraudier(kit) {
  west(kit)
  east(kit)
  canopies(kit)
}
