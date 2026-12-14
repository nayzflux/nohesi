// Inspect the rendered ground ribbons, including the outlying corners that
// land on a different level at an underpass. Separate bridge and stair meshes
// intentionally include vertical sides and aren't part of this test.
import assert from 'node:assert/strict'
import { terrain, streetBorders, evict } from '../src/terrain.js'
import { paths } from '../src/paths.js'
import { size } from '../src/lyon.js'
import { prism, roadCandidates } from '../src/clearance.js'

const keys = process.argv.slice(2).map(Number)
if (!keys.length) keys.push(-4990,-4998,-4000,-2997,5998,3999,-3991,2003,6996,4004,8002,
  -2996,-3990,-3989,-2998,-2999,-3997,-3996,7002,7003,8001,9001,8000,9000,999,10998)
const report = {}
let elapsed = 0, obstruction = 0
const worst = []
for (const key of keys) {
  const i=Math.round(key/1000),j=key-i*1000
  const tile=terrain(i*size,j*size)
  evict(i*size,j*size)
  streetBorders(tile)
  for (const path of tile.paths) {
    const [kind,,bridge,,levels] = path
    if (bridge || levels || !['rail','tram','cycleway','footway','pedestrian','path'].includes(kind)) continue
    const details=report[kind]??={pieces:0,metres:0,steep:0,vertical:0}
    const builder={
      face(a,b,c,d,ink,material,u,v,uv) {
        // Bank shelves close vertically and are emitted as actual quads.
        if(d){
          assert.ok(!uv||uv.length===8)
          this.face(a,b,c,null,ink,material,u,v,uv?.slice(0,6))
          this.face(a,c,d,null,ink,material,u,v,uv&&[...uv.slice(0,2),...uv.slice(4)])
          return
        }
        assert.ok([a,b,c].every(p=>p.length===3&&p.every(Number.isFinite)))
        if (uv) assert.ok(uv.length===6 && uv.every(Number.isFinite))
        const x=b[0]-a[0], y=b[1]-a[1], z=b[2]-a[2]
        const X=c[0]-a[0], Y=c[1]-a[1], Z=c[2]-a[2]
        const det=Math.abs(x*Z-z*X)
        if(det<1e-5)return
        details.pieces++
        details.metres+=det/2
        const grade=Math.hypot(y*Z-z*Y,x*Y-y*X)/det
        if (grade>.6) details.steep++
        if (grade>1.3) {
          details.vertical++
          if(det>.05)worst.push({kind,key,x:a[0],z:a[2],grade})
        }
        const points=[a,b,c]
        for(const q of roadCandidates(points,-.35,.24,3.8)){
          if (prism(points,q,-.35,.24,3.8))obstruction++
        }
      }
    }
    const start=performance.now()
    paths({paths:[path]},builder)
    elapsed+=performance.now()-start
  }
}
for(const row of Object.values(report)) row.metres=Math.round(row.metres)
console.table(report)
console.table(worst.sort((a,b)=>b.grade-a.grade).slice(0,6))
console.log({tiles:keys.length,geometryMs:Math.round(elapsed),obstruction})
