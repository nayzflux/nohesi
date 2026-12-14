import renewals from './map/renewals.js'
import {polygon} from './map-mesh.js'
import {flatDetails, flatRoof} from './roof.js'
import {volumeProfile} from './volume-profile.js'

export {volumeProfile}

// Share the ownership test between the tower index, the skyline renderer
// and the intermediate LOD. A tall roof may stand on a much lower podium.
export function skylineFootprint(tile,height,rings,clearance=0) {
  if(height>=530)return true
  const additions=renewals[tile.key]
  if(additions?.some(row=>row[3]===rings) && additions.some(row=>row[0]>=530))return true
  const profile=!clearance && volumeProfile(tile,rings,null,height/10)
  return Boolean(profile && profile.peak-profile.base>=53)
}

function strip(batch,ring,y,top,tint,material,tower=false) {
  const floors=Math.max(1,Math.round((top-y)/(material?.userData?.storey??(tower?3.7:3.4))))
  const fascia=tower&&material&&top-y>=3
  const edge=fascia?top-.18:top
  for(let i=0;i<ring.length;i+=2) {
    const j=(i+2)%ring.length
    const x=ring[i]/10,z=ring[i+1]/10,X=ring[j]/10,Z=ring[j+1]/10
    const length=Math.hypot(X-x,Z-z)
    if(length<.01)continue
    const finish=length>=1.8&&top-y>=2.4?material:undefined
    const bays=Math.max(1,Math.round(length/(tower?2.45:2.95)))
    batch.face([x,y,z],[X,y,Z],[X,edge,Z],[x,edge,z],tint,finish,bays/4,floors/4)
    if(fascia)batch.face([x,edge,z],[X,edge,Z],[X,top,Z],[x,top,z],0xc5cdd1)
  }
}

// Surveyed, non-horizontal silhouettes. The cap and cladding meet at the
// very same vertices, even where an edge crosses several roof strips.
function crown(batch,[points,indices,edges,mast,,cladding],floor,tint,material) {
  const vertices=points.map(([x,y,z])=>[x/10000,y/100,z/10000])
  for(let i=0;i<indices.length;i+=3) {
    const a=vertices[indices[i]],b=vertices[indices[i+1]],c=vertices[indices[i+2]]
    const rise=Math.max(a[1],b[1],c[1])-Math.min(a[1],b[1],c[1])
    batch.face(a,b,c,null,rise>.6?0x718c9c:0xa8bbc5)
  }
  for(const [i,j] of edges) {
    const a=vertices[i],b=vertices[j]
    const width=Math.hypot(b[0]-a[0],b[2]-a[2])
    const u=Math.max(1,Math.round(width/2.45))/4
    // Clip the last row of windows with the crown instead of stretching it.
    batch.face([a[0],floor,a[2]],[b[0],floor,b[2]],b,a,cladding??tint,cladding==null&&width>1.8?material:undefined,1,1,
      [0,0,u,0,u,(b[1]-floor)/14.8,0,(a[1]-floor)/14.8])
  }
  if(mast) {
    const [x,z,start,end]=mast.map(v=>v/10)
    const corners=[[-.1,-.1],[.1,-.1],[.1,.1],[-.1,.1]].map(([u,v])=>[x+u,end,z+v])
    for(const [i,a] of corners.entries()) {
      const b=corners[(i+1)%4]
      batch.face([a[0],start,a[2]],[b[0],start,b[2]],b,a,0xd1d7dc)
    }
    batch.face(...corners,0xdd4c39)
  }
}

export function drawVolumes(batch,volume,rings,tint,roof,material,far=false) {
  // The caller supplies the same road-reserved batch as the original roof.
  const paint=!far&&flatRoof(volume.tile,rings)
  function cap(contours,level,colour,surface) {
    const at=p=>[p.x,level,p.y]
    polygon(contours,(a,b,c)=>{
      if(Math.abs((b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x))<1e-8)return
      if(surface)surface(batch,at(a),at(b),at(c))
      else batch.face(at(a),at(b),at(c),null,colour)
    })
  }
  function parapet(outer,[rise,inner],y) {
    const edge=y+rise/10
    strip(batch,outer,y,edge,tint)
    strip(batch,inner,y,edge,0x88847e)
    cap([outer,inner],edge,0xd1cdc3)
  }
  let y=volume.top
  cap(rings,y,roof,paint)
  const tower=volume.peak-volume.base>=35
  for(const [h,parts,rims,profile] of volume.levels) {
    const top=h/10
    for(const [index,contours] of parts.entries()) {
      for(const ring of contours)strip(batch,ring,y,top,tint,far?undefined:material,tower)
      cap(contours,top,roof,paint)
      if(!far&&rims?.[index])parapet(contours[0],rims[index],top)
    }
    if(profile)crown(batch,profile,top,tint,far?undefined:material)
    y=top
  }
  if(!far&&volume.rim) {
    parapet(rings[0],volume.rim,y)
    flatDetails(volume.tile,rings,batch,y)
  }
}
