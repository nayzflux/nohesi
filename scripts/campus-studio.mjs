import * as T from 'three'
import { batch } from '../src/map-mesh.js'
import { campus } from '../src/campus.js'
import { studio } from '../src/campus-kit.js'
import owners from '../src/map/campus-owners.js'
import extra from '../src/map/campus-extra.js'

const poses = {
  // Roof silhouettes at La Doua. Use with campus-review.mjs --street.
  gym:[2182.11,-2623,[112,243,127],[43,170,41]],
  gymFront:[2182.11,-2623,[89,174,128],[80,177,89]],
  gymWing:[2182.11,-2623,[137,178,42],[87,174,66]],
  gymNorth:[2182.11,-2623,[44,175,-29],[18,173,9]],
  eastGym:[2716.3,-2422.8,[78,218,58],[27,173,10]],
  astree:[2860.6,-2846.2,[-48,218,62],[12,172,-9]],
  astreeLane:[2860.6,-2846.2,[53,174,15],[17,176,24]],
  pasteur:[3074.55,-2721.06,[-48,226,76],[25,170,23]],
  berthollet:[2910.7,-2613.8,[37,226,54],[-11,173,-18]],
  grignardRoof:[2790.5,-2796.6,[52,219,57],[-10,173,-13]],
  jacquardRoof:[3290.5,-2805.8,[45,227,71],[-4,172,-8]],
  lippmann:[2678.5,-2707.1,[-60,213,50],[8,171,-19]],
  pascal:[2987.3,-2699.4,[47,248,61],[-13,171,-21]],
  verne:[3122.1,-2772.4,[44,232,-69],[-9,171,17]],
  enssib:[2256.8,-2503.1,[-58,225,38],[10,171,-11]],
  cei:[3643.4,-3178.6,[50,215,34],[-12,171,-9]],
  polytech:[2687.3,-2394.9,[-28,211,45],[8,170,-11]],
  bu: [2842.7,-2707.9,[74,173,85],[16,182,29]],
  grignard:[2731.85,-2768.86,[26,171.9,27],[63,176,2]],
  arcade:[2731.85,-2768.86,[10,171.72,1.34],[24,172,1.34]],
  marquee:[2229.36,-2699.44,[29,169.5,23],[10,171,8]],
  jacquard:[3222,-2788.64,[10,192,25],[8,174,7]],
  sapin:[2319.07,-2608.16,[32,170,15],[18,172,1.7]],
  ramp:[3048.86,-2503.59,[28,174,9],[12,172,1]],
  rotunda:[3148.7,-2872.63,[24,172,4],[3.3,172,5]],
  cycles:[3165.74,-3000.91,[8,171,-14],[1.5,171,5]],
  themis:[2962.06,-2820.5,[11,169.4,9.3],[3.5,172,1.5]],
  dugouts:[3472.04,-3138.12,[13,172,19],[.84,171,7]],
  inl: [2669.3,-2838.4,[-27,171,-19],[3,178,19]],
  fermi: [2669.3,-2838.4,[-5,170.5,-25],[2,178,17]],
  cpe: [2689.5,-2915.9,[32,171,81],[49,179,34]],
  factory: [3141.7,-2627.1,[-19,171,-34],[24,180,11]],
  rot: [3145.3,-2894.35,[-20,171,-53],[0,174,-14]],
  gaston: [2988.3,-2742.5,[12,171,-35],[0,175,0]],
  rotTop: [3145.3,-2894.35,[22,229,40],[0,174,0]],
  gastonTop: [2988.3,-2742.5,[-36,197,27],[0,175,0]],
  gastonWest: [2988.3,-2742.5,[-39,171,1],[0,175,0]],
  rotFront: [3145.3,-2894.35,[2,171,-43],[0,173,-19]],
  bassi:[3128.8,-2737.7,[5,171,37],[0,175,0]],
  seguin:[3272.1,-2731.5,[-14,171,35],[0,175,0]],
  dome:[2512.6,-2811.8,[17,170.5,24],[0,175,0]],
  pagode:[2661.7,-2943.6,[17,170.5,24],[0,175,0]],
  haefely:[2508.8,-2924.5,[64,171,87],[28,180,28]],
  graaff:[2562.7,-2810.9,[-7,171,59],[12,176,21]],
  atrium:[2473,-2411.5,[-24,171,44],[22,175,18]],
  condorcet:[2608.4,-2388.5,[57,171,36],[23,173,10]],
  mendel:[2821.2,-2580.9,[-59,172,26],[24,181,9]],
  quai:[2924.9,-2557.3,[34,171,157],[6,176,100]],
  quaiNorth:[2924.9,-2557.3,[51,171,-26],[7,175,25]],
  halle:[2991,-2636,[-37,171,34],[0,174,0]],
  capelle:[3677.9,-2855.5,[-34,171,22],[0,175,4]],
  relief:[3677.9,-2855.5,[-8,171,42],[0,175,16]],
  halleInside:[2991,-2636,[1,171,22],[0,174,2]],
  stacks:[3244.8,-2675.8,[89,213,67],[41,184,8]],
  galilee:[3059.8,-2594.9,[-8,171,-30],[35,174,5]],
  student:[3059.8,-2594.9,[28.4,188,76.4],[26.22,172,53.35]],
  dining:[3059.8,-2594.9,[55,171,74],[31,172,45]],
  mdeGate:[3164.2,-2932.4,[4,171,22],[27,173,22]],
  mde:[3164.2,-2932.4,[15,171,-25],[17,174,4]],
  double:[2976.8,-2570.3,[-29,171,18],[15,178,42]],
  expo:[2976.8,-2570.3,[32,171,-25],[35,178,12]],
  chaufferie:[3244.8,-2675.8,[83,171,-50],[41,184,8]],
  insa: [3314.5,-2768.3,[64,171,70],[25,175,27]],
  skyline: [2689.5,-2915.9,[142,245,89],[48,179,0]],
  upper: [3141.7,-2627.1,[88,216,-42],[29,179,12]],
  buEast: [2842.7,-2707.9,[68,171,11],[32,181,31]]
}

const canvas=document.querySelector('canvas')
let view, render
function stage() {
  const renderer=new T.WebGLRenderer({canvas,antialias:true,preserveDrawingBuffer:true})
  renderer.setSize(1080,640)
  renderer.shadowMap.enabled=true
  renderer.shadowMap.type=T.PCFSoftShadowMap
  const scene=new T.Scene()
  scene.background=new T.Color(0xb9d3ea)
  scene.add(new T.HemisphereLight(0xd5e5ff,0xded7c6,1.67))
  const sun=new T.DirectionalLight(0xfff3df,2.4)
  sun.castShadow=true
  sun.shadow.mapSize.set(2048,2048)
  Object.assign(sun.shadow.camera,{left:-77,right:77,bottom:-77,top:77,near:1,far:300})
  sun.shadow.bias=-.0002
  sun.shadow.normalBias=.034
  scene.add(sun,sun.target)
  for(const key of Object.keys({...owners,...extra})){
    const kit=batch()
    campus({key:+key},kit)
    scene.add(kit.finish())
  }
  const ground=new T.Mesh(new T.PlaneGeometry(2000,2000),new T.MeshLambertMaterial({color:0xb8b4aa}))
  ground.position.set(3000,169.45,-2700)
  ground.rotation.x=-Math.PI/2
  ground.receiveShadow=true
  scene.add(ground)
  const camera=new T.PerspectiveCamera(42,1080/640,.12,680)
  return (eye,target) => {
    camera.position.set(...eye)
    camera.lookAt(...target)
    sun.target.position.set(...target)
    sun.position.set(target[0]-53,target[1]+106,target[2]+86)
    renderer.render(scene,camera)
  }
}

async function gameShot(eye, target) {
  const {createView}=await import('../src/view.js')
  const {createGame}=await import('../src/game.js')
  const {nearest}=await import('../src/road.js')
  const {ground,walkHeight}=await import('../src/terrain.js')
  const {photosReady}=await import('../src/facades.js')
  view ??= createView(canvas,true)
  const [x,,z]=target
  const game=createGame(0,{density:0},nearest(x,z,-1,155).s)
  // The target may be a forecourt or a pavement with a surveyed grade
  // above the coarse DEM. Preserve the orbit's own ground datum.
  Object.assign(game.car,{x,z,y:walkHeight(x,z)})
  const dx=eye[0]-x,dz=eye[2]-z,dy=eye[1]-ground(x,z)-3
  const orbit={range:Math.hypot(dx,dy,dz),angle:Math.atan2(dx,dz),tilt:Math.atan2(dy,Math.hypot(dx,dz))}
  view.quality(true)
  view.reset()
  let pending
  do {
    pending=view.render(game,0,0,false,orbit,{clock:15,weather:'clear'})
    await photosReady()
  } while(pending)
}

window.plate=async(name,street)=>{
  const [x,z,a,b]=poses[name], {at}=studio(null,false,x,z)
  if(street)await gameShot(at(...a),at(...b))
  else (render??=stage())(at(...a),at(...b))
  return canvas.toDataURL('image/png').split(',')[1]
}
