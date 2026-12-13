import { nearest, road, roadTiles, width } from './road.js'
import { ground } from './terrain.js'

const furnitureHeight = {
  bench: 0.97,
  waste_basket: 0.92,
  bus_stop: 2.87,
  tram_stop: 2.87,
  traffic_signals: 3.41
}

// Resolve the map point once, including the offset away from junctions.
// Both rendering and collision generation use the corrected position.
export function streetObjects(tile, batch, board) {
  const { prop, face } = batch
  const metal = 0x445462
  const silver = 0x939fa1
  const white = 0xf2eee3
  const red = 0xc93530
  const wood = 0xb47642
  // Keep the same local geometry before and after the anchors give way.
  function furnitureParts(kind, side, height) {
    const parts = []
    function part(x, y, z, width, h, depth, color, shape = 'box', weight = 1) {
      parts.push({ x, y: y - height / 2, z, width, height: h, depth, color, shape, angle: 0, weight })
    }

    if (kind === 'waste_basket') {
      part(0, 0.42, 0, 0.48, 0.86, 0.48, metal, 'drum', 8)
      part(0, 0.86, 0, 0.52, 0.06, 0.52, silver, 'drum')
      part(0, 0.9, 0, 0.36, 0.04, 0.36, 0x25282b, 'drum')
      return parts
    }

    if (kind === 'traffic_signals') {
      part(0, 1.55, 0, 0.105, 3.3, 0.105, metal, 'drum', 3)
      part(0, 2.87, 0, 0.41, 1.07, 0.3, 0x202734)
      return parts
    }

    if (kind === 'bus_stop' || kind === 'tram_stop') {
      part(0, 1.35, 0, 0.12, 2.72, 0.12, metal)
      part(0, 2.58, 0, 0.56, 0.58, 0.15, red)
      for (const z of [-1.4, 1.4]) {
        part(side * 0.23, 1.14, z, 0.09, 2.3, 0.09, metal)
      }
      part(0, 2.3, 0, 1.35, 0.13, 3.25, metal)
      part(side * 0.28, 0.51, 0, 0.48, 0.14, 2.65, silver)
      return parts
    }

    for (const z of [-0.68, 0.68]) {
      part(0, 0.22, z, 0.49, 0.5, 0.09, metal)
      part(side * 0.22, 0.68, z, 0.07, 0.58, 0.07, metal)
    }
    for (let i = 0; i < 4; i++) {
      part(i * 0.14 - 0.21, 0.48, 0, 0.12, 0.064, 1.9, wood)
    }
    for (let i = 0; i < 2; i++) {
      part(0.215 * side, 0.72 + i * 0.16, 0, 0.066, 0.12, 1.9, wood)
    }
    return parts
  }

  function fixture(kind, x, y, z, yaw, height, side, color) {
    const id = [kind, tile.key, x, y, z].join(':')
    return batch.fixture?.({ id, tile: tile.key, kind, x, y, z, yaw, height, side, color })
  }
  function lamp(x, y, z, yaw, side, height) {
    if (fixture('lamp', x, y, z, yaw, height, side)) return
    const dx = Math.cos(yaw) * side
    const dz = Math.sin(yaw) * side
    const top = y + height
    const lightX = x - 1.6 * dx
    const lightZ = z - 1.6 * dz
    prop(x, y + height / 2 - 0.16, z, 0.13, height + 0.35, 0.13, metal, yaw, 'drum')
    prop(x, y + 0.43, z, 0.27, 0.9, 0.27, metal, yaw, 'drum')
    prop(x - dx * 0.79, top, z - dz * 0.79, 1.72, 0.1, 0.12, silver, yaw)
    prop(lightX, top, lightZ, 0.91, 0.2, 0.39, metal, yaw)
    prop(lightX, top - 0.115, lightZ, 0.72, 0.07, 0.29, 0xffedb0, yaw)
    batch.lamps ??= []
    batch.lamps.push(lightX, top - 0.2, lightZ)
  }

  for (const q of roadTiles.get(tile.key) ?? []) {
    if (!q.fast || q.tunnel) continue
    for (let s = Math.ceil(q.s / 44) * 44; s < q.s + q.len; s += 44) {
      const p = road(s, q.width + 0.54)
      lamp(p.x, p.y, p.z, q.yaw, 1, 9.3)
      if (s % 440 !== 0 || fixture('gantry', p.x, p.y, p.z, q.yaw, 7, q.width)) continue
      const center = road(s)
      prop(p.x, p.y + 3.45, p.z, 0.23, 7, 0.25, metal, q.yaw)
      prop(center.x, center.y + 7, center.z, q.width * 2 + 1, 0.25, 0.25, metal, q.yaw)
      const name = q.name.replace('Boulevard ', '').slice(0, 22)
      board(name + '  ↓', '#1754a2', center.x, center.y + 6.26, center.z, q.yaw, 5.8, 1.44)
    }
  }

  for (const [kind, X, Z, extra, d] of tile.points) {
    if (kind === 'shop' || kind === 'crossing') continue
    let x = X / 10
    let z = Z / 10
    const base = ground(x, z)
    const p = nearest(x, z, -1, 16, -1, undefined, q => !q.tunnel && (!q.bridge || Math.abs(q.a.y - base) < 3))
    const yaw = p?.yaw ?? 0
    const side = p?.offset < 0 ? -1 : 1
    const across = side * Math.cos(yaw)
    const along = side * Math.sin(yaw)
    const edge = p ? width(p.s) : 0
    let y = base
    if (kind === 'wood' && p && p.distance < edge + 2) continue
    if (p && p.distance < edge + 1.55 && Math.abs(y - p.y) < 1.8) y = p.y + 0.11
    if (p && p.distance < edge + 0.46) {
      if (kind === 'tree' && p.distance < edge - 1.25) continue
      const b = road(p.s, side * (edge + 0.52))
      x = b.x
      z = b.z
      y = b.y + 0.1
      const junction = nearest(x, z, p.segment.id, 12, -1, y, undefined, 0.32)
      if (junction) continue
    }
    function add(offset, h, distance, width, height, depth, color, shape = 'box') {
      const px = x + Math.cos(yaw) * offset + Math.sin(yaw) * distance
      const pz = z + Math.sin(yaw) * offset - Math.cos(yaw) * distance
      prop(px, y + h, pz, width, height, depth, color, yaw, shape)
    }

    const height = furnitureHeight[kind]
    if (height) {
      // Use the source coordinates for the ID even when moved onto a kerb.
      // Traffic rules refer to the same map point.
      const key = X + ',' + Z
      const id = kind + ':' + key
      const parts = furnitureParts(kind, side, height)
      if (batch.fixture?.({ id, tile: tile.key, kind, x, y, z, yaw, height, side, parts })) continue
      for (const part of parts) {
        add(part.x, part.y + height / 2, -part.z, part.width, part.height, part.depth, part.color, part.shape)
      }
      if (kind === 'traffic_signals') {
        batch.signals ??= []
        batch.signalKeys ??= []
        for (let i = 0; i < 3; i++) {
          const lens = [0x3b1719, 0x3d2a14, 0x143a22][i]
          add(0, 3.22 - i * 0.34, -0.16, 0.245, 0.245, 0.1, lens, 'dome')
          add(0, 3.37 - i * 0.34, -0.19, 0.33, 0.045, 0.23, metal)
          batch.signals.push(x - Math.sin(yaw) * 0.24, y + 3.22 - i * 0.34, z + Math.cos(yaw) * 0.24)
        }
        batch.signalKeys.push(key)
      } else if (kind === 'bus_stop' || kind === 'tram_stop') {
        const label = kind === 'tram_stop' ? 'T' : 'BUS'
        board(label, '#c62830', x, y + 2.6, z + 0.09, yaw, 0.58, 0.42)
        board(extra || 'TCL', '#ad2528', x - across * 0.7, y + 2.22, z - along * 0.7, yaw + side * Math.PI / 2, 3.2, 0.36)
      }
      continue
    }
    if (batch.physics) {
      if (kind === 'street_lamp') lamp(x, y, z, yaw, side, 6.6)
      else if (kind === 'tree' || kind === 'wood') batch.trunk(x, y, z)
      else if (kind === 'stop' || kind === 'give_way' || kind === 'sign') {
        fixture('sign', x, y, z, yaw, 2.4, side, kind === 'sign' ? 0x2764a1 : red)
      }
      continue
    }
    if (kind === 'tree' || kind === 'wood') {
      const h = Number(extra) || 6 + (Math.abs(X) % 50) / 10
      const diameter = Math.min(h * 0.78, Math.max(d || h * 0.56, 2))
      const seed = Math.abs(X + Z)
      const tint = [0x94a84e, 0x668747, 0x83984e, 0xa2af57, 0x608555][seed % 5]
      const angle = seed * 2.4
      const bark = 0x645343
      add(0, h * 0.27 - 0.35, 0, 0.14 + h * 0.023, h * 0.55 + 0.85, 0.15 + h * 0.024, bark, 'drum')
      prop(x, y + h * 0.73, z, diameter, h * 0.63, diameter, tint, angle, 'foliage')
      for (const side of [-1, 1]) {
        const dx = Math.cos(angle) * diameter * side
        const dz = Math.sin(angle) * diameter * side
        prop(x + dx * 0.11, y + h * 0.47, z + dz * 0.11, 0.12 + h * 0.008,
          h * 0.29, 0.16, bark, angle, 'drum', 0, -side * 0.54)
        prop(x + dx * 0.25, y + h * (side > 0 ? 0.59 : 0.68), z + dz * 0.25,
          diameter * 0.73, h * 0.45, diameter * 0.75, tint, angle + side, 'foliage')
      }
    } else if (kind === 'street_lamp') {
      lamp(x, y, z, yaw, side, 6.6)
    } else if (kind === 'bollard' || kind === 'drinking_water') {
      add(0, 0.47, 0, 0.15, 0.98, 0.15, metal, 'drum')
      add(0, 0.87, 0, 0.16, 0.13, 0.16, white, 'drum')
    } else if (kind === 'bicycle_parking') {
      for (const t of [-0.6, 0, 0.6]) {
        for (const s of [-0.34, 0.34]) {
          add(s, 0.4, t, 0.055, 0.8, 0.055, silver)
        }
        add(0, 0.8, t, 0.74, 0.055, 0.055, silver)
      }
    } else if (kind === 'subway_entrance') {
      add(0, 1.35, 0, 0.12, 2.72, 0.12, metal)
      add(0, 2.58, 0, 0.56, 0.58, 0.15, red)
      board('M', '#c62830', x, y + 2.6, z + 0.09, yaw, 0.58, 0.42)
    } else {
      if (fixture('sign', x, y, z, yaw, 2.4, side, kind === 'sign' ? 0x2764a1 : red)) continue
      add(0, 1.15, 0, 0.08, 2.38, 0.08, silver, 'drum')
      if (kind === 'stop') {
        add(0, 2.25, 0.04, 0.69, 0.66, 0.08, white)
        board('STOP', '#bd2625', x - 0.09 * Math.sin(yaw), y + 2.26, z + 0.09 * Math.cos(yaw), yaw, 0.65, 0.6)
      } else if (kind === 'give_way') {
        const corner = t => [x + t * Math.cos(yaw), 2.6 + y, z + t * Math.sin(yaw)]
        face(corner(-0.43), corner(0.43), [x, y + 1.85, z], null, red)
      } else {
        add(0, 2.25, 0, 0.71, 0.58, 0.09, 0x2764a1)
      }
    }
  }
}
