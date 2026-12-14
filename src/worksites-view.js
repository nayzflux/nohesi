import * as T from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { road, width, walkWidth, segmentAt, axis } from './road.js'
import { terrain } from './terrain.js'
import { size } from './lyon.js'
import { roadAt } from './surface.js'
import { inBuilding } from './placement.js'
import { blockedByFence } from './enclosures.js'
import { crossesTrack, onPlatform, stationTracks } from './stations.js'
import { obstructs, volume } from './clearance.js'

const rubber=0x2d3034,zinc=0x818991,red=0xe4392a,yellow=0xffcf19,orange=0xff671f,white=0xfff9df

// Portable AK5, B0, B1 or K5a. A single vertex-coloured mesh per type, built
// only after at least one valid site has entered the camera neighbourhood.
function model(type){
  const parts=[]
  function part(geometry,colour,x,y,z,angle=0) {
    geometry.rotateZ(angle).translate(x,y,z)
    const g=geometry.index?geometry.toNonIndexed():geometry
    g.deleteAttribute('uv')
    const n=g.getAttribute('position').count
    const rgb=new Float32Array(3*n),tint=new T.Color(colour)
    for(let i=0;i<n;i++)tint.toArray(rgb,i*3)
    g.setAttribute('color',new T.BufferAttribute(rgb,3))
    parts.push(g)
  }
  const box=(x,y,z,w,h,d,c,a)=>part(new T.BoxGeometry(w,h,d),c,x,y,z,a)
  const disc=(x,y,z,r,c)=>part(new T.CircleGeometry(r,20),c,x,y,z)
  if(type==='cone'){
    box(0,.028,0,.395,.095,.395,rubber)
    for(let i=0;i<5;i++){
      const radius=k=>.173-.025*k
      part(new T.CylinderGeometry(radius(i+1),radius(i),.126,10),i%2?white:orange,0,.138+.126*i,0)
    }
  }else{
    box(0,.07,0,.53,.19,.52,rubber)
    box(0,.166,0,.36,.04,.32,zinc)
    box(0,.82,0,.063,1.31,.062,zinc)
    box(0,.541,.058,.88,.25,.058,white)
    for(let i=-1;i<=1;i++)box(.244*i,.541,.093,.132,.215,.014,red,-.33)
    if(type==='ban'||type==='entry'){
      part(new T.CylinderGeometry(.456,.456,.06,24).rotateX(Math.PI/2),zinc,0,1.26,.072)
      disc(0,1.26,.112,.45,red)
      if(type==='entry')box(0,1.26,.127,.65,.147,.02,white)
      else disc(0,1.26,.124,.354,white)
    }else{
      const triangle=(r,z,c)=>{
        const shape=new T.Shape()
        shape.moveTo(-r*.866,-r/2)
        shape.lineTo(r*.866,-r/2)
        shape.lineTo(0,r)
        shape.closePath()
        part(new T.ShapeGeometry(shape),c,0,1.12,z)
      }
      triangle(.61,.065,zinc)
      triangle(.59,.077,red)
      triangle(.467,.09,yellow)
      // Worker, shovel and pile of earth.
      disc(.053,1.352,.109,.051,rubber)
      box(-.027,1.245,.11,.09,.18,.018,rubber,-.65)
      box(-.104,1.111,.11,.063,.17,.018,rubber,-.47)
      box(-.18,1.008,.11,.051,.149,.018,rubber,-.66)
      box(-.002,1.147,.11,.168,.05,.018,rubber,-.24)
      box(.054,1.045,.11,.055,.175,.018,rubber,.26)
      box(.048,1.227,.11,.173,.042,.018,rubber,.28)
      box(.126,1.132,.11,.024,.386,.017,rubber,.87)
      box(.252,.982,.11,.132,.067,.017,rubber,.28)
      box(.195,.949,.11,.201,.055,.017,rubber)
    }
  }
  return mergeGeometries(parts)
}

// The game already streams and places furniture. Do not start a tile or
// move furniture to make room. Try a short run of sidewalk on the right,
// avoiding crossings, tram platforms, traffic lanes and tall steps.
export function worksiteAnchor(span,dir,cone=false,offset=0){
  const edge=dir>0?span.a:span.b
  const route=axis(edge)
  const w=cone?.4:1.07,h=cone?.72:1.78,d=cone?.4:.52
  for(const delta of cone?[0,-.8,.8]:[-5,-2,1.5,-8,4.5,7.5]){
    const s=edge+dir*(delta+offset)
    if(s<route.start||s>route.end)continue
    const q=segmentAt(s)
    if(q.fast||q.tunnel||q.bridge||q.order||q.private||q.one&&dir<0||
        q.name!==segmentAt((span.a+span.b)/2).name||Math.abs(q.grade)>.115)continue
    const walk=walkWidth(q,dir,(s-q.s)/q.len)
    if(walk<w+.27)continue
    const along=road(s,dir*(width(s)+w/2+.24))
    const {x,z}=along,tile=terrain(x,z)
    // At a tile seam an as-yet unstreamed bench may be just behind the
    // sign. Prefer another position rather than pulling in distant tiles.
    if(!tile?.claimed||Math.min(x-tile.x0,z-tile.z0,tile.x0+size-x,tile.z0+size-z)<2.5)continue
    const ground=roadAt(x,z,along.y,.4,.4)
    if(!ground?.walk||ground.q.id!==q.id)continue
    const y=ground.y,yaw=q.yaw+(dir<0?Math.PI:0)
    if(tile.claimed.some(f=>f.platform?onPlatform(f,x,z,w*.55):
      Math.hypot(x-f.x,z-f.z)<w*.58+(f.radius??.4)+.19))continue
    const solid=volume(x,y+h/2,z,w,h,d,yaw)
    if(obstructs(solid,.14,-.3,4.2)||crossesTrack(solid,stationTracks(tile))||
      inBuilding(x,z,y,w*.55,h)||blockedByFence(x,z,y,yaw,w,d,h))continue
    return {x,y,z,yaw,s,type:cone?'cone':!span.closed?'works':span.dir?'entry':'ban'}
  }
}

export function createWorksiteView(scene){
  const meshes=new Map(),placed=new Map()
  const transform=new T.Object3D()
  let previous,fromX,fromZ,after=0
  function instance({type,x,y,z,yaw}){
    let mesh=meshes.get(type)
    if(!mesh){
      mesh=new T.InstancedMesh(model(type),new T.MeshLambertMaterial({vertexColors:true,side:T.DoubleSide}),72)
      mesh.count=0
      mesh.frustumCulled=false
      mesh.castShadow=mesh.receiveShadow=true
      meshes.set(type,mesh)
      scene.add(mesh)
    }
    transform.position.set(x,y,z)
    transform.rotation.y=-yaw
    transform.updateMatrix()
    if(mesh.count<72)mesh.setMatrixAt(mesh.count++,transform.matrix)
  }
  return (sites,camera)=>{
    if(!sites&&!previous)return
    const now=performance.now()
    const {x,z}=camera
    if(previous===sites&&Math.hypot(x-fromX,z-fromZ)<20&&now<after)return
    if(sites!==previous)placed.clear()
    after=now+1200
    previous=sites
    fromX=x
    fromZ=z
    for(const mesh of meshes.values())mesh.count=0
    const kept=[]
    // Closures have priority over a nearby caution for the same project.
    const spans=sites?.spans??[]
    for(let i=spans.length-1;i>=0;i--){
      const span=spans[i]
      for(const dir of span.dir?[span.dir]:[1,-1]){
        const s=dir>0?span.a:span.b
        const p=road(s)
        if(Math.hypot(p.x-x,p.z-z)>245)continue
        const key=span.key+':'+s+':'+dir
        let sign=placed.get(key)
        if(!sign){
          sign=worksiteAnchor(span,dir)
          if(!sign)continue
          placed.set(key,sign)
        }
        if(kept.some(q=>Math.hypot(q.x-sign.x,q.z-sign.z)<(q.type==='cone'?1:15)))continue
        instance(sign)
        kept.push(sign)
        if(!span.dir){
          for(const d of [4,8,12]){
            if(d>span.b-span.a)break
            const cone=worksiteAnchor(span,dir,true,d)
            if(!cone||kept.some(q=>Math.hypot(q.x-cone.x,q.z-cone.z)<1.5))continue
            instance(cone)
            kept.push(cone)
          }
        }
      }
    }
    for(const mesh of meshes.values()){
      mesh.visible=mesh.count>0
      mesh.instanceMatrix.needsUpdate=true
    }
  }
}
