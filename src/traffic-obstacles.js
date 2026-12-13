import RAPIER from '@dimforge/rapier3d-compat'
import { Euler, Quaternion, Vector3 } from 'three'
import { trafficPose, laneOffset } from './road.js'
import { trafficHalfWidth, trafficHalfLength, clamp } from './physics.js'

// Project each box onto the three axes of a lane. A fallen post can
// obstruct more than one lane even if its centre lies on the verge.
function extent(axes, direction) {
  let total = 0
  for (const axis of axes) total += Math.abs(axis.dot(direction))
  return total
}

export function obstruction(debris, pose, direction, range) {
  if (!debris.length) return Infinity
  const forward = new Vector3(Math.sin(pose.yaw), pose.grade ?? 0, -Math.cos(pose.yaw))
  forward.normalize().multiplyScalar(direction)
  const right = new Vector3(Math.cos(pose.yaw), 0, Math.sin(pose.yaw))
  const up = right.clone().cross(forward).multiplyScalar(direction)
  let gap = Infinity
  for (const piece of debris) {
    if (piece.expires) continue
    const centre = new Vector3().copy(piece.position).sub(pose)
    if (centre.length() > range + 18) continue
    for (const part of piece.parts) {
      const offset = new Vector3(part.x, part.y, part.z).applyQuaternion(piece.rotation).add(centre)
      const rotation = new Quaternion().copy(piece.rotation)
      rotation.multiply(new Quaternion().setFromAxisAngle(new Vector3(0, 1, 0), part.angle))
      const axes = [
        new Vector3(part.width / 2, 0, 0).applyQuaternion(rotation),
        new Vector3(0, part.height / 2, 0).applyQuaternion(rotation),
        new Vector3(0, 0, part.depth / 2).applyQuaternion(rotation)
      ]
      if (Math.abs(offset.dot(up) - 0.7) > 0.88 + extent(axes, up)) continue
      if (Math.abs(offset.dot(right)) > trafficHalfWidth + 0.25 + extent(axes, right)) continue
      const length = extent(axes, forward)
      const distance = offset.dot(forward)
      if (distance + length < -trafficHalfLength || distance - length > range) continue
      gap = Math.min(gap, distance - length - trafficHalfLength)
    }
  }
  return gap
}

export function avoidDebris(game, t, count, poses) {
  if (!game.debris.length) return
  const pose = trafficPose(t)
  const range = 12 + t.speed * 1.5 + t.speed ** 2 / 12
  const gap = obstruction(game.debris, pose, t.direction, range)
  if (gap === Infinity) return
  t.desired = Math.min(t.desired, Math.sqrt(12 * Math.max(0, gap - 3)))
  if (t.stun || t.signal || count < 2) return
  for (const lane of [t.lane + 1, t.lane - 1]) {
    if (lane < 0 || lane >= count) continue
    const lateral = laneOffset(t.s, lane, t.direction) - t.offset
    const other = {
      ...pose,
      x: pose.x + Math.cos(pose.yaw) * lateral,
      z: pose.z + Math.sin(pose.yaw) * lateral
    }
    if (obstruction(game.debris, other, t.direction, range) !== Infinity) continue
    const occupied = poses.some(vehicle => {
      const dx = vehicle.x - other.x
      const dz = vehicle.z - other.z
      if (Math.abs(vehicle.y - other.y) > 2) return false
      if (Math.abs(dx * Math.cos(pose.yaw) + dz * Math.sin(pose.yaw)) > 2) return false
      const along = (dx * Math.sin(pose.yaw) - dz * Math.cos(pose.yaw)) * t.direction
      return along > -Math.max(14, vehicle.speed * 1.6) && along < Math.max(12, t.speed * 1.4)
    })
    if (occupied) continue
    t.signal = lane - t.lane
    t.signalTime = 0
    t.lane = lane
    break
  }
}

// The lane controller handles ordinary traffic. For contacts with debris,
// airborne and overturned cars, exchange 3D impulses through a rigid body.
// Groups: 1 road, 2 traffic, 4 loose debris, 8 anchored props, 16 player, 32 chips.
export function prepareTraffic(scene, game) {
  const airborne = !game.car.grounded || Math.abs(game.car.roll) > 0.4 || Math.abs(game.car.pitch) > 0.45
  if (!scene.proxies && !game.debris.length && !airborne) return
  scene.proxies ??= new Map()
  const nearby = new Set()
  for (const t of game.traffic) {
    const pose = trafficPose(t)
    const close = game.debris.some(piece => !piece.fixed && !piece.expires &&
      scene.objects.has(piece.id) && Math.hypot(piece.position.x - pose.x, piece.position.z - pose.z) < 16)
    const verticalGap = game.car.y - pose.y
    const contact3D = (airborne || Math.abs(verticalGap) > 0.6) &&
      Math.abs(verticalGap) < 4 && Math.hypot(game.car.x - pose.x, game.car.z - pose.z) < 8
    if (!close && !contact3D) continue
    nearby.add(t)
    let proxy = scene.proxies.get(t)
    if (!proxy) {
      const body = scene.world.createRigidBody(RAPIER.RigidBodyDesc.dynamic()
        .setGravityScale(0).setCcdEnabled(true).enabledTranslations(true, false, true)
        .enabledRotations(false, true, false))
      const mass = [1370, 1820, 1540, 2360][t.type % 4]
      const collider = scene.world.createCollider(RAPIER.ColliderDesc.cuboid(trafficHalfWidth, 0.6, trafficHalfLength)
        .setMass(mass).setCollisionGroups(0x00020004), body)
      proxy = { body, collider }
      scene.proxies.set(t, proxy)
    }
    const { body, collider } = proxy
    proxy.contact3D = contact3D
    collider.setCollisionGroups(contact3D ? 0x00020014 : 0x00020004)
    const position = new Vector3(pose.x, pose.y + 0.62, pose.z).sub(scene.origin)
    const yaw = pose.yaw
    const forward = new Vector3(Math.sin(yaw), 0, -Math.cos(yaw)).multiplyScalar(t.direction)
    const right = new Vector3(Math.cos(yaw), 0, Math.sin(yaw))
    const velocity = forward.clone().multiplyScalar(t.speed).addScaledVector(right, t.sideSpeed)
    body.setTranslation(position, true)
    body.setRotation(new Quaternion().setFromEuler(new Euler(Math.atan(pose.grade), -yaw - t.angle, 0, 'YXZ')), true)
    body.setLinvel(velocity, true)
    body.setAngvel(new Vector3(0, -t.spin, 0), true)
    proxy.forward = forward
    proxy.right = right
  }
  for (const [t, proxy] of scene.proxies) {
    if (nearby.has(t)) continue
    scene.world.removeRigidBody(proxy.body)
    scene.proxies.delete(t)
  }
}

export function transferImpulses(scene) {
  if (!scene.proxies) return
  for (const [t, proxy] of scene.proxies) {
    const velocity = new Vector3().copy(proxy.body.linvel())
    const speed = velocity.dot(proxy.forward)
    const side = velocity.dot(proxy.right)
    const change = Math.hypot(t.speed - speed, t.sideSpeed - side)
    if (change > 0.2) {
      t.stun = Math.min(2.2, 0.3 + change * 0.15)
      t.cross = null
    }
    t.speed = speed
    t.sideSpeed = side
    t.spin = clamp(-proxy.body.angvel().y, -5, 5)
  }
}
