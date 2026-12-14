import ground from './map/canopy-ground.js'
import { landHeight } from './terrain.js'

// Same maximum radius for scene validation and for the instanced clumps.
export function coverRadius(kind,h) {
  return kind===1?.58:kind===2?.52+.46*h:Math.min(1.82,.74+.39*h)
}

export function groundCover(tile) {
  if(!ground[tile.key])return []
  const data=atob(ground[tile.key]),rows=[]
  for(let i=0;i<data.length;i+=5){
    const xy=data.charCodeAt(i)|(data.charCodeAt(i+1)<<8)|(data.charCodeAt(i+2)<<16)
    const code=data.charCodeAt(i+3)|(data.charCodeAt(i+4)<<8)
    const x=tile.x0+(xy&4095)/10,z=tile.z0+(xy>>12)/10,h=(code&31)/10
    const kind=(code>>5)&3,direction=(code>>7)&15
    const seed=Math.abs(Math.imul(xy,73856093)^Math.imul(tile.key,19349663))
    rows.push({x,z,kind,h,direction,shade:!!(code&2048),seed,radius:coverRadius(kind,h)})
  }
  return rows
}

const colors=[
  [0x9ca85b,0x899852,0xb0a15e,0x89a958],
  [0x779343,0x6a873e,0x8c984a,0x649150],
  [0x71924a,0x63833b,0x81a556,0x5d8050]
]
const shaded=[0x658047,0x527545,0x48693f,0x597946]

// Single foliage batch, including grasses. Keep every cluster low to
// the actual tessellated ground and inside its pre-checked footprint.
export function* understory(tile,batch) {
  let done=0
  for(const p of groundCover(tile)){
    const {x,z,kind,h,direction,shade,seed,radius}=p
    const y=landHeight(x,z)
    const angle=direction?(direction-1)*Math.PI/8:seed%103
    const c=Math.cos(angle),s=Math.sin(angle)
    const count=kind===1?2:kind===2?3:4
    const tones=shade?shaded:colors[kind-1]
    for(let i=0;i<count;i++){
      const side=i===0?0:i%2?1:-1
      const u=side*radius*(i===3?.08:.34)
      const v=i===3?-.29*radius:side*(direction?.03:.13)*radius
      const height=h*(i===0?1.06:.68+((seed>>i)&3)*.06)
      const width=radius*(i===0?1.1:.84)
      batch.prop(x+c*u-s*v,y+height*.36,z+s*u+c*v,width,height,width*(direction?.71:.93),
        tones[(seed+i)%4],angle+i*.21,'foliage')
    }
    if(++done%16===0)yield
  }
}
