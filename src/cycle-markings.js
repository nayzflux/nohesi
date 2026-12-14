import * as T from 'three'
import { texture } from './graphics.js'
import { decal } from './map-mesh.js'
import { frame, surfaceY } from './surface.js'
import { clearIntervals, crosswalks, streetNeighbours, lanes } from './pavement.js'
import { contains } from './polygons.js'
import { surveyMarks } from './ortho.js'
import { terrain } from './terrain.js'
import { nearest, road, width } from './road.js'
import { size, unpack } from './lyon.js'
import { cycleSurvey, cycleFingerprint } from './cycle-survey.js'
import baked from './map/cycle-paint.js'

// One atlas for OSM tracks, shared greenways and the stencils on the road.
// The rider is elongated in the direction of travel, like a road stencil.
export const cyclePeriod=24
const slots=['plain','single','reverse','dual','green','walk','stencil','bus']
const lane=160, repeat=1536, ink='#fbf6de'

function line(c,...coords){
  c.beginPath()
  c.moveTo(coords[0],coords[1])
  for(let i=2;i<coords.length;i+=2)c.lineTo(coords[i],coords[i+1])
  c.stroke()
}

function dot(c,x,y,r){
  c.beginPath()
  c.arc(x,y,r,0,Math.PI*2)
  c.fill()
}

function bike(c,x,sign=1,chevron=true) {
  c.save()
  c.translate(x,repeat/2)
  c.scale(sign*.78,sign*1.25)
  c.lineWidth=5
  c.lineCap=c.lineJoin='round'
  for(const u of [-21,21]){
    c.beginPath()
    c.arc(u,18,12,0,Math.PI*2)
    c.stroke()
  }
  line(c,-21,18,-9,-3,13,-3,21,18)
  line(c,-9,-3,-14,0,-1,7,0,18)
  line(c,13,-3,8,-11)
  c.lineWidth=7
  line(c,-12,-4,0,-19,7,-10,17,-10)
  dot(c,7,-29,6)
  if(chevron){
    c.lineWidth=6
    line(c,-19,-44,0,-56,19,-44)
  }
  c.restore()
}

function pedestrian(c,x){
  c.save()
  c.translate(x,repeat/2)
  c.lineCap=c.lineJoin='round'
  c.lineWidth=7
  dot(c,2,-33,7)
  line(c,-2,7,0,-20)
  line(c,-18,3,-11,-16,0,-20,9,-3,20,0)
  line(c,-16,33,-2,7,10,18,14,33)
  c.restore()
}

export function paintCycleAtlas(c) {
  for(const [i,style] of slots.entries()){
    c.save()
    c.translate(i*lane,0)
    if(!['walk','stencil','bus'].includes(style)){
      c.fillStyle=style==='green'?'#777c70':'#a35b4d'
      c.fillRect(0,0,lane,repeat)
      c.fillStyle=ink
      if(style!=='green'){
        for(const x of [6,lane-10])c.fillRect(x,0,4,repeat)
        if(style==='dual')for(let y=0;y<repeat;y+=repeat/6)c.fillRect(lane/2-2,y,4,75)
      }
    }
    c.fillStyle=c.strokeStyle=style==='walk'?'#555d58':ink
    if(style==='dual'){
      bike(c,42,-1)
      bike(c,118)
    }else if(style==='green'||style==='walk'){
      bike(c,112,1,false)
      pedestrian(c,48)
    }else bike(c,lane/2,style==='reverse'?-1:1,style!=='plain'&&style!=='bus')
    c.restore()
  }
}

export const cycleMaterial=decal.clone()
cycleMaterial.map=texture(slots.length*lane,repeat,paintCycleAtlas)
cycleMaterial.map.wrapT=T.RepeatWrapping
cycleMaterial.alphaTest=.42
cycleMaterial.polygonOffsetFactor=-2
cycleMaterial.polygonOffsetUnits=-9

export function cycleU(style,u){
  // Leave a gutter so an oblique miter cannot sample the next atlas slot.
  return (slots.indexOf(style)+Math.min(.988,Math.max(.012,u)))/slots.length
}

function blockers(tile){
  const marks=[]
  for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++){
    const neighbour=terrain(tile.x0+i*size,tile.z0+j*size)
    if(!neighbour)continue
    marks.push(...crosswalks(neighbour))
    for(const mark of surveyMarks(neighbour.key))if(mark.survey.count===1)marks.push(mark)
    // OSM fallback STOP bars and triangles, including their upstream word.
    for(const [kind,X,Z,extra] of neighbour.points){
      if(kind!=='give_way' && (kind!=='stop'||extra))continue
      const p=nearest(X/10,Z/10,-1,9,-1,undefined,q=>!q.fast&&!q.bridge&&!q.tunnel)
      if(!p || p.distance>width(p.s)+2.5)continue
      const dir=p.segment.one||p.offset>=0?1:-1
      const {x,z,y,yaw}=road(p.s)
      const dx=Math.cos(yaw),dz=Math.sin(yaw),half=width(p.s)
      // Extend up the approach only.
      const depth=kind==='stop'?5:1.6
      const a={x:x-dx*half-dz*dir*depth*.5,y,z:z-dz*half+dx*dir*depth*.5}
      const b={x:a.x+dx*half*2,y,z:a.z+dz*half*2}
      marks.push({a,b,dx,dz,grade:0,width:depth*.5,len:half*2})
    }
  }
  return marks
}

const cream=0xf5efdc

function paintSide(face,q,side,kind,others,record,packed) {
  const {a,b,len,lanes}=q,f=frame(q)
  const half=Math.min(f.wa,f.wb)
  // Paint, never a new traffic lane. In a pinch only the bicycle pictogram
  // fits. A double-sens cyclable is permission, not a painted lane separator.
  const space=2*half/lanes
  if(len<.24 || half<1.17 || space<1.85)return
  const lined=kind==='lane' || kind==='advisory'
  const width=Math.min(kind==='advisory'?1.32:1.55,space*.43,half*.74)
  const centre=kind==='bus'?Math.min(1.13,space*.33):Math.max(.63,width*.51)
  function point(t,inset,rise=0) {
    const s=(f.wa-inset)*side,e=(f.wb-inset)*side
    const x=(a.x+f.nax*s)*(1-t)+(b.x+f.nbx*e)*t
    const z=(a.z+f.naz*s)*(1-t)+(b.z+f.nbz*e)*t
    return [x,(rise ? surfaceY(q,x,z) : a.y+(b.y-a.y)*t)+rise,z]
  }
  function stripe(t,r){
    if(face(point(t,width-.065,.017),point(t,width+.065,.017),
      point(r,width+.065,.017),point(r,width-.065,.017),cream,decal)){
      record?.push(Math.round(t*65535),Math.round(r*65535))
    }
  }
  if(packed){
    for(let i=1;i<packed.length;i+=2)stripe(packed[i-1]/65535,packed[i]/65535)
    if(!(packed.length%2))return
  }else if(lined && width>=1.04){
    const periods=kind==='advisory'?4.5:3
    for(const [u,v] of clearIntervals(point(0,width),point(1,width),others,.49)){
      const low=u*len,high=v*len
      for(let d=Math.floor((q.s+low)/periods)*periods-q.s;d<high;d+=periods){
        const t=Math.max(d,low)/len, r=Math.min(d+periods*.49,high)/len
        if((r-t)*len<.16)continue
        stripe(t,r)
      }
    }
  }
  if(len<2.7)return
  const style=kind==='bus'?'bus':'stencil'
  const u0=cycleU(style,.24),u1=cycleU(style,.76)
  const dv=side*.055
  const span=kind==='bus'?42:29
  function symbol(t){
    const dt=1.25/len,w=Math.min(.59,width*.45)
    if(face(point(t-dt,centre+w,.021),point(t-dt,centre-w,.021),
      point(t+dt,centre-w,.021),point(t+dt,centre+w,.021),0xffffff,
      cycleMaterial,1,1,[u0,.5-dv,u1,.5-dv,u1,.5+dv,u0,.5+dv])){
      record?.push(Math.round(t*65535))
    }
  }
  if(packed)return symbol(packed.at(-1)/65535)
  for(const [start,end] of clearIntervals(point(0,centre),point(1,centre),others,1.05)){
    const available=(end-start)*len
    if(available<2.58 || (q.s+start*len)%span+available<span)continue
    // Keep the BUS word in the middle of its own lane.
    if(kind==='bus' && q.one && q.section?.[4] && lanes>=2 &&
       (q.s%55)+len>=55)continue
    symbol((start+end)/2)
    break
  }
}

// Deliberately separate from the baked streets. A new register never changes
// routing, traffic, an intersection mesh, the height field or a collision.
export function cyclePaint(tile,batch){
  for(const step of cyclePaintSteps(tile,batch));
}

export function* cyclePaintSteps(tile,batch,record){
  const survey=cycleSurvey(tile)
  if(!survey?.roads.length)return
  if(!record && baked[tile.key]){
    const [checksum,plans]=unpack(baked[tile.key])
    if(checksum===cycleFingerprint(tile.key) && plans.length===2*survey.roads.length && !survey.stale){
      const face=batch.face.bind(batch)
      for(const [i,{q,gid,left,right}] of survey.roads.entries()){
        if(i && i%18===0)yield
        batch.inspectCycle?.(q,gid)
        if(plans[i*2].length)paintSide(face,q,-1,left,null,null,plans[i*2])
        if(plans[i*2+1].length)paintSide(face,q,1,right,null,null,plans[i*2+1])
      }
      return
    }
  }
  const exclusions=[...blockers(tile),...survey.rails]
  let processed=0
  for(const {q,left,right,gid} of survey.roads){
    if(++processed%12===0)yield
    batch.inspectCycle?.(q,gid)
    const {others}=streetNeighbours(q)
    const obstacles=others.slice()
    for(const mark of exclusions){
      if(Math.hypot(mark.a.x-q.a.x,mark.a.z-q.a.z)<q.len+mark.len+q.width+7)obstacles.push(mark)
    }
    // The projected foot of a slip lane can also lie in the stronger
    // street's polygon. Check the actual carved lane, not only its axis.
    // Requiring a single convex support keeps an entire stencil or none.
    let supports
    const face=(a,b,c,d,...rest)=>{
      supports??=lanes(q)
      if(!supports.some(({p})=>contains(p,a[0],a[2],.002)&&contains(p,b[0],b[2],.002)
        &&contains(p,c[0],c[2],.002)&&contains(p,d[0],d[2],.002)))return false
      batch.face(a,b,c,d,...rest)
      return true
    }
    const l=[],r=[]
    if(left)paintSide(face,q,-1,left,obstacles,l)
    if(right)paintSide(face,q,1,right,obstacles,r)
    record?.push(l,r)
  }
}
