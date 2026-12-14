// Run node scripts/roof-check.mjs after packing the survey. Tests the game
// decoder and emitted geometry for every observed block, without WebGL.
import { unzlibSync } from 'fflate'
import roofs from '../src/map/roof.js'
import models from '../src/map/models.js'
import municipal from '../src/map/municipal.js'
import volumes from '../src/map/volumes.js'
import { ground, evict } from '../src/terrain.js'
import tiles from '../src/map/tiles.js'
import { unpack } from '../src/lyon.js'
import { footprintKey } from '../src/facades.js'
import { polygon } from '../src/map-mesh.js'
import { roofModel, roofFootprint, distantRoof } from '../src/roof.js'
import { roofTop } from '../src/roof-level.js'
import levels from '../src/map/roof-level.js'
import campus from '../src/map/campus-owners.js'
import campusExtra from '../src/map/campus-extra.js'

const stats={tiles:0,models:0,shells:0,pans:0,stacks:0,flues:0,units:0,lights:0,extraTriangles:0,
  sectioned:0,sectionTriangles:0,largestSection:0,joinedEdges:0}
const extension={meshes:0,roofSurveys:0,panTriangles:0,detailTriangles:0,osmFallback:0}
const alignment={active:0,fallback:0}
const loads=[]
const gableTint=0xedc4a0
let area=0, active, block, overhead=0, shellFaces=null
function check(value,message) {
  if (!value) throw new Error(active.key+' '+block+': '+message)
}

// Area alone misses a slit underneath a gable or between wings. Temporarily
// close the bottom at eave height and check every structural edge in 3D.
// Adjacent faces may subdivide a shared line differently, so count the
// intervals between consecutive vertices, including along light wells.
function checkJoints(faces,rings,eave) {
  const points=[], uses=new Map(), tol=1e-7
  function index(p) {
    const i=points.findIndex(q=>Math.abs(p[0]-q[0])<tol &&
      Math.abs(p[1]-q[1])<tol && Math.abs(p[2]-q[2])<tol)
    if (i>=0) return i
    return points.push(p)-1
  }
  for (const ring of rings) {
    const loop=[]
    for (let i=0;i<ring.length;i+=2) loop.push([ring[i]/10,eave,ring[i+1]/10])
    faces.push(loop)
  }
  for (const loop of faces.map(face=>face.map(index))) {
    let a=loop.at(-1)
    for (const b of loop) {
      if (a===b) continue
      const [x,y,z]=points[a], dx=points[b][0]-x, dy=points[b][1]-y, dz=points[b][2]-z
      const length2=dx*dx+dy*dy+dz*dz, cuts=[]
      for (let j=0;j<points.length;j++) {
        if (j===a || j===b) continue
        const [u,v,w]=points[j]
        const t=((u-x)*dx+(v-y)*dy+(w-z)*dz)/length2
        if (t>0 && t<1 && Math.abs(x+t*dx-u)<tol && Math.abs(y+t*dy-v)<tol &&
            Math.abs(z+t*dz-w)<tol) cuts.push([t,j])
      }
      cuts.sort((p,q)=>p[0]-q[0])
      cuts.push([1,b])
      for (const [,j] of cuts) {
        const id=Math.min(a,j)*points.length+Math.max(a,j)
        uses.set(id,(uses.get(id)??0)+1)
        a=j
      }
    }
  }
  for (const [id,count] of uses) {
    if (count!==2) check(false,'joint '+points[Math.floor(id/points.length)]+' to '+
      points[id%points.length]+' used '+count+' times')
  }
  stats.joinedEdges+=uses.size
}
const batch={
  face(a,b,c,d,colour,material,u,v,uv,attrs) {
    for (const p of d?[a,b,c,d]:[a,b,c]) check(p.length===3&&p.every(Number.isFinite),'coordinate')
    check(Number.isInteger(colour)&&colour>=0&&colour<=0xffffff,'colour')
    // Exclude decorative ridge caps (their folded bases sit inside the roof).
    if (shellFaces && (material ? attrs[0]>=0 : colour===gableTint))
      shellFaces.push(d?[a,b,c,d]:[a,b,c])
    if (material && attrs[0]>=0) {
      check(!d && uv.length===6 && attrs.length===6 && [...uv,...attrs].every(Number.isFinite),'UV')
      check(attrs[0]>=0 && attrs[0]<4 && attrs[1]>=0 && attrs[1]<=1,'material')
      stats.pans++
      area+=Math.abs((b[0]-a[0])*(c[2]-a[2])-(b[2]-a[2])*(c[0]-a[0]))*.5
    } else {
      overhead+=d?2:1
      if (d && colour===0xdac5ac) stats.stacks+=.25
      if (d && colour===0x473b32) stats.flues++
      if (d && colour===0x9fa7a7) stats.units++
      if (d && colour===0x364958) stats.lights++
    }
  }
}

for (const k of new Set([...Object.keys(roofs),...Object.keys(municipal),...Object.keys(levels)])) {
  const tile=active={key:Number(k)}
  const mesh=models[k]?unpack(models[k]):[]
  const parts=unpack(tiles[k])[3]
  const original=mesh.length, skipped=new Set()
  if (municipal[k]) {
    const [version,start,replaced,extra]=unpack(municipal[k])
    block='municipal'
    check(version===1 && start===original,'unexpected model offset')
    for (const [index,handle] of replaced) {
      check(parts[index] && footprintKey(parts[index][3])===handle,'stale replacement')
      skipped.add(index)
    }
    extension.meshes+=extra.length
    mesh.push(...extra)
  }
  if (!roofs[k]&&!levels[k]) continue
  const data=roofs[k]?unzlibSync(Buffer.from(roofs[k],'base64')):new Uint8Array(4)
  const nModels=data[0]|data[1]<<8, nShells=data[2]|data[3]<<8
  const stepped=volumes[k]?unpack(volumes[k]):{}
  const col=Math.round(tile.key/1000)
  evict(col*240+120,(tile.key-col*1000)*240+120)
  let city=0,shells=0,aligned=0
  overhead=0
  for (const [id,[bridge,xyz,indices]] of mesh.entries()) {
    if (bridge) continue
    block='model '+id
    const points=[]
    for (let i=0;i<xyz.length;i+=3) points.push(xyz.slice(i,i+3).map(v=>v/10))
    const cover=roofModel(tile,id,points,indices)
    if (!cover) continue
    city++
    check(distantRoof(tile,id)>0,'model LOD')
    const initial=stats.pans, start=overhead
    for (let i=0;i<indices.length;i+=3) {
      cover.face(batch,i,points[indices[i]],points[indices[i+1]],points[indices[i+2]])
    }
    cover.finish(batch)
    if (id>=original) {
      extension.roofSurveys++
      extension.panTriangles+=stats.pans-initial
      extension.detailTriangles+=overhead-start
    }
  }
  check(city===nModels, 'stale CityGML signature')
  for (const [index,[height,style,pitched,rings,name,clearance=0]] of parts.entries()) {
    if (name) continue
    block='shell '+footprintKey(rings)
    const ring=rings[0], levels=[]
    for (let i=0;i<ring.length;i+=Math.max(1,Math.floor(ring.length/16))*2)
      levels.push(ground(ring[i]/10,ring[i+1]/10))
    levels.sort((a,b)=>a-b)
    const datum=levels[levels.length>>1]
    const base=datum+clearance/10, initialTop=Math.max(base+.9,datum+height/10)
    const top=roofTop(tile,rings,initialTop)
    if (top!==initialTop) {
      const handle=footprintKey(rings)
      check(top>=base+2.2 && !clearance && !stepped[handle],'calibrated height or owner')
      check(!campus[k]?.includes(handle) && !campusExtra[k]?.includes(handle),'dedicated campus')
      aligned++
      alignment[skipped.has(index)?'fallback':'active']++
    }
    const eave=top-(pitched?Math.min(2,(top-base)*.2):0)
    const cover=roofFootprint(tile,rings,eave,top,0xbc7751,base,gableTint)
    if (!cover) continue
    shells++
    check(cover.eave>base && cover.eave<=top && distantRoof(tile,'f'+footprintKey(rings))>0,'eaves or LOD')
    if (skipped.has(index)) {
      extension.osmFallback++
      continue
    }
    stats.shells++
    area=0
    const initial=stats.pans+overhead
    if (cover.sectioned) shellFaces=[]
    cover.draw(batch)
    if (cover.sectioned) {
      check(!clearance && !stepped[footprintKey(rings)] && top===initialTop,'volume overlap')
      checkJoints(shellFaces,rings,cover.eave)
      shellFaces=null
      const count=stats.pans+overhead-initial
      stats.sectioned++
      stats.sectionTriangles+=count
      stats.largestSection=Math.max(stats.largestSection,count)
    }
    let target=0
    polygon(rings,(a,b,c)=>{target+=Math.abs((b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x))*.5})
    check(Math.abs(area-target)<.00001,'area '+area+' vs '+target)
  }
  check(shells===nShells,'stale footprint key')
  check(aligned===(levels[k]?.length??0)/8,'stale elevation or footprint checksum')
  stats.models+=city
  stats.tiles++
  stats.extraTriangles+=overhead
  loads.push({key:tile.key,triangles:overhead})
}
loads.sort((a,b)=>a.triangles-b.triangles)
console.log(stats)
console.log('Municipal subset and excluded OSM fallback records:',extension)
console.log('Calibrated absolute elevations:',alignment)
console.log('Added untextured triangles per tile (median, 95%, max):',
  loads[loads.length>>1],loads[Math.floor(.95*loads.length)],loads.at(-1))
