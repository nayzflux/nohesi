import RAPIER from '@dimforge/rapier3d-compat'
import { Euler, Quaternion, Vector3 } from 'three'
import { mass, inertia } from './chassis.js'

// Gameplay calibration in kg and joules. Only the normal component of
// the incident velocity can do work on the mounting.
const shelter = { mass: 280, fracture: 75000 }
const mounts = {
  bus_stop: shelter,
  tram_stop: shelter,
  traffic_signals: { mass: 46, yield: 4000, fracture: 23000 },
  bench: { mass: 78, fracture: 5500 },
  waste_basket: { mass: 18, fracture: 350 },
  sign: { mass: 21, yield: 1500, fracture: 11000 },
  lamp: { mass: 98, yield: 9000, fracture: 65000 },
  gantry: { mass: 230, yield: 21000, fracture: 160000 },
  rail: { mass: 130, yield: 14000, fracture: 185000 }
}

const steel = 0x939fa1
const dark = 0x445462

function box(width, height, depth, x, y, z, color, angle = 0) {
  return { width, height, depth, x, y, z, color, angle }
}

// Each piece shares its local shapes between Rapier and the renderer.
// A yielded rail forms a shallow V. A pole bends at its foot.
function partsFor(object, bend) {
  const { kind, length, side, height } = object
  if (kind === 'rail') {
    const parts = []
    for (const end of [-1, 1]) {
      const centre = end * length / 4
      const angle = -end * bend
      const dent = Math.sin(bend) * length / 4
      parts.push(box(0.16, 0.29, length / 2, dent, 0.30, centre, 0xadb5bc, angle))
      parts.push(box(0.09, 0.2, length / 2, dent, -0.25, centre, steel, angle))
    }
    const postCount = Math.ceil(length / 4)
    for (let i = 0; i < postCount; i++) {
      const z = length * ((i + 0.5) / postCount - 0.5)
      const x = Math.sin(bend) * (length / 2 - Math.abs(z))
      parts.push(box(0.15, 0.84, 0.15, x, 0, z, 0x756f68))
    }
    return parts
  }

  const width = kind === 'sign' ? 0.09 : 0.15
  const parts = [box(width, height, width, 0, 0, 0, steel)]
  const top = height / 2
  if (kind === 'lamp') {
    parts.push(box(0.25, 0.8, 0.25, 0, 0.4 - top, 0, dark))
    parts.push(box(1.72, 0.1, 0.12, -side * 0.79, top, 0, steel))
    parts.push(box(0.91, 0.2, 0.39, -side * 1.6, top, 0, dark))
  } else if (kind === 'gantry') {
    parts.push(box(side * 2 + 1, 0.25, 0.25, -side, top, 0, dark))
    parts.push(box(5.8, 1.44, 0.09, -side, top - 0.74, 0, 0x1754a2))
  } else {
    parts.push(box(0.7, 0.62, 0.085, 0, top - 0.16, 0, object.color))
  }
  return parts
}

function mounted(object, normal, amount = 0) {
  const rotation = new Quaternion().setFromEuler(new Euler(object.pitch ?? 0, -object.yaw, 0, 'YXZ'))
  let bend = 0
  if (amount) {
    if (object.kind === 'rail') {
      const local = normal.clone().applyQuaternion(rotation.clone().invert())
      bend = Math.sign(local.x) * Math.min(0.23, amount / object.length)
    } else {
      const axis = new Vector3(0, 1, 0).cross(normal).normalize()
      rotation.premultiply(new Quaternion().setFromAxisAngle(axis, amount))
    }
  }
  const position = new Vector3(0, object.height / 2, 0).applyQuaternion(rotation).add(object)
  return {
    id: object.id, kind: object.kind, position, rotation,
    parts: object.parts ?? partsFor(object, bend), mass: mounts[object.kind].mass,
    fixed: true, bent: amount > 0
  }
}

function spawn(scene, piece) {
  const position = new Vector3().copy(piece.position).sub(scene.origin)
  const desc = piece.fixed ? RAPIER.RigidBodyDesc.fixed() : RAPIER.RigidBodyDesc.dynamic()
  desc.setTranslation(position.x, position.y, position.z).setRotation(piece.rotation)
  if (!piece.fixed) {
    desc.setLinvel(piece.velocity.x, piece.velocity.y, piece.velocity.z)
    desc.setAngvel(piece.spin).setCcdEnabled(true).setSleeping(piece.sleeping)
  }
  const body = scene.world.createRigidBody(desc)
  // Light fragments bounce off the scenery but cannot support a tyre.
  const groups = piece.expires ? 0x00200009 : piece.fixed ? 0x0008ffff : 0x0004ffff
  const colliders = []
  const totalWeight = piece.parts.reduce((sum, part) => sum + (part.weight ?? 1), 0)
  for (const part of piece.parts) {
    const rotation = new Quaternion().setFromAxisAngle(new Vector3(0, 1, 0), part.angle)
    const shape = part.shape === 'drum'
      ? RAPIER.ColliderDesc.cylinder(part.height / 2, part.width / 2)
      : RAPIER.ColliderDesc.cuboid(part.width / 2, part.height / 2, part.depth / 2)
    shape
      .setTranslation(part.x, part.y, part.z)
      .setRotation(rotation)
      .setCollisionGroups(groups)
      .setMass(piece.mass * (part.weight ?? 1) / totalWeight)
      .setFriction(0.57)
      .setRestitution(0.14)
    colliders.push(scene.world.createCollider(shape, body))
  }
  // A long bench or shelter can touch the bumper well before its centre.
  let footprint = 0
  if (piece.fixed) {
    for (const part of piece.parts) {
      const centre = Math.hypot(part.x, part.z)
      const radius = Math.hypot(part.width, part.depth) / 2
      footprint = Math.max(footprint, centre + radius)
    }
  }
  const entry = { body, colliders, piece, footprint }
  scene.objects.set(piece.id, entry)
  return entry
}

function remove(scene, id) {
  const entry = scene.objects.get(id)
  if (!entry) return
  scene.world.removeRigidBody(entry.body)
  scene.objects.delete(id)
}

export function syncObjects(scene, game) {
  scene.objects ??= new Map()
  if (scene.lastFixtures === scene.fixtures) return
  scene.lastFixtures = scene.fixtures
  const active = new Set()
  for (const object of scene.fixtures) {
    if (game.broken[object.id] !== undefined) continue
    active.add(object.id)
    if (!scene.objects.has(object.id)) spawn(scene, mounted(object))
  }
  for (const piece of game.debris) {
    if (!scene.activeDebris.has(piece.id)) continue
    active.add(piece.id)
    if (!scene.objects.has(piece.id)) spawn(scene, piece)
  }
  for (const id of scene.objects.keys()) {
    if (!active.has(id)) remove(scene, id)
  }
}

function shards(game, scene, object, point, normal, speed) {
  for (let i = 0; i < 5; i++) {
    const position = point.clone().add(scene.origin)
    position.y += 0.16 * i
    const velocity = normal.clone().multiplyScalar(Math.min(9, speed * 0.4))
    velocity.add(new Vector3(Math.sin(i * 5), 1.5 + i * 0.5, Math.cos(i * 5)))
    const shard = {
      id: object.id + '/chip/' + i, kind: 'chip', mass: 0.14,
      expires: game.elapsed + 2.4 + i * 0.3,
      parts: [box(0.09, 0.045, 0.16, 0, 0, 0, i % 2 ? dark : steel)],
      position, velocity, rotation: new Quaternion(), spin: new Vector3(i, 3, 5)
    }
    game.debris.push(shard)
    spawn(scene, shard)
  }
}

function impactAt(game, point, severity) {
  const { car } = game
  const side = (point.x - car.x) * Math.cos(car.yaw) + (point.z - car.z) * Math.sin(car.yaw)
  return {
    x: point.x, y: point.y - 0.42, z: point.z, yaw: car.yaw, forward: car.speed,
    side: Math.sign(side), severity, wall: true, time: game.elapsed
  }
}

// Predict failure before solving the rigid contact. Otherwise the solver
// would stop the car against an immovable post just before releasing it.
export function breakMounts(scene, game, dt) {
  const { chassis, shell } = scene
  const velocity = new Vector3().copy(chassis.linvel())
  const reach = (velocity.length() + 8) * dt
  let impact = null
  for (const object of scene.fixtures) {
    const entry = scene.objects.get(object.id)
    if (!entry?.piece.fixed) continue
    const dx = game.car.x - object.x
    const dz = game.car.z - object.z
    if (Math.hypot(dx, dz) > 2.5 + entry.footprint + reach && !entry.piece.bent) continue
    const material = mounts[object.kind]
    for (const collider of entry.colliders) {
      const contact = shell.contactCollider(collider, reach)
      if (!contact) continue
      const normal = new Vector3().copy(contact.normal1)
      const speed = normal.dot(chassis.velocityAtPoint(contact.point1))
      if (speed <= 0 || contact.distance > speed * dt + 0.003) continue
      const point = new Vector3().copy(contact.point1)
      const arm = point.clone().sub(chassis.translation())
      const inverseRotation = new Quaternion().copy(chassis.rotation()).invert()
      const moment = arm.cross(normal).applyQuaternion(inverseRotation)
      const inverse = 1 / mass + moment.x ** 2 / inertia.x + moment.y ** 2 / inertia.y + moment.z ** 2 / inertia.z
      const energy = 0.5 * speed ** 2 / inverse
      const fracture = material.fracture * (entry.piece.bent ? 0.65 : 1)
      const detached = energy >= fracture
      // Benches and bins break free as a unit without bending like a post.
      const canBend = material.yield !== undefined
      if (!detached && (!canBend || entry.piece.bent || energy < material.yield)) continue
      const amount = canBend ? Math.min(0.45, 0.08 + 0.37 * energy / fracture) : 0
      const piece = mounted(object, normal, amount)
      if (detached) {
        const remaining = Math.sqrt(Math.max(0, speed ** 2 - 2 * fracture * inverse))
        const impulse = (speed - remaining) / inverse
        chassis.applyImpulseAtPoint(normal.clone().multiplyScalar(-impulse), point, true)
        piece.fixed = false
        piece.velocity = new Vector3()
        piece.spin = new Vector3()
      }
      remove(scene, object.id)
      game.broken = { ...game.broken, [object.id]: object.tile }
      game.debris = game.debris.filter(previous => previous.id !== object.id)
      game.debris.push(piece)
      const replacement = spawn(scene, piece)
      if (detached) {
        // Kick the released mounting in the direction of the hit. The
        // remaining contact impulse is handled by Rapier on the next step.
        const impulse = Math.min(piece.mass * 3, Math.sqrt(0.1 * fracture * piece.mass))
        replacement.body.applyImpulseAtPoint(normal.clone().multiplyScalar(impulse), point, true)
        if (canBend) shards(game, scene, object, point, normal, speed)
      }
      impact = impactAt(game, point.add(scene.origin), speed)
      break
    }
  }
  return impact
}

export function recordDebris(scene, game) {
  for (const piece of game.debris) {
    const entry = scene.objects.get(piece.id)
    if (!entry || piece.fixed) continue
    if (piece.expires <= game.elapsed) {
      remove(scene, piece.id)
      continue
    }
    const { body } = entry
    if (piece.sleeping && body.isSleeping()) continue
    piece.position = new Vector3().copy(body.translation()).add(scene.origin)
    piece.rotation = new Quaternion().copy(body.rotation())
    piece.velocity = new Vector3().copy(body.linvel())
    piece.spin = new Vector3().copy(body.angvel())
    piece.sleeping = body.isSleeping()
  }
  if (game.debris.some(piece => piece.expires <= game.elapsed)) {
    game.debris = game.debris.filter(piece => !piece.expires || piece.expires > game.elapsed)
  }
}

export function chassisImpact(scene, game) {
  const threshold = 0.36
  if (scene.contactDelta.lengthSq() < threshold ** 2) return null
  let strongest = null
  function inspect(collider, other) {
    scene.world.contactPair(collider, other, (manifold, flipped) => {
      if (!manifold.numContacts()) return
      const normal = manifold.normal()
      const severity = Math.abs(scene.contactDelta.dot(normal))
      if (severity < threshold || severity <= (strongest?.severity ?? 0)) return
      // Suspension landings and small bottom-outs are not crashes.
      if (collider === scene.shell && Math.abs(normal.y) > 0.8 && Math.abs(game.car.roll) < 1) return
      const local = flipped ? manifold.localContactPoint2(0) : manifold.localContactPoint1(0)
      const point = new Vector3().copy(local).applyQuaternion(collider.rotation())
      point.add(collider.translation()).add(scene.origin)
      strongest = impactAt(game, point, severity)
    })
  }
  for (const collider of [scene.shell, scene.roof]) {
    scene.world.contactPairsWith(collider, other => inspect(collider, other))
  }
  return strongest
}
