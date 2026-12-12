import * as T from 'three'
import { texture, mesh } from './graphics.js'
import { tunnel } from './road.js'
import { size } from './lyon.js'
import { terrain, evict, streets, surface, paths } from './terrain.js'
import { architecture, landmarks } from './architecture.js'
import { furniture } from './furniture.js'
import { batch } from './map-mesh.js'
import { facade } from './facades.js'
import { trams } from './tram.js'

let seed = 391
function random() {
  seed = 16807 * seed % 2147483647
  return seed / 2147483647
}
function asphalt() {
  const map = texture(768, 768, (ctx, w, h) => {
    const data = ctx.createImageData(w, h)
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const index = (x + y * w) * 4
        const stripe = Math.cos((x / w - 0.5) * 6 * Math.PI)
        const grey = 82 + 33 * (random() - 0.5) + 4 * Math.cos(stripe * Math.PI)
        data.data[index] = grey
        data.data[index + 1] = grey + 1
        data.data[index + 2] = grey + 9
        data.data[index + 3] = 255
      }
    }
    ctx.putImageData(data, 0, 0)
    for (let i = 0; i < 2300; i++) {
      ctx.fillStyle = random() < 0.5 ? '#11132410' : '#ffffee10'
      ctx.fillRect(random() * w, random() * h, 1 + random() * 2, random() * 53)
    }
  })
  map.wrapT = map.wrapS = T.RepeatWrapping
  return new T.MeshLambertMaterial({ map, vertexColors:true, side: T.DoubleSide })
}

function sky(scene) {
  const sun = new T.Vector3(0.35, 0.163, -0.92).normalize()
  const material = new T.ShaderMaterial({
    side: T.BackSide,
    depthWrite: false,
    uniforms: { sun: { value: sun } },
    vertexShader: `
      varying vec3 direction;
      void main() {
        direction = position;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
      }
    `,
    fragmentShader: `
      varying vec3 direction;
      uniform vec3 sun;
      float hash(vec2 p) {
        return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.54);
      }
      float noise(vec2 p) {
        vec2 i = floor(p);
        vec2 f = smoothstep(0., 1., fract(p));
        return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),
                   mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x), f.y);
      }
      void main() {
        vec3 d = normalize(direction);
        float h = max(0., d.y);
        float distanceSun = length(d-sun);
        vec3 c = mix(vec3(1.,.6,.37), vec3(.095,.385,.74), smoothstep(.018,.36,h));
        c = mix(c,vec3(.039,.167,.404),smoothstep(.46,1.,h));
        vec2 uv = d.xz / (h+.04) * vec2(1.7,4.7);
        float cloud = noise(uv)*.57 + noise(uv*2.9)*.26 + noise(uv*7.)*.12 + noise(uv*15.)*.05;
        float density = smoothstep(.49,.69,cloud) * smoothstep(.04,.21,h);
        c = mix(c, mix(vec3(1.,.66,.48),vec3(1.,.937,.811),cloud),density*.86);
        c += vec3(1.,.49,.12) * .47 * exp(-distanceSun*4.);
        c += vec3(1.,.8,.48) * .5 * exp(-distanceSun*14.);
        c = mix(c, vec3(1.,1.,.84),1.-smoothstep(.033,.035,distanceSun));
        gl_FragColor = vec4(c,1.);
        #include <colorspace_fragment>
      }
    `
  })
  const dome = mesh(scene, new T.SphereGeometry(2050, 32, 24), material)
  dome.renderOrder = -10
  return dome
}

export function buildWorld(scene) {
  const dome = sky(scene)
  scene.fog = new T.FogExp2(0xffdfc5, 0.0044)
  const ambient = new T.HemisphereLight(0xfff5ff, 0xc3acbd, 1.62)
  scene.add(ambient)
  const sun = new T.DirectionalLight(0xffe2b2, 2.45)
  scene.add(sun, sun.target)
  sun.castShadow = true
  sun.shadow.mapSize.set(2048, 2048)
  Object.assign(sun.shadow.camera, { left: -39, right: 39, top: 39, bottom: -39, near: 1, far: 205 })
  sun.shadow.camera.updateProjectionMatrix()
  sun.shadow.bias = -0.00028
  sun.shadow.normalBias = 0.032
  const roadMat = asphalt()
  const materials = {
    stone: [0,1,2,3].map(i=>facade('stone',i)),
    business: facade('glass',1), church: facade('church'), hall: facade('hall')
  }
  const loaded = new Map()
  const details = new Map()
  const skyline = batch()
  const transit = trams(scene)
  landmarks(skyline)
  scene.add(skyline.finish())
  const distant = new Map()
  // Keep the most recognisable silhouettes visible beyond the street-level tiles.
  for (const [x,z] of [[-860,-490],[-879,-678],[1564,-362],[1350,-615],[1822,-494],
      [1967,-142],[1706,-116],[-1210,2800],[220,-111],[228,-1110]]) {
    for(let i=-1;i<=1;i++) for(let j=-1;j<=1;j++) {
      const t=terrain(x+i*size,z+j*size)
      if(!t || distant.has(t.key))continue
      const b=batch()
      architecture(t,b,materials,true)
      const group=b.finish()
      scene.add(group)
      distant.set(t.key,group)
    }
  }

  function discard(map,key) {
    const group=map.get(key)
    for (const obj of group.children) {
      if(obj.isInstancedMesh) obj.dispose()
      else obj.geometry.dispose()
      if(obj.material.userData.local) {
        obj.material.map.dispose()
        obj.material.dispose()
      }
    }
    scene.remove(group)
    map.delete(key)
  }
  function load(t,detail) {
    const b=batch()
    if(detail) {
      paths(t,b)
      furniture(t,b)
    } else {
      surface(t,b)
      streets(t,b,roadMat)
      architecture(t,b,materials)
    }
    const group=b.finish()
    group.userData.x=t.x0+120
    group.userData.z=t.z0+120
    scene.add(group)
    const target=detail?details:loaded
    target.set(t.key,group)
  }
  let lastX=Infinity,lastZ=Infinity
  return (camera,s,time,orbit) => {
    const {x,z}=camera.position
    if(Math.hypot(x-lastX,z-lastZ)>12) {
      lastX=x
      lastZ=z
      for(const map of [details,loaded]) for(const [key,obj] of map){
        const {x:u,z:v}=obj.userData
        const dist=Math.hypot(u-x,v-z)
        const limit=map===details?350:625
        obj.visible=dist<limit
        if(dist>limit+155)discard(map,key)
      }
      evict(x,z)
      for(let i=-3;i<=3;i++) for(let j=-3;j<=3;j++) {
        const u=(Math.floor(x/size)+i+.5)*size,v=(Math.floor(z/size)+j+.5)*size
        const dist=Math.hypot(u-x,v-z)
        if(dist>625)continue
        const t=terrain(u,v)
        if(!t)continue
        if(!loaded.has(t.key))load(t,false)
        if(dist<350 && !details.has(t.key))load(t,true)
      }
      for(const [k,g] of distant)g.visible=!loaded.get(k)?.visible
    }
    transit(camera,time)
    dome.position.copy(camera.position)
    sun.target.position.copy(camera.position)
    sun.position.copy(camera.position).add(new T.Vector3(62, 52, -45))
    const inside = !orbit && tunnel(s)
    ambient.intensity = inside ? 0.94 : 1.62
    scene.fog.density = inside ? 0.008 : orbit ? 0.00265 : 0.0019
    scene.fog.color.set(inside ? 0x504747 : 0xffdfc5)
  }
}
