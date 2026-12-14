// Jacques Sapin, Lyon 1. The two large sports halls have different spans
// and a common low changing block. One material runs up all the surveyed
// roof steps without restarting a row of windows at each change of height.
import { DoubleSide, MeshLambertMaterial, RepeatWrapping } from 'three'
import { texture } from './graphics.js'
import { localPlan } from './campus-kit.js'
import { footprintKey } from './volume-profile.js'

let hall
function sportsHall() {
  // Four elevations in a single repeating bay, top to bottom. Opaque end
  // panels, recessed glazing between piers, curtain wall, service wing.
  const map=texture(192,1024,ctx=>{
    function panel(colour,x,y,w,h) {
      ctx.fillStyle=colour
      ctx.fillRect(x,y,w,h)
    }
    for(let i=0;i<4;i++) {
      ctx.save()
      ctx.translate(0,i*256)
      panel('#d2cfc0',0,0,192,256)
      for(let x=0;x<192;x+=48) {
        panel('#b5b4ab',x,0,2,256)
        panel('#e1ded1',x+2,0,1,256)
      }
      for(let y=44;y<230;y+=57)panel('#b6b5ad',0,y,192,2)
      if(i===1||i===2) {
        panel('#7a7a73',0,14,192,165)
        panel(i===2?'#405562':'#b8b8b0',9,21,174,146)
        const l=i===2?10:73,r=192-l
        panel('#283a43',l-5,20,r-l+10,151)
        for(let x=l;x<r;x+=23) {
          panel('#4b6677',x,24,20,71)
          panel('#718690',x,97,20,26)
          panel('#364957',x,126,20,40)
        }
        for(const x of [0,178]) {
          panel('#999e9b',x,10,14,242)
          panel('#e2e0d6',x+2,10,10,242)
        }
        panel('#777f81',0,169,192,8)
        panel('#dedace',0,168,192,3)
      } else if(i===3) {
        panel('#374852',15,66,162,69)
        for(let x=19;x<174;x+=39)panel('#537183',x,71,36,59)
        panel('#ede9df',9,135,174,6)
      }
      panel('#9b9d98',0,229,192,27)
      panel('#a6a7a1',0,0,192,17)
      panel('#f3eee1',0,4,192,8)
      ctx.restore()
    }
  })
  map.wrapS=RepeatWrapping
  const material=new MeshLambertMaterial({map,side:DoubleSide})
  material.userData.wall=true
  return material
}

export function campusStyle(tile,rings) {
  if(tile.key!==8989 || footprintKey(rings)!==9795923)return null
  return hall??=sportsHall()
}

// Keep the normal clipping and wall batching underneath. The UV elevation
// comes from the complete hall, including the low walls below each terrace.
export function campusCladding(batch,material) {
  return {face(a,b,c,d,...args) {
    if(!d || a[1]===c[1])return batch.face(a,b,c,d,...args)
    const [x,z]=localPlan((a[0]+b[0])/2-2182.11,(a[2]+b[2])/2+2623)
    const [u,v]=localPlan(b[0]-a[0],b[2]-a[2])
    const along=Math.abs(u)>Math.abs(v)
    const west=x<66.4 && z<34.6,south=x>66.5 && z>55.25,east=x>81.8 && z<43.8
    const top=west||south?177.7:east?174.5:z>55.25||x>81.8?172.1:170.4
    const band=west?along?1:0:south||east?along?0:2:3
    const repeats=Math.max(1,Math.round(Math.hypot(u,v)/(band===1?6:band===2?5:3.2)))
    const at=y=>1-(band+.98-.96*Math.max(0,Math.min(1,(y-167.25)/(top-167.25))))/4
    const low=at(a[1]),high=at(c[1])
    return batch.face(a,b,c,d,0xffffff,material,1,1,[0,low,repeats,low,repeats,high,0,high])
  }}
}
