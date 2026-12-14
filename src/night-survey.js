import { unpack } from './lyon.js'
import encoded from './map/night-survey.js'

// Relative warmth and brightness of illuminated pavement in two night flights.
// The camera is not a calibrated photometer. Remap onto the game's palette.
const hues=[0xffad62,0xffbe70,0xffca82,0xffd69f,0xffe8cd,0xeef3ff]
const palette=hues.flatMap(color=>Array.from({length:9},(_,i)=>({color,intensity:.76+.06*i})))
const buckets=new Map()
const cell=(x,z)=>Math.floor(x/12)*10000+Math.floor(z/12)
const rows=unpack(encoded)
let key=0
for(let i=0;i<rows.length;i+=2){
  key+=rows[i]
  const x=Math.round(key/16384), z=key-x*16384, id=cell(x,z)
  if(!buckets.has(id)) buckets.set(id,[])
  buckets.get(id).push({x,z,light:palette[rows[i+1]]})
}

// Match at the lamp head, including the arm and the small adjustment made
// by placement at the kerb. Never extrapolate a dark or unsurveyed street.
// This lookup is only for street lights. Keep tunnel tubes independent.
export function nightSurvey(x,z) {
  const id=cell(x,z)
  let limit=4.5**2, best
  for(let i=-1;i<=1;i++) for(let j=-1;j<=1;j++){
    const group=buckets.get(id+i*10000+j)
    if(!group) continue
    for(const p of group){
      const d=(p.x-x)**2+(p.z-z)**2
      if(d<limit){
        limit=d
        best=p.light
      }
    }
  }
  return best
}
