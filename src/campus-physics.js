// Physics buildings north of the tram loop. Their silhouettes are easy to
// lose in a roof extrusion: two different radial roofs, a suspended cuboid
// with black ceramic diamonds, and the smaller concrete accelerator hall.
import { studio, arc, concrete, chalk, zinc, glass, frame, shadow, gravel } from './campus-kit.js'

export function pagode(batch,far) {
  const {at, face, prism, wall}=studio(batch,far,2661.7,-2943.6)
  const octagon=r=>arc(-.09,-.06,r,8.2,368.2,8).slice(0,8)
  const sides=prism(octagon(7.86),165,173.21,glass)
  const rim=octagon(10.24)
  const peak=at(-.09,184.56,-.06)
  for(let i=0;i<8;i++){
    const w=wall(...rim[i],...rim[(i+1)%8])
    face(w.point(0,173.13),w.point(w.w,173.13),peak,null,i%2?0x79a69c:0x84aca4)
    if(far)continue
    face(w.point(0,173.13),at(-.09,173.13,-.06),w.point(w.w,173.13),null,frame)
    w.trim(w.w/2,173.14,0,w.w+.16,.17,.22,0x597471)
    for(let j=0;j<7;j++){
      const p=rim[i],q=rim[(i+1)%8]
      const rib=wall(p[0]+(q[0]-p[0])*j/7,p[1]+(q[1]-p[1])*j/7,-.09,-.06)
      rib.brace(0,173.16,rib.w,184.59,0,.053,j?.062:.16,j?0x61877f:0x53756f)
    }
    const g=sides[i]
    g.lights(.06,g.w-.06,168.24,173.11,4)
    g.trim(0,170.72,.032,.31,4.87,.31,concrete)
    if(i===2)g.doors(g.w/2,168.52,.11)
  }
}

export function dome(batch,far) {
  const {at, face, box, prism, wall}=studio(batch,far,2512.6,-2811.8)
  const n=far?12:28
  const ring=r=>arc(-.61,.12,r,0,360,n).slice(0,n)
  const sides=prism(ring(8.13),165,173.75,concrete)
  const annex=box(6.1,-2.16,11.67,2.38,165,173.56,concrete,zinc)
  let prev=173.75, points=ring(8.19)
  const profile=far?[[7.61,177.25],[5.3,180.22],[2.67,181.6]]:
    [[8.11,175.17],[7.51,177.37],[6.36,179.1],[4.72,180.65],[2.43,181.62],[.83,181.96]]
  for(const [r,y] of profile){
    const next=ring(r)
    for(let i=0;i<n;i++){
      const j=(i+1)%n
      const a=wall(...points[i],...points[j]), b=wall(...next[i],...next[j])
      face(a.point(0,prev),a.point(a.w,prev),b.point(b.w,y),b.point(0,y),i%2?0xd4d0c3:chalk)
      if(!far){
        const rib=wall(...points[i],...next[i])
        rib.brace(0,prev,rib.w,y,0,.113,.092,0xb1b1a9)
      }
    }
    prev=y
    points=next
  }
  for(let i=0;i<n;i++){
    const w=wall(...points[i],...points[(i+1)%n])
    face(w.point(0,prev),w.point(w.w,prev),at(-.61,182.27,.12),null,concrete)
    if(far)continue
    const g=sides[i]
    g.trim(0,171.14,.051,.071,5.25,.126,zinc)
    g.trim(g.w/2,173.85,.055,g.w+.06,.21,.23,shadow)
  }
  if(far)return
  const door=wall(-2.77,8.34,1.52,8.34)
  door.trim(2.15,171.12,-.17,4.31,5.22,.56,zinc)
  for(let i=0;i<21;i++)door.trim(2.15,168.83+i*.219,.126,4.08,.054,.072,shadow)
  annex[3].doors(2.18,168.8,.12,2.82,3.54)
}

// Each module has a genuine apex. No image of the tile cladding is used.
// The black modules on Haefely measure about 1.15 m across. The concrete
// modules on Van de Graaff are wider and use a much deeper relief.
function diamonds({face},w,low,top,black){
  const palette=black?[0x30363c,0x434a50,0x383c43,0x222934]:[0xe5e2d9,0xcac8c2,0xd5d3c9,0xafaead]
  const spacing=black?1.15:1.9
  const cols=Math.round(w.w/spacing),rows=Math.round((top-low)/spacing)
  const step=w.w/cols,rise=(top-low)/rows
  for(let i=0;i<cols;i++)for(let j=0;j<rows;j++){
    const x=i*step,y=low+j*rise,apex=w.point(x+.5*step,y+.5*rise,black?.162:.39)
    const a=w.point(x,y,.012),b=w.point(x+step,y,.012)
    const c=w.point(x+step,y+rise,.012),d=w.point(x,y+rise,.012)
    face(a,b,apex,null,palette[3])
    face(b,c,apex,null,palette[2])
    face(c,d,apex,null,palette[1])
    face(d,a,apex,null,palette[0])
  }
}

function prouve(w){
  const n=Math.round(w.w/1.82)
  w.lights(.08,w.w-.08,171.87,174.21,n)
  w.trim(w.w/2,173.38,.05,w.w,.083,.15,zinc)
  w.trim(w.w/2,171.77,.078,w.w,.11,.21,zinc)
  for(let i=0;i<n;i++)w.trim(i*w.w/n,172.05,.062,.083,4.27,.159,concrete)
}

export function haefely(batch,far){
  const kit=studio(batch,far,2508.8,-2924.5)
  const {box,prism,block,wall}=kit
  const east=box(14.03,.04,44.69,53.35,165,175.54,0xcac7b9,gravel)
  prism([[.04,8],[.04,16.35],[13.93,16.35],[13.93,.08],[4.75,.08],[1.68,8]],
    165,171.31,concrete,gravel)
  const core=box(20.08,17.92,37.88,37.31,175.54,193.06,0x31383e,gravel)
  const orange=box(20.13,37.31,37.88,45.68,175.54,179.21,0xaa543e,gravel)
  if(far)return
  for(const w of core) {
    diamonds(kit,w,w===core[0]?179.22:175.62,192.65,true)
    w.trim(w.w/2,192.86,.02,w.w+.29,.45,.32,shadow)
  }
  for(const w of [east[0],east[2],east[3]])prouve(w)
  prouve(wall(14.03,0,14.03,16.43))
  const service=wall(14.03,17.95,14.03,43.89)
  service.panel(.05,170.44,25.9,175.24,.015,frame)
  for(const t of [0,6.52,13.07,19.36,25.94])
    service.trim(t,171.85,.23,.47,7.29,.68,shadow)
  for(let j=0;j<23;j++)orange[0].trim(j*.801,177.32,.031,.042,3.54,.063,0xd87f61)
  for(let i=0;i<6;i++)block(24.4+(i%3)*3.76,193.16,21.32+Math.floor(i/3)*4.97,1.34,.25,1.33,chalk)
  for(let i=0;i<8;i++)block(22.44+(i%4)*4.31,175.76,9.52+Math.floor(i/4)*4.6,1.27,.48,1.27,zinc,0,0,'drum')
}

export function vanDeGraaff(batch,far){
  const kit=studio(batch,far,2562.7,-2810.9)
  const {box,block,wall}=kit
  const wing=box(2.64,.15,28.12,32.57,165,175.59,0xc4c2b9,gravel)
  const hall=box(.08,17.87,20.79,33.52,165,177.31,concrete,gravel)
  const upper=box(11.45,17.87,20.79,33.52,177.31,182.45,concrete,gravel)
  if(far)return
  for(const w of [wing[2],wing[3],wall(2.64,.16,2.64,17.84)])prouve(w)
  for(const w of [hall[0],hall[1],hall[3]])diamonds(kit,w,172.58,177.24,false)
  for(const w of upper)diamonds(kit,w,177.34,182.31,false)
  hall[0].trim(15.91,171.05,.32,5.24,4.28,.49,shadow)
  hall[0].trim(15.91,170.93,.59,4.38,3.76,.11,frame)
  for (const x of [13.71,17.46])for(const z of [24.83,29.52])block(x,182.67,z,1.55,.47,1.45,chalk)
}
