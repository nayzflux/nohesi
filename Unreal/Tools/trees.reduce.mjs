// The CC0 sources have millions of polygons. Keep the actual scanned bark,
// simplify the wood and distribute textured sprays on the original foliage.
import { readFileSync, writeFileSync } from 'node:fs'
import { Vector3 } from 'three'
import { MeshoptSimplifier as simplify } from '../Saved/Trees/node_modules/meshoptimizer/meshopt_simplifier.module.js'

await simplify.ready
const folder = new URL('../Saved/Trees/', import.meta.url)
const file = name => new URL(name, folder)
let seed = 9842
function random() {
  seed = (1664525 * seed + 1013904223) >>> 0
  return seed / 4294967296
}

function wood(position, normal, uv, indices, trunk) {
  const count = trunk ? 2600 : 5100
  // Weld the dense photogrammetric trunk before simplification. Restrict
  // welding to neighbouring UVs to retain the seams in the bark texture.
  if (trunk && indices.length > 200000) {
    const cells = new Map()
    const representative = new Uint32Array(position.length / 3)
    for (let i = 0; i < representative.length; i++) {
      const key = [
        Math.round(position[3 * i] * 11),
        Math.round(position[3 * i + 1] * 11),
        Math.round(position[3 * i + 2] * 11),
        Math.floor(uv[2 * i] * 4),
        Math.floor(uv[2 * i + 1] * 4)
      ].join('/')
      if (!cells.has(key)) cells.set(key, i)
      representative[i] = cells.get(key)
    }
    const triangles = []
    for (let i = 0; i < indices.length; i += 3) {
      const a = representative[indices[i]]
      const b = representative[indices[i + 1]]
      const c = representative[indices[i + 2]]
      if (a !== b && b !== c && a !== c) triangles.push(a, b, c)
    }
    indices = new Uint32Array(triangles)
  }
  const [faces] = simplify.simplify(indices, position, 3, 3 * count, trunk ? 0.09 : 0.1, trunk ? [] : ['Prune'])
  const [remap, size] = simplify.compactMesh(faces)
  function reorder(array, stride) {
    const result = new Float32Array(size * stride)
    for (let i = 0; i < remap.length; i++) {
      if (remap[i] >= size) continue
      result.set(array.subarray(i * stride, (i + 1) * stride), remap[i] * stride)
    }
    return result
  }
  return [reorder(position, 3), reorder(normal, 3), reorder(uv, 2), faces]
}

function sprays(position, large) {
  const vertices = []
  const normals = []
  const uv = []
  const indices = []
  const radius = large ? 1.65 : 0.31
  const samples = 2900
  for (let i = 0; i < samples; i++) {
    const p = new Vector3().fromArray(position, 3 * Math.floor(random() * position.length / 3))
    const angle = random() * Math.PI * 2
    const u = new Vector3(Math.sin(angle), 0, Math.cos(angle))
    const v = new Vector3(0, 1, 0).applyAxisAngle(u, (random() - 0.5) * 2.9)
    const n = new Vector3().crossVectors(u, v)
    const length = radius * (0.75 + random() * 0.5)
    for (const [a, b] of [[0, 0], [1, 0], [1, 1], [0, 1]]) {
      const q = p.clone()
      q.addScaledVector(u, (a - 0.5) * length * (large ? 1 : 0.40))
      q.addScaledVector(v, (b - 0.5) * length * (large ? 0.45 : 1))
      vertices.push(...q.toArray())
      normals.push(...n.toArray())
      if (large) uv.push(0.15 + a * 0.85, 0.47 * (1 - b))
      else uv.push(0.545 + a * 0.31, 1 - b)
    }
    const start = 4 * i
    indices.push(start, start + 1, start + 2, start, start + 2, start + 3)
  }
  return [new Float32Array(vertices), new Float32Array(normals), new Float32Array(uv), new Uint32Array(indices)]
}

for (const [name, id] of [['Sapling', 'tree_small_02'], ['Broadleaf', 'jacaranda_tree']]) {
  const source = JSON.parse(readFileSync(file(id + '_1k.gltf')))
  const binary = readFileSync(file(id + '.bin'))
  function read(index) {
    const accessor = source.accessors[index]
    const view = source.bufferViews[accessor.bufferView]
    const ArrayType = {5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array}[accessor.componentType]
    return new ArrayType(binary.buffer, binary.byteOffset + view.byteOffset, view.byteLength / ArrayType.BYTES_PER_ELEMENT)
  }
  const accessors = []
  const bufferViews = []
  const blocks = []
  let offset = 0
  function save(array, type) {
    blocks.push(Buffer.from(array.buffer, array.byteOffset, array.byteLength))
    const stride = { VEC3: 3, VEC2: 2, SCALAR: 1 }[type]
    const accessor = {
      bufferView: bufferViews.length,
      componentType: type === 'SCALAR' ? 5125 : 5126,
      count: array.length / stride,
      type
    }
    if (type === 'VEC3') {
      accessor.min = [Infinity, Infinity, Infinity]
      accessor.max = [-Infinity, -Infinity, -Infinity]
      for (let i = 0; i < array.length; i++) {
        accessor.min[i % 3] = Math.min(accessor.min[i % 3], array[i])
        accessor.max[i % 3] = Math.max(accessor.max[i % 3], array[i])
      }
    }
    bufferViews.push({buffer: 0, byteOffset: offset, byteLength: array.byteLength})
    offset += array.byteLength
    return accessors.push(accessor) - 1
  }
  const materials = source.materials.map(m => ({ name: m.name }))
  const primitives = source.meshes[0].primitives.map(({attributes, indices, material}) => {
    const key = materials[material].name
    const pos = read(attributes.POSITION)
    const [p, n, uv, faces] = key.endsWith('leaves')
      ? sprays(pos, name === 'Broadleaf')
      : wood(pos, read(attributes.NORMAL), read(attributes.TEXCOORD_0), read(indices), key.endsWith('trunk'))
    console.log(key, faces.length / 3)
    return {
      material,
      attributes: {POSITION: save(p, 'VEC3'), NORMAL: save(n, 'VEC3'), TEXCOORD_0: save(uv, 'VEC2')},
      indices: save(faces, 'SCALAR')
    }
  })
  const gltf = {
    asset: {version:'2.0'}, scene:0, scenes:[{nodes:[0]}], nodes:[{mesh:0,name}],
    meshes:[{name, primitives}], materials, accessors, bufferViews,
    buffers:[{uri: name + '.bin', byteLength: offset}]
  }
  writeFileSync(file(name + '.bin'), Buffer.concat(blocks))
  writeFileSync(file(name + '.gltf'), JSON.stringify(gltf))
}
