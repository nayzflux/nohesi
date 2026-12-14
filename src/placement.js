import { addSportsSolids, sportsFootprint } from './sports.js'
import { addLugdunumSolids, isLugdunumFootprint } from './lugdunum.js'
import { squareOccupied } from './squares.js'
import { isRhonePoolModel, addRhonePoolSolids } from './rhone-pool.js'
import { isParillyFootprint, addParillySolids } from './parilly.js'
import { addFourviereSolids } from './fourviere.js'
import { fitTree } from './tree-clearance.js'
import { landmarkMask, originalBlocks } from './landmark-cuts.js'
import { landmarkBlocks } from './map/landmark-extra.js'
import { recessedContact } from './recess.js'
import { nearbySegments, nearest, road, width, walkWidth, segmentAt, wrap } from './road.js'
import { terrain, landHeight, walkHeight, ground, inWater } from './terrain.js'
import { inventoryProfile, inventoryYaw, inventoryFits } from './inventory.js'
import { volume, obstructs } from './clearance.js'
import { size } from './lyon.js'
import { addCampusSolids, isCampusModel, isCampusShell, campusOccupied } from './campus.js'
import { addCampusLinkSolids, campusLinkOccupied } from './campus-links.js'
import { addCampusGroundSolids, insideCourt } from './campus-grounds.js'
import { addStationSolids, stationMask, stationFootprint } from './railway-stations.js'
import { stock } from './municipal.js'
import { projectShell } from './building-topology.js'
import official from './map/benches.js'
import garden from './map/squares-garden.js'
import { roofTop } from './roof-level.js'
import { volumeProfile } from './volume-profile.js'
import { blockedByFence } from './enclosures.js'
import { entryDirection, signalFor } from './signals.js'
import { signage } from './signs.js'
import { stationTracks, crossesTrack, onPlatform, tramPlatform, tramMarker,
  coveredPlatform, platformSurvey, stopAxis } from './stations.js'

// Use the same coordinates as the visible buildings, including courtyard
// holes. Index the projected triangles, not the convex hull of a large block.
const bearings={...garden.bearings,...official}
const cell=16
const cache=new WeakMap()
export function buildings(tile) {
  return stock(tile).models
}

// Preserve the indices of every surviving triangle for the photo survey.
// A single CityGML block can contain a landmark and ordinary neighbours.
export function shellMask(tile,id,xyz,indices) {
  if(isCampusShell(tile,id,xyz)||isRhonePoolModel(tile,xyz))return true
  const landmark=landmarkMask(tile,id,xyz,indices)
  if(landmark===true)return true
  const station=stationMask(tile,id,xyz,indices)
  if(!station||!landmark)return station||landmark
  return landmark.map((bit,i)=>bit|station[i])
}

export function visibleShell(tile,id,xyz,indices) {
  const hidden=shellMask(tile,id,xyz,indices)
  return hidden===true?[]:hidden?indices.filter((_,i)=>!hidden[Math.floor(i/3)]):indices
}

export function footprints(tile) {
  return stock(tile).footprints
}

// Partial crowns (sheds, lanterns and rooftop plant) can share a terrace
// with the next storey. Keep their projections separate so the peak of one
// wing cannot turn every lower roof into a wall. Scale x,z to ring units.
function crownSolids(add, floor, [points,indices]) {
  for(let i=0;i<indices.length;i+=3) {
    const a=points[indices[i]],b=points[indices[i+1]],c=points[indices[i+2]]
    const roof=Math.max(a[1],b[1],c[1])/100
    add([[a[0]/1000,a[2]/1000,b[0]/1000,b[2]/1000,c[0]/1000,c[2]/1000]],floor,roof)
  }
}

function solids(tile) {
  const owner=stock(tile)
  if(cache.has(owner))return cache.get(owner)
  const grid=new Map()
  function add(rings,base,top,owner=rings) {
    const ring=rings[0]
    let a=Infinity,b=Infinity,c=-Infinity,d=-Infinity
    for(let i=0;i<ring.length;i+=2){
      a=Math.min(a,ring[i]);b=Math.min(b,ring[i+1])
      c=Math.max(c,ring[i]);d=Math.max(d,ring[i+1])
    }
    if(c-a<.25||d-b<.25)return
    const block={rings,base,top,a,b,c,d,owner}
    for(let i=Math.floor(a/(10*cell));i<=Math.floor(c/(10*cell));i++)
      for(let j=Math.floor(b/(10*cell));j<=Math.floor(d/(10*cell));j++){
        const key=i*4096+j
        if(!grid.has(key))grid.set(key,[])
        grid.get(key).push(block)
      }
  }
  for(const [h,,,rings,,clearance=0,piers] of footprints(tile)){
    if(isCampusModel(tile,rings)||isParillyFootprint(tile,rings)||sportsFootprint(tile,rings)||stationFootprint(tile,rings)||isLugdunumFootprint(tile,rings))continue
    const base=ground(rings[0][0]/10,rings[0][1]/10)
    const stepped=!clearance && volumeProfile(tile,rings,null,h/10)
    if(stepped) {
      let floor=stepped.top
      add(rings,Math.min(base,stepped.base)-3,floor)
      for(const [dm,parts,,crown] of stepped.levels) {
        // A measured tower-wide area keeps the original full-height hull.
        const partial=crown?.[4]===null
        const roof=crown&&!partial?stepped.peak:dm/10
        for(const part of parts)add(part,floor,roof)
        if(partial)crownSolids(add,roof,crown)
        floor=roof
      }
    } else {
      const top=clearance?base+h/10:roofTop(tile,rings,base+h/10)
      add(rings,base+clearance/10-(clearance?0:3),top)
    }
    for(const part of piers??[])add(part,base-3,base+clearance/10)
  }
  for(const [id,[bridge,xyz,all]] of buildings(tile).entries()){
    if(bridge)continue
    const indices=visibleShell(tile,id,xyz,all)
    if(!indices.length)continue
    // A landmark or station may mask a subset of a block. In that case
    // recompute from the surviving shell and never restore the retired faces.
    const packed=indices===all ? owner.hulls?.[id] : null
    const [low,high,faces]=packed??projectShell(xyz,indices)
    for(const face of faces){
      const i=3*face
      const a=indices[i]*3,b=indices[i+1]*3,c=indices[i+2]*3
      add([[xyz[a],xyz[a+2],xyz[b],xyz[b+2],xyz[c],xyz[c+2]]],low/10-.45,high/10,xyz)
    }
  }
  for(const [rings,base,top] of landmarkBlocks[tile.key]??[])add(rings,base,top)
  addRhonePoolSolids(tile,add)
  addCampusSolids(tile,add)
  addSportsSolids(tile,add)
  addCampusGroundSolids(tile,add)
  addCampusLinkSolids(tile,add)
  addStationSolids(tile,add)
  addLugdunumSolids(tile,add)
  addFourviereSolids(tile,add)
  addParillySolids(tile,add)
  for(const [rings,base,top] of originalBlocks[tile.key]??[])add(rings,base,top)
  cache.set(owner,grid)
  return grid
}

function overlaps(x,z,radius,block) {
  if(x+radius<block.a||x-radius>block.c||z+radius<block.b||z-radius>block.d)return false
  let inside=false
  for(const ring of block.rings)for(let i=0,j=ring.length-2;i<ring.length;j=i,i+=2){
    const a=ring[i],b=ring[i+1],dx=ring[j]-a,dz=ring[j+1]-b
    if((b>z)!==(ring[j+1]>z) && x<a+(z-b)*dx/dz)inside=!inside
    const t=Math.max(0,Math.min(1,((x-a)*dx+(z-b)*dz)/(dx*dx+dz*dz||1)))
    if((x-a-t*dx)**2+(z-b-t*dz)**2<radius*radius)return true
  }
  return inside
}

export function inBuilding(x,z,y,radius=.15,height=2.2) {
  for (let i=Math.floor((x-100-radius)/size);i<=Math.floor((x+100+radius)/size);i++){
    for(let j=Math.floor((z-100-radius)/size);j<=Math.floor((z+100+radius)/size);j++){
      const tile=terrain(i*size,j*size)
      if(!tile)continue
      const grid=solids(tile)
      for(let u=Math.floor((x-radius)/cell);u<=Math.floor((x+radius)/cell);u++)
        for(let v=Math.floor((z-radius)/cell);v<=Math.floor((z+radius)/cell);v++){
          const list=grid.get(u*4096+v)
          if(!list)continue
          for(const block of list) {
            if(block.base<y+height && block.top>y+.05 && overlaps(x*10,z*10,radius*10,block))return true
          }
        }
    }
  }
  return false
}

// Deepest contact of a disc with the walls around it: the direction that
// frees it and by how much. Courtyards stay open, as drawn.
export function blockAt(x,z,y,radius=.9,height=1.3) {
  let best
  // An entire building is stored with its centroid. A facade can belong
  // to the tile across the street even if the car is well inside this tile.
  for(let i=Math.floor((x-100-radius)/size);i<=Math.floor((x+100+radius)/size);i++)
    for(let j=Math.floor((z-100-radius)/size);j<=Math.floor((z+100+radius)/size);j++){
      const tile=terrain(i*size,j*size)
      if(tile)best=contact(solids(tile),x,z,y,radius,height,best)
    }
  if(!best)return
  // Projected roof triangles include the space under a recessed facade.
  // Limit a contact by the same road prism as streetWalls, including its
  // elevation. A roof above an arcade must not act as a wall on the road.
  for(const q of nearbySegments(x,z,18)){
    const u=x-q.a.x,v=z-q.a.z
    const t=u*q.dx+v*q.dz
    if(t<-.28 || t>q.len+.28)continue
    const rise=y-q.a.y-t*q.grade
    if(rise<-.38 || rise+height>(q.tunnel?6.05:4.15))continue
    const a=q.a.half??q.width,b=q.b.half??q.width
    const lateral=v*q.dx-u*q.dz
    const free=a+(b-a)*t/q.len+.28-Math.abs(lateral)
    if(free>=radius)return
    if(free<0 || radius-free>=best.depth)continue
    const side=Math.sign(lateral)
    best={nx:q.dz*side,nz:-q.dx*side,depth:radius-free}
  }
  return best
}

function contact(grid,x,z,y,radius,height,best) {
  const X=x*10,Z=z*10,R=radius*10
  for(let u=Math.floor((x-radius)/cell);u<=Math.floor((x+radius)/cell);u++)
    for(let v=Math.floor((z-radius)/cell);v<=Math.floor((z+radius)/cell);v++){
      for(const block of grid.get(u*4096+v)??[]) {
        if(block.base>=y+height || block.top<=y+.3)continue
        if(X+R<block.a||X-R>block.c||Z+R<block.b||Z-R>block.d)continue
        let inside=false,near=Infinity,px=0,pz=0
        for(const ring of block.rings)for(let i=0,j=ring.length-2;i<ring.length;j=i,i+=2){
          const a=ring[i],b=ring[i+1],dx=ring[j]-a,dz=ring[j+1]-b
          if((b>Z)!==(ring[j+1]>Z) && X<a+(Z-b)*dx/dz)inside=!inside
          const t=Math.max(0,Math.min(1,((X-a)*dx+(Z-b)*dz)/(dx*dx+dz*dz||1)))
          const ex=X-a-t*dx,ez=Z-b-t*dz,d=ex*ex+ez*ez
          if(d<near){near=d;px=ex;pz=ez}
        }
        const d=Math.sqrt(near)
        if(!inside && d>=R)continue
        const depth=(inside?R+d:R-d)/10
        if(best && best.depth>=depth)continue
        const sign=inside?-1:1,n=d||1
        const hit=recessedContact(block.owner,x,z,y,radius,height,{nx:sign*px/n,nz:sign*pz/n,depth})
        if(hit && (!best || hit.depth>best.depth))best=hit
      }
    }
  return best
}

const sizes={
  fire_hydrant:[.48,.95,.48],
  tree:[.58,4.4,.58],wood:[.56,4.5,.56],bench:[.62,1,1.98],waste_basket:[.52,1,.52],
  bicycle_parking:[.97,1.45,1.68],bus_stop:[1.5,3.02,3.35],tram_stop:[.26,3.02,.81],
  subway_entrance:[.8,3,.6],traffic_signals:[.54,3.6,.64],street_lamp:[.36,6.8,.36],
  sign:[.78,2.65,.24],stop:[.76,2.6,.25],give_way:[.88,2.7,.24],bollard:[.2,1.02,.2]
}

// Bench faces -u in the model. OSM bearings run clockwise from north (-z).
// Without a surveyed direction, face the closest path or street, with the
// seat parallel to it even where the mapped point lies on the centreline.
export function seatYaw(tile,X,Z,street) {
  const bearing=bearings[X+','+Z]
  if(bearing!==undefined)return bearing*Math.PI/180+Math.PI/2
  const x=X/10,z=Z/10
  let best=Math.min(10,street?.distance??Infinity)
  let yaw
  for(const [kind,,bridge,line] of tile.paths) {
    if(bridge || !['footway','path','pedestrian','bankWalk'].includes(kind))continue
    for(let i=2;i<line.length;i+=2){
      const ax=line[i-2]/10,az=line[i-1]/10
      const dx=line[i]/10-ax,dz=line[i+1]/10-az
      const length=dx*dx+dz*dz
      if(length<.01)continue
      const t=Math.max(0,Math.min(1,((x-ax)*dx+(z-az)*dz)/length))
      const gap=Math.hypot(x-ax-t*dx,z-az-t*dz)
      if(gap>=best)continue
      best=gap
      yaw=Math.atan2(dx,-dz)+((z-az)*dx-(x-ax)*dz<0?Math.PI:0)
    }
  }
  return yaw
}

// Plan platforms before the poles, benches and trees. A neighbouring tile
// must leave space for the ends of the same platform even if loaded first.
const stations=new WeakMap()
function platformsOn(tile) {
  const cached=stations.get(tile)
  if(cached && cached.borders===tile.borders)return cached.list
  const list=[]
  const stops=tile.points.filter(p=>p[0]==='tram_stop')
  for(const point of stops){
    const [kind,X,Z]=point
    const site=tramPlatform(X/10,Z/10,stationTracks(tile),list,inBuilding)
    const id=kind+':'+X+','+Z
    if(site)list.push({...site,id,key:tile.key,point,kind,compact:false})
  }
  // Both positions can refer to one island. Associate the other direction
  // after placement so either of the two tracks can supply the best fit.
  for(const a of list)if(a.platform.island)for(const point of stops){
    if(list.some(b=>b.point===point))continue
    const [kind,X,Z]=point,x=X/10,z=Z/10
    if(Math.hypot(x-a.x,z-a.z)>=17)continue
    const survey=platformSurvey(x,z,stopAxis(x,z,stationTracks(tile)))
    if(survey?.id===a.platform.source)(a.shared??=[]).push(kind+':'+X+','+Z)
  }
  stations.set(tile,{borders:tile.borders,list})
  return list
}

export function placement(tile) {
  const claimed=[]
  const platforms=platformsOn(tile).slice()
  for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++){
    if(!i&&!j)continue
    const other=terrain(tile.x0+i*size,tile.z0+j*size)
    if(other?.points.some(([kind,x,z])=>kind==='tram_stop' &&
      Math.abs(x/10-tile.x0-size/2)<size/2+42 && Math.abs(z/10-tile.z0-size/2)<size/2+42)){
      platforms.push(...platformsOn(other))
    }
  }
  let tracks
  const transit=([kind])=>kind==='bus_stop'||kind==='tram_stop'||kind==='subway_entrance'
  const ordered=tile.points.filter(p=>p[0]==='tram_stop').concat(
    tile.points.filter(p=>transit(p)&&p[0]!=='tram_stop'),tile.points.filter(p=>!transit(p)))
  function place(point,compact=false) {
    if(compact && point[7]?.fitting)point=point.slice(0,7)
    const [kind,X,Z,extra]=point
    if(!transit(point)) {
      const margin=kind==='tree'||kind==='wood'?2:0
      if(campusOccupied(X/10,Z/10,margin)||campusLinkOccupied(X/10,Z/10,margin))return
    }
    if((kind==='drinking_water'||kind==='bench') && squareOccupied(X/10,Z/10))return
    if(kind==='wood' && insideCourt(X/10,Z/10))return
    const light=kind==='traffic_signals'?signalFor(X,Z):undefined
    if(kind==='traffic_signals' && !light)return
    const approach=light && road(light.s)
    const profile=inventoryProfile(point)
    const rental=kind==='velov' && point[7]?.station
    if(!sizes[kind] && kind!=='drinking_water' && !profile)return
    if((kind==='stop' && extra) || (kind==='sign' && !signage(extra).length))return
    const originalX=profile?.[3]??X/10,originalZ=profile?.[4]??Z/10
    const id=kind+':'+X+','+Z
    const stop=kind==='tram_stop'||kind==='bus_stop'
    if(stop||profile)tracks??=stationTracks(tile)
    if(kind==='tram_stop'){
      // The surface map omits tram tracks inside buildings. Never put
      // their totems on a roof or on the next road (Perrache).
      if(coveredPlatform(originalX,originalZ))return
      const anchor=platforms.find(a=>a.id===id || a.shared?.includes(id))
      if(anchor){
        if(!claimed.includes(anchor))claimed.push(anchor)
        return anchor
      }
      compact=true
    }
    const tree=kind==='tree'||kind==='wood'
    const sign=kind==='traffic_signals'||kind==='stop'||kind==='give_way'||kind==='sign'
    if(!compact&&transit(point)&&point[5]===0)compact=true
    const [w,h,d]=compact?[.26,3.01,.81]:profile??sizes[kind]??[.6,1.13,.6]
    const radius=tree?Math.max(.23,(Number(extra)||8)*.015+.1):Math.max(w,d)/2
    const base=ground(originalX,originalZ)
    const p=nearest(originalX,originalZ,-1,18,-1,undefined,q=>!q.tunnel &&
      (Math.abs(q.a.y-base)<(q.bridge?2.45:3.75)))
    const facing=kind==='bench'?seatYaw(tile,X,Z,p):undefined
    if(kind==='wood' && p && p.distance<width(p.s)+1.4)return
    if(tree && p && p.distance<width(p.s)-1.4)return
    function attempt(x,z,yaw,side) {
      // Markers projected onto the road centreline are snapped to the
      // approach curb. Keep poles, furniture and the entire shelter clear.
      const y=walkHeight(x,z,base)
      if(approach) {
        // The surveyed pole can be nearer a crossing street. Face the
        // direction that actually receives this light, on the same deck.
        if(Math.abs(y-approach.y)>1.65)return
        yaw=approach.yaw+(light.dir<0?Math.PI:0)
        side=Math.sign((x-approach.x)*Math.cos(yaw)+(z-approach.z)*Math.sin(yaw))||side
      }
      if(facing!==undefined){yaw=facing;side=1}
      if(profile) {
        if(kind!=='bench'||bearings[X+','+Z]===undefined)yaw=inventoryYaw(point,yaw,side)
        side=1
      }
      if(Math.abs(y-base)>3.2 || !Number.isFinite(y))return
      if(platforms.some(a=>onPlatform(a,x,z,radius+.1)))return
      // The baked dock row is a rigid assembly. Its individual thin
      // upright hitboxes fit closer than the bounding circles of the bikes.
      if(claimed.some(a=>!a.platform && !(rental && a.point?.[7]?.station===rental)
        && (a.x-x)**2+(a.z-z)**2 < (radius+(rental&&a.kind==='bicycle_parking'?1.27:a.radius)+.1)**2))return
      if(sign&&!light&&point[8]?.heading!==undefined)yaw=point[8].heading
      else {
        const noEntry=kind==='sign' && /^(?:fr:)?(?:b1|no_entry)(?:[,;(]|$)/i.test(extra) && entryDirection(p)
        if(noEntry ? noEntry<0 : sign && !light && side<0 && !p?.segment.one){yaw+=Math.PI;side=-side}
      }
      const box=volume(x,y+h/2,z,tree?2*radius:w,h,tree?2*radius:d,yaw)
      if(obstructs(box,.16,-.32,4.2) || (stop||profile)&&crossesTrack(box,tracks))return
      if(inBuilding(x,z,y,tree?radius+.18:w*.51,h))return
      if((kind==='bench'||profile) && blockedByFence(x,z,y,yaw,w,d,h))return
      if(profile && (inWater(x,z)||!inventoryFits(point,x,y,z,yaw,walkHeight,inBuilding)))return
      if(!profile&&d>1.3)for(const dir of [-1,1]) {
        const a=x+Math.sin(yaw)*d*.46*dir,b=z-Math.cos(yaw)*d*.46*dir
        if(inBuilding(a,b,y,w*.47,h) || Math.abs(walkHeight(a,b)-y)>.29)return
      }
      if(tree && landHeight(x,z)<y-1.6 && !p)return
      const anchor={x,z,radius,y,kind,compact,yaw,side,point,id,key:tile.key}
      if(tree&&!fitTree(anchor,tile))return
      claimed.push(anchor)
      return anchor
    }
    const side=p&&sign&&Math.abs(p.offset)<.35&&!p.segment.one&&point[8]?.dir ? point[8].dir : p?.offset<0?-1:1
    if((kind==='traffic_signals'||kind==='street_lamp'||kind==='fire_hydrant') && point[6]){
      const [x,z,face]=point[6]
      const surveyed=attempt(x,z,p?.yaw??0,face||side)
      if(surveyed)return surveyed
    }
    if(kind==='tram_stop'){
      const marker=tramMarker(originalX,originalZ,tracks,attempt)
      if(marker)return marker
    }
    // Never detach a dock from a missing terminal or move part of a row
    // to the opposite kerb when the latest terrain no longer fits.
    if(rental && point[7].role && !claimed.some(a=>a.point?.[7]?.station===rental))return
    const keep=attempt(originalX,originalZ,p?.yaw??0,side)
    if(point[7]?.fitting>=3)return keep
    if(keep || kind==='wood' || rental)return keep
    if(kind==='bench') {
      // Slight survey offsets can put the seat through the park railings.
      // Keep its bearing and try the grass side first, away from the road.
      const yaw=facing??p?.yaw??0
      const normal=p?.yaw??yaw
      for(const gap of [.55,1.05,1.55,-.55,-1.05,-1.55]){
        const seat=attempt(originalX+side*gap*Math.cos(normal),originalZ+side*gap*Math.sin(normal),yaw,side)
        if(seat)return seat
      }
    }
    const fallback=()=>{
      if(!transit(point))return
      if(!compact)return place(point,true)
      // Some platforms are on a plaza, in a bus terminal or by a turning
      // circle. Look for an unobstructed pole position on the same side.
      for(const r of [.8,1.6,2.4,3.6,5.2,7.2,9,12])for(let i=0;i<16;i++){
        const yaw=(p?.yaw??0)+i*Math.PI/8
        const x=originalX+r*Math.cos(yaw),z=originalZ+r*Math.sin(yaw)
        if(kind!=='tram_stop' && p && Math.abs(p.offset)>.3 && (p.offset+(x-originalX)*Math.cos(p.yaw)+
            (z-originalZ)*Math.sin(p.yaw))*side<0)continue
        const pick=attempt(x,z,p?.yaw??0,side)
        if(pick)return pick
      }
      // A central bus platform may be narrower than the car lanes in
      // the fitted road model. Only if the platform is unusable, resolve
      // a marker on the surveyed outer sidewalk of the SAME carriageway.
      // Never cross to the other direction of travel or across a junction.
      if(kind!=='bus_stop'||!p?.segment.one||side>0||p.distance>=width(p.s)||
         p.segment.fast||p.segment.private||!(p.segment.section?.[1]>0))return
      for(const shift of [0,-.8,.8,-1.7,1.7,-2.8,2.8]){
        const s=wrap(p.s+shift), q=segmentAt(s)
        if(q.id!==p.segment.id||!q.one||q.tunnel||q.bridge!==p.segment.bridge||
            !(q.section?.[1]>0)||Math.cos(q.yaw-p.yaw)<.96)continue
        const walk=walkWidth(q,1,(s-q.s)/q.len)
        if(walk<.76)continue
        for(const gap of [.51,.92,1.38,1.88]){
          if(gap>walk-.19)break
          const a=road(s,width(s)+gap)
          if(Math.hypot(a.x-originalX,a.z-originalZ)>8.5||Math.abs(a.y-base)>1.2||
              inWater(a.x,a.z)||blockedByFence(a.x,a.z,a.y,q.yaw,w,d,h))continue
          const pick=attempt(a.x,a.z,q.yaw,1)
          if(pick)return pick
        }
      }
    }
    if(!p)return fallback()
    const edge=width(p.s)
    if(p.distance>edge+4.4 || tree && p.distance>edge+1.5)return fallback()
    const shifts=sign?[0,-1.2,-2.5,-4,1.3,2.5,-6]:tree?[0,.86,-.86]:
      compact?[0,-.8,.8,-1.75,1.75,-3,3,-4.8,4.8,-6.5,6.5]:[0,-1.25,1.25,-2.65,2.65]
    for(const shift of shifts){
      const s=wrap(p.s+shift)
      const q=segmentAt(s)
      if(q.tunnel || Math.abs(q.a.y-base)>3.5)continue
      const signSide=sign && q.one && Math.abs(p.offset)<.35?1:side
      const walk=walkWidth(q,signSide,(s-q.s)/q.len)
      const offset=width(s)+Math.max(w*.5+.27,Math.min(walk*.6,compact?.56:sign?.67:1.04))
      const pos=road(s,signSide*offset)
      const pick=attempt(pos.x,pos.z,q.yaw,signSide)
      if(pick)return pick
    }
    return fallback()
  }
  return {place,claimed,ordered}
}

// The renderer and simulation use one set of anchors. Keep broken objects
// in this plan so removing one never relocates anything next to it.
// In small steps, so the furniture of a tile can be placed over several frames.
export function* fixtureSteps(tile) {
  if(tile.claimed && tile.fixtureBorders===tile.borders && tile.fixtureStock===stock(tile))return tile.claimed
  const {place,claimed,ordered}=placement(tile)
  let placed=0
  for(const point of ordered){
    place(point)
    yield
  }
  const controls=tile.points.filter(([kind])=>kind==='traffic_signals'||kind==='stop'||kind==='give_way')
  for(const [kind,X,Z] of tile.points) {
    if(kind!=='crossing'||(X+Z)%2)continue
    if(controls.some(([,A,B])=>(A-X)**2+(B-Z)**2<240**2))continue
    const q=nearest(X/10,Z/10,-1,9,-1,undefined,q=>!q.tunnel)?.segment
    if(q&&!q.fast&&!q.private&&q.lanes>=2)place(['sign',X,Z,'C20a'])
  }
  tile.fixtureBorders=tile.borders
  tile.fixtureStock=stock(tile)
  tile.claimed=claimed
  return claimed
}

export function fixtures(tile) {
  const steps=fixtureSteps(tile)
  let step
  do step=steps.next()
  while(!step.done)
  return step.value
}
