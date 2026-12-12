import * as T from 'three'
import { texture, mesh, flat } from './graphics.js'
import { road, axis, chunks, highway, tunnel, width, zone, crossing, inNetwork } from './road.js'
import { rivers } from './lyon.js'

const cube = new T.BoxGeometry()
const leaves = new T.DodecahedronGeometry(1, 0)
const roof = new T.ConeGeometry(1, 1, 8)
const stone = new T.MeshLambertMaterial()
const glow = flat(0xffffff)
let seed = 391
function random() {
  seed = 16807 * seed % 2147483647
  return seed / 2147483647
}
const pick = items => items[Math.floor(random() * items.length)]

function facade(modern) {
  const map = texture(512, 512, ctx => {
    ctx.fillStyle = modern ? '#bed0df' : '#f5e1c4'
    ctx.fillRect(0, 0, 512, 512)
    for (let y = 0; y < 512; y += 128) {
      ctx.fillStyle = '#957e7144'
      ctx.fillRect(0, y, 512, 7)
      ctx.fillStyle = '#fff6db'
      ctx.fillRect(0, y + 7, 512, 4)
      for (let x = 0; x < 512; x += 128) {
        ctx.fillStyle = '#fff4da'
        ctx.fillRect(x + 25, y + 18, 78, 99)
        ctx.fillStyle = pick(['#324053', '#535367', '#4b596a', '#ffa968', '#5f6b7b'])
        if (modern) {
          ctx.fillRect(x + 3, y + 6, 121, 106)
          continue
        }
        ctx.fillRect(x + 31, y + 23, 66, 88)
        ctx.fillStyle = '#f3dbc3'
        ctx.fillRect(x + 60, y + 22, 6, 88)
        ctx.fillRect(x + 30, y + 47, 67, 5)
        ctx.fillStyle = '#31303b'
        ctx.fillRect(x + 19, y + 85, 90, 6)
        for (let i = 20; i < 110; i += 9) ctx.fillRect(x + i, y + 88, 3, 25)
        ctx.fillRect(x + 19, y + 112, 90, 4)
        ctx.fillStyle = '#9b7c6855'
        ctx.fillRect(x + 10, y + 117, 110, 8)
      }
    }
  })
  map.wrapS = map.wrapT = T.RepeatWrapping
  map.repeat.set(modern ? 3 : 1.5, modern ? 4 : 1.5)
  return new T.MeshLambertMaterial({ map })
}

function sign(city, motorway, arrows = '↓          ↓') {
  const map = texture(1024, 288, (ctx, w, h) => {
    ctx.fillStyle = '#f2f0de'
    ctx.fillRect(0, 0, w, h)
    ctx.fillStyle = motorway ? '#1455ac' : '#067866'
    ctx.fillRect(8, 8, w - 16, h - 16)
    ctx.fillStyle = '#fffdea'
    ctx.textAlign = 'center'
    ctx.font = 'bold 94px Arial'
    ctx.fillText(city, 512, 129, 945)
    ctx.font = 'bold 134px Arial'
    ctx.fillText(arrows, 512, 247)
  })
  return new T.MeshBasicMaterial({ map })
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
  return new T.MeshLambertMaterial({ map, side: T.DoubleSide })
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
  const dome = mesh(scene, new T.SphereGeometry(640, 32, 24), material)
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
  const classic = facade(false)
  const business = facade(true)
  const groups = new Map()
  const dummy = new T.Object3D()
  let origin = road(0)

  function add(x, y, z, w, h, d, color, geo = cube, mat = stone, tilt = 0) {
    const key = mat.id + ':' + geo.id
    if (!groups.has(key)) groups.set(key, { geo, mat, items: [] })
    const cos = Math.cos(origin.yaw)
    const sin = Math.sin(origin.yaw)
    dummy.position.set(origin.x + cos * x - sin * z, y, origin.z + sin * x + cos * z)
    dummy.scale.set(w, h, d)
    dummy.rotation.set(0, -origin.yaw, tilt, 'YXZ')
    dummy.updateMatrix()
    groups.get(key).items.push([dummy.matrix.clone(), color])
  }

  function flush(parent) {
    for (const { geo, mat, items } of groups.values()) {
      const obj = new T.InstancedMesh(geo, mat, items.length)
      items.forEach(([matrix, color], i) => {
        obj.setMatrixAt(i, matrix)
        obj.setColorAt(i, new T.Color(color))
      })
      obj.receiveShadow = mat !== glow
      obj.castShadow = mat !== glow
      parent.add(obj)
    }
    groups.clear()
  }

  function tree(x, y = 0, scale = 1) {
    const h = (4 + random() * 2) * scale
    add(x, y + h / 2, 0, 0.37, h, 0.39, 0x594033)
    const tint = pick([0x758238, 0x4d7139, 0x668540, 0x9b9629, 0xc28324, 0x658442])
    add(x, y + h, 0, 2.85 * scale, 2.8 * scale, 2.6 * scale, tint, leaves)
    add(x + scale, y + h + 1.5, -0.6, 2.1 * scale, 2.1 * scale, 2.2 * scale, tint, leaves)
    add(x - 1.4, y + h - 0.2, 0.9, 1.8 * scale, 1.9 * scale, 2.1 * scale, tint, leaves)
  }

  function house(x, modern, base = 0) {
    const h = modern ? 24 + Math.floor(random() * 13) * 3 : 14 + Math.floor(random() * 4) * 3
    const color = modern ? pick([0xb4cede, 0xe7d9d4, 0xbfb8c8]) : pick([0xffdfbb, 0xefb485, 0xfffbe8, 0xf0c89d, 0xeeb693])
    add(x, base + h / 2, 0, 17, h, 19.9, color, cube, modern ? business : classic)
    add(x, base + h, 0, 17.6, 0.66, 20.25, 0xffedcd)
    add(x, base + h + 1.2, 0, 16, 2.1, 19.3, modern ? 0x727c8a : pick([0x835044, 0x504956, 0x984f35]))
    add(x - 3, base + h + 2.5, 4, 2, 2.5, 1.3, 0xb1937b)
    if (!modern) {
      const side = Math.sign(x)
      add(x - side * 8.53, base + 1.8, 0, 0.15, 3.6, 18, 0x504043)
      add(x - side * 9.1, base + 3.48, 0, 1.35, 0.27, 16, pick([0x951f27, 0x254244, 0xe7b175]))
      for (const height of [4, h - 3]) add(x, base + height, 0, 18, 0.41, 20, 0xe0c2a0)
      for (let z = -9; z <= 9; z += 3) add(x - side * 8.62, base + 1.71, z, 0.33, 3.43, 0.38, 0xe0c2a0)
    }
  }

  function lamp(side, offset) {
    add(offset, 4.68, 0, 0.126, 9.32, 0.126, 0x41404a)
    add(offset - side * 1.08, 9.51, 0, 2.36, 0.114, 0.13, 0x41404a, cube, stone, -side * 0.193)
    add(offset - side * 2.5, 9.71, 0, 1.18, 0.157, 0.47, 0x282f3e)
    add(offset - side * 2.5, 9.61, 0, 1.03, 0.066, 0.37, 0xffffde, cube, glow)
  }

  function ribbon(parent, start, end) {
    const positions = []
    const uv = []
    const index = []
    const n = Math.ceil((end - start) / 2)
    for (let i = 0; i <= n; i++) {
      const s = start + i * (end - start) / n
      const edge = width(s) + 0.6
      for (const x of [-edge, edge]) {
        const p = road(s, x)
        positions.push(p.x, -axis(s).id * 0.00045, p.z)
        uv.push(x / 11.4 + 0.5, (s - start) / 11.4)
      }
      const a = i * 2
      if (i) index.push(a - 2, a - 1, a, a, a - 1, a + 1)
    }
    const geo = new T.BufferGeometry()
    geo.setAttribute('position', new T.Float32BufferAttribute(positions, 3))
    geo.setAttribute('uv', new T.Float32BufferAttribute(uv, 2))
    geo.setIndex(index)
    geo.computeVertexNormals()
    mesh(parent, geo, roadMat).receiveShadow = true
  }

  const ground = mesh(scene, new T.PlaneGeometry(26000, 26000), 0x929553, 0, -1.5)
  ground.rotation.x = -Math.PI / 2
  const water = []
  for (const river of rivers) {
    const curve = new T.CatmullRomCurve3(river.points.map(([x, z]) => new T.Vector3(x, -0.85, z)))
    const points = curve.getSpacedPoints(650)
    const positions = []
    const index = []
    for (let i = 0; i < points.length; i++) {
      const p = points[i]
      const tangent = curve.getTangentAt(i / 650)
      water.push({ x: p.x, z: p.z, radius: river.width / 2 })
      for (const side of [-1, 1]) {
        const offset = side * river.width / 2
        positions.push(p.x - tangent.z * offset, p.y, p.z + tangent.x * offset)
      }
      const a = i * 2
      if (i) index.push(a - 2, a - 1, a, a, a - 1, a + 1)
    }
    const geo = new T.BufferGeometry()
    geo.setAttribute('position', new T.Float32BufferAttribute(positions, 3))
    geo.setIndex(index)
    geo.computeVertexNormals()
    mesh(scene, geo, new T.MeshPhongMaterial({ color: 0x39869b, side: T.DoubleSide }))
  }

  function onWater(p) {
    return water.some(w => Math.abs(w.x - p.x) < 120 && (w.x - p.x) ** 2 + (w.z - p.z) ** 2 < (w.radius + 12) ** 2)
  }

  function district(p) {
    if (p.x > -341 && p.x < 41 && p.z > -115 && p.z < 146) return 'square'
    if (p.x > 825 && p.x < 1970 && p.z < 0.72 * p.x - 2710 && p.z > -3100) return 'park'
    if (p.x > 1230 && p.x < 2190 && p.z > -1130 && p.z < 240) return 'business'
    return 'city'
  }

  origin = { x: -145, z: 0, yaw: 0.37 }
  add(0, -0.36, 0, 298, 0.58, 181, 0xc48056)
  add(0, 0.45, 0, 13, 1, 10, 0x86756b)
  add(0, 2.8, 0, 8, 4.1, 5, 0xb09d89)
  add(0, 7, 0, 3.5, 1.4, 1.3, 0x36554c, leaves)
  add(-2.6, 8.5, 0, 0.9, 1.4, 0.87, 0x36554c, leaves)
  add(-3.3, 9.6, 0, 1.1, 0.6, 0.6, 0x36554c, leaves)
  add(0, 9, 0, 0.8, 1.8, 0.72, 0x324d48, leaves)
  add(0, 11, 0, 0.6, 0.65, 0.63, 0x324d48, leaves)
  for (const x of [-1.6, 1.6]) {
    for (const z of [-0.5, 0.5]) add(x, 6, z, 0.43, 2.4, 0.38, 0x36554c)
  }
  origin = { x: 1610, z: -421, yaw: 0 }
  add(0, 70, 0, 32, 145, 32, 0xc47953, new T.CylinderGeometry(0.55, 0.55, 1, 18), business)
  add(0, 153, 0, 18, 24, 18, 0x44475a, roof)
  origin = { x: -884, z: -515, yaw: 0 }
  add(0, 0, 0, 168, 98, 186, 0x738540, leaves)
  add(0, 97, 0, 48, 41, 28, 0xf0d4ab)
  for (const x of [-22, 22]) {
    for (const z of [-14, 14]) {
      add(x, 104, z, 9, 52, 9, 0xffe6bf)
      add(x, 138, z, 7, 16, 7, 0x4a5357, roof)
    }
  }
  flush(scene)

  const boards = new Map()
  function board(s, fast, edge) {
    const name = s < 120 ? 'LYON  ·  PERRACHE' : zone(s).toUpperCase()
    if (!boards.has(name)) boards.set(name, sign(name, fast))
    for (const side of [-1, 1]) {
      origin = road(s)
      if (side < 0) origin.yaw += Math.PI
      add(edge + 0.5, 3.55, 0, 0.19, 7.1, 0.22, 0x505664)
      add(edge * 0.75, 6.93, 0, edge * 0.5 + 2, 0.25, 0.32, 0x505664)
      const size = fast ? 8.7 : 6.3
      add(edge * 0.52, 6.65, 0.14, size, size * 0.28, 0.13, 0x5c697d)
      add(edge * 0.52, 6.65, 0.24, size, size * 0.28, 0.11, 0xffffff, cube, boards.get(name))
    }
  }

  function junctionSign(s, side, edge) {
    // A street plate before the junction names the road the driver can turn onto.
    const ahead = road(s + side * 32)
    const junction = crossing(ahead.x, ahead.z, s, 4)
    if (!junction || Math.abs(Math.sin(junction.yaw - origin.yaw)) < 0.65) return
    const before = road(s + side * 28)
    if (crossing(before.x, before.z, s, 4)) return
    const name = zone(junction.s).toUpperCase()
    const route = axis(junction.s)
    const sin = Math.sin(junction.yaw - origin.yaw) * side
    const left = route.loop || (sin > 0 ? junction.s - route.start : route.end - junction.s) > 35
    const right = route.loop || (sin > 0 ? route.end - junction.s : junction.s - route.start) > 35
    const arrows = left && right ? '←          →' : left ? '←' : '→'
    const key = name + arrows
    if (!boards.has(key)) boards.set(key, sign(name, highway(junction.s), arrows))
    const yaw = origin.yaw
    if (side < 0) origin.yaw += Math.PI
    add(edge + 0.85, 2.19, 0, 0.14, 4.38, 0.14, 0x414758)
    add(edge + 0.85, 4.33, 0, 5.3, 1.49, 0.11, 0x525866)
    add(edge + 0.85, 4.33, 0.09, 5.3, 1.49, 0.1, 0xffffff, cube, boards.get(key))
    origin.yaw = yaw
  }

  function buildChunk({ start, end }) {
    seed = start + 8129
    const group = new T.Group()
    ribbon(group, start, end)
    for (let s = start + 2; s < end; s += 4) {
      origin = road(s)
      const edge = width(s)
      const fast = highway(s)
      const inside = tunnel(s)
      const junction = crossing(origin.x, origin.z, s, 4)
      const index = Math.floor((s - axis(s).start) / 4)
      if (!fast && !junction && !inside) {
        const next = road(s + 4)
        const cross = crossing(next.x, next.z, s, 4)
        if (cross && Math.abs(Math.sin(cross.yaw - origin.yaw)) > 0.72) {
          for (let x = -7; x <= 7; x++) add(x, 0.022, 0, 0.48, 0.01, 2.8, 0xeee9da)
        }
      }
      if (inside && !junction) {
        add(0, 7.8, 0, edge * 2 + 2, 0.6, 4.8, 0x494754)
        if (index % 2 === 0) add(0, 7.42, 0, 7.4, 0.12, 0.34, 0xffdfa1, cube, glow)
      }
      for (const side of [-1, 1]) {
        if (!junction) {
          add(side * 0.13, 0.009, 0, 0.115, 0.014, 4.04, 0xfaf3dc)
          if (index % 3 === 1) {
            add(side * 3.8, 0.01, 0, 0.16, 0.014, 3.8, 0xfdf6e7)
            if (fast) add(side * 7.6, 0.01, 0, 0.16, 0.014, 3.8, 0xfdf6e7)
          }
        }
        const curb = road(s, side * (edge + 1))
        if (crossing(curb.x, curb.z, s, 4)) continue
        add(side * (edge - 0.48), 0.009, 0, 0.17, 0.015, 4.08, 0xfff9e3)
        if (inside) {
          add(side * (edge + 0.55), 3.78, 0, 1.1, 7.8, 4.7, 0x726660)
          add(side * edge, 1.05, 0, 0.16, 0.36, 4.6, 0xe7a454)
          continue
        }
        const bank = onWater(road(s, side * (edge + 16)))
        const span = fast || bank ? 1 : 9
        add(side * (edge + span / 2), -0.76, 0, span, 1.8, 4.35, 0xaaa59e)
        if (fast || bank) {
          add(side * (edge + 0.22), 0.68, 0, 0.19, 0.28, 4.21, 0xa5adbd)
          add(side * (edge + 0.22), 0.37, 0, 0.13, 0.78, 0.16, 0x515261)
          if (index % 4 === 1) add(side * edge, 0.68, 0, 0.09, 0.17, 0.14, 0xffb636, cube, glow)
        }
        if (!junction) junctionSign(s, side, edge)
        if (index % 8 === 1) lamp(side, side * (edge + 0.58))
        if (bank) continue
        const lot = road(s, side * (edge + 18))
        const kind = district(lot)
        if (index % 4 === 2 && !crossing(curb.x, curb.z, s, 7)) tree(side * (edge + 3.2), 0, 1.15)
        if (kind === 'park' || (fast && Math.abs(origin.x) > 2500)) {
          if (!inNetwork(lot.x, lot.z, 7)) tree(side * (edge + 18), -1.5, 1.7)
        } else if (index % 5 === 2 && kind !== 'square' && !inNetwork(lot.x, lot.z, 14)) {
          house(side * (edge + 18), kind === 'business', -0.5)
        }
      }
      const spacing = fast ? 150 : 90
      if (!inside && index % spacing === 18 && !crossing(origin.x, origin.z, s, edge + 4)) board(s, fast, edge)
    }
    const axisEnd = axis(end)
    if (!axisEnd.loop && end === axisEnd.end) {
      origin = road(end)
      if (!crossing(origin.x, origin.z, end, 2)) {
        const edge = width(end)
        for (let x = -edge + 0.5; x < edge; x++) {
          const tint = Math.floor(x + edge) % 2 ? 0xfc4d32 : 0xe9e9dc
          add(x, 0.55, -2.45, 1, 1.1, 0.57, tint)
        }
      }
    }
    flush(group)
    scene.add(group)
    return group
  }

  const loaded = new Map()
  return (camera, s) => {
    dome.position.copy(camera.position)
    for (const chunk of chunks) {
      const distance = Math.hypot(chunk.x - camera.position.x, chunk.z - camera.position.z)
      let group = loaded.get(chunk)
      if (!group && distance < 485) {
        group = buildChunk(chunk)
        loaded.set(chunk, group)
      }
      if (!group) continue
      group.visible = distance < 460
      if (distance > 860) {
        for (const item of group.children) {
          if (item.isInstancedMesh) item.dispose()
          else item.geometry.dispose()
        }
        scene.remove(group)
        loaded.delete(chunk)
      }
    }
    sun.target.position.copy(camera.position)
    sun.position.copy(camera.position).add(new T.Vector3(62, 52, -45))
    const inside = tunnel(s)
    ambient.intensity = inside ? 0.93 : 1.62
    scene.fog.density = inside ? 0.009 : 0.0048
    scene.fog.color.set(inside ? 0x504747 : 0xffdfc5)
  }
}
