// Verify the compiled geometry, including the actual near/far renderer,
// against the current road volumes. The LAS cache isn't needed here.
import {terrain,ground,evict} from '../src/terrain.js'
import {reserve,prism,roadCandidates} from '../src/clearance.js'
import {size,unpack} from '../src/lyon.js'
import {volumeProfile,drawVolumes} from '../src/volumes.js'
import data from '../src/map/volumes.js'
import terraces from '../src/map/terraces.js'
import {footprintKey} from '../src/volume-profile.js'

const tally={records:0,loaded:0,stepped:0,parapets:0,upperParapets:0,additionalStoreys:0,
  tiers:0,nearTriangles:0,farTriangles:0,outside:0,obstructions:0,degenerate:0,
  stale:0,underRoof:0,missingCap:0,crowns:0,masts:0}
const settings={margin:.28,bottom:-.38,top:4.15,tunnelTop:6.05}
const material={userData:{storey:3.4}}
const links=[]

function inside(x,z,rings) {
  let result=false
  for(const ring of rings)for(let i=0,j=ring.length-2;i<ring.length;j=i,i+=2) {
    const ax=ring[i]/10,az=ring[i+1]/10,bx=ring[j]/10,bz=ring[j+1]/10
    if((az>z)!==(bz>z)&&x<ax+(bx-ax)*(z-az)/(bz-az))result=!result
  }
  return result
}
function area(parts) {
  let sum=0
  for(const rings of parts)for(const [id,ring] of rings.entries()) {
    let a=0
    for(let i=0,j=ring.length-2;i<ring.length;j=i,i+=2)
      a+=ring[i]*ring[j+1]-ring[i+1]*ring[j]
    sum+=Math.abs(a)/200*(id?-1:1)
  }
  return sum
}
function nested(parts,below) {
  for(const rings of parts)for(const ring of rings)for(let i=0;i<ring.length;i+=2) {
    const j=(i+2)%ring.length
    for(const t of [0,.5]) {
      const x=(ring[i]*(1-t)+ring[j]*t)/10, z=(ring[i+1]*(1-t)+ring[j+1]*t)/10
      if(!below.some(r=>inside(x,z,r)))tally.outside++
    }
  }
}
function inspect(volume,rings,far) {
  let highest=0, area=0
  function tri(a,b,c) {
    tally[far?'farTriangles':'nearTriangles']++
    const x=b[0]-a[0],y=b[1]-a[1],z=b[2]-a[2]
    const X=c[0]-a[0],Y=c[1]-a[1],Z=c[2]-a[2]
    const projected=Math.abs(x*Z-z*X)*.5
    if(!Number.isFinite(projected)||Math.hypot(y*Z-z*Y,x*Y-y*X,projected)<1e-8) {
      if(tally.degenerate<3)console.error('Degenerate face',volume.tile.key,far,a,b,c)
      tally.degenerate++
    }
    highest=Math.max(highest,a[1],b[1],c[1])
    area+=projected
    if(far)return
    for(const q of roadCandidates([a,b,c],.26,-.36,6.03))
      if(prism([a,b,c],q,.26,-.36,q.tunnel?6.03:4.13))tally.obstructions++
  }
  const raw={face(a,b,c,d){tri(a,b,c);if(d)tri(a,c,d)},prop(){}}
  drawVolumes(far?raw:reserve(raw,settings),volume,rings,0xaabbcc,0x776666,material,far)
  return {highest,area}
}

for(const key of new Set([...Object.keys(data),...Object.keys(terraces)])) {
  const i=Math.round(+key/1000),j=+key-i*1000
  const x=(i+.5)*size,z=(j+.5)*size
  evict(x,z)
  const tile=terrain(x,z)
  const secondary=terraces[key]?unpack(terraces[key]):{}
  tally.records+=(data[key]?Object.keys(unpack(data[key])).length:0)+Object.keys(secondary).length
  for(const [h,, ,rings,name,clearance] of tile.buildings) {
    if(clearance)continue
    const distant=volumeProfile(tile,rings,null,h/10)
    if(!distant)continue
    const samples=[],ring=rings[0]
    for(let i=0;i<ring.length;i+=Math.max(1,Math.floor(ring.length/16))*2)
      samples.push(ground(ring[i]/10,ring[i+1]/10))
    samples.sort((a,b)=>a-b)
    const base=samples[samples.length>>1]
    const volume=volumeProfile(tile,rings,base,h/10)
    if(!volume){tally.stale++;continue}
    tally.loaded++
    if(volume.rim) {
      tally.parapets++
      nested([[volume.rim[1]]],[rings])
    }
    if(volume.levels.length)tally.stepped++
    let floor=volume.top, below=[rings], expected=area(below)
    if(floor-base<(secondary[footprintKey(rings)]?2.59:4.2))tally.underRoof++
    for(const [y,parts,rims,cap] of volume.levels) {
      nested(parts,below)
      if(rims)for(const [j,rim] of rims.entries())if(rim) {
        tally.upperParapets++
        nested([[rim[1]]],[parts[j]])
      }
      const rise=y/10-floor
      if(rise<2)tally.underRoof++
      tally.additionalStoreys+=Math.round(rise/3.3)
      floor=y/10
      below=parts
      expected+=area(parts)
      if(cap){
        tally.crowns++
        expected+=cap[4]
        for(const [x,h,z] of cap[0]) {
          if(!inside(x/10000,z/10000,rings))tally.outside++
          if(h/100<=floor)tally.underRoof++
        }
        if(cap[3]){
          tally.masts++
          expected+=.04
        }
      }
      tally.tiers++
    }
    const near=inspect(volume,rings,false), far=inspect(distant,rings,true)
    if(Math.abs(far.area-expected)>.01||Math.abs(far.highest-volume.peak)>.01||near.highest<volume.peak-.01)tally.missingCap++
    links.push({key,x:ring[0]/10,z:ring[1]/10,base,h:volume.peak-base,rise:volume.peak-volume.top,tiers:volume.levels.length})
  }
}
console.log(JSON.stringify({tally,largest:links.sort((a,b)=>b.rise-a.rise).slice(0,10)},null,2))
if(!tally.loaded||tally.loaded!==tally.records||tally.outside||tally.obstructions||tally.stale||
  tally.underRoof||tally.missingCap||tally.degenerate)process.exitCode=1
