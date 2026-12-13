import assert from 'node:assert/strict'
import test from 'node:test'
import { Object3D, PerspectiveCamera, Vector3 } from 'three'
import { placeCockpit } from '../src/cockpit.js'
import { vehicleScale } from '../src/physics.js'

test('looking around rotates the two passes about the same driver seat', () => {
  const body = new Object3D()
  body.position.set(-1770.85, 32, 816)
  body.rotation.set(0.19, -1.72, 0.073, 'YXZ')
  body.scale.setScalar(vehicleScale)
  const world = new PerspectiveCamera()
  const head = new Object3D()
  head.position.set(0.012, -0.003, -0.01)
  const seat = body.localToWorld(new Vector3(-0.35, 1.15, 0))
  const origin = body.localToWorld(new Vector3(-0.35, 1.15, 0).add(head.position))
  for (const [yaw, pitch] of [[0, 0], [1.32, -0.3], [-1.4, 0.72], [Math.PI, 0]]) {
    placeCockpit(world, body, head, { yaw, pitch }, -0.12, 0.02)
    assert.ok(world.position.distanceTo(origin) < 1e-10)
    const forward = new Vector3(0, 0, -1).applyQuaternion(head.quaternion)
    assert.ok(Math.abs(forward.y - Math.sin(-0.12 - pitch)) < 1e-10)
    assert.ok(Math.abs(forward.x - Math.sin(yaw) * Math.cos(-0.12 - pitch)) < 1e-10)
    // A cabin point and its world-space counterpart must project to one ray.
    const mark = new Vector3(0.42, -0.17, -0.68)
    const outside = mark.clone().multiplyScalar(vehicleScale).applyQuaternion(body.quaternion).add(seat)
    const inside = head.worldToLocal(mark).multiplyScalar(vehicleScale)
    assert.ok(inside.distanceTo(world.worldToLocal(outside)) < 1e-10)
  }
})
