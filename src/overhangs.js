import measures from './map/overhangs.js'
import {obstructs,volume} from './clearance.js'
import {supportedSpans} from './storefronts.js'

// Only used by the offline placement audit. A missing measurement must
// never cache a negative result while a streamed facade is still loading.
export const overhangProbe={}
const tables=new WeakMap()

export function attachOverhangs(tile,id,count,slot,wall) {
  const rows=measures[tile.key]
  if(!rows)return
  let table=tables.get(tile)
  if(!table){
    table=new Map()
    for(const row of rows) {
      const key=row[0]*65536+row[2]
      if(!table.has(key))table.set(key,{})
      table.get(key)[row.length===10?'rim':'decks']=row
    }
    tables.set(tile,table)
  }
  const entry=table.get(id*65536+slot)
  if(!entry)return
  const complete=row=>row && row[1]===count && Math.abs(wall.right-wall.left-row[3]*.05)<.034
  const {rim,decks}=entry
  const r=wall.reading
  if(complete(rim) && r?.quality>=181 && Math.abs(wall.top-rim[4]*.1)<.051 &&
     Math.abs(r.depth-rim[5]*.01)<.001 && Math.abs((r.slope??0)-rim[6]*.0001)<.00001)
    wall.rim=rim
  const scan=wall.record?.scan
  if(!scan || !complete(decks) || Math.abs(scan.base-decks[4]*.1)>.01 || scan.side!==decks[5])return
  // Recheck apertures if the facade pack has changed since fitting.
  const slabs=[...scan.slabs]
  for(const deck of decks[6]) {
    const [x,y,w,d]=deck.map(v=>v*.01)
    if(slabs.some(s=>Math.abs(s.x-x)<(s.w+w)*.5+.32 && Math.abs(s.y-y)<1.50))continue
    if(!scan.rows.some(row=>row.some(q=>!(q.code&131) && q.h>=1.55 && Math.abs(q.x-x)<w*.25 &&
       q.y-y>=.04 && q.y-y<.96)))continue
    const added={x,y,w,d,k:0,compact:true}
    if(overhangProbe.balcony)added.onPlaced=()=>overhangProbe.balcony(deck)
    slabs.push(added)
  }
  if(slabs.length!==scan.slabs.length)wall.record={...wall.record,scan:{...scan,slabs}}
}

// The roof has its original skin and returns() already closed the soffit.
// Add only the folded fascia inside its outer edge. The small section and
// zinc colours are stylised, the length, depth envelope and pitch are not.
export function drawRim(batch,wall) {
  const {original,rim,top,recess}=wall
  if(!original?.triangles || !rim || !recess)return
  const {dx,dz,plane,left,right}=original
  const a=left+rim[7]*.01,b=left+rim[8]*.01
  const side=Math.sign(recess)
  const room=Math.abs(recess)-Math.abs(rim[6])*.00005*(right-left)
  if(a<left || b>right || b-a<2.5 || room<.299)return
  // A tilted gable, missing top triangle, or a gap at the eave breaks
  // support even when the recessed ground-floor wall is continuous.
  if(!supportedSpans({...original,base:wall.base,top},top-.16,top,b-a-.005)
     .some(([u,v])=>u<=a && v>=b))return
  // The merged CityGML plane can deviate by up to 75 mm per vertex.
  // Keep the entire section under the soffit even at the innermost one.
  let lip=.006
  for(const tri of original.triangles)for(const [x,y,z] of tri)
    if(y===top)lip=Math.max(lip,.006+side*(plane-z*dx+x*dz))
  if(lip>=.09)return
  const pitch=rim[9]*.01, height=.115+Math.min(.045,pitch*.075)
  const mid=(a+b)*.5, centre=plane-side*.05
  if(obstructs(volume(mid*dx-centre*dz,top-height*.5,mid*dz+centre*dx,
      b-a,height,.11,Math.atan2(dz,dx)),.28,-.38,6.05))return
  const section=u=>[[lip,0],[lip,height-.036],[lip+(.094-lip)*.34,height],[.094,height],[.094,0]]
    .map(([inset,h])=>[u*dx-(plane-side*inset)*dz,top-h,u*dz+(plane-side*inset)*dx])
  const start=section(side>0?a:b),end=section(side>0?b:a)
  const tones=[pitch>.12?0x91857a:0x89969a,0xa7a49b,0x645f5c,0x554f4b]
  for(let i=0;i<4;i++)batch.face(start[i],start[i+1],end[i+1],end[i],tones[i])
  batch.face(start[4],start[3],start[2],start[1],tones[2])
  batch.face(start[4],start[1],start[0],null,tones[2])
  batch.face(end[0],end[1],end[2],end[3],tones[2])
  batch.face(end[0],end[3],end[4],null,tones[2])
  overhangProbe.rim?.(rim,start,end)
}
