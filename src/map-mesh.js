import * as T from 'three'
import { canopy } from './foliage.js'

let foliage

// One indexed mesh per surface material per tile. Small repeated props share
// geometry and use instance colours rather than individual draw calls.
const palette = new Map()
const color = value => {
  if (!palette.has(value)) palette.set(value, new T.Color(value))
  return palette.get(value)
}
const solid = new T.MeshLambertMaterial({ vertexColors:true, side:T.DoubleSide, flatShading:true })
const paint = new T.MeshLambertMaterial({ flatShading:true })
// Anything painted or laid flat on another surface: lane lines, crossings,
// gutters, rails, cycle lanes. Drawn just in front of what it lies on, so the
// two never flicker into each other however far away.
export const decal = new T.MeshLambertMaterial({ vertexColors:true, side:T.DoubleSide, flatShading:true,
  polygonOffset:true, polygonOffsetFactor:-2, polygonOffsetUnits:-8 })
const landMaterial=new T.MeshLambertMaterial({vertexColors:true})
const shapes = {
  box:new T.BoxGeometry(), crown:new T.IcosahedronGeometry(.55,0),
  drum:new T.CylinderGeometry(.5,.5,1,12), spire:new T.ConeGeometry(.5,1,8),
  dome:new T.SphereGeometry(.5,12,6),
  // Lamp masts, lantern glass and litter bags narrow towards the top.
  taper:new T.CylinderGeometry(.3,.5,1,10)
}
const dummy = new T.Object3D()
export function batch() {
  const buffers = new Map(), props = new Map()
  let landMesh
  function relief(x,z,stride,n,heights,land,tint,openings,hidden) {
    const geo=new T.BufferGeometry(),positions=[],colors=[],indices=[]
    for(let j=0;j<=n;j++)for(let i=0;i<=n;i++){
      const k=j*(n+1)+i
      positions.push(x+i*stride,heights[k],z+j*stride)
      const c=color(land[Math.min(j,n-1)*n+Math.min(i,n-1)]||tint)
      colors.push(c.r,c.g,c.b)
      if(i&&j&&!openings?.has(k-n-2)&&!hidden?.has(k-n-2))indices.push(k-n-2,k-1,k,k-n-2,k,k-n-1)
    }
    // Give each trimmed portal cell an independent floor without dragging
    // the connected hillside triangles down across the tunnel entrance.
    if(openings)for(const [k,y] of openings) {
      const a=x+k%(n+1)*stride,b=z+Math.floor(k/(n+1))*stride
      face([a,y,b],[a,y,b+stride],[a+stride,y,b+stride],[a+stride,y,b],0x746e64)
    }
    geo.setIndex(indices)
    geo.setAttribute('position',new T.Float32BufferAttribute(positions,3))
    geo.setAttribute('color',new T.Float32BufferAttribute(colors,3))
    geo.computeVertexNormals()
    landMesh=new T.Mesh(geo,landMaterial)
    landMesh.receiveShadow=true
  }
  function face(a,b,c,d,tint,material=solid,u=1,v=1,uv,photoUV) {
    if (!buffers.has(material)) buffers.set(material,{p:[],rgb:[],idx:[],tex:[],survey:[]})
    const {p,rgb,idx,tex,survey} = buffers.get(material)
    if (photoUV) survey.push(...photoUV)
    const i=p.length/3, col=color(tint)
    p.push(...a,...b,...c)
    idx.push(i,i+1,i+2)
    if (d) {
      p.push(...d)
      idx.push(i,i+2,i+3)
    }
    for (let k=0;k<(d?4:3);k++) rgb.push(col.r,col.g,col.b)
    if (material.map) {
      if (uv) tex.push(...uv)
        else if (d) tex.push(0,0,u,0,u,v,0,v)
        else tex.push(0,0,u,0,u,v)
    }
  }
  function prop(x,y,z,w,h,d,tint,yaw=0,shape='box',pitch=0,roll=0) {
    if (!props.has(shape)) props.set(shape,[])
    props.get(shape).push([x,y,z,w,h,d,tint,yaw,pitch,roll])
  }
  function finish() {
    const group=new T.Group()
    if(landMesh)group.add(landMesh)
    for (const [mat,{p,rgb,idx,tex,survey}] of buffers) {
      const geo=new T.BufferGeometry()
      geo.setAttribute('position',new T.Float32BufferAttribute(p,3))
      geo.setAttribute('color',new T.Float32BufferAttribute(rgb,3))
      if (survey.length) geo.setAttribute('photoUV', new T.Float32BufferAttribute(survey, 2))
      if (tex.length) geo.setAttribute('uv',new T.Float32BufferAttribute(tex,2))
      geo.setIndex(idx)
      geo.computeVertexNormals()
      const m=new T.Mesh(geo,mat)
      m.castShadow=mat.userData.wall || false
      m.receiveShadow=true
      group.add(m)
    }
    for (const [shape,items] of props) {
      if (shape === 'foliage') foliage ??= canopy()
      const tree = shape === 'foliage'
      const geometry = tree ? foliage.geometry : shapes[shape]
      const material = tree ? foliage.material : paint
      const m = new T.InstancedMesh(geometry, material, items.length)
      items.forEach(([x,y,z,w,h,d,tint,yaw,pitch,roll],i)=>{
        dummy.position.set(x,y,z)
        dummy.rotation.set(pitch,-yaw,roll,'YXZ')
        dummy.scale.set(w,h,d)
        dummy.updateMatrix()
        m.setMatrixAt(i,dummy.matrix)
        m.setColorAt(i,color(tint))
      })
      m.castShadow=true
      m.receiveShadow = !tree
      group.add(m)
    }
    return group
  }
  return {face,prop,relief,finish}
}

export function polygon(rings,emit) {
  const contours=rings.map(r=>{
    const a=[]
    for(let i=0;i<r.length;i+=2) a.push(new T.Vector2(r[i]/10,r[i+1]/10))
    return a
  })
  const triangles=T.ShapeUtils.triangulateShape(contours[0],contours.slice(1))
  const points=contours.flat()
  for (const [a,b,c] of triangles) emit(points[a],points[b],points[c])
}
