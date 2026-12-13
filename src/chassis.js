import RAPIER from '@dimforge/rapier3d-compat'
import { Euler, Quaternion, Vector3 } from 'three'

export const physicsReady = RAPIER.init()
export const mass = 1450
export const inertia = new Vector3(1900, 2050, 520)
export const gravity = 9.81
export const radius = 0.34
export const centreHeight = 0.43
export const wheelbase = 2.46
export const track = 1.64
export const frontArm = 1.49
export const rearArm = frontArm - wheelbase
export const shellOffset = -(frontArm + rearArm) / 2
const identity = new Quaternion()
const up = new Vector3(0, 1, 0)
const down = new Vector3(0, -1, 0)
const contexts = new WeakMap()

// Rapier works in local metres. Keep the high precision map coordinates outside WASM.
export function createScene(car) {
  const origin = new Vector3(car.x, car.y, car.z)
  const world = new RAPIER.World({ x: 0, y: -gravity, z: 0 })
  const rotation = car.rotation ?? new Quaternion().setFromEuler(
    new Euler(Math.atan(car.grade ?? 0), -car.yaw, 0, 'YXZ')
  )
  const chassis = world.createRigidBody(RAPIER.RigidBodyDesc.dynamic()
    .setTranslation(0, centreHeight, 0)
    .setRotation(rotation)
    .setCanSleep(false)
    .setCcdEnabled(true)
    .setAdditionalMassProperties(mass, new Vector3(), inertia, identity))

  const shell = world.createCollider(RAPIER.ColliderDesc.roundCuboid(0.79, 0.175, 1.87, 0.075)
    .setTranslation(0, -0.02, shellOffset)
    .setCollisionGroups(0x0010ffff)
    .setDensity(0)
    .setFriction(0.38)
    .setRestitution(0.12), chassis)
  const roof = world.createCollider(RAPIER.ColliderDesc.roundCuboid(0.6, 0.14, 0.86, 0.12)
    .setTranslation(0, 0.36, 0)
    .setCollisionGroups(0x0010ffff)
    .setDensity(0), chassis)
  const scene = {
    world, origin, chassis, shell, roof, probe: new RAPIER.Ball(radius),
    surfaces: new Map(), yawRate: null
  }
  contexts.set(car, scene)
  return scene
}

export function sceneFor(car) {
  return contexts.get(car)
}

export function releaseScene(car) {
  const scene = contexts.get(car)
  if (scene) {
    scene.world.free()
    contexts.delete(car)
  }
}

// The same dynamics run on a level test track and in the streamed city.
export function testTrack(car) {
  const scene = createScene(car)
  const floor = new RAPIER.ColliderDesc(new RAPIER.HalfSpace(up))
  scene.world.createCollider(floor)
  scene.world.timestep = 0
  scene.world.step()
  return scene
}

export function beginStep(scene, car, dt) {
  const { world, chassis } = scene
  world.timestep = dt
  const rotation = new Quaternion().copy(chassis.rotation())
  const forward = new Vector3(0, 0, -1).applyQuaternion(rotation)
  const right = new Vector3(1, 0, 0).applyQuaternion(rotation)
  const vertical = up.clone().applyQuaternion(rotation)

  // Traffic impulses and restored snapshots may change the local speeds.
  if (scene.speed !== car.speed || scene.lateral !== car.lateral || scene.lift !== car.lift) {
    const velocity = forward.clone().multiplyScalar(car.speed)
    velocity.addScaledVector(right, car.lateral)
    velocity.addScaledVector(vertical, car.lift)
    chassis.setLinvel(velocity, true)
  }
  if (scene.yawRate !== car.yawRate || scene.pitchRate !== car.pitchRate || scene.rollRate !== car.rollRate) {
    const spin = new Vector3(car.pitchRate, -car.yawRate, car.rollRate).applyQuaternion(rotation)
    chassis.setAngvel(spin, true)
  }
  if (scene.x !== car.x || scene.z !== car.z || scene.y !== car.y) {
    const position = new Vector3(car.x, car.y + centreHeight, car.z).sub(scene.origin)
    chassis.setTranslation(position, true)
  }
  return {
    forward, right, vertical, rotation,
    position: new Vector3().copy(chassis.translation()),
    velocity: new Vector3().copy(chassis.linvel()),
    spin: new Vector3().copy(chassis.angvel()),
    force: new Vector3(), torque: new Vector3()
  }
}

export function finishStep(scene, frame, car, dt) {
  const { world, chassis, origin } = scene
  chassis.applyImpulse(frame.force.multiplyScalar(dt), true)
  chassis.applyTorqueImpulse(frame.torque.multiplyScalar(dt), true)
  // The change from free motion isolates the impulse of rigid contacts.
  const predicted = new Vector3().copy(chassis.linvel())
  predicted.y -= gravity * dt
  world.step()
  scene.contactDelta = predicted.sub(chassis.linvel())
  const position = new Vector3().copy(chassis.translation()).add(origin)
  const orientation = new Quaternion().copy(chassis.rotation())
  const euler = new Euler().setFromQuaternion(orientation, 'YXZ')
  const inverse = orientation.clone().invert()
  const velocity = new Vector3().copy(chassis.linvel()).applyQuaternion(inverse)
  const spin = new Vector3().copy(chassis.angvel()).applyQuaternion(inverse)
  car.rotation = { x: orientation.x, y: orientation.y, z: orientation.z, w: orientation.w }
  const change = -euler.y - car.yaw
  car.yaw += Math.atan2(Math.sin(change), Math.cos(change))
  car.pitch = euler.x
  car.roll = euler.z
  car.x = scene.x = position.x
  car.y = scene.y = position.y - centreHeight
  car.z = scene.z = position.z
  car.speed = scene.speed = -velocity.z
  car.lateral = scene.lateral = velocity.x
  car.lift = scene.lift = velocity.y
  car.pitchRate = scene.pitchRate = spin.x
  car.yawRate = scene.yawRate = -spin.y
  car.rollRate = scene.rollRate = spin.z
}

// Sweep a round tyre along its suspension, so it can ride up the edge
// of a kerb before the centre of the wheel has crossed the edge.
export function suspension(scene, frame, wheel, steering, dt) {
  const extension = 0.11
  const start = 0.28
  const arm = new Vector3(wheel.x, radius - centreHeight + start, -wheel.z)
  arm.applyQuaternion(frame.rotation)
  const origin = arm.clone().add(frame.position)
  const axis = down.clone().applyQuaternion(frame.rotation)
  const hit = scene.world.castShape(origin, identity, axis, scene.probe, 0,
    start + extension, true, undefined, 0x00100007, undefined, scene.chassis)
  const normal = hit && new Vector3().copy(hit.normal1)
  const alignment = normal?.dot(frame.vertical)
  if (!hit || alignment < 0.24 || normal.y < 0.15) {
    wheel.load = 0
    wheel.verticalSpeed = 0
    wheel.travel = Math.max(-extension, wheel.travel - dt * 2)
    return null
  }

  const travel = start - hit.time_of_impact
  const point = arm.addScaledVector(axis, hit.time_of_impact).addScaledVector(normal, -radius)
  const velocity = frame.spin.clone().cross(point).add(frame.velocity)
  const surface = hit.collider.parent()
  if (surface?.isDynamic()) {
    velocity.sub(surface.velocityAtPoint(point.clone().add(frame.position)))
  }
  // Positive compression velocity increases damping. On a bank the
  // spring opposes the component of the reaction along the strut.
  const compression = -velocity.dot(normal) / alignment
  const rate = wheel.front ? 78000 : 94000
  const share = (wheel.front ? -rearArm : frontArm) / wheelbase
  const preload = mass * gravity * share / 2
  const bump = Math.max(0, travel - 0.085)
  const spring = preload + rate * travel + 450000 * bump
  wheel.verticalSpeed = compression
  wheel.travel = Math.min(0.12, travel)
  // Digressive damping limits the high-speed response to sharp edges.
  const damper = 8200 * 2.5 * Math.tanh(compression / 2.5)
  wheel.load = Math.max(0, spring + damper) / alignment
  if (wheel.load === 0) return null

  const forward = frame.forward.clone().multiplyScalar(Math.cos(steering))
  forward.addScaledVector(frame.right, Math.sin(steering)).projectOnPlane(normal).normalize()
  const right = forward.clone().cross(normal)
  return {
    normal, point, forward, right, surface,
    grip: scene.surfaces.get(hit.collider.handle) ?? 1,
    along: velocity.dot(forward), across: velocity.dot(right)
  }
}

export function applyTyre(frame, contact, load, fx, fy, dt) {
  const force = contact.normal.multiplyScalar(load)
  force.addScaledVector(contact.forward, fx)
  force.addScaledVector(contact.right, fy)
  frame.force.add(force)
  frame.torque.add(contact.point.clone().cross(force))
  if (contact.surface?.isDynamic()) {
    contact.surface.applyImpulseAtPoint(force.multiplyScalar(-dt), contact.point.add(frame.position), true)
  }
}
