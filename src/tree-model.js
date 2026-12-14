import { treeProfile } from './tree.js'
import { fitBough } from './tree-clearance.js'
import { crownPad } from './tree-botany.js'

// A tree is drawn from two instanced shapes, a tapered cylinder for wood and
// a tuft of leaves, as a tree is built: a trunk flaring into the ground,
// boughs leaving it, and a crown made of the tufts those boughs carry, each
// with its own size, height and shade. The surveyed height and spread decide
// the habit: slender, rounded or broad.
const barks = [0x645343, 0x74685a, 0x574a3d]

function shade(tint, light, warm = 0) {
  const r = Math.min(255, Math.round((tint >> 16 & 255) * light * (1 + warm)))
  const g = Math.min(255, Math.round((tint >> 8 & 255) * light))
  const b = Math.min(255, Math.round((tint & 255) * light * (1 - warm)))
  return r << 16 | g << 8 | b
}

// `wood` draws trunk and boughs, `leaf` the masses of the crown; both take the
// arguments of a batch's prop().
export function drawTree(anchor, kind, wood, leaf) {
  const { x, y, z } = anchor
  const { seed, h, diameter, tint, thick, habit } = treeProfile(anchor.point,true)
  let state = seed % 2147483646 + 1
  const random = () => (state = state * 16807 % 2147483647) / 2147483647
  const broad = diameter / h > 0.66, slender = diameter / h < 0.4
  const angle = (seed % 997) * 0.0063
  const bark=habit?.bark??barks[seed%3]
  // How much of the height is clear trunk; the rest is crown.
  const base = habit?.base ?? (kind === 'wood' ? 0.23 : Math.min(0.54, Math.max(2.55 / h, 0.31 + (seed % 13) / 110)))
  const tall = h * (1 - base)
  const fork = h * base - Math.min(0.55, h * 0.1)
  const stem = h * base + tall * 0.42
  wood(x, y + (stem - 0.62) / 2, z, thick, stem + 0.62, thick, bark, angle, 'taper')
  // The trunk widens where the roots leave it.
  wood(x, y + 0.14, z, thick * 1.6, 0.46, thick * 1.6, habit?shade(bark,.83):bark, angle + 1, 'taper')

  // The crown: tufts of leaves spread through its height on a spiral, each a
  // flattened pad rather than a ball, some near the stem and some far out,
  // with air between them. A slender tree keeps them close to the stem; a
  // broad one carries them far out on long boughs.
  const count = slender ? 6 + seed % 2 : broad ? 9 + seed % 2 : 7 + seed % 3
  const half = diameter / 2
  for (let i = 0; i < count; i++) {
    const turn = angle + i * 2.39996 + (random() - 0.5) * 0.7
    const share = (i + 0.5) / count
    // Where the tuft sits in the height of the crown, from its lowest boughs to its top.
    const jitter=random()
    const pad=habit&&crownPad(habit,share,jitter)
    const level = pad?.level ?? Math.min(0.9, (broad ? 0.14 + 0.62 * share : 0.1 + 0.78 * share) + (jitter - 0.5) * 0.1)
    // The outline of the crown at that height: widest below the middle, closing towards the top.
    const outline = half * (pad?.reach ?? (slender ? 0.5 : broad ? 0.98 : 0.8)) * Math.pow(Math.sin(Math.PI * Math.min(0.97, 0.1 + level * 0.9)), 0.7)
    const reach = i === count - 1 ? outline * 0.12 : outline * (0.22 + 0.6 * random())
    const size = diameter * Math.min(.7,(pad?.size??(slender?.6:.56))*(.82+.4*random()))
    let height = size * (pad ? pad.aspect*(.91+.18*random()) : .72+.26*random())
    let dx = Math.cos(turn) * reach, dz = Math.sin(turn) * reach
    // Tufts far out hang a little.
    let centre = h * base + tall * level - reach * (pad?.drop??.12)
    if(pad){
      // Respect measured total height and the clear bole. The outer
      // envelope of the foliage atlas extends .54 on each vertical side.
      const bottom=Math.max(.15,h*base-diameter*.12),top=h+diameter*.08
      if(habit.column)height=Math.max(height,1.64*tall/count)
      height=Math.min(height,(top-bottom)/1.08)
      centre=Math.max(bottom+height*.54,Math.min(top-height*.54,centre))
    }
    // A bough leaves the stem below its tuft and climbs to it.
    const foot = Math.min(stem - 0.2, Math.max(fork, centre - reach * 0.9 - 0.4))
    let rise = centre - foot, angleOut = turn, length = reach, scale = 1, vertical = 1
    const girth = thick * (0.3 + 0.18 * random()) * (1 - 0.4 * level)
    // Draw the same random numbers even if the deck hides this branch.
    const depth = size * (0.9 + 0.2 * random())
    const color = shade(tint, 0.9 + 0.24 * level + 0.08 * random(), (random() - 0.5) * 0.08)
    if (anchor.crownClearance) {
      const fit = fitBough(anchor.crownClearance, x, y + foot, z, dx, rise, dz, Math.max(size,depth), height, girth*.55)
      if (!fit) continue
      ;({ dx, dz, rise, scale, vertical } = fit)
      angleOut = Math.atan2(dz, dx)
      length = Math.hypot(dx, dz)
    }
    const branch=habit?.shape==='plane'?shade(bark,.84+.11*(i%3)):bark
    wood(x + dx / 2, y + foot + rise / 2, z + dz / 2, girth, Math.hypot(length, rise), girth, branch, angleOut, 'taper', 0, -Math.atan2(length, rise))
    leaf(x + dx, y + foot + rise, z + dz, size * scale, height * vertical, depth * scale, color, turn + i, 'foliage')
  }
}
