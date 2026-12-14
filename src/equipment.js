import equipment from './map/equipment.js'

const kinds = ['street_lamp','traffic_signals','fire_hydrant']
// Compact, independently decodable tile records. Only the point positions
// are needed by the traffic server. Surface detail stays encoded until drawn.
function unpack(key,data,covers=false) {
  const i=Math.round(key/1000),j=key-i*1000
  const view=new DataView(Uint8Array.from(atob(data), c=>c.charCodeAt(0)).buffer)
  const rows=[]
  let at=0
  function u16() { const n=view.getUint16(at,true); at+=2; return n }
  while(at<view.byteLength) {
    const flags=view.getUint8(at++)
    const x=u16()+i*24000-1200,z=u16()+j*24000-1200
    if(covers){
      const y=u16()+65536*view.getUint8(at++)
      rows.push([flags,x,z,y,view.getUint8(at++),view.getUint8(at++),u16(),
        view.getInt8(at++)*2,view.getInt8(at++)*2])
    } else rows.push([flags&3,x,z,flags&4?u16():undefined,flags&8?1:flags&16?-1:0])
  }
  return rows
}

// The source coordinate remains the ID and the signal's road attachment.
// Slot 6 is the measured pole, in metres, to try before kerb placement.
// Never mutate the source array: live and offline decoding must agree.
export function equipmentPoints(key, points) {
  const block = equipment[key]?.[0]
  if (!block) return points
  const patched = points.slice()
  for (const [type,x,z,index,side] of unpack(key,block)) {
    const kind = kinds[type]
    const patch = [x/100,z/100,side]
    if (index === undefined) {
      patched.push([kind,Math.round(x/10),Math.round(z/10),'',null,null,patch])
    } else {
      const source = points[index]
      if (source?.[0] !== kind || Math.hypot(source[1]-x/10,source[2]-z/10)>125) continue
      const copy = source.slice()
      copy[6] = patch
      patched[index] = copy
    }
  }
  return patched
}

// Red cast-iron column, dark bolt circles, reflective collar and two
// capped hose outlets. Reuse the game's instanced low-poly primitives.
export function drawHydrant({prop},x,y,z,yaw) {
  const red=0xb32c27, bright=0xd04131, metal=0x54505a
  const band=(height,diameter,h,tint)=>prop(x,y+height,z,diameter,h,diameter,tint,yaw,'drum')
  band(.055,.36,.15,metal)
  band(.43,.234,.65,red)
  band(.155,.287,.055,bright)
  band(.68,.248,.055,0xe8debd)
  band(.766,.292,.05,metal)
  band(.84,.262,.11,bright)
  band(.916,.082,.052,metal)
  for(const sign of [-1,1]) {
    const outlet=(u,w,d,tint)=>prop(x+sign*u*Math.cos(yaw),y+.51,z+sign*u*Math.sin(yaw),
      w,d,w,tint,yaw,'drum',0,Math.PI/2)
    outlet(.137,.157,.102,bright)
    outlet(.203,.135,.043,metal)
    outlet(.227,.054,.024,0xc0ad85)
  }
}

export function hasGrates(key) {
  return !!equipment[key]?.[2]
}

// Surface elevations and two local slopes are fitted offline, over the full
// cover. Render only faces, with no shadow-casting solid in the tyre path.
export function drawCovers(tile,batch) {
  const block = equipment[tile.key]?.[1]
  if (!block) return
  const rows = tile.equipmentCovers ??= unpack(tile.key,block,true)
  for (const [type,X,Z,Y,W,D,A,U,V] of rows) {
    const w=W/200, d=D/200, c=Math.cos(A/1000), s=Math.sin(A/1000)
    const at=(u,v,h)=>[X/100+c*u+s*v,(Y+U*u+V*v+h)/1000,Z/100+s*u-c*v]
    function plate(a,b,r,t,h,tint) {
      batch.face(at(a,b,h),at(r,b,h),at(r,t,h),at(a,t,h),tint)
    }
    if(type===4) {
      // Circular lids have a raised, ribbed outer casting.
      const centre=at(0,0,9)
      let last=at(w,0,9)
      for(let i=1;i<=12;i++) {
        const angle=i*Math.PI/6, next=at(w*Math.cos(angle),d*Math.sin(angle),9)
        batch.face(centre,last,next,null,0x514f4c)
        last=next
      }
      for(const row of [-.42,0,.42]) {
        const r=row ? .52 : .72
        plate(-w*r,(row-.055)*d,w*r,(row+.055)*d,12,0x383735)
      }
    } else {
      plate(-w,-d,w,d,9,0x645f58)
      plate(-w*.86,-d*.89,w*.86,d*.89,12,type===3?0x292b2e:0x454342)
      if(type===3) {
        for(let i=-2;i<=2;i++)plate(-w*.85,d*(i*.31-.047),w*.85,d*(i*.31+.047),15,0x656463)
        plate(-w*.06,-d*.87,w*.06,d*.87,15,0x656463)
      } else {
        for(const v of [-.65,.65])plate(-w*.17,d*(v-.055),w*.17,d*(v+.055),15,0x2a2928)
      }
    }
  }
}
