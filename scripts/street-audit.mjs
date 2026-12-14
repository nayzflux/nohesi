import { dressed, pebbles, pavers } from '../src/setts.js'
import { decodeSurveyWalls, drawSurveyWall } from '../src/survey-walls.js'
import { lanes } from '../src/pavement.js'
import { contains } from '../src/polygons.js'
import { decal } from '../src/map-mesh.js'
import { paint } from '../src/markings.js'
import { prism, volume } from '../src/clearance.js'
import { roadTiles } from '../src/road.js'
import { surfaceY } from '../src/surface.js'
import { drawRetaining } from '../src/retaining.js'
import { unpackStreets } from '../src/street-pack.js'

// A grid of actual segment extents: the neighbour responsible for an intrusion
// may have been baked into another tile. Keep this independent of render order.
export function roadIndex(lists=roadTiles.values()){
  const index=new Map()
  for(const list of lists)for(const q of list) {
    const {a,b}=q
    const w=Math.max(a.half??q.width,b.half??q.width)
    const box={q,left:Math.min(a.x,b.x)-w,right:Math.max(a.x,b.x)+w,
      near:Math.min(a.z,b.z)-w,far:Math.max(a.z,b.z)+w,
      low:Math.min(a.y,b.y),high:Math.max(a.y,b.y)}
    for(let i=Math.floor(box.left/16);i<=Math.floor(box.right/16);i++)
      for(let j=Math.floor(box.near/16);j<=Math.floor(box.far/16);j++){
        const key=i*10000+j
        if(!index.has(key))index.set(key,[])
        index.get(key).push(box)
      }
  }
  return index
}

// 3D area, including vertical faces whose footprint alone has zero area.
function polygonArea(part,[x,y,z]){
  let area=0
  for(let i=0;i<part.length;i++){
    const [a,b,c]=part[i], [u,v,w]=part[(i+1)%part.length]
    area+=Math.hypot((b-y)*(w-z)-(c-z)*(v-y),
      (c-z)*(u-x)-(a-x)*(w-z),(a-x)*(v-y)-(b-y)*(u-x))/2
  }
  return area
}

export function inspectTile(key,index) {
  const hits=new Map(),counts={surface:0,wall:0,retaining:0,prop:0}
  const asphalt={},slabs={}
  let retaining=false, survey=false, color
  function probe(points,kind,rise=0) {
    counts[kind]++
    let left=Infinity,right=-Infinity,near=Infinity,far=-Infinity,min=Infinity,max=-Infinity
    for(const p of points){
      left=Math.min(left,p[0]);right=Math.max(right,p[0])
      near=Math.min(near,p[2]);far=Math.max(far,p[2])
      min=Math.min(min,p[1]);max=Math.max(max,p[1])
    }
    const bottom=(kind==='surface'?1.5:.32)-rise
    for(let i=Math.floor(left/16);i<=Math.floor(right/16);i++)
      for(let j=Math.floor(near/16);j<=Math.floor(far/16);j++){
        const bucket=index.get(i*10000+j)
        if(!bucket)continue
        for(const b of bucket) {
          // A pair spanning several cells is tested at its first common cell.
          if(Math.floor(Math.max(left,b.left)/16)!==i||Math.floor(Math.max(near,b.near)/16)!==j)continue
          if(b.low+bottom>max||b.high+3.8+rise<min||b.left>right||b.right<left||b.near>far||b.far<near)continue
          const q=b.q
          const top=(q.tunnel?2.4:3.8)+rise
          const contact=prism(points,q,-.35,bottom,top)
          if(!contact)continue
          // Evaluate the lower slice first so that a tall inclined obstacle
          // cannot hide its foot behind a centre high above the lane.
          const part=prism(contact,q,-.35,bottom,2.2+rise)??contact
          const center=part.reduce((a,p)=>a.map((v,i)=>v+p[i]/part.length),[0,0,0])
          const [x,y,z]=center
          // Use the physical edge of the same tapered section as prism().
          // The 35 cm audit inset selects contacts, it does not move the kerb.
          const along=(x-q.a.x)*q.dx+(z-q.a.z)*q.dz
          const offset=Math.abs((z-q.a.z)*q.dx-(x-q.a.x)*q.dz)
          const start=q.a.half??q.width,end=q.b.half??q.width
          const depth=start+(end-start)*along/q.len-offset
          const h=y-surfaceY(q,x,z)
          const area=polygonArea(part,center)
          // Quantization leaves mm-wide slivers on previously clipped faces.
          if(area<.003 || h+rise<.32)continue
          // At junctions a segment can extend into a neighbouring lane which
          // owns the surface. Keep small pavement seams for inspection.
          // An overhead road covering the bore axis is also an obstruction.
          const covered=lanes(q).some(({p})=>contains(p,x,z,-.002))
          const overhead=q.tunnel && offset<.9 && h>=1.5
          const blocking=covered && (kind!=='surface'||overhead) && h-rise<2.2
          const id=kind+'/'+q.s+'/'+color+'/'+blocking
          if(!hits.has(id)||area>hits.get(id).area)hits.set(id,{key,kind,s:q.s,name:q.name,x,y,z,h,depth,area,rise,
            color:color.toString(16),tunnel:q.tunnel,bridge:q.bridge,covered,blocking})
        }
      }
  }
  const batch={slabs,
    face(a,b,c,d,ink,material){
      if(material===decal||material===paint)return
      color=ink
      const kind=survey?'pcrs':retaining?'retaining':material===asphalt||material===dressed||material===pebbles||material===pavers||(material===slabs&&ink===0x8c8580)?'surface':'wall'
      if(d)probe([a,c,d],kind)
      probe([a,b,c],kind)
    },
    prop(x,y,z,w,h,d,ink,yaw,shape,pitch,roll){
      color=ink
      const box=volume(x,y,z,w,h,d,yaw,pitch,roll)
      probe(box.corners,'prop',box.rise)
    }
  }
  return {batch,asphalt,counts,hits,retaining(){
    retaining=true
    drawRetaining(key,batch)
    const panels=decodeSurveyWalls(key)
    if(panels.length){
      counts.pcrs=0
      survey=true
      for(const w of panels)drawSurveyWall(w,batch)
    }
  }}
}

export function auditTile(key,bytes,index){
  const packed=unpackStreets(bytes,key)
  const audit=inspectTile(key,index)
  for(const _ of packed.replay(audit.batch,audit.asphalt));
  audit.retaining()
  return {counts:audit.counts,hits:[...audit.hits.values()]}
}

export function assertClear(hits) {
  // A lateral intrusion by a deck can miss a car centred on the
  // lower lane and still be visible or driveable from the other side.
  const blocked=hits.filter(hit=>hit.blocking || hit.kind==='surface')
  if(blocked.length)throw Error('Street clearance failed ('+blocked.length+'). '+JSON.stringify(blocked.slice(0,3)))
}
