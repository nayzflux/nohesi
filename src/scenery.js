import * as T from 'three'
import { mesh } from './graphics.js'
import { fetchChunk } from './data.js'
import { tunnel, chunkTiles, chunksNear, tileKey, section, PX, PZ, HW } from './road.js'
import { buildStreets } from './streets.js'

// The city is streamed in 256 m tiles cut from 1024 m data blocks.
const tile = 256
const block = 1024
const cellSize = 4
const side = block / cellSize + 1
const X0 = -4608, Z0 = -6144, blocksX = 11, blocksZ = 13
const near = 760
const far = 930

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
  const dome = mesh(scene, new T.SphereGeometry(2300, 32, 24), material)
  dome.renderOrder = -10
  return dome
}

// ---- Relief ---------------------------------------------------------------
const blocks = new Map()

function heights(bx, bz) {
  const key = bx + bz * 64
  let entry = blocks.get(key)
  if (!entry) {
    entry = { ready: false, h: null }
    blocks.set(key, entry)
    if (bx < 0 || bz < 0 || bx >= blocksX || bz >= blocksZ) return entry
    fetchChunk('t_' + bx + '_' + bz).then(data => {
      if (!data) return
      // Undo the plane predictor of scripts/geo/terrain.py.
      const d = data.h
      const v = new Uint16Array(side * side)
      for (let j = 0; j < side; j++) {
        for (let i = 0; i < side; i++) {
          const n = j * side + i
          const left = i ? v[n - 1] : 0
          const up = j ? v[n - side] : 0
          const corner = i && j ? v[n - side - 1] : 0
          v[n] = d[n] + (i && j ? left + up - corner : left + up)
        }
      }
      const h = new Float32Array(side * side)
      for (let n = 0; n < h.length; n++) h[n] = 140 + v[n] * 0.05
      entry.h = h
      entry.ready = true
    })
  }
  return entry
}

// Height of the relief under a point, undefined while its block is not loaded.
export function ground(x, z) {
  const fx = (x - X0) / cellSize, fz = (z - Z0) / cellSize
  const bx = Math.floor(fx / (side - 1)), bz = Math.floor(fz / (side - 1))
  const entry = blocks.get(bx + bz * 64)
  if (!entry || !entry.ready) return undefined
  const lx = fx - bx * (side - 1), lz = fz - bz * (side - 1)
  const i = Math.min(side - 2, Math.floor(lx)), j = Math.min(side - 2, Math.floor(lz))
  const tx = lx - i, tz = lz - j
  const h = entry.h, n = j * side + i
  // Same diagonal split as the rendered triangles.
  return tx + tz < 1
    ? h[n] + (h[n + 1] - h[n]) * tx + (h[n + side] - h[n]) * tz
    : h[n + side + 1] + (h[n + side] - h[n + side + 1]) * (1 - tx) + (h[n + 1] - h[n + side + 1]) * (1 - tz)
}

const groundMaterial = new T.MeshLambertMaterial({ vertexColors: false })
const cells = tile / cellSize
const gridIndex = (() => {
  const index = new Uint16Array(cells * cells * 6)
  let n = 0
  for (let j = 0; j < cells; j++) {
    for (let i = 0; i < cells; i++) {
      const a = j * (cells + 1) + i
      index[n++] = a
      index[n++] = a + cells + 1
      index[n++] = a + 1
      index[n++] = a + 1
      index[n++] = a + cells + 1
      index[n++] = a + cells + 2
    }
  }
  return new T.BufferAttribute(index, 1)
})()
const gridUv = (() => {
  const uv = new Float32Array((cells + 1) ** 2 * 2)
  for (let j = 0, n = 0; j <= cells; j++) {
    for (let i = 0; i <= cells; i++) {
      uv[n++] = i / cells
      uv[n++] = 1 - j / cells
    }
  }
  return new T.BufferAttribute(uv, 2)
})()

// Ground colours are painted per tile: the land, then pavements and asphalt
// under every street so junctions and squares join without seams.
function paint(tx, tz) {
  const size = 512
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = size
  const ctx = canvas.getContext('2d')
  const scale = size / tile
  ctx.fillStyle = '#b5ad9c'
  ctx.fillRect(0, 0, size, size)
  ctx.setTransform(scale, 0, 0, scale, -tx * tile * scale, -tz * tile * scale)
  ctx.lineCap = 'round'
  ctx.lineJoin = 'round'
  const list = chunksNear((tx + 0.5) * tile, (tz + 0.5) * tile, tile / 2 + 60)
  for (const pass of [0, 1]) {
    for (const chunk of list) {
      const info = section(chunk.first)
      if (info.structure) continue
      if (pass === 0 && info.kind < 2) continue
      ctx.beginPath()
      for (let g = chunk.first; g <= chunk.last; g++) ctx.lineTo(PX[g], PZ[g])
      const half = HW[(chunk.first + chunk.last) >> 1]
      ctx.strokeStyle = pass ? '#55565f' : '#b9b1a4'
      ctx.lineWidth = pass ? half * 2 + 0.5 : half * 2 + (info.kind > 4 ? 4.2 : 5.4)
      ctx.stroke()
    }
  }
  const map = new T.CanvasTexture(canvas)
  map.colorSpace = T.SRGBColorSpace
  map.anisotropy = 4
  return map
}

function relief(tx, tz) {
  const x0 = tx * tile, z0 = tz * tile
  const bx = Math.floor((x0 - X0) / block), bz = Math.floor((z0 - Z0) / block)
  const entry = heights(bx, bz)
  if (!entry.ready) return null
  const ox = (x0 - X0 - bx * block) / cellSize, oz = (z0 - Z0 - bz * block) / cellSize
  const h = entry.h
  const count = (cells + 1) ** 2
  const position = new Float32Array(count * 3)
  const normal = new Float32Array(count * 3)
  for (let j = 0, n = 0; j <= cells; j++) {
    for (let i = 0; i <= cells; i++, n += 3) {
      const gi = ox + i, gj = oz + j
      const at = (di, dj) => h[Math.min(side - 1, Math.max(0, gj + dj)) * side + Math.min(side - 1, Math.max(0, gi + di))]
      position[n] = x0 + i * cellSize
      position[n + 1] = at(0, 0)
      position[n + 2] = z0 + j * cellSize
      const nx = at(-1, 0) - at(1, 0), nz = at(0, -1) - at(0, 1)
      const len = Math.hypot(nx, 2 * cellSize, nz)
      normal[n] = nx / len
      normal[n + 1] = 2 * cellSize / len
      normal[n + 2] = nz / len
    }
  }
  const geometry = new T.BufferGeometry()
  geometry.setAttribute('position', new T.BufferAttribute(position, 3))
  geometry.setAttribute('normal', new T.BufferAttribute(normal, 3))
  geometry.setAttribute('uv', gridUv)
  geometry.setIndex(gridIndex)
  const material = groundMaterial.clone()
  material.map = paint(tx, tz)
  const part = new T.Mesh(geometry, material)
  part.receiveShadow = true
  return part
}

export function buildWorld(scene) {
  const dome = sky(scene)
  scene.fog = new T.FogExp2(0xffdfc5, 0.0023)
  const ambient = new T.HemisphereLight(0xfff5ff, 0xc3acbd, 1.62)
  scene.add(ambient)
  const sun = new T.DirectionalLight(0xffe2b2, 2.45)
  scene.add(sun, sun.target)
  sun.castShadow = true
  sun.shadow.mapSize.set(2048, 2048)
  Object.assign(sun.shadow.camera, { left: -45, right: 45, top: 45, bottom: -45, near: 1, far: 260 })
  sun.shadow.camera.updateProjectionMatrix()
  sun.shadow.bias = -0.00028
  sun.shadow.normalBias = 0.032
  const offset = new T.Vector3(62, 52, -45)
  const tiles = new Map()

  const blockOf = entry => heights(Math.floor((entry.tx * tile - X0) / block), Math.floor((entry.tz * tile - Z0) / block))

  function build(entry) {
    const land = relief(entry.tx, entry.tz)
    if (!land) return false
    const group = new T.Group()
    group.add(land)
    const list = chunkTiles.get(tileKey(entry.tx * tile, entry.tz * tile))
    if (list) group.add(buildStreets(list, ground))
    scene.add(group)
    entry.group = group
    return true
  }

  function discard(entry) {
    if (!entry.group) return
    entry.group.traverse(item => {
      if (!item.isMesh) return
      item.geometry.dispose()
      if (item.material.map && item.material !== undefined && item.material.map.isCanvasTexture) {
        item.material.map.dispose()
        item.material.dispose()
      }
    })
    scene.remove(entry.group)
  }

  let warm = true
  return (camera, s, car, dt) => {
    dome.position.copy(camera.position)
    const cx = camera.position.x, cz = camera.position.z
    const reach = Math.ceil(near / tile)
    const ti = Math.floor(cx / tile), tj = Math.floor(cz / tile)
    let pending = null
    let missing = 0
    for (let j = tj - reach; j <= tj + reach; j++) {
      for (let i = ti - reach; i <= ti + reach; i++) {
        const distance = Math.hypot((i + 0.5) * tile - cx, (j + 0.5) * tile - cz)
        if (distance > near) continue
        const key = i + 512 + (j + 512) * 1024
        let entry = tiles.get(key)
        if (!entry) {
          const bx = Math.floor((i * tile - X0) / block), bz = Math.floor((j * tile - Z0) / block)
          entry = { tx: i, tz: j, group: null, empty: bx < 0 || bz < 0 || bx >= blocksX || bz >= blocksZ }
          tiles.set(key, entry)
        }
        if (!entry.group && !entry.empty) missing++
        // Asking for the heights starts the download; only loaded tiles can be built.
        if (!entry.group && blockOf(entry).ready && (!pending || distance < pending.distance)) pending = { entry, distance }
      }
    }
    // One tile per frame keeps the frame time flat; the first frames fill the surroundings at once.
    if (pending) {
      const built = build(pending.entry)
      if (built && warm) {
        for (const entry of tiles.values()) {
          if (!entry.group && blockOf(entry).ready && Math.hypot((entry.tx + 0.5) * tile - cx, (entry.tz + 0.5) * tile - cz) < 330) build(entry)
        }
        warm = false
      }
    }
    for (const [key, entry] of tiles) {
      const distance = Math.hypot((entry.tx + 0.5) * tile - cx, (entry.tz + 0.5) * tile - cz)
      if (distance > far) {
        discard(entry)
        tiles.delete(key)
      }
    }
    sun.target.position.copy(camera.position)
    sun.position.copy(camera.position).add(offset)
    const inside = tunnel(s)
    ambient.intensity = inside ? 0.93 : 1.62
    scene.fog.density = inside ? 0.009 : 0.0023
    scene.fog.color.set(inside ? 0x504747 : 0xffdfc5)
    // Tell the caller to keep drawing while the surroundings are still arriving.
    return missing > 0
  }
}
