// The road graph applies tapers, junction tables and shared grades in JS.
// Export the resulting geometry, so the offline footprint cut uses precisely
// the same road, not the pre-smoothed raw lines from the IGN shapefile.
import { writeFileSync } from 'node:fs'
import { network } from '../src/road.js'

const count = network.reduce((n, r) => n + r.segments.length, 0)
const data = new Float32Array(count * 14)
let i = 0
for (const {segments} of network) {
  for (const { a, b, dx, dz, width, id, bridge, tunnel, fast } of segments) {
    const flags = Number(bridge) | (Number(tunnel) << 1) | (Number(fast) << 2)
    data.set([a.x, a.z, a.y, b.x, b.z, b.y, a.half ?? width, b.half ?? width,
      a.nx ?? -dz, a.nz ?? dx, b.nx ?? -dz, b.nz ?? dx, id, flags], i)
    i += 14
  }
}
writeFileSync('.geo/road-reserve.f32',data)
console.log(count, 'road sections')
