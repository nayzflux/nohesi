// Audit real CityGML against the same street prisms and wall builder as the game.
// Count triangle / street intersections, not buildings or unique area. Adjacent
// segments overlap, especially around junctions.
import { unpack } from '../src/lyon.js'
import models from '../src/map/models.js'
import { prism, reserve, roadCandidates } from '../src/clearance.js'
import { missingFaces, streetWalls } from '../src/architecture.js'

const tally={models:0,patches:0,cuts:0,alongStreet:0,covered:0,otherRoad:0,centreline:0,unexplained:0,intrusions:0}
const streets=new Map()
const clearance={margin:.28,bottom:-.38,top:4.15,tunnelTop:6.05}
const focus=process.argv.slice(2).filter(arg=>arg!=='--details')
const details=process.argv.includes('--details')?[]:null

// Is the sample behind a rendered facet, looking outwards from the road?
function covers([a,b,c],q,x,y) {
  const along=p=>(p[0]-q.a.x)*q.dx+(p[2]-q.a.z)*q.dz
  const ax=along(a),bx=along(b)-ax,cx=along(c)-ax
  const by=b[1]-a[1],cy=c[1]-a[1],det=bx*cy-cx*by
  if(Math.abs(det)<.00001)return false
  const u=((x-ax)*cy-(y-a[1])*cx)/det
  const v=((y-a[1])*bx-(x-ax)*by)/det
  return u>=-1e-6&&v>=-1e-6&&u+v<=1.000001
}

for(const [key,data] of Object.entries(models)) {
  if(focus.length&&!focus.includes(key))continue
  for(const [model,[bridge,xyz,indices]] of unpack(data).entries()) {
    if(bridge)continue
    const points=[]
    let base=Infinity
    for(let i=0;i<xyz.length;i+=3) {
      points.push([xyz[i]/10,xyz[i+1]/10,xyz[i+2]/10])
      base=Math.min(base,xyz[i+1]/10)
    }
    tally.models++
    tally.patches+=missingFaces(points,indices,base).length/3
    for(let i=0;i<indices.length;i+=3) {
      const a=points[indices[i]],b=points[indices[i+1]],c=points[indices[i+2]]
      const x=b[0]-a[0],y=b[1]-a[1],z=b[2]-a[2]
      const X=c[0]-a[0],Y=c[1]-a[1],Z=c[2]-a[2]
      const nx=y*Z-z*Y,nz=x*Y-y*X,h=Math.hypot(nx,nz)
      if(Math.abs(z*X-x*Z)>=h*.38)continue
      const roads=roadCandidates([a,b,c],.28,-.38,6.05)
      let facets
      for(const q of roads) {
        const cut=prism([a,b,c],q,.28,-.38,q.tunnel?6.05:4.15)
        if(!cut)continue
        tally.cuts++
        if(!facets) {
          facets=[]
          const batch={face(a,b,c,d) {
            facets.push([a,b,c])
            if(d)facets.push([a,c,d])
          }}
          const walls=streetWalls(batch,reserve(batch,clearance),roads)
          walls.model(points,indices,base)
          walls.face(a,b,c,null,0xffffff)
          for(const tri of facets) {
            for(const r of roadCandidates(tri,.26,-.36,6.03)) {
              if(prism(tri,r,.26,-.36,r.tunnel?6.03:4.13))tally.intrusions++
            }
          }
        }
        if(q.bridge||q.tunnel||Math.abs(nx*q.dz-nz*q.dx)<.7*h)continue
        const mid=k=>cut.reduce((s,p)=>s+p[k],0)/cut.length
        const t=(mid(0)-q.a.x)*q.dx+(mid(2)-q.a.z)*q.dz
        const hit=facets.some(face=>covers(face,q,t,mid(1)))
        tally.alongStreet++
        if(hit)tally.covered++
        else {
          const offset=p=>(p[2]-q.a.z)*q.dx-(p[0]-q.a.x)*q.dz
          const side=Math.sign(offset(cut[0]))
          const w=(q.a.half??q.width)*(1-t/q.len)+(q.b.half??q.width)*t/q.len+.29
          const sample=[q.a.x+t*q.dx-q.dz*side*w,mid(1),q.a.z+t*q.dz+q.dx*side*w]
          let reason
          if(cut.some(p=>side*offset(p)<.2))reason='centreline'
          else if(roadCandidates([sample],.28,-.38,6.05).some(r=>
            r!==q&&prism([sample],r,.28,-.38,r.tunnel?6.05:4.15)))reason='otherRoad'
          else {
            reason='unexplained'
            if(focus.length)console.log(q.name,q.s,cut)
          }
          tally[reason]++
          if(details)details.push({key,model,index:i,s:+q.s.toFixed(3),name:q.name,reason,
            x:+mid(0).toFixed(2),z:+mid(2).toFixed(2)})
        }
        const row=streets.get(q.name)??{cuts:0,covered:0}
        row.cuts++
        if(hit)row.covered++
        streets.set(q.name,row)
      }
    }
  }
}
console.log(tally)
if(details)console.table(details)
for(const street of ['Rue Montcharmont','Rue de Pazzi','Rue des Augustins','Rue Boissac','Passage Thiaffait',
  'Rue du Boeuf','Rue Saint Jean','Rue Saint Georges','Rue du Doyenné','Rue de la Bombarde','Rue Ferrachat',
  'Rue de Gadagne','Rue Saint Nicolas','Rue des Templiers']) {
  if(streets.has(street))console.log(street,streets.get(street))
}
if(!tally.models||tally.intrusions)process.exitCode=1
