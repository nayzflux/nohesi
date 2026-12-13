import * as T from 'three'
import { texture } from './graphics.js'

// The GPS line painted on the road ahead and the beacon over the destination.
export function guidance(scene) {
  const map = texture(64, 128, ctx => {
    ctx.clearRect(0, 0, 64, 128)
    ctx.fillStyle = '#d3ff3955'
    ctx.fillRect(0, 0, 64, 128)
    ctx.strokeStyle = '#eaff8f'
    ctx.lineWidth = 11
    ctx.lineJoin = 'miter'
    for (const y of [36, 100]) {
      ctx.beginPath()
      ctx.moveTo(8, y + 18)
      ctx.lineTo(32, y - 14)
      ctx.lineTo(56, y + 18)
      ctx.stroke()
    }
  })
  map.wrapT = T.RepeatWrapping
  const count = 90
  const geometry = new T.BufferGeometry()
  const position = new Float32Array((count + 1) * 6)
  const uv = new Float32Array((count + 1) * 4)
  const index = []
  for (let i = 0; i < count; i++) index.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2)
  geometry.setAttribute('position', new T.BufferAttribute(position, 3))
  geometry.setAttribute('uv', new T.BufferAttribute(uv, 2))
  geometry.setIndex(index)
  const line = new T.Mesh(geometry, new T.MeshBasicMaterial({
    map, transparent: true, depthWrite: false, side: T.DoubleSide, fog: false,
    polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -8
  }))
  line.frustumCulled = false
  line.renderOrder = 3
  line.visible = false
  scene.add(line)

  const beacon = new T.Group()
  const beam = new T.Mesh(
    new T.CylinderGeometry(1.5, 1.5, 150, 16, 1, true),
    new T.MeshBasicMaterial({ color: 0xd3ff39, transparent: true, opacity: 0.3, depthWrite: false, side: T.DoubleSide, fog: false })
  )
  beam.position.y = 75
  const ring = new T.Mesh(
    new T.TorusGeometry(4.2, 0.28, 8, 32),
    new T.MeshBasicMaterial({ color: 0xd3ff39, fog: false })
  )
  ring.rotation.x = Math.PI / 2
  ring.position.y = 0.5
  beacon.add(beam, ring)
  beacon.visible = false
  scene.add(beacon)

  return (route, time) => {
    line.visible = beacon.visible = Boolean(route)
    if (!route) return
    beacon.position.set(route.x, route.y, route.z)
    ring.scale.setScalar(1 + 0.12 * Math.sin(time * 4))
    const { points } = route
    if (points.length < 2) { line.visible=false; return }
    const start = Math.min(points.length - 2, route.index + 1)
    let used = 0
    for (let i = 0; i <= count; i++) {
      const p = points[Math.min(points.length - 1, start + i)]
      const nx = Math.cos(p.yaw), nz = Math.sin(p.yaw)
      const half = 0.61
      position.set([p.x - nx * half, p.y + 0.055, p.z - nz * half, p.x + nx * half, p.y + 0.055, p.z + nz * half], i * 6)
      uv.set([0, p.at / 5, 1, p.at / 5], i * 4)
      if (start + i < points.length) used = i
    }
    geometry.setDrawRange(0, used * 6)
    geometry.attributes.position.needsUpdate = true
    geometry.attributes.uv.needsUpdate = true
    map.offset.y = -time * .65 % 1
  }
}
