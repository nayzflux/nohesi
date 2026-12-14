// Clip level by level. Projection is in local metres along, across and
// vertically above the road. Interpolate extra attributes (UVs) at every cut.
import { nearbySegments } from './road.js'

function partition(points, plane, outside) {
  const values = points.map(plane)
  if (values.every(d => d >= 0)) return points
  if (values.every(d => d <= 0)) {
    if (outside) outside.push(points)
    return null
  }
  const inside = [], rest = []
  for (let i = 0, j = points.length - 1; i < points.length; j = i++) {
    const a = points[j], b = points[i]
    const before = values[j], after = values[i]
    if ((before < 0 && after > 0) || (before > 0 && after < 0)) {
      const t = before / (before - after)
      const cut = a.map((v, k) => v + (b[k] - v) * t)
      inside.push(cut)
      if (outside) rest.push(cut)
    }
    if (after >= 0) inside.push(b)
    if (outside && after <= 0) rest.push(b)
  }
  if (outside && rest.length >= 3) outside.push(rest)
  return inside.length >= 3 ? inside : null
}

export function prism(points, q, margin, bottom, top, outside) {
  const { a, b, len, dx, dz, grade } = q
  const wa = (a.half ?? q.width) + margin
  const wb = (b.half ?? q.width) + margin
  const taper = (wb - wa) / len
  const pad = Math.max(0, margin)
  // Fast reject for the much more common disjoint case. A common outside
  // plane is sufficient. A corner-only inclusion test would miss a road
  // through the middle of a long wall.
  let shared = 63
  for (const p of points) {
    const x = p[0] - a.x, z = p[2] - a.z
    const t = x * dx + z * dz, u = z * dx - x * dz
    const h = p[1] - a.y - grade * t
    const w = wa + taper * t
    shared &= (h < bottom ? 1 : 0) | (h > top ? 2 : 0) |
      (t < -pad ? 4 : 0) | (t > len + pad ? 8 : 0) |
      (u > w ? 16 : 0) | (u < -w ? 32 : 0)
    if (!shared) break
  }
  if (shared) {
    if (outside) outside.push(points)
    return null
  }
  const along = p => (p[0] - a.x) * dx + (p[2] - a.z) * dz
  const side = p => (p[2] - a.z) * dx - (p[0] - a.x) * dz
  const rise = p => p[1] - a.y - grade * along(p)
  let part = points
  for (const plane of [
    p => rise(p) - bottom, p => top - rise(p),
    p => along(p) + pad, p => len + pad - along(p),
    p => wa + taper * along(p) - side(p), p => wa + taper * along(p) + side(p)
  ]) {
    part = partition(part, plane, outside)
    if (!part) break
  }
  return part
}

// Project a rotated box onto the street plane. The renderer applies roll,
// pitch, and finally yaw (YXZ). Include the lean of a slanted support when
// computing its footprint instead of treating it as a vertical post.
export function volume(x, y, z, w, h, d, yaw=0, pitch=0, roll=0) {
  const dx = Math.cos(yaw), dz = Math.sin(yaw)
  let u = w / 2, v = d / 2, rise = h / 2
  if (roll) {
    const s = Math.abs(Math.sin(roll)), c = Math.abs(Math.cos(roll))
    ;[u, rise] = [c*u + s*rise, s*u + c*rise]
  }
  if (pitch) {
    const s = Math.abs(Math.sin(pitch)), c = Math.abs(Math.cos(pitch))
    ;[v, rise] = [c*v + s*rise, s*v + c*rise]
  }
  const corners = [
    [x-u*dx+v*dz, y, z-u*dz-v*dx], [x+u*dx+v*dz, y, z+u*dz-v*dx],
    [x+u*dx-v*dz, y, z+u*dz+v*dx], [x-u*dx-v*dz, y, z-u*dz+v*dx]
  ]
  return { corners, rise }
}

export function obstructs(box, margin=.1, bottom=.08, top=4.1, roads) {
  const { corners, rise } = box
  const candidates = roads ?? roadCandidates(corners, margin, bottom-rise, top+rise)
  return candidates.some(q => prism(corners, q, margin, bottom-rise, top+rise))
}

// Carve the traversable space out of a face. Keep its UV and optional survey
// coordinates barycentric on either side of the cut. In particular, never
// discard an entire long bridge wall because its centroid lies over a lane.
export function reserve(batch, { margin=.10, bottom=-.32, top=4.25, roads, props=true, tunnelTop=top }={}) {
  const roof=q=>q.tunnel?tunnelTop:top
  function face(a, b, c, d, tint, material, u=1, v=1, uv, photoUV) {
    const points = d ? [a,b,c,d] : [a,b,c]
    const candidates = roads ?? roadCandidates(points, margin, bottom, Math.max(top,tunnelTop))
    if (!candidates.length || !candidates.some(q => prism(points,q,margin,bottom,roof(q)))) {
      batch.face(a,b,c,d,tint,material,u,v,uv,photoUV)
      return
    }
    const tex = uv ?? [0,0,u,0,u,v,0,v]
    const vertices = points.map((p,i) => [p[0],p[1],p[2],tex[2*i],tex[2*i+1],
      photoUV?.[2*i]??0,photoUV?.[2*i+1]??0])
    let fragments = d ? [vertices.slice(0,3),[vertices[0],vertices[2],vertices[3]]] : [vertices]
    for (const q of candidates) {
      const next = []
      for (const triangle of fragments) {
        const rest = []
        if (prism(triangle,q,margin,bottom,roof(q),rest)) next.push(...rest)
        else next.push(triangle)
      }
      if (!next.length) return
      fragments = next
    }
    for (const fragment of fragments) {
      for (let i=1;i+1<fragment.length;i++) {
        const p=fragment[0],r=fragment[i],s=fragment[i+1]
        // A second clipping plane can pass through an existing edge and
        // leave three collinear vertices. Never send that sliver to the
        // normal / UV generator. Check all axes so vertical walls survive.
        const x=r[0]-p[0],y=r[1]-p[1],z=r[2]-p[2]
        const X=s[0]-p[0],Y=s[1]-p[1],Z=s[2]-p[2]
        const nx=y*Z-z*Y,ny=z*X-x*Z,nz=x*Y-y*X
        if(nx*nx+ny*ny+nz*nz<4e-16)continue
        batch.face(p.slice(0,3),r.slice(0,3),s.slice(0,3),null,tint,material,1,1,
          [p[3],p[4],r[3],r[4],s[3],s[4]], photoUV && [p[5],p[6],r[5],r[6],s[5],s[6]])
      }
    }
  }
  function prop(x,y,z,w,h,d,c,yaw,shape,pitch,roll) {
    if (!obstructs(volume(x,y,z,w,h,d,yaw,pitch,roll),margin,bottom,top,roads)) {
      batch.prop(x,y,z,w,h,d,c,yaw,shape,pitch,roll)
    }
  }
  return { ...batch, face, prop: props ? prop : batch.prop }
}

export function roadCandidates(points, margin, bottom, top) {
  let left = Infinity, right = -Infinity, near = Infinity, far = -Infinity
  let low = Infinity, high = -Infinity
  for (const [x, y, z] of points) {
    left = Math.min(left, x)
    right = Math.max(right, x)
    near = Math.min(near, z)
    far = Math.max(far, z)
    low = Math.min(low, y)
    high = Math.max(high, y)
  }
  const x = (left + right) / 2, z = (near + far) / 2
  const radius = Math.hypot(right - left, far - near) / 2
  return nearbySegments(x, z, radius + 12 + margin).filter(q => {
    const { a, b } = q
    const width = Math.max(a.half ?? q.width, b.half ?? q.width) + margin
    return Math.max(a.y,b.y) + top + .1 > low && Math.min(a.y,b.y) + bottom - .1 < high &&
      Math.max(a.x,b.x) + width > left && Math.min(a.x,b.x) - width < right &&
      Math.max(a.z,b.z) + width > near && Math.min(a.z,b.z) - width < far
  })
}
