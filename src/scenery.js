import * as T from 'three'
import { lightWindows } from './window-light.js'
import { texture, mesh } from './graphics.js'
import { tunnel } from './road.js'
import { size } from './lyon.js'
import { nightSurvey } from './night-survey.js'
import { streetLighting } from './weather.js'
import { drawRetaining } from './retaining.js'
import { water, terrain, evict, streetSteps, surface, pathSteps } from './terrain.js'
import { architecture, landmarks, skylineTiles } from './architecture.js'
import { furniture, lightShops } from './furniture.js'
import { batch } from './map-mesh.js'
import { facade, walls, photosPending, retainPhotos, releasePhotos } from './facades.js'
import { heads, lampIndex, scan } from './signals.js'
import { trams } from './tram.js'
import { fetchBlock } from './building-data.js'
import { unpackStreets } from './street-pack.js'
import { enclosureSteps } from './enclosures.js'
import { drawCampusGrounds } from './campus-grounds.js'
import { skylineRing, visibility } from './horizon.js'
import { streetBorderSteps, surfaceSteps } from './terrain.js'
import { architectureSteps } from './architecture.js'
import { furnitureSteps } from './furniture.js'
import { drawGuards } from './guards.js'
import { debris } from './debris.js'

// Keep file:// and the development map self-contained. In production start
// fetching in order of distance, before any tile needs its geometry.
function requestStreets(t) {
  if (typeof __STREET_VERSION__ === 'undefined' || !__STREET_VERSION__ ||
    location.protocol === 'file:' || t.fetching || t.bytes) return
  t.fetching = true
  const streets = fetch('./streets/' + __STREET_VERSION__ + '/' + t.key + '.bin', {signal:AbortSignal.timeout(6000)})
    .then(r => {
      if (!r.ok) throw Error(r.statusText)
      return r.arrayBuffer()
    })
    .then(data => { t.bytes = new Uint8Array(data) })
    .catch(() => { /* Missing tile or disconnected. Use the same local mesher. */ })
  // Share the scheduling barrier with the road but tolerate independent
  // failures. Even without the detailed block, the base city stays playable.
  Promise.allSettled([streets,fetchBlock(t)]).then(() => { t.fetching = false })
}

let seed = 391
function random() {
  seed = 16807 * seed % 2147483647
  return seed / 2147483647
}
function pavingSlabs() {
  const tiles = texture(512, 512, ctx => {
    ctx.fillStyle = '#afa89e'
    ctx.fillRect(0, 0, 512, 512)
    for (let row = 0; row < 6; row++) {
      for (let column = -1; column < 4; column++) {
        const x = 128 * column + row % 2 * 64
        const y = row * 512 / 6
        const grey = 222 + Math.floor(random() * 23)
        ctx.fillStyle = 'rgb(' + grey + ',' + grey + ',' + grey + ')'
        ctx.fillRect(x + 1, y + 1, 126, 83)
        ctx.fillStyle = '#ffffffab'
        ctx.fillRect(x + 1, y + 1, 126, 1)
      }
    }
    const image = ctx.getImageData(0, 0, 512, 512)
    for (let i = 0; i < image.data.length; i += 4) {
      const grit = (random() - 0.5) * 39
      for (let j = 0; j < 3; j++) image.data[i + j] += grit
    }
    ctx.putImageData(image, 0, 0)
  })
  tiles.wrapS = tiles.wrapT = T.RepeatWrapping
  return new T.MeshLambertMaterial({ map: tiles, side: T.DoubleSide, vertexColors: true })
}

function asphalt() {
  const map = texture(768, 768, (ctx, w, h) => {
    const data = ctx.createImageData(w, h)
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const index = (x + y * w) * 4
        const grain = random() - 0.5
        const grey = 81 + 45 * grain + (random() < 0.07 ? 29 * grain : 0)
        data.data[index] = grey
        data.data[index + 1] = grey + 1
        data.data[index + 2] = grey + 3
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
  const mat = new T.MeshLambertMaterial({ map, vertexColors: true, side: T.DoubleSide })
  const wet = { value: 0 }
  const tag = { value: false }
  mat.userData.tag = tag
  mat.userData.wet = wet
  mat.onBeforeCompile = shader => {
    shader.uniforms.wet = wet
    shader.uniforms.tag = tag
    shader.fragmentShader = 'uniform float wet; uniform bool tag;\n' + shader.fragmentShader.replace(
      '#include <map_fragment>', `
        #include <map_fragment>
        vec2 p = vMapUv;
        float grit = texture2D(map, p * 3.19).r;
        float mottle = texture2D(map, p * .047, 2.).r;
        // Portal triangles share the road mesh. Its dark tunnel tint
        // keeps the covered section dry even when viewed from outdoors.
        float exposed = wet * step(.9, vColor.g);
        float puddle = smoothstep(.079, .116, mottle);
        diffuseColor.rgb *= clamp(.95 + (grit - .1) * 1.7 + (mottle - .1) * 3., .64, 1.38);
        diffuseColor.rgb *= 1. - exposed * (.26 + puddle * .31);
      `).replace('#include <opaque_fragment>', `
        #include <opaque_fragment>
        if (tag) gl_FragColor.a = mix(1., .73 - puddle * .31, exposed);
      `)
  }
  return mat
}

const mixColor = (a, b, t) => a.clone().lerp(b, Math.min(1, Math.max(0, t)))
const ramp = (a, b, x) => Math.min(1, Math.max(0, (x - a) / (b - a)))
const tone = hex => new T.Color(hex)
const palette = {
  zenithDay: tone(0x1c5fc4), zenithDusk: tone(0x0a2b67), zenithNight: tone(0x02050f),
  midDay: tone(0x4a93dd), midDusk: tone(0x1862bd), midNight: tone(0x060b1d),
  lowDay: tone(0xb9d8f2), lowDusk: tone(0xff995e), lowNight: tone(0x0d1428),
  cloudDay: tone(0xffffff), cloudDusk: tone(0xffa97a), cloudNight: tone(0x1a2238),
  sunDay: tone(0xfff3df), sunDusk: tone(0xffb070), moon: tone(0x8ea6ff),
  fogDay: tone(0xcfdfee), fogDusk: tone(0xffdfc5), fogNight: tone(0x161d36)
}

// Position of the sun and the colours of the sky for an hour of the day.
export function daylight(hour) {
  const turn = (hour - 13) / 24 * Math.PI * 2
  const height = Math.cos(turn) * 0.78 - 0.1
  const azimuth = 0.364 + (hour - 17.5) / 24 * Math.PI * 2
  const flat = Math.sqrt(1 - height * height)
  const day = ramp(-0.02, 0.32, height)
  const night = 1 - ramp(-0.24, 0.03, height)
  const dusk = Math.max(0, 1 - Math.abs(height - 0.06) / 0.3) * (1 - night * 0.6)
  const blend = (a, b, c) => mixColor(mixColor(palette[a + 'Night'], palette[b + 'Dusk'], 1 - night), palette[c + 'Day'], day * (1 - dusk * 0.75))
  return {
    sun: new T.Vector3(Math.sin(azimuth) * flat, height, -Math.cos(azimuth) * flat),
    height, day, night, dusk,
    zenith: blend('zenith', 'zenith', 'zenith'), mid: blend('mid', 'mid', 'mid'), low: blend('low', 'low', 'low'),
    cloud: blend('cloud', 'cloud', 'cloud'), fog: blend('fog', 'fog', 'fog'),
    light: mixColor(palette.sunDusk, palette.sunDay, ramp(0.1, 0.5, height))
  }
}

function sky(scene) {
  const material = new T.ShaderMaterial({
    side: T.BackSide,
    depthWrite: false,
    uniforms: {
      time: { value: 0 },
      cover: { value: 0 },
      sun: { value: new T.Vector3(0.35, 0.163, -0.92).normalize() },
      zenith: { value: new T.Color() }, mid: { value: new T.Color() }, low: { value: new T.Color() },
      cloudTint: { value: new T.Color() }, glow: { value: 1 }, night: { value: 0 }
    },
    vertexShader: `
      varying vec3 direction;
      void main() {
        direction = position;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
      }
    `,
    fragmentShader: `
      varying vec3 direction;
      uniform vec3 sun, zenith, mid, low, cloudTint;
      uniform float glow, night, cover, time;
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
        vec3 c = mix(low, mid, smoothstep(.018,.36,h));
        c = mix(c, zenith, smoothstep(.46,1.,h));
        vec2 uv = d.xz / (h + .06) * vec2(1.3, 1.9) + time * vec2(.006, .002);
        float cloud = noise(uv)*.57 + noise(uv*2.9)*.26 + noise(uv*7.)*.12 + noise(uv*15.)*.05;
        cloud += noise(uv * 30.) * .026 + noise(uv * 64.) * .013;
        float density = smoothstep(.50, .72, cloud + .31 * cover) * smoothstep(.015, .18, h);
        // Stars and the moon come out as the sun goes below the horizon.
        vec2 cell = floor(d.xz / (d.y + .35) * 190.);
        float spark = fract(sin(dot(cell, vec2(127.1, 311.7))) * 43758.5453);
        float star = step(.9972, spark) * smoothstep(.05, .3, d.y) * night * (.5 + .5 * fract(spark * 91.7));
        c += vec3(.9, .95, 1.) * star * (1. - density);
        float moon = length(d + sun);
        c += vec3(.75, .82, 1.) * night * (1. - smoothstep(.045, .05, moon) + .25 * exp(-moon * 9.));
        float rim = smoothstep(.3, .7, cloud) * (1. - smoothstep(.6, .84, cloud));
        vec3 litCloud = cloudTint * (.53 + .34 * rim + .22 * noise(uv * 3.7));
        c = mix(c, litCloud, density * .94);
        c += vec3(1.,.49,.12) * .47 * glow * exp(-distanceSun*4.);
        c += vec3(1.,.8,.48) * .5 * glow * exp(-distanceSun*14.);
        c = mix(c, vec3(1.,1.,.84), (1.-smoothstep(.033,.035,distanceSun)) * step(-.02, sun.y) * (1. - cover));
        gl_FragColor = vec4(c,1.);
        #include <colorspace_fragment>
      }
    `
  })
  const dome = mesh(scene, new T.SphereGeometry(2050, 32, 24), material)
  dome.renderOrder = -10
  return dome
}

export function buildWorld(scene, settle = false) {
  const dome = sky(scene)
  const illuminate = streetLighting(scene)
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
  const slabs = pavingSlabs()
  const materials = {
    stone: [0,1,2,3].map(i=>facade('stone',i)),
    canut: facade('canut', 2),
    renaissance: facade('renaissance', 3),
    quays: facade('quays', 0),
    business: facade('glass',1), church: facade('church'), hall: facade('hall')
  }
  const loaded = new Map()
  const details = new Map()
  const paths = new Map()
  const guards = new Map()
  const fragments = debris(scene)
  let broken = new Map()
  // Glow of the street lamps and the lit lamp of every traffic light.
  const sprite = texture(64, 64, ctx => {
    const g = ctx.createRadialGradient(32, 32, 0, 32, 32, 32)
    g.addColorStop(0, '#ffffffff')
    g.addColorStop(0.3, '#ffffffaa')
    g.addColorStop(1, '#ffffff00')
    ctx.fillStyle = g
    ctx.fillRect(0, 0, 64, 64)
  })
  const lampGlow = new T.PointsMaterial({ map: sprite, vertexColors: true, size: 3.4, transparent: true, opacity: 0, depthWrite: false, blending: T.AdditiveBlending })
  const signalGlow = new T.PointsMaterial({ map: sprite, size: 0.62, vertexColors: true, transparent: true, depthWrite: false, fog: false })
  const lampColours = [[1, 0.1, 0.08], [1, 0.62, 0.05], [0.15, 1, 0.45]]
  let hour = -1
  let previousWeather
  let shelter = 0
  let previousTime
  const tunnelFog = tone(0x504747)
  let light = daylight(17.5)
  const skyline = batch()
  const transit = trams(scene)
  landmarks(skyline)
  scene.add(skyline.finish())
  const distant = new Map()
  // Tower and monument silhouettes share the same tile owner as the
  // street model. Select the sectors from the data, not camera locations.
  for(const key of skylineTiles){
    const i=Math.round(key/1000),j=key-i*1000
    const t=terrain((i+.5)*size,(j+.5)*size)
    if(!t)continue
    const b=batch()
    architecture(t,b,materials,true)
    const group=b.finish()
    scene.add(group)
    distant.set(key,group)
  }

  const horizon=skylineRing(scene,loaded,distant)
  function updateGuards(key) {
    if(guards.has(key))discard(guards,key)
    const deck=loaded.get(key)
    if(!deck)return
    const b=batch()
    drawGuards(key,b,broken)
    const group=b.finish()
    if(!group.children.length)return
    group.visible=deck.visible
    scene.add(group)
    guards.set(key,group)
  }

  function discard(map,key) {
    if(map===loaded && guards.has(key))discard(guards,key)
    const group=map.get(key)
    releasePhotos(group)
    for (const obj of group.children) {
      if(obj.isInstancedMesh) obj.dispose()
      else obj.geometry.dispose()
      if(obj.material.userData?.local) {
        obj.material.map.dispose()
        obj.material.dispose()
      }
    }
    scene.remove(group)
    map.delete(key)
  }
  // A tile is built in steps, a few milliseconds of them per frame, so that
  // new streets arrive without a hitch in the drive.
  function* build(t,detail) {
    const b=batch()
    if(detail==='paths') {
      yield* pathSteps(t,b)
      yield* enclosureSteps(t,b)
      drawCampusGrounds(t,b)
    } else if(detail) {
      yield* furnitureSteps(t,b,broken)
    } else {
      let packed
      if (t.bytes) {
        try {
          packed = unpackStreets(t.bytes,t.key)
          t.borders = packed.borders
          t.tin = packed.tin
        } catch (error) {
          console.warn('Recalcul des rues',t.key,error)
          t.bytes = undefined
        }
      }
      // The cuts along the streets come with the baked tile; without it they are worked out here, a few at a time.
      yield* streetBorderSteps(t)
      yield* surfaceSteps(t,b)
      yield
      b.slabs = slabs
      if (packed) yield* packed.replay(b,roadMat)
      else yield* streetSteps(t,b,roadMat)
      drawRetaining(t.key,b)
      yield
      yield* architectureSteps(t,b,materials)
    }
    yield
    const group=b.finish()
    retainPhotos(group)
    group.userData.tubes = b.tubes
    group.userData.lamps = b.lamps
    if (b.lamps) {
      const glow = new T.Points(new T.BufferGeometry(), lampGlow)
      // Resolve the observation once per lamp. Reuse it for the halo and
      // the local light pool, never for underground tubes.
      const readings=group.userData.readings=[]
      const colors=new Float32Array(b.lamps.length), tint=new T.Color()
      for(let j=0;j<b.lamps.length;j+=3){
        const measured=nightSurvey(b.lamps[j],b.lamps[j+2])
        readings.push(measured)
        tint.set(measured?.color??0xffd9a0).multiplyScalar(measured?.intensity??1).toArray(colors,j)
      }
      glow.geometry.setAttribute('position', new T.Float32BufferAttribute(b.lamps, 3))
      glow.geometry.setAttribute('color', new T.Float32BufferAttribute(colors,3))
      group.add(glow)
    }
    if (b.signals) {
      const lamps = new T.Points(new T.BufferGeometry(), signalGlow)
      lamps.geometry.setAttribute('position', new T.Float32BufferAttribute(b.signals, 3))
      lamps.geometry.setAttribute('color', new T.Float32BufferAttribute(new Float32Array(b.signals.length), 3))
      lamps.userData.keys = b.signalKeys
      group.add(lamps)
      group.userData.signals = lamps
    }
    group.userData.x=t.x0+120
    group.userData.z=t.z0+120
    scene.add(group)
    const target=detail==='paths'?paths:detail?details:loaded
    target.set(t.key,group)
    if(!detail)updateGuards(t.key)
  }
  let lastX=Infinity,lastZ=Infinity
  let queue=[]
  let first=true
  let job=null
  return (camera, s, time, orbit, clock = 17.5, weather = 'clear', post = false, damage) => {
    water.uniforms.surfaceTag.value = post ? 0.18 : 1
    roadMat.userData.tag.value = post
    // In the aerial view the district to show is the one looked at, out to
    // what the camera can see around it, not the one the camera hangs over.
    const reach=orbit?orbit.range:0
    const {x,z}=orbit?camera.getWorldDirection(new T.Vector3()).multiplyScalar(reach).add(camera.position):camera.position
    const moved = Math.hypot(x - lastX, z - lastZ)
    let changed=false
    if(damage && damage!==broken){
      // Rewind can also restore a sign and its lights. Rebuild only the
      // affected detail group, leaving the street and architecture intact.
      const stale=new Set(), damagedRails=new Set()
      const mark=event=>(event.kind==='guard'?damagedRails:stale).add(event.key)
      for(const [id,event] of damage)if(!broken.has(id))mark(event)
      for(const [id,event] of broken)if(!damage.has(id))mark(event)
      for(const key of stale){
        if(details.has(key))discard(details,key)
        if(job?.detail===true&&job.key===key)job=null
      }
      changed=stale.size>0
      broken=damage
      for(const key of damagedRails)updateGuards(key)
    }
    fragments(broken,time)
    if (moved > 12 || changed) {
      // Guests receive traffic snapshots and never run the local planner.
      scan(x,z)
      // After a teleport the whole neighbourhood is built at once, like on the first frame.
      if (moved > 300) first = true
      lastX=x
      lastZ=z
      for(const map of [details,paths,loaded]) for(const [key,obj] of map){
        const {x:u,z:v}=obj.userData
        const dist=Math.hypot(u-x,v-z)
        const limit=map===loaded?visibility.near:350+reach
        obj.visible=dist<limit
        if(map===loaded && guards.has(key))guards.get(key).visible=obj.visible
        if(dist>limit+155)discard(map,key)
      }
      evict(x,z)
      queue=[]
      for(let i=-3;i<=3;i++) for(let j=-3;j<=3;j++) {
        const u=(Math.floor(x/size)+i+.5)*size,v=(Math.floor(z/size)+j+.5)*size
        const dist=Math.hypot(u-x,v-z)
        if(dist>visibility.near)continue
        const t=terrain(u,v)
        if(!t)continue
        const building=detail=>job && job.key===t.key && job.detail===detail
        if(!loaded.has(t.key) && !building(false))queue.push({t,detail:false,dist})
        if(dist<350+reach && !paths.has(t.key) && !building('paths'))queue.push({t,detail:'paths',dist:dist+245})
        if(dist<350+reach && !details.has(t.key) && !building(true))queue.push({t,detail:true,dist:dist+260})
      }
      queue.sort((a,b)=>b.dist-a.dist)
      for (let i=queue.length-1;i>=0;i--) if (!queue[i].detail) requestStreets(queue[i].t)
    }
    // Building a tile costs a few milliseconds: one per frame keeps the drive smooth.
    // The very first frame fills the whole neighbourhood before the game appears.
    const deadline=first?Infinity:performance.now()+5
    do {
      if(!job){
        if(!queue.length || queue.at(-1).t.fetching)break
        const {t,detail}=queue.pop()
        if((detail==='paths'?paths:detail?details:loaded).has(t.key))continue
        job={key:t.key,detail,steps:build(t,detail)}
      }
      if(job.steps.next().done)job=null
    } while(performance.now()<deadline)
    // Keep the loading curtain up until the local road and its neighbours
    // are present. Finish the distant blocks under the normal frame budget.
    first=first && queue.some(item=>item.dist<365)
    for(const g of loaded.values())if(g.visible && g.userData.joinery){
      for(const prop of g.userData.joinery){
        const sphere=prop.boundingSphere
        prop.visible=sphere.center.distanceToSquared(camera.position)<(sphere.radius+visibility.relief)**2
      }
    }
    for(const [k,g] of distant)g.visible=!loaded.get(k)?.visible
    const buildingHorizon=horizon(camera, first||job||queue.length ? 0 : settle?Infinity:moved>300?24:4)

    // Day and night.
    const rain = weather === 'rain'
    const cover = rain ? 1 : weather === 'cloudy' ? 0.78 : 0
    const inside = !orbit && tunnel(s)
    if (Math.abs(clock - hour) > 0.004 || previousWeather !== weather) {
      hour = clock
      previousWeather = weather
      light = daylight(clock)
      const grey = tone(0x9caec2).multiplyScalar(1 - 0.94 * light.night)
      light.fog.lerp(grey, cover)
      light.low.lerp(grey, cover)
      light.mid.lerp(grey.clone().multiplyScalar(0.52), cover)
      light.cloud.lerp(grey, cover)
      const u = dome.material.uniforms
      u.cover.value = cover
      u.sun.value.copy(light.sun)
      u.zenith.value.copy(light.zenith)
      u.mid.value.copy(light.mid)
      u.low.value.copy(light.low)
      u.cloudTint.value.copy(light.cloud)
      u.glow.value = (light.day * 0.4 + light.dusk) * (1 - cover)
      u.night.value = light.night
      const moon = light.height < -0.04
      sun.color.copy(moon ? palette.moon : light.light)
      light.direct = moon ? 0.75 * light.night : 2.6 * ramp(-0.04, 0.22, light.height)
      light.direct *= 1 - cover * 0.92
      // The city never gets fully dark: its own lights tint the night.
      ambient.color.set(0xd5e5ff).lerp(tone(0x849ac8), light.night)
      ambient.groundColor.set(0xb7a087).lerp(tone(0x494257), light.night)
      light.lamps = ramp(0.18, 0.72, light.night + light.dusk * 0.54 + cover * 0.34)
      lampGlow.opacity = light.lamps * 0.78
      light.windows = ramp(0.2, 0.8, light.night + light.dusk * 0.3) * 0.95
      scene.environmentIntensity = 0.12 + 0.3 * light.day
    }
    for (const wall of walls) wall.emissiveIntensity = light.windows
    lightWindows(light.windows)
    lightShops(light.lamps)
    const dt = Math.abs(time - previousTime)
    if (previousTime === undefined || moved > 120 || dt > 0.5 || orbit) shelter = Number(inside)
    else shelter = T.MathUtils.damp(shelter, Number(inside), 7, dt)
    previousTime = time
    light.shelter = shelter
    light.cover = cover
    light.rain = rain
    light.inside = inside
    sun.intensity = (1 - shelter) * light.direct
    dome.material.uniforms.time.value = time
    roadMat.userData.wet.value = rain ? 1 : 0
    water.uniforms.time.value = time
    water.uniforms.horizon.value.copy(light.low)
    water.uniforms.sun.value.copy(light.sun)
    water.uniforms.direct.value = light.day * (1 - cover)
    water.uniforms.daylight.value = (1 - light.night * 0.94) * (1 - cover * 0.46)
    illuminate(camera, inside ? loaded.values() : details.values(), inside ? 1 : light.lamps, inside, post)
    // Traffic lights: only the lamp of the current phase is lit.
    for (const group of details.values()) {
      const lamps = group.userData.signals
      if (!lamps || !group.visible) continue
      const colour = lamps.geometry.attributes.color
      lamps.userData.keys.forEach((key, n) => {
        const rule = heads.get(key)
        const on = lampIndex(rule, time)
        for (let i = 0; i < 3; i++) {
          const k = i === on ? 1 : 0.02
          colour.setXYZ(n * 3 + i, lampColours[i][0] * k, lampColours[i][1] * k, lampColours[i][2] * k)
        }
      })
      colour.needsUpdate = true
    }
    transit(camera,time)
    dome.position.copy(camera.position)
    sun.target.position.copy(camera.position)
    // The shadow light follows the sun by day and the moon by night.
    const above = light.height < -0.04 ? light.sun.clone().negate() : light.sun.clone()
    above.y = Math.max(above.y, 0.18)
    sun.position.copy(camera.position).addScaledVector(above.normalize(), 95)
    const outdoors = 0.62 + 0.93 * (1 - light.night) - 0.18 * light.dusk
    ambient.intensity = T.MathUtils.lerp(outdoors, 0.56, shelter)
    // Air is clearer above the river basin. Keep the 2–3 km skyline
    // readable from the hills, in both orbit and driving cameras.
    const altitude = T.MathUtils.smoothstep(camera.position.y,178,295)
    const haze = 0.000355 - altitude * 0.000079 + cover ** 4 * 0.00082
    scene.fog.density = T.MathUtils.lerp(haze, 0.008, shelter)
    scene.fog.color.copy(light.fog).lerp(tunnelFog, shelter)
    light.pending = queue.length > 0 || !!job || buildingHorizon || photosPending()
    light.waiting = first
    return light
  }
}
