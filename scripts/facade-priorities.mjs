// Allocate the optional photomesh pass by visibility from the road, not
// addresses. Never use a street name as a substitute for an observation.
import { readFileSync, readdirSync, mkdirSync, writeFileSync } from 'node:fs'
import { nearbySegments } from '../src/road.js'
import { surveyOf } from '../src/survey.js'

const walls=(process.env.LYON_FACADES ?? 'F:/lyon-work/facades')+'/walls'
const dest=process.env.LYON_MESH ?? 'F:/lyon-work/mesh-2023'
const entries={}
let total=0

function priority(x,z,dx,dz,side,w,base,top,seen){
  if(w<2.6 || top-base<3.25 || (top-base)*w>26000)return 0
  let best=0
  const samples=w>25?[.2,.5,.8]:[.5]
  for(const t of samples){
    const u=x+w*t*dx,v=z+w*t*dz
    for(const q of nearbySegments(u,v,46)){
      if(q.tunnel || q.private)continue
      const d=Math.min(q.len,Math.max(0,(u-q.a.x)*q.dx+(v-q.a.z)*q.dz))
      const ax=q.a.x+d*q.dx-u,az=q.a.z+d*q.dz-v
      const y=q.a.y+q.grade*d
      if(y>top+1||y<base-9)continue
      const distance=Math.hypot(ax,az)
      const exposure=(dx*az-dz*ax)*side/Math.max(.05,distance)
      if(exposure<.33||distance<q.width-.22)continue
      const approach=Math.abs(dx*q.dx+dz*q.dz)
      const reach=Math.max(0,distance-q.width-2)
      const value=exposure*(.64+.36*approach)*(q.major?1.32:1)*(q.fast?1.2:1)/(1+(reach/10)**1.5)
      best=Math.max(best,value)
    }
  }
  if(best<.12)return 0
  const size=Math.sqrt(Math.min(1,(top-base)*w/145))
  return Math.round(1000*best*size*(seen?.source===1?.37:seen?.n?.9:1))
}

for(const file of readdirSync(walls).filter(f=>f.endsWith('.json')).sort()){
  const tile=JSON.parse(readFileSync(walls+'/'+file,'utf8'))
  const survey=surveyOf(tile)
  const list=[]
  for(const {id,walls:faces} of tile.models){
    const model=survey.model(id,faces.length)
    for(const [i,[dx,dz,v,l,r,b,h,sign,area]] of faces.entries()){
      if(area<9)continue
      const score=priority(l*dx-v*dz,l*dz+v*dx,dx,dz,Math.sign(sign),r-l,b,h,model?.wall(i))
      if(score>=70)list.push(['models',id,i,score])
    }
  }
  for(const {key,walls:faces,base,eave} of tile.footprints){
    const model=survey.footprint(key,faces.length)
    const area=faces.reduce((sum,[r,x,z,X,Z])=>r?sum:sum+x*Z-X*z,0)
    for(const [i,[r,x,z,X,Z]] of faces.entries()){
      if(r)continue
      const d=Math.hypot(X-x,Z-z)
      if(d<2.6)continue
      const score=priority(x,z,(X-x)/d,(Z-z)/d,-Math.sign(area),d,base,eave,model?.wall(i))
      if(score>=70)list.push(['footprints',key,i,score])
    }
  }
  if(list.length)entries[tile.key]=list.sort((a,b)=>b[3]-a[3])
  total+=list.length
}
mkdirSync(dest,{recursive:true})
writeFileSync(dest+'/priorities.json',JSON.stringify(entries))
console.log({tiles:Object.keys(entries).length,total})
