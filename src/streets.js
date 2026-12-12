import * as T from 'three'
import { texture } from './graphics.js'
import { Batch } from './batch.js'
import { PX, PY, PZ, HW, SEC, section, axisOf, crossing, nearest } from './road.js'

// Carriageways, markings, kerbs, bridge decks and tunnel tubes of one map tile,
// all generated from the same two-metre stations that carry the cars.
function asphalt() {
  let seed = 4127
  const random = () => (seed = seed * 16807 % 2147483647) / 2147483647
  const map = texture(512, 512, (ctx, w, h) => {
    const image = ctx.createImageData(w, h)
    for (let i = 0; i < w * h; i++) {
      const grey = 74 + 30 * (random() - 0.5)
      image.data[i * 4] = grey
      image.data[i * 4 + 1] = grey + 1
      image.data[i * 4 + 2] = grey + 8
      image.data[i * 4 + 3] = 255
    }
    ctx.putImageData(image, 0, 0)
    for (let i = 0; i < 900; i++) {
      ctx.fillStyle = random() < 0.5 ? '#11132412' : '#ffffee0e'
      ctx.fillRect(random() * w, random() * h, 1 + random() * 3, 1 + random() * 26)
    }
  })
  map.wrapS = map.wrapT = T.RepeatWrapping
  return map
}

export const materials = {
  road: new T.MeshLambertMaterial({ map: asphalt(), side: T.DoubleSide, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2 }),
  paint: new T.MeshBasicMaterial({ color: 0xf1ecdc, side: T.DoubleSide, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -6 }),
  solid: new T.MeshLambertMaterial({ vertexColors: true, flatShading: true, side: T.DoubleSide }),
  glow: new T.MeshBasicMaterial({ color: 0xffe3ad, side: T.DoubleSide })
}

const walk = 0xb9b1a4
const kerb = 0x8d887f
const concrete = 0x9d9990
const rail = 0x6f7680
const tube = 0x6d6660
const roof = 0x47454c

function frame(g) {
  const r = axisOf(g)
  const last = r.first + r.count - 1
  const a = g > r.first ? g - 1 : r.loop ? last - 1 : g
  const b = g < last ? g + 1 : r.loop ? r.first + 1 : g
  let tx = PX[b] - PX[a], tz = PZ[b] - PZ[a]
  const len = Math.hypot(tx, tz) || 1
  tx /= len
  tz /= len
  return { x: PX[g], y: PY[g], z: PZ[g], nx: -tz, nz: tx, tx, tz, half: HW[g], s: r.start + (g - r.first) * 2, index: g - r.first }
}

const at = (f, offset, dy = 0) => [f.x + f.nx * offset, f.y + dy, f.z + f.nz * offset]

export function buildStreets(list, ground) {
  const road = new Batch(1 / 9)
  const paint = new Batch()
  const solid = new Batch()
  const glow = new Batch()

  for (const chunk of list) {
    const r = axisOf(chunk.first)
    const frames = []
    for (let g = chunk.first; g <= chunk.last; g++) {
      const f = frame(g)
      // Openings: another carriageway at the same level under the centre line or the kerb.
      f.cross = crossing(f.x, f.z, f.s, 0.4, f.y) !== null
      const reach = f.half + 1.3
      f.left = crossing(f.x - f.nx * reach, f.z - f.nz * reach, f.s, 0.3, f.y) !== null
      f.right = crossing(f.x + f.nx * reach, f.z + f.nz * reach, f.s, 0.3, f.y) !== null
      frames.push(f)
    }
    for (let i = 0; i < frames.length - 1; i++) {
      const a = frames[i], b = frames[i + 1]
      const info = section(chunk.first + i)
      const k = info.kind
      const fast = k < 2
      const deck = info.structure === 1
      const bore = info.structure === 2
      road.quad(at(a, -a.half), at(a, a.half), at(b, b.half), at(b, -b.half))

      const line = (oa, ob, w = 0.075) => paint.quad(at(a, oa - w, 0.02), at(a, oa + w, 0.02), at(b, ob + w, 0.02), at(b, ob - w, 0.02))
      const open = !a.cross && !b.cross
      const total = info.forward + info.backward
      if (open && total) {
        const size = h => 2 * h / total
        const centre = h => info.backward * size(h) - h
        const dash = fast ? a.index % 6 < 2 : a.index % 3 === 0
        if (info.forward && info.backward && k < 5) {
          if (k < 4 || total > 2) {
            line(centre(a.half) - 0.12, centre(b.half) - 0.12)
            line(centre(a.half) + 0.12, centre(b.half) + 0.12)
          } else if (dash) line(centre(a.half), centre(b.half))
        }
        if (dash) {
          for (let n = 1; n < info.forward; n++) line(centre(a.half) + n * size(a.half), centre(b.half) + n * size(b.half))
          for (let n = 1; n < info.backward; n++) line(centre(a.half) - n * size(a.half), centre(b.half) - n * size(b.half))
        }
        if (k < 4 && !info.roundabout) {
          if (!a.left && !b.left) line(-a.half + 0.28, -b.half + 0.28, 0.06)
          if (!a.right && !b.right) line(a.half - 0.28, b.half - 0.28, 0.06)
        }
      }

      for (const side of [-1, 1]) {
        if (side < 0 ? a.left || b.left : a.right || b.right) continue
        const ia = side * a.half, ib = side * b.half
        if (bore) {
          const wa = side * (a.half + 0.45), wb = side * (b.half + 0.45)
          solid.quad(at(a, wa, 0), at(a, wa, 5.8), at(b, wb, 5.8), at(b, wb, 0), tube)
          solid.quad(at(a, wa - side * 0.04, 0.95), at(a, wa - side * 0.04, 1.3), at(b, wb - side * 0.04, 1.3), at(b, wb - side * 0.04, 0.95), 0xdf9d4f)
          solid.quad(at(a, ia, 0), at(a, wa, 0.16), at(b, wb, 0.16), at(b, ib, 0), kerb)
        } else if (fast) {
          const oa = side * (a.half + 0.32), ob = side * (b.half + 0.32)
          solid.quad(at(a, ia, 0), at(a, oa - side * 0.1, 0.82), at(b, ob - side * 0.1, 0.82), at(b, ib, 0), 0xb4b1a9)
          solid.quad(at(a, oa - side * 0.1, 0.82), at(a, oa + side * 0.12, 0.82), at(b, ob + side * 0.12, 0.82), at(b, ob - side * 0.1, 0.82), 0xc6c3ba)
          solid.quad(at(a, oa + side * 0.12, 0.82), at(a, oa + side * 0.3, deck ? -1 : -0.7), at(b, ob + side * 0.3, deck ? -1 : -0.7), at(b, ob + side * 0.12, 0.82), concrete)
        } else {
          const reach = k > 4 ? 1.9 : 2.5
          const oa = side * (a.half + reach), ob = side * (b.half + reach)
          solid.quad(at(a, ia, 0), at(a, ia, 0.14), at(b, ib, 0.14), at(b, ib, 0), kerb)
          solid.quad(at(a, ia, 0.14), at(a, oa, 0.14), at(b, ob, 0.14), at(b, ib, 0.14), walk)
          solid.quad(at(a, oa, 0.14), at(a, oa, deck ? -1 : -0.9), at(b, ob, deck ? -1 : -0.9), at(b, ob, 0.14), deck ? concrete : kerb)
          if (deck) {
            // Railing: top bar, mid bar and posts.
            for (const [low, high] of [[1.0, 1.12], [0.52, 0.58]]) {
              solid.quad(at(a, oa, low), at(a, oa, high), at(b, ob, high), at(b, ob, low), rail)
            }
            solid.quad(at(a, oa, 0.14), at(a, oa, 1.12), at(a, oa - side * 0.08, 1.12), at(a, oa - side * 0.08, 0.14), rail)
          }
        }
      }
      if (deck) {
        const reach = fast ? 0.62 : (k > 4 ? 1.9 : 2.5)
        solid.quad(at(a, -a.half - reach, -1), at(a, a.half + reach, -1), at(b, b.half + reach, -1), at(b, -b.half - reach, -1), 0x7d7a74)
        if (a.index % 14 === 7 && ground) {
          const base = ground(a.x, a.z)
          if (base !== undefined && a.y - base > 4.2) {
            const below = nearest(a.x, a.z, r.id, 14, -1, base + 0.6)
            if (!below || below.distance > below.width + 2.2) {
              solid.box(a.x, a.z, base - 1.5, a.y - 1, a.tx, a.tz, 1.3, Math.min(a.half * 1.5, 8), 0x8a8780)
            }
          }
        }
      }
      if (bore) {
        solid.quad(at(a, -a.half - 0.45, 5.8), at(a, a.half + 0.45, 5.8), at(b, b.half + 0.45, 5.8), at(b, -b.half - 0.45, 5.8), roof)
        if (a.index % 4 === 0) {
          for (const o of [-0.5, 0.5]) {
            glow.quad(at(a, a.half * o - 0.5, 5.74), at(a, a.half * o + 0.5, 5.74), at(b, b.half * o + 0.5, 5.74), at(b, b.half * o - 0.5, 5.74))
          }
        }
        // Portal: a concrete face around the mouth where the tube meets open air.
        const before = i > 0 ? section(chunk.first + i - 1).structure : chunk.first > r.first ? section(chunk.first - 1).structure : 2
        const after = chunk.first + i + 1 < r.first + r.count - 1 ? section(chunk.first + i + 1).structure : 2
        for (const [f, outside] of [[a, before], [b, after]]) {
          if (outside === 2) continue
          const w = f.half + 0.45
          solid.quad(at(f, -w - 1.6, 5.8), at(f, w + 1.6, 5.8), at(f, w + 1.6, 7.6), at(f, -w - 1.6, 7.6), 0xa7a297)
          for (const side of [-1, 1]) {
            solid.quad(at(f, side * w, -0.5), at(f, side * (w + 1.6), -0.5), at(f, side * (w + 1.6), 7.6), at(f, side * w, 7.6), 0xa7a297)
          }
        }
      }
    }
  }

  const group = new T.Group()
  for (const [batch, material, casts] of [[road, materials.road, false], [paint, materials.paint, false], [solid, materials.solid, true], [glow, materials.glow, false]]) {
    const part = batch.mesh(material)
    if (!part) continue
    part.receiveShadow = material !== materials.glow && material !== materials.paint
    part.castShadow = casts
    group.add(part)
  }
  return group
}
