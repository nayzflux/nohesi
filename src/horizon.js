import * as T from 'three'
import { size, tileId, hasTile } from './lyon.js'
import { terrain, water } from './terrain.js'
import { polygon } from './map-mesh.js'
import { buildings } from './placement.js'
import { frame } from './surface.js'
import { roadTiles } from './road.js'
import { treeProfile } from './tree.js'
import { namedBuilding, detailed } from './architecture.js'
import { distantPalette } from './survey.js'
import { footprintKey } from './facades.js'

// Keep the real roofline across the rivers. Two indexed meshes per sector:
// large masses and landscape, then secondary volumes, streets and tree lines.
// Neither casts shadows into the near scene or keeps terrain/fixture caches alive.
const solid=new T.MeshLambertMaterial({vertexColors:true,flatShading:true,side:T.DoubleSide})
const colours=new Map()
function shade(hex) {
  if(!colours.has(hex))colours.set(hex,new T.Color(hex))
  return colours.get(hex)
}
const walls=[0xd8bc9e,0xdac6af,0xe6c3a1,0xc7b5a3,0xe2cdb4]
const roofs=[0xb7674d,0xaa624b,0xcd7955,0xa86149]
const special=new Set(['museum','basilica','hotel','opera'])

function buffer(){
  const xyz=[],rgb=[],idx=[]
  function vertex(x,y,z,tint,gain=1){
    const c=shade(tint)
    rgb.push(c.r*gain,c.g*gain,c.b*gain)
    return xyz.push(x,y,z)/3-1
  }
  function triangle(a,b,c){idx.push(a,b,c)}
  function quad(a,b,c,d){idx.push(a,b,c,a,c,d)}
  function finish(mat=solid){
    if(!idx.length)return
    const geo=new T.BufferGeometry()
    geo.setIndex(idx)
    geo.setAttribute('position',new T.Float32BufferAttribute(xyz,3))
    if(mat===solid)geo.setAttribute('color',new T.Float32BufferAttribute(rgb,3))
    geo.computeVertexNormals()
    return new T.Mesh(geo,mat)
  }
  return {vertex,triangle,quad,finish}
}

// Share the original vertices within each material, retaining pitched roofs
// and courtyards. No box approximations at the transition out of street LOD.
function shell(out,xyz,indices,tint,roof,base) {
  const count=xyz.length/3, lookup=new Int32Array(2*count)
  function v(i,cap){
    const j=i+(cap?count:0)
    if(!lookup[j]){
      const y=xyz[i*3+1]/10
      const footing=!cap&&y<base+.1
      lookup[j]=1+out.vertex(xyz[i*3]/10,footing?y-2:y,xyz[i*3+2]/10,cap?roof:tint,cap?1:footing?.54:.86)
    }
    return lookup[j]-1
  }
  for(let i=0;i<indices.length;i+=3){
    const a=indices[i]*3,b=indices[i+1]*3,c=indices[i+2]*3
    const u=xyz[b]-xyz[a],h=xyz[b+1]-xyz[a+1],w=xyz[b+2]-xyz[a+2]
    const x=xyz[c]-xyz[a],y=xyz[c+1]-xyz[a+1],z=xyz[c+2]-xyz[a+2]
    const cap=(u*z-w*x)**2>.145*((h*z-w*y)**2+(u*y-h*x)**2)
    if(cap && Math.max(xyz[a+1],xyz[b+1],xyz[c+1])<=base*10+1)continue
    out.triangle(v(a/3,cap),v(b/3,cap),v(c/3,cap))
  }
}

export function sector(tile,landmarkTile=false) {
  const {x0,z0,n,step,heights,key}=tile
  const core=buffer(),small=buffer(),river=buffer()
  const height=(x,z)=>{
    const a=Math.max(0,Math.min(n-1,(x-x0)/step)),b=Math.max(0,Math.min(n-1,(z-z0)/step))
    const i=Math.min(n-2,Math.floor(a)),j=Math.min(n-2,Math.floor(b)),u=a-i,v=b-j,k=j*n+i
    return (1-v)*(heights[k]*(1-u)+heights[k+1]*u)+v*(heights[k+n]*(1-u)+heights[k+n+1]*u)
  }

  // Low-resolution supporting mesh. A short vertical return covers differences
  // with the finely cut foreground without stretching a road down a slope.
  const cells=16, vertices=[]
  for(let j=0;j<=cells;j++)for(let i=0;i<=cells;i++){
    const x=x0+i*size/cells,z=z0+j*size/cells,y=height(x,z)-1
    const k=vertices.length
    const current=core.vertex(x,y,z,Math.abs(height(x-12,z)-height(x+12,z))+Math.abs(height(x,z-12)-height(x,z+12))>4?0x869365:0xb8aa94)
    vertices.push(current)
    if(i&&j)core.quad(vertices[k-cells-2],vertices[k-1],current,vertices[k-cells-1])
    if((i===0||i===cells)&&j)core.quad(vertices[k-cells-1],current,core.vertex(x,y-12,z,0x948876),core.vertex(x,height(x,z-15)-13,z-15,0x948876))
    if((j===0||j===cells)&&i)core.quad(vertices[k-1],current,core.vertex(x,y-12,z,0x948876),core.vertex(x-15,height(x-15,z)-13,z,0x948876))
  }
  for(const [kind,rings,y,end=y] of tile.areas){
    if(kind!=='water')continue
    const at=p=>river.vertex(p.x,(y+(end-y)*(p.y-z0)/size)/10,p.y,0xffffff)
    polygon(rings,(a,b,c)=>river.triangle(at(a),at(b),at(c)))
  }

  for(const [id,[bridge,xyz,indices]] of buildings(tile).entries()){
    let x=0,z=0,base=Infinity,top=-Infinity
    for(let i=0;i<xyz.length;i+=3){
      x+=xyz[i];z+=xyz[i+2]
      base=Math.min(base,xyz[i+1]);top=Math.max(top,xyz[i+1])
    }
    x*=.3/xyz.length;z*=.3/xyz.length
    const h=(top-base)/10
    if(!bridge&&h<3)continue
    const name=namedBuilding(x,z)
    if(landmarkTile&&(name||h>=52))continue
    if(special.has(name)||detailed.some(d=>(x-d.x)**2+(z-d.z)**2<(bridge?784:400)))continue
    const modern=h>40 || x>1320&&x<2250&&z>-740&&z<400 || z>1390&&x<-860
    const {tint,roof}=bridge?{}:distantPalette(tile,id)
    const seed=Math.abs(Math.floor(x*43+z*79))
    shell(h>=14||bridge?core:small,xyz,indices,bridge?0x938577:tint??(modern?0x93adba:walls[seed%5]),
      bridge?0x9f9587:roof??(modern?0x8795a1:roofs[seed%4]),bridge?-Infinity:base/10)
  }
  for(const [h,style,pitched,rings,,clearance=0] of tile.buildings){
    if(h<35||landmarkTile&&h>=530)continue
    const out=h>=140?core:small, ring=rings[0]
    const seed=Math.abs(ring[0]*43+ring[1]*79)
    const datum=height(ring[0]/10,ring[1]/10)
    const base=datum+(clearance?clearance/10:-4),top=datum+h/10
    const colour=distantPalette(tile,'f'+footprintKey(rings))
    const tint=colour.tint??(style?0xa9bbc4:walls[seed%5])
    const roof=colour.roof??(style?0x8795a1:roofs[seed%4])
    for(const contour of rings){
      const edge=[]
      for(let i=0;i<contour.length;i+=2){
        const x=contour[i]/10,z=contour[i+1]/10
        edge.push(out.vertex(x,base,z,tint,.52),out.vertex(x,top,z,tint,.87))
      }
      for(let i=0;i<edge.length;i+=2)out.quad(edge[i],edge[i+1],edge[(i+3)%edge.length],edge[(i+2)%edge.length])
    }
    const cap=p=>out.vertex(p.x,top,p.y,roof)
    polygon(rings,(a,b,c)=>out.triangle(cap(a),cap(b),cap(c)))
  }

  for(const q of roadTiles.get(key)??[]){
    if(q.tunnel || !q.bridge&&!q.major&&!q.fast)continue
    const f=frame(q), {a,b}=q, out=q.bridge?core:small
    const A=(s,dy)=>out.vertex(a.x+s*f.nax*f.wa,a.y+dy,a.z+s*f.naz*f.wa,dy?0x95897b:0x575559)
    const B=(s,dy)=>out.vertex(b.x+s*f.nbx*f.wb,b.y+dy,b.z+s*f.nbz*f.wb,dy?0x95897b:0x575559)
    out.quad(A(-1,0),A(1,0),B(1,0),B(-1,0))
    if(q.bridge)for(const s of [-1,1])out.quad(A(s,-1.5),B(s,-1.5),B(s,.55),A(s,.55))
  }
  for(const point of tile.points){
    if(point[0]!=='tree' && point[0]!=='wood')continue
    const {seed,h,diameter,tint}=treeProfile(point)
    if(h<4 || point[0]==='wood'&&seed%3)continue
    const x=point[1]/10,z=point[2]/10,y=height(x,z)
    const out=h>=12?core:small,r=diameter*.5
    // Two staggered crown rings and a tapered trunk. Varying the azimuth
    // and waist breaks up the repeating silhouettes along the riverbanks.
    const apex=out.vertex(x+Math.cos(seed)*r*.18,y+h,z+Math.sin(seed)*r*.18,tint)
    const low=out.vertex(x,y+h*.32,z,tint,.31)
    const bottom=[],top=[]
    for(let i=0;i<5;i++){
      const a=i*Math.PI*.4+seed
      const w=r*(.86+.13*Math.cos(a*3+seed))
      bottom.push(out.vertex(x+Math.cos(a)*w,y+h*(.53+.04*Math.sin(a)),z+Math.sin(a)*w,tint,.57))
      top.push(out.vertex(x+Math.cos(a+.52)*w*.91,y+h*(.82+.05*Math.cos(a*2)),z+Math.sin(a+.52)*w*.91,tint,.88))
    }
    for(let i=0;i<5;i++){
      const k=(i+1)%5
      out.triangle(bottom[i],bottom[k],low)
      out.quad(bottom[i],top[i],top[k],bottom[k])
      out.triangle(top[i],apex,top[k])
    }
    for(const [a,b] of [[.18,0],[0,.18]])out.quad(
      out.vertex(x-a,y-1.6,z-b,0x645345),out.vertex(x+a,y-1.6,z+b,0x645345),
      out.vertex(x+a*.7,y+h*.54,z+b*.7,0x645345),out.vertex(x-a*.7,y+h*.54,z-b*.7,0x645345))
  }
  return {mass:core.finish(),blocks:small.finish(),river:river.finish(water)}
}

// Hysteresis keeps a simplified sector available until the full street tile
// has actually arrived. Horizon work never holds up a drivable first frame.
export function skylineRing(scene,near,landmarks) {
  const ring=new Map()
  const pending=[]
  let lastX=Infinity,lastZ=Infinity
  return (camera,budget=3)=>{
    const {x,z}=camera.position
    if(Math.hypot(x-lastX,z-lastZ)>24){
      lastX=x
      lastZ=z
      pending.length=0
      for(const [key,item] of ring) {
        const d=item.d=Math.hypot(item.x-x,item.z-z)
        if(d>2030||d<330){
          for(const obj of item.meshes){
            scene.remove(obj)
            obj.geometry.dispose()
          }
          ring.delete(key)
        }
      }
      const yaw=-camera.rotation.y
      for(let i=-8;i<=8;i++)for(let j=-8;j<=8;j++){
        const u=(Math.floor(x/size)+i+.5)*size,v=(Math.floor(z/size)+j+.5)*size
        const d=Math.hypot(u-x,v-z)
        if(d>1800 || d<425)continue
        const key=tileId(u,v)
        if(ring.has(key)||!hasTile(key))continue
        const ahead=((u-x)*Math.sin(yaw)-(v-z)*Math.cos(yaw))/d
        pending.push({key,x:u,z:v,d,priority:d*(1.35-.6*ahead)})
      }
      pending.sort((a,b)=>b.priority-a.priority)
    }
    const deadline=performance.now()+budget
    while(pending.length && performance.now()<deadline){
      const entry=pending.pop()
      const {mass,river,blocks}=sector(terrain(entry.x,entry.z),landmarks.has(entry.key))
      const meshes=[mass,river,blocks].filter(Boolean)
      for(const obj of meshes)scene.add(obj)
      ring.set(entry.key,{...entry,meshes,blocks})
    }
    for(const [key,item] of ring){
      const visible=item.d<=1800 && !near.get(key)?.visible
      for(const obj of item.meshes)obj.visible=visible&&(obj!==item.blocks||item.d<=1100)
    }
    return pending.length>0
  }
}
