import { unzlibSync } from 'fflate'
import records from './map/survey-walls.js'

// PCRS 01..06, OSM rail 07. The same envelope is used by the road cut,
// rendering, post placement and contact. Bit 3 marks a retaining face,
// bit 4 adds a protective railing and bit 5 marks measured masonry.
export const wallRadius=code=>[0,.13,.2,.125,.11,.14,.27,code&8?.18:.11][code&7]
export const hasSurveyWalls=key=>!!records[key]

export function decodeSurveyWalls(key, block=records[key]) {
  if(!block)return []
  const bytes=unzlibSync(Uint8Array.from(atob(block),c=>c.charCodeAt(0)))
  if(bytes.length%17)throw Error('Invalid PCRS wall tile')
  const view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength)
  const i=Math.round(key/1000),u=i*240,v=(key-i*1000)*240
  const result=[]
  for(let j=0;j<bytes.length;j+=17){
    const value=k=>view.getInt16(j+k,true)
    const code=bytes[j],x=u+value(1)/50,z=v+value(3)/50
    const a=value(9)/20,b=value(11)/20,foot=-value(13)/20,footEnd=-value(15)/20
    const dx=value(5)/50,dz=value(7)/50,len=Math.hypot(dx,dz)
    const radius=wallRadius(code)
    if(!radius||len<.2||foot>=0||footEnd>=0)throw Error('Invalid PCRS panel')
    // Keep the enclosure API's walking level separate from the coping.
    const height=Math.max(.15,-Math.max(foot,footEnd)-.25)
    result.push({survey:code,p:[x,a-height,z],r:[x+dx,b-height,z+dz],len,dx:dx/len,dz:dz/len,
      height,foot:foot+height,footEnd:footEnd+height,radius})
  }
  return result
}

// The bottom may follow a second street several metres below the coping.
// Interpolate both independently. Closed ends avoid paper-thin silhouettes
// beside gates, corners and driveways.
export function drawSurveyWall(w,batch){
  const {p,r,dx,dz,radius,len,survey,height}=w
  const foot=w.foot-height,footEnd=w.footEnd-height
  const type=survey&7, bank=!!(survey&8),measured=!!(survey&32)
  const guard=type===7&&!bank
  const fence=type===4||type===7||!!(survey&16)
  const high=p[1]+height, end=r[1]+height
  function at(t,lateral,dy){
    return [p[0]+dx*len*t-dz*lateral,high+(end-high)*t+dy,p[2]+dz*len*t+dx*lateral]
  }
  const face=(a,b,c,d,shade)=>batch.face(a,b,c,d,shade)
  // Keep the post and lip inside the same finite cut as the impact
  // shape. In particular neither end may protrude past an opening.
  function post(t,bottom,top,width,tint){
    const a=Math.max(0,t-width/len),b=Math.min(1,t+width/len)
    for(const s of [-width,width]){
      face(at(a,s,bottom),at(b,s,bottom),at(b,s,top),at(a,s,top),tint)
      const u=s<0?a:b
      face(at(u,-width,bottom),at(u,width,bottom),at(u,width,top),at(u,-width,top),tint)
    }
  }
  if(guard){
    // Galvanised W beam, folded back at the edge, with inset stanchions.
    const section=[[-.055,-.35],[.061,-.277],[.012,-.19],[.061,-.089],[-.055,0]]
    for(let i=1;i<section.length;i++){
      const [u,h]=section[i-1],[v,k]=section[i]
      face(at(0,u,h),at(0,v,k),at(1,v,k),at(1,u,h),[0,0x89959d,0xc0c9cd,0x8c979d,0xe0ded2][i])
    }
    const n=Math.max(1,Math.ceil(len/2.5))
    for(let i=0;i<n;i++){
      const t=(i+.5)/n
      post(t,foot+(footEnd-foot)*t,-.08,.054,0x65727a)
    }
    return
  }
  const sill=fence?-.98:0
  const cap=type===6?-.02:sill
  const base=cap-.105
  // Six-sided masonry, inset base and a pale chamfer beneath the coping.
  const body=measured&&type===1?0xc2b197:bank||type===2?0xa19787:type===6?0x918772:type===3?0xbfae98:0xc2b39f
  const half=radius+.028
  for(const s of [-1,1]){
    const d=s*radius,e=s*half
    if(measured){
      // Recessed shadow below a pale stone drip course. Use the same
      // endpoints as the face so the reveal follows the coping uphill.
      face(at(0,d,foot),at(1,d,footEnd),at(1,d,base-.054),at(0,d,base-.054),body)
      face(at(0,d,base-.054),at(1,d,base-.054),at(1,d,base),at(0,d,base),0x897864)
    }else face(at(0,d,foot),at(1,d,footEnd),at(1,d,base),at(0,d,base),body)
    face(at(0,d,base),at(1,d,base),at(1,e,cap),at(0,e,cap),0xb2a28f)
  }
  for(const t of [0,1]){
    const h=t?footEnd:foot
    face(at(t,-radius,h),at(t,radius,h),at(t,half,cap),at(t,-half,cap),body)
  }
  face(at(0,-half,cap),at(1,-half,cap),at(1,half,cap),at(0,half,cap),0xd8cbb8)
  if(!fence)return
  const metal=bank?0x34494a:0x46534e
  face(at(0,0,-.89),at(1,0,-.89),at(1,0,-.84),at(0,0,-.84),metal)
  for(const s of [-.036,.036])
    face(at(0,s,-.068),at(1,s,-.068),at(1,s,0),at(0,s,0),metal)
  face(at(0,-.036,0),at(1,-.036,0),at(1,.036,0),at(0,.036,0),0x6f817d)
  const bays=Math.ceil(len/2.1),n=bays*Math.max(1,Math.round(len/bays/(bank?.165:.28)))
  for(let i=0;i<=bays;i++)post(i/bays,sill,-.03,.035,metal)
  for(let i=1;i<n;i++){
    if((i*bays)%n===0)continue
    const t=i/n,d=.014/len
    face(at(t-d,0,-.88),at(t+d,0,-.88),at(t+d,0,-.04),at(t-d,0,-.04),metal)
  }
}
