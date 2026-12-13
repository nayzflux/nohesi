import RAPIER from '@dimforge/rapier3d-compat'
import { Quaternion, Vector3 } from 'three'
import { terrain, surface, streets, ground, roofLevel } from './terrain.js'
import { size, tileId, unpack } from './lyon.js'
import { streetObjects } from './street-objects.js'
import { nearest, roadTiles, trafficPose } from './road.js'
import { polygon } from './map-mesh.js'
import models from './map/models.js'

// The geometry generators already clip road mouths and cut the hillsides.
// Collect their triangles directly, without depending on the WebGL scene.
function triangles(origin) {
  const vertices = []
  const indices = []
  function vertex(x, y, z) {
    const index = vertices.length / 3
    vertices.push(x - origin.x, y - origin.y, z - origin.z)
    return index
  }

  function face(a, b, c, d) {
    const first = vertex(...a)
    indices.push(first, vertex(...b), vertex(...c))
    if (d) indices.push(first, first + 2, vertex(...d))
  }

  function relief(x, z, stride, n, heights, land, tint, openings) {
    for (let j = 0; j <= n; j++) {
      for (let i = 0; i <= n; i++) {
        const k = j * (n + 1) + i
        const base = k - n - 2
        const v = vertex(x + i * stride, heights[k], z + j * stride)
        if (!i || !j || openings?.has(base)) continue
        indices.push(v - n - 2, v - 1, v, v - n - 2, v, v - n - 1)
      }
    }
    if (!openings) return
    for (const [k, h] of openings) {
      const a = x + k % (n + 1) * stride
      const b = z + Math.floor(k / (n + 1)) * stride
      face([a, h, b], [a, h, b + stride], [a + stride, h, b + stride], [a + stride, h, b])
    }
  }

  function build() {
    if (!indices.length) return null
    return RAPIER.ColliderDesc.trimesh(new Float32Array(vertices), new Uint32Array(indices),
      RAPIER.TriMeshFlags.FIX_INTERNAL_EDGES)
  }
  return { face, relief, build }
}

function buildings(tile, mesh) {
  // Survey meshes sometimes close an underpass with a single facade
  // (notably at Perrache). Cut the road corridor out of those faces.
  const decks = []
  for (let i = -1; i <= 1; i++) {
    for (let j = -1; j <= 1; j++) {
      for (const q of roadTiles.get(tile.key + i * 1000 + j) ?? []) {
        if (q.fast || q.tunnel) decks.push(q)
      }
    }
  }
  function wall(a, b, c) {
    const minY = Math.min(a[1], b[1], c[1])
    const maxY = Math.max(a[1], b[1], c[1])
    const x = (a[0] + b[0] + c[0]) / 3
    const z = (a[2] + b[2] + c[2]) / 3
    const radius = Math.max(...[a, b, c].map(p => Math.hypot(p[0] - x, p[2] - z)))
    const overlaps = decks.filter(q => {
      if (q.a.y < minY - 3.5 || q.a.y > maxY + 1.5) return false
      const reach = radius + q.width + q.len + 2
      return Math.abs(q.a.x - x) <= reach && Math.abs(q.a.z - z) <= reach
    })
    clipFace(mesh, [a, b, c], overlaps)
  }
  if (models[tile.key]) {
    for (const [bridge, xyz, indices] of unpack(models[tile.key])) {
      if (bridge) continue
      const points = []
      for (let i = 0; i < xyz.length; i += 3) {
        points.push([xyz[i] / 10, xyz[i + 1] / 10, xyz[i + 2] / 10])
      }
      for (let i = 0; i < indices.length; i += 3) {
        wall(points[indices[i]], points[indices[i + 1]], points[indices[i + 2]])
      }
    }
  }

  for (const [height, , , rings] of tile.buildings) {
    const base = ground(rings[0][0] / 10, rings[0][1] / 10)
    const top = roofLevel(rings[0], base, height)
    for (const ring of rings) {
      for (let i = 0; i < ring.length; i += 2) {
        const next = (i + 2) % ring.length
        const x = ring[i] / 10
        const z = ring[i + 1] / 10
        const u = ring[next] / 10
        const v = ring[next + 1] / 10
        let bottom = Math.min(base, ground(x, z), ground(u, v)) - 2
        // Foundations on steep hillsides must stop above the tunnel lining.
        const tunnel = nearest((x + u) / 2, (z + v) / 2, -1, 25, -1, undefined, q => q.tunnel)
        if (tunnel && top > tunnel.y && bottom > tunnel.y - 5) bottom = Math.max(bottom, tunnel.y + 6)
        if (bottom >= top) continue
        mesh.face([x, bottom, z], [u, bottom, v], [u, top, v], [x, top, z])
      }
    }
    polygon(rings, (a, b, c) => mesh.face([a.x, top, a.y], [b.x, top, b.y], [c.x, top, c.y]))
  }
}

// At a merge the survey often contains two overlapping sheets with a
// step between them. Subtract the main carriageway from the minor one.
// Test vertical clearance separately to keep bridges and tunnels intact.
function outsideDeck(vertices, deck) {
  const { a, b, dx, dz } = deck
  const side = (p, sign) => {
    const half = p.half ?? deck.width
    return [p.x + (p.nx ?? -dz) * sign * half, p.z + (p.nz ?? dx) * sign * half]
  }
  const corners = [side(a, -1), side(b, -1), side(b, 1), side(a, 1)]
  const parts = []
  let inside = vertices
  for (let i = 0; i < 4; i++) {
    const [x, z] = corners[i]
    const [u, v] = corners[(i + 1) % 4]
    const distance = p => (u - x) * (p[2] - z) - (v - z) * (p[0] - x)
    const next = []
    const outside = []
    for (let j = 0; j < inside.length; j++) {
      const p = inside[j]
      const q = inside[(j + 1) % inside.length]
      const start = distance(p)
      const end = distance(q)
      if (start >= 0) next.push(p)
      else outside.push(p)
      if ((start >= 0) !== (end >= 0)) {
        const t = start / (start - end)
        const cut = p.map((c, k) => c + (q[k] - c) * t)
        next.push(cut)
        outside.push(cut)
      }
    }
    if (outside.length >= 3) parts.push(outside)
    if (next.length < 3) return [vertices]
    inside = next
  }
  return parts
}

function clipFace(mesh, vertices, overlaps) {
  if (!overlaps.length) return mesh.face(...vertices)
  let pieces = [vertices]
  for (const deck of overlaps) {
    pieces = pieces.flatMap(poly => outsideDeck(poly, deck))
  }
  for (const poly of pieces) {
    const start = new Vector3().fromArray(poly[0])
    for (let i = 2; i < poly.length; i++) {
      const first = new Vector3().fromArray(poly[i - 1]).sub(start)
      const second = new Vector3().fromArray(poly[i]).sub(start)
      if (first.cross(second).lengthSq() > 1e-8) mesh.face(poly[0], poly[i - 1], poly[i])
    }
  }
}

function roadBatch(roads) {
  let overlaps = []
  function beginStreet(q, others) {
    overlaps = q.id === 0 ? [] : others.filter(other => {
      if (other.id !== 0) return false
      const d = (other.a.x - q.a.x) * q.dx + (other.a.z - q.a.z) * q.dz
      return Math.abs(other.a.y - q.a.y - d * q.grade) < 1.65
    })
  }
  function face(a, b, c, d) {
    clipFace(roads, d ? [a, b, c, d] : [a, b, c], overlaps)
  }
  return { beginStreet, face }
}

function loadTile(scene, x, z) {
  const tile = terrain(x, z)
  const origin = new Vector3(x, 0, z)
  const offset = origin.clone().sub(scene.origin)
  const colliders = []
  const fixtures = []
  function add(description, grip = 1) {
    if (!description) return
    const collider = scene.world.createCollider(description.setCollisionGroups(0x0001ffff))
    scene.surfaces.set(collider.handle, grip)
    colliders.push(collider)
  }

  function meshCollider(mesh, grip) {
    add(mesh.build()?.setTranslation(offset.x, offset.y, offset.z), grip)
  }
  function prop(x, y, z, width, height, depth, colour, yaw) {
    const rotation = new Quaternion().setFromAxisAngle(new Vector3(0, 1, 0), -yaw)
    add(RAPIER.ColliderDesc.cuboid(width / 2, height / 2, depth / 2)
      .setTranslation(x - scene.origin.x, y - scene.origin.y, z - scene.origin.z)
      .setRotation(rotation))
  }

  if (tile) {
    const land = triangles(origin)
    // The decorative quay skirt can overlap the M7. Its road cut already
    // exists in the relief grid, which is the load-bearing river bank.
    surface(tile, { relief: land.relief, face() {} })
    meshCollider(land, 0.62)
    const roads = triangles(origin)
    const batch = {
      physics: true,
      ...roadBatch(roads),
      prop,
      fixture(object) {
        object.tile = tile.key
        fixtures.push(object)
        return true
      },
      trunk(x, y, z) {
        add(RAPIER.ColliderDesc.cylinder(1.7, 0.14)
          .setTranslation(x - scene.origin.x, y + 1.4 - scene.origin.y, z - scene.origin.z))
      }
    }
    streets(tile, batch)
    meshCollider(roads, 1)
    streetObjects(tile, batch)
    const walls = triangles(origin)
    buildings(tile, walls)
    meshCollider(walls, 0.8)
  } else {
    add(RAPIER.ColliderDesc.cuboid(size / 2, 1, size / 2)
      .setTranslation(offset.x + size / 2, 164 - scene.origin.y, offset.z + size / 2), 0.62)
  }
  return { fixtures, colliders, x, z }
}

function ensureTiles(scene, point, margin, needed) {
  const minX = Math.floor((point.x - margin) / size)
  const minZ = Math.floor((point.z - margin) / size)
  for (let i = minX; i * size <= point.x + margin; i++) {
    for (let j = minZ; j * size <= point.z + margin; j++) {
      const key = tileId(i * size, j * size)
      needed.add(key)
      if (!scene.tiles.has(key)) scene.tiles.set(key, loadTile(scene, i * size, j * size))
    }
  }
}

export function streamCity(scene, game) {
  const { car, debris } = game
  const moved = !scene.last || Math.hypot(car.x - scene.last.x, car.z - scene.last.z) >= 8
  if (!moved && (!debris.length || game.elapsed < scene.nextDebrisCheck)) return
  scene.nextDebrisCheck = game.elapsed + 0.15
  scene.last = { x: car.x, z: car.z }
  scene.tiles ??= new Map()
  const needed = new Set()
  ensureTiles(scene, car, 52, needed)

  // A flying object must keep its ground even when the player drives away.
  // Wake distant obstacles when another car approaches them.
  scene.activeDebris = new Set()
  const traffic = debris.length ? game.traffic.map(trafficPose) : []
  for (const piece of debris) {
    const { x, z } = piece.position
    if (Math.hypot(x - car.x, z - car.z) < 42) {
      scene.activeDebris.add(piece.id)
      continue
    }
    if (piece.fixed) continue
    if (piece.sleeping && !traffic.some(p => Math.hypot(p.x - x, p.z - z) < 28)) continue
    scene.activeDebris.add(piece.id)
    ensureTiles(scene, piece.position, 12 + piece.velocity.length() * 0.2, needed)
  }

  scene.fixtures = []
  for (const [key, tile] of scene.tiles) {
    const distance = Math.max(Math.abs(tile.x + size / 2 - car.x), Math.abs(tile.z + size / 2 - car.z))
    if (distance > size / 2 + 85 && !needed.has(key)) {
      for (const collider of tile.colliders) {
        scene.surfaces.delete(collider.handle)
        scene.world.removeCollider(collider, true)
      }
      scene.tiles.delete(key)
      continue
    }
    for (const object of tile.fixtures) {
      if (Math.hypot(car.x - object.x, car.z - object.z) < 32) scene.fixtures.push(object)
    }
  }
}
