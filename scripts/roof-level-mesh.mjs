// Produce small before / after structural meshes for roof-level-audit.py.
// Only the roof surface counts. Caps and chimneys are observations above it.
import {readFileSync} from 'node:fs'
import {roofFootprint} from '../src/roof.js'
import {roofTop} from '../src/roof-level.js'
import {polygon} from '../src/map-mesh.js'
import {ground,evict,terrain} from '../src/terrain.js'

function surface(tile,building) {
  const [height,,pitched,rings]=building, outline=rings[0], levels=[]
  for (let i=0;i<outline.length;i+=Math.max(1,Math.floor(outline.length/16))*2)
    levels.push(ground(outline[i]/10,outline[i+1]/10))
  const base=levels.sort((a,b)=>a-b)[levels.length>>1]
  const original=base+height/10, corrected=roofTop(tile,rings,original)
  if (corrected===original) throw Error('Stale altitude cache at '+tile.key)
  function draw(top) {
    const eave=top-(pitched?Math.min(2,(top-base)*.2):0)
    const cover=roofFootprint(tile,rings,eave,top,0,base,0)
    const parts=[]
    if (cover) {
      cover.draw({face(a,b,c,d,colour,material,u,v,uv,attrs){
        if (material&&attrs[0]>=0) parts.push([a,b,c])
      }})
    } else if (pitched && rings.length===1 && outline.length===8) {
      const apex=[(outline[0]+outline[4])/20,top,(outline[1]+outline[5])/20]
      const point=i=>[outline[i]/10,eave,outline[i+1]/10]
      for (let i=0;i<8;i+=2) parts.push([point(i),point((i+2)%8),apex])
    } else polygon(rings,(a,b,c)=>parts.push([a,b,c].map(p=>[p.x,top,p.y])))
    return parts
  }
  return [draw(original),draw(corrected)]
}

for (const [key,index] of JSON.parse(readFileSync(0,'utf8'))) {
  const col=Math.round(key/1000), x=col*240+120, z=(key-1000*col)*240+120
  evict(x,z)
  const tile=terrain(x,z)
  process.stdout.write(JSON.stringify(surface(tile,tile.buildings[index]))+'\n')
}
