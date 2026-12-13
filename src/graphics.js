import * as T from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'

const cube = new T.BoxGeometry()
const palette = new Map()

export function paint(value) {
  if (value.isMaterial) return value
  if (!palette.has(value)) palette.set(value, new T.MeshStandardMaterial({ color: value }))
  return palette.get(value)
}

export function flat(color) {
  return new T.MeshBasicMaterial({ color })
}

export function mesh(parent, geometry, material, x = 0, y = 0, z = 0) {
  const part = new T.Mesh(geometry, paint(material))
  part.position.set(x, y, z)
  parent.add(part)
  return part
}

export function box(parent, material, x, y, z, width, height, depth) {
  const part = mesh(parent, cube, material, x, y, z)
  part.scale.set(width, height, depth)
  return part
}

export function texture(width, height, draw) {
  // The headless city audit visits the same meshes without painting bitmaps.
  if (typeof document === 'undefined') return new T.Texture()
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  draw(canvas.getContext('2d'), width, height)
  const map = new T.CanvasTexture(canvas)
  map.colorSpace = T.SRGBColorSpace
  map.anisotropy = 8
  return map
}

export function label(parent, text, x, y, z, width, height, ink, background, font = 'bold 84px Arial') {
  const map = texture(512, 128, ctx => {
    if (background) {
      ctx.fillStyle = background
      ctx.fillRect(0, 0, 512, 128)
    }
    ctx.font = font
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillStyle = ink
    ctx.fillText(text, 256, 68, 490)
  })
  const mat = new T.MeshBasicMaterial({ map, transparent: !background })
  return mesh(parent, new T.PlaneGeometry(width, height), mat, x, y, z)
}

// Combine rigid parts sharing a material, leaving the independent suspension and lights movable.
export function bake(group) {
  const batches = new Map()
  for (const part of [...group.children]) {
    if (!part.isMesh) continue
    part.updateMatrix()
    if (!batches.has(part.material)) batches.set(part.material, [])
    const geo = part.geometry.index ? part.geometry.toNonIndexed() : part.geometry.clone()
    if (!part.material.map) geo.deleteAttribute('uv')
    batches.get(part.material).push(geo.applyMatrix4(part.matrix))
    group.remove(part)
  }
  for (const [material, geometry] of batches) {
    const part = mesh(group, mergeGeometries(geometry), material)
    part.castShadow = true
    part.receiveShadow = !material.isMeshBasicMaterial
  }
  return group
}

export const shade = new T.MeshBasicMaterial({
  map: texture(128, 128, ctx => {
    const g = ctx.createRadialGradient(64, 64, 25, 64, 64, 64)
    g.addColorStop(0, '#100f1fee')
    g.addColorStop(1, '#100f1f00')
    ctx.fillStyle = g
    ctx.fillRect(0, 0, 128, 128)
  }),
  transparent: true,
  depthWrite: false
})
