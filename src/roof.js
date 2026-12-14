import { unzlibSync } from 'fflate'
import { roofData } from './building-data.js'
import { footprintKey } from './facades.js'
import { pan } from './roof-material.js'
import { adorn, ridge } from './roof-detail.js'
import { shell, wings, fittings } from './roof-shapes.js'
import { sectioned } from './roof-sections.js'

// See scripts/roof-pack.py. Skip spans, ridges and measurements in distant
// LODs. A missing tile is allowed while its binary data is still streaming.
const loaded = new WeakMap()
const unit = Math.PI / 128
function survey(tile) {
  const cached = loaded.get(tile)
  if (cached) return cached
  const encoded = roofData(tile)
  if (!encoded) return
  const raw = atob(encoded), packed = new Uint8Array(raw.length)
  for (let i=0;i<raw.length;i++) packed[i] = raw.charCodeAt(i)
  const bytes = unzlibSync(packed)
  const u16 = i => bytes[i] | bytes[i+1]<<8
  const u24 = i => u16(i) | bytes[i+2]<<16
  const offset = new Map()
  let at = 4
  for (let i=0,n=u16(0);i<n;i++) {
    offset.set(u16(at), at+6)
    at += 12 + u24(at+9)
  }
  for (let i=0,n=u16(2);i<n;i++) {
    offset.set('f'+u24(at),at+3)
    const kind=bytes[at+7]
    at += 10 + bytes[at+9]*8 + (kind===254 ? 17 : kind===253 ? 3 : kind===252 ? bytes[at+8] : 0)
  }
  const data = {bytes, u16, offset}
  loaded.set(tile,data)
  return data
}

function rgb(colour) {
  const r = colour >> 11, g = (colour >> 5) & 63, b = colour & 31
  return ((r<<3 | r>>2)<<16) | ((g<<2 | g>>4)<<8) | (b<<3 | b>>2)
}

// Presence of a roof record is only evidence for the corresponding
// version of the model. A roof record can include colour without ridges.
export function hasRoofSurvey(tile,key,stamp) {
  const data=survey(tile), at=data?.offset.get(key)
  return at!==undefined && (typeof key==='string' || stamp===(data.u16(at-4)|data.u16(at-2)<<16))
}

export function distantRoof(tile, key) {
  const data = survey(tile), at = data?.offset.get(key)
  if (at !== undefined) return rgb(data.u16(at))
}

export function flatRoof(tile, rings) {
  const data = survey(tile), at = data?.offset.get('f'+footprintKey(rings))
  if (at === undefined) return null
  return pan(rgb(data.u16(at)), data.bytes[at+2]&~3, data.bytes[at+3]*unit, 0)
}

export function flatDetails(tile, rings, batch, top) {
  const data = survey(tile), at = data?.offset.get('f'+footprintKey(rings))
  if (at === undefined || data.bytes[at+4] !== 0) return
  const details = reader(tile,data,at+6).features(false)
  fittings(batch,rings,details,rgb(data.u16(at)),()=>top)
}

function reader(tile, data, at) {
  const {bytes,u16} = data
  function uint() {
    let n=0, shift=0, b
    do {
      b=bytes[at++]
      n |= (b&127) << shift
      shift += 7
    } while (b&128)
    return n
  }
  function features(model) {
    const col = Math.round(tile.key / 1000), row = tile.key - col * 1000
    const list = []
    for (let i=0,n=bytes[at++];i<n;i++) {
      const face = model ? uint() : 0
      list.push({face, x:col*240+(u16(at)<<16>>16)/10, z:row*240+(u16(at+2)<<16>>16)/10,
        w:bytes[at+4]/10, d:bytes[at+5]/10, h:(bytes[at+6]&63)/20,
        kind:bytes[at+6]>>6, angle:bytes[at+7]*unit})
      at += 8
    }
    return list
  }
  function span() {
    const tint=rgb(u16(at))
    const draw=pan(tint,bytes[at+2],bytes[at+3]*unit,bytes[at+4]/64)
    at+=5
    return {tint,draw}
  }
  return {uint, features, span}
}

// The order of triangles is part of the survey. A re-export of an apparently
// identical mesh can reorder faces. Reject the entire detailed record then.
function signature(points, indices) {
  let n = 2166136261
  for (const point of points) for (const v of point)
    n = Math.imul(n ^ (Math.round(v*10)&65535), 16777619)
  for (const v of indices) n = Math.imul(n ^ (v&65535), 16777619)
  return n
}

export function roofModel(tile, id, points, indices) {
  const data = survey(tile), at = data?.offset.get(id)
  if (at === undefined || signature(points,indices) !== (data.u16(at-4) | data.u16(at-2)<<16)) return null
  const {uint, features, span} = reader(tile,data,at+6)
  const pans = new Array(indices.length / 3)
  for (let n=uint();n>0;n--) {
    const paint = span()
    for (let count=uint(), t=0;count>0;count--) pans[t+=uint()] = paint
  }
  const crests = []
  for (let count=uint(), e=0;count>0;count--) crests.push(e+=uint())
  const details = features(true)
  const seen = new Uint8Array(pans.length)
  return {
    face(batch, i, a, b, c) {
      const paint = pans[i/3]
      if (!paint) return false
      seen[i/3]=1
      paint.draw(batch,a,b,c)
      return true
    },
    finish(batch) {
      for (const e of crests) {
        const t=Math.floor(e/3)
        if (!seen[t]) continue
        ridge(batch,points[indices[e]],points[indices[3*t+(e+1)%3]],pans[t].tint)
      }
      if (!details.length) return
      // Only triangles that made it into the near mesh may support a stack.
      // In particular, some towers are replaced by separate landmark models.
      for (const d of details) {
        if (!seen[d.face]) continue
        const base = pans[d.face]
        const support = (x,z) => {
          for (let t=0;t<pans.length;t++) {
            if (pans[t]!==base || !seen[t]) continue
            const a=points[indices[t*3]], b=points[indices[t*3+1]], c=points[indices[t*3+2]]
            const u=b[0]-a[0], v=b[2]-a[2], p=c[0]-a[0], q=c[2]-a[2]
            const det=u*q-v*p
            const l=((x-a[0])*q-(z-a[2])*p)/det
            const r=(u*(z-a[2])-v*(x-a[0]))/det
            if (l>=-1e-5 && r>=-1e-5 && l+r<=1.00001)
              return a[1]+l*(b[1]-a[1])+r*(c[1]-a[1])
          }
        }
        adorn(batch,d,support,base.tint)
      }
    }
  }
}

export function roofFootprint(tile, rings, eave, top, fallback, base, tint, surveyed) {
  const data = survey(tile), at = data?.offset.get('f'+footprintKey(rings))
  if (at === undefined) return null
  const {bytes,u16} = data
  const envelope={rings,original:eave,top,base,tint:tint??fallback,
    edgeColour:i=>surveyed?.wall?.(i)?.tint ?? tint ?? fallback}
  if (bytes[at+4]===252) return sectioned(envelope,data,at+7,bytes[at+3]*unit,rgb)
  if (bytes[at+4]===254) {
    const wing=i=>({colour:rgb(u16(i)),style:bytes[i+2],angle:bytes[i+3]*unit,
      kind:bytes[i+4],rise:bytes[i+5]/10,offset:bytes[i+6]/10})
    return wings(envelope,bytes[at+7]*unit,(u16(at+8)<<16>>16)/10,[wing(at+10),wing(at+17)])
  }
  const details = reader(tile,data,at+6).features(false)
  const profile=bytes[at+4]===253 ? {fraction:bytes[at+7]/255,left:bytes[at+8]/10,right:bytes[at+9]/10} : null
  return shell(envelope,{colour:rgb(u16(at)),style:bytes[at+2],angle:bytes[at+3]*unit,
    kind:bytes[at+4],rise:bytes[at+5]/10,details,profile})
}
