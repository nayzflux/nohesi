import { tileId, unpack } from './lyon.js'
import { nearest, road, segmentAt, width } from './road.js'
import { surfaceY } from './surface.js'
import { decal } from './map-mesh.js'
import data from './map/ortho.js'

// The imagery sees only the topmost level. Retain the survey elevation and
// orientation to avoid attaching paint to another deck after a map rebuild.
const tiles=unpack(data)
const decoded=new Map()
export function surveyMarks(key) {
  if(decoded.has(key)) return decoded.get(key)
  const out=[]
  for(const [X,Z,A,L,W,count,D,Y,dir,station] of tiles[key]??[]) {
    const x=X/100,z=Z/100,length=L/100,band=W/100,pitch=D/100
    const u=Math.cos(A/1000),v=Math.sin(A/1000)
    const stop=count===1
    const dx=stop?u:-v, dz=stop?v:u
    const len=stop?length:(count-1)*pitch+band
    const p=nearest(x,z,-1,8,-1,Y/10,q=>!q.tunnel&&!q.fast&&!q.private&&Math.abs(q.dx*dx+q.dz*dz)<.215)
    if(!p||p.distance>width(p.s)||Math.abs(p.y-Y/10)>.35) continue
    const centre={...road(p.s),x,z}
    const end=t=>({x:x+t*dx,y:p.y,z:z+t*dz})
    const survey={count,band,pitch,length,dir,station}
    out.push({centre,s:p.s,dx,dz,width:(stop?band:length)/2,len,grade:0,survey,
      a:end(-len/2),b:end(len/2)})
  }
  if(out.length) decoded.set(key,out)
  return out
}

function neighbours(key,visit) {
  for(let i=-1;i<=1;i++) for(let j=-1;j<=1;j++){
    for(const mark of surveyMarks(key+i*1000+j)) if(visit(mark))return mark
  }
}

// Keep the OSM fallback under trees, in shadow, and wherever the aerial
// evidence was insufficient. A pedestrian node may belong to another tile.
export function refineCrosswalks(tile,result) {
  if(tile.key===undefined) return
  for(let i=result.length-1;i>=0;i--){
    const c=result[i]
    if(neighbours(tile.key,m=>{
      if(m.survey.count===1 || Math.abs(m.centre.y-c.centre.y)>1.4) return false
      const d=Math.hypot(m.centre.x-c.centre.x,m.centre.z-c.centre.z)
      return d<3.2 || (d<6.8 && segmentAt(c.s).id===segmentAt(m.s).id && Math.abs(c.dx*m.dx+c.dz*m.dz)>.92)
    })) result.splice(i,1)
  }
  for(const mark of surveyMarks(tile.key)) if(mark.survey.count>1) result.push(mark)
}

export function paintSurvey(mark,batch) {
  if(!mark.survey) return false
  const {centre,s,dx,dz,survey:{count,band,pitch,length}}=mark
  const owner=segmentAt(s)
  const stripe=count===1?length:band, extent=count===1?band:length
  function at(offset,along) {
    const x=centre.x+dx*offset+dz*along,z=centre.z+dz*offset-dx*along
    return [x,surfaceY(owner,x,z)+.02,z]
  }
  const steps=Math.ceil(extent/.78)
  for(let i=0;i<count;i++){
    const o=(i-(count-1)/2)*pitch
    for(let j=0;j<steps;j++){
      const a=(j/steps-.5)*extent,b=((j+1)/steps-.5)*extent
      batch.face(at(o-stripe/2,a),at(o+stripe/2,a),at(o+stripe/2,b),at(o-stripe/2,b),0xf2eee3,decal)
    }
  }
  return true
}

export function paintStop(p,dir,batch,crossings) {
  const pos=road(p.s)
  const mark=neighbours(tileId(pos.x,pos.z),m=>m.survey.dir===dir&&
    m.survey.station===Math.round(p.s*10)&&segmentAt(m.s).id===p.segment.id)
  if(!mark) return false
  if(crossings.some(c=>Math.abs(mark.centre.y-c.centre.y)<1.4&&
    Math.hypot(c.centre.x-mark.centre.x,c.centre.z-mark.centre.z)<c.width+.4)) return false
  return paintSurvey(mark,batch)
}
