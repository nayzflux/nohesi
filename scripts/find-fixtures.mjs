// Where the mapped points of some kinds end up once placed, to aim scripts/model-review.mjs.
//   node scripts/find-fixtures.mjs x z radius kind [kind…]
import { terrain } from '../src/terrain.js'
import { placement } from '../src/placement.js'
import { size } from '../src/lyon.js'
const [cx,cz,radius,...kinds]=process.argv.slice(2)
const R=Number(radius)
for(let i=Math.floor((cx-R)/size);i<=Math.floor((+cx+R)/size);i++)for(let j=Math.floor((cz-R)/size);j<=Math.floor((+cz+R)/size);j++){
  const t=terrain(i*size,j*size)
  if(!t)continue
  const {place}=placement(t)
  for(const p of t.points){
    if(p[0]==='shop'||p[0]==='crossing')continue
    const a=place(p)
    if(!a||!kinds.includes(p[0]))continue
    if(Math.hypot(a.x-cx,a.z-cz)>R)continue
    console.log(p[0],a.x.toFixed(0)+','+a.z.toFixed(0),'yaw',a.yaw.toFixed(2),'side',a.side,a.compact?'compact':'',JSON.stringify(p[3]))
  }
}
