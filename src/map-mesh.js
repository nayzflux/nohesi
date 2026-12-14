import * as T from 'three'
import { canopy } from './foliage.js'
import { campusResolution, campusFrame, bleedCampusEdges, paintCampus } from './campus-grounds-paint.js'
import { sportsResolution, paintSports } from './map/sports.js'

let foliage
export const sharedCanopy = () => foliage ??= canopy()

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
// Paint mapped gardens and squares from the original polygon rings. The
// resolution of a colour boundary is independent of the height samples.
function landCover(x,z,span,areas) {
  const res=campusResolution(x,z,span)||sportsResolution(x,z,span)
  if(typeof document==='undefined'||(!res&&!areas?.some(([kind])=>kind!=='water')))return landMaterial
  const canvas=document.createElement('canvas')
  canvas.width=canvas.height=res||512
  const ctx=canvas.getContext('2d')
  const frame=res?campusFrame(ctx,x,z,span):null
  if(!frame) {
    ctx.scale(canvas.width/span,canvas.height/span)
    ctx.translate(-x,-z)
  }
  for(const [kind,rings] of areas??[]) {
    if(kind==='water')continue
    ctx.fillStyle=kind==='green'?'#829954':kind==='bellecour'?'#d89a69':'#cbbfa7'
    ctx.beginPath()
    for(const ring of rings){
      ctx.moveTo(ring[0]/10,ring[1]/10)
      for(let i=2;i<ring.length;i+=2)ctx.lineTo(ring[i]/10,ring[i+1]/10)
      ctx.closePath()
    }
    ctx.fill('evenodd')
    if(frame)bleedCampusEdges(ctx,rings,x,z,span)
  }
  if(res)paintCampus(ctx,x,z,span)
  if(res)paintSports(ctx,x,z,span)
  const mat=landMaterial.clone()
  mat.map=new T.CanvasTexture(canvas)
  frame?.(mat.map)
  mat.map.colorSpace=T.SRGBColorSpace
  mat.userData.local=true
  mat.onBeforeCompile=shader=>{
    shader.fragmentShader=shader.fragmentShader.replace('#include <map_fragment>', '')
      .replace('#include <color_fragment>',`
        #include <color_fragment>
        vec4 cover=texture2D(map,vMapUv);
        diffuseColor.rgb=mix(diffuseColor.rgb,cover.rgb,cover.a);
      `)
  }
  return mat
}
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
  function relief(x,z,stride,n,heights,land,tint,openings,hidden,cuts,areas) {
    const geo=new T.BufferGeometry(),positions=[],colors=[],indices=[],uv=[]
    const material=landCover(x,z,n*stride,areas)
    // Average the four adjacent slope classifications at each grid corner.
    // Interpolate that field at cut vertices. Selecting just the cell to the
    // south-east painted identical sawteeth down a straight embankment.
    const lawn=new Float32Array((n+1)*(n+1))
    for(let j=0;j<n;j++)for(let i=0;i<n;i++){
      const cell=land[j*n+i]
      const weight=cell===0x98a26c?.68:cell===0x86975a?1:0
      if(!weight)continue
      const k=j*(n+1)+i
      lawn[k]+=weight
      lawn[k+1]+=weight
      lawn[k+n+1]+=weight
      lawn[k+n+2]+=weight
    }
    for(let j=0;j<=n;j++)for(let i=0;i<=n;i++)
      lawn[j*(n+1)+i]/=(i===0||i===n?1:2)*(j===0||j===n?1:2)
    const grass=color(0x86975a), paving=color(tint)
    const vertex=(u,y,v)=>{
      positions.push(x+u*stride,y,z+v*stride)
      const i=Math.max(0,Math.min(n-1,Math.floor(u))),j=Math.max(0,Math.min(n-1,Math.floor(v)))
      const a=u-i,b=v-j,k=j*(n+1)+i
      const t=(1-b)*((1-a)*lawn[k]+a*lawn[k+1])+b*((1-a)*lawn[k+n+1]+a*lawn[k+n+2])
      colors.push(paving.r+(grass.r-paving.r)*t,paving.g+(grass.g-paving.g)*t,paving.b+(grass.b-paving.b)*t)
      if(material.map)uv.push(u/n,1-v/n)
    }
    for(let j=0;j<=n;j++)for(let i=0;i<=n;i++){
      const k=j*(n+1)+i
      vertex(i,heights[k],j)
      if(i&&j&&!openings?.has(k-n-2)&&!hidden?.has(k-n-2)&&!cuts?.has(k-n-2))indices.push(k-n-2,k-1,k,k-n-2,k,k-n-1)
    }
    // Share vertices and normals between the intact grid and its trimmed
    // triangles. Separate flat-shaded batches made every cut look serrated.
    const vertices=new Map()
    for(const [k,tris] of cuts??[]) {
      if(hidden?.has(k)||openings?.has(k))continue
      for(const [a,y,b] of tris) {
        const u=(a-x)/stride,v=(b-z)/stride
        if(Number.isInteger(u)&&Number.isInteger(v)&&Math.abs(heights[v*(n+1)+u]-y)<.001){
          indices.push(v*(n+1)+u)
          continue
        }
        const id=Math.round((a-x)*1000)*262144+Math.round((b-z)*1000)
        let index=vertices.get(id)
        if(index===undefined){
          index=positions.length/3
          vertices.set(id,index)
          vertex(u,y,v)
        }
        indices.push(index)
      }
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
    if(uv.length)geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2))
    geo.computeVertexNormals()
    landMesh=new T.Mesh(geo,material)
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
    // Close mouldings are cullable in small street sections independently
    // of the block. The shader keeps drawing the same openings at any range.
    if (shape==='joinery')shape='joinery/'+Math.floor(x/65)+'/'+Math.floor(z/65)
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
      if (shape === 'foliage') sharedCanopy()
      const tree = shape === 'foliage'
      const trim=shape.startsWith('joinery/')
      const geometry = tree ? foliage.geometry : trim ? shapes.box : shapes[shape]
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
      if(trim){
        m.computeBoundingSphere()
        ;(group.userData.joinery??=[]).push(m)
      }
      // Crowns shade one another and stand in the shadow of the buildings like everything else.
      m.receiveShadow = true
      group.add(m)
    }
    return group
  }
  return {face,prop,decoration:prop,relief,finish,terrainMesh:true}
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
