// Run the actual geometry builders, without a WebGL context. Only inspect the
// primitives that the renderer receives. Do not equate an IGN point with a mesh.
import { writeFileSync, mkdirSync } from 'node:fs'
import { architecture } from '../src/architecture.js'
import { terrain, surface, paths, streets, evict, ground } from '../src/terrain.js'
import { furniture } from '../src/furniture.js'
import { prism, roadCandidates, volume } from '../src/clearance.js'
import { roadTiles, road, width, nearest } from '../src/road.js'
import { size } from '../src/lyon.js'

const output = process.argv[2] ?? '.tests/city'
const focus = process.argv.slice(3).map(Number)
mkdirSync(output, {recursive:true})
const wall = {userData:{}}
const materials = {stone: Array(4).fill(wall), church:wall, business:wall, quays:wall, hall:wall, canut:wall, renaissance:wall}
const asphalt = {}, slabs = {}
let layer, tile, tiles=0, faces=0, props=0, segments=0, owner, color, shapeName
let issues = new Map()
const totals = {}, severity = {}, grid = []
const buckets = {}
function issue(category, q, x, z, depth) {
  const key = category + ':' + q.s
  if (issues.has(key) && issues.get(key).depth >= depth) return
  const source = layer==='routes'&&category!=='altitude' ? {owner:owner?.s,ink:color?.toString(16),shape:shapeName} : {}
  issues.set(key, { category, s:q.s, name:q.name, x, z, depth,...source })
}

function obstacle(points, category) {
  const low = category === 'chemins' ? .06 : .18
  for (const q of roadCandidates(points, -.26, low, 2.45)) {
    const part = prism(points, q, -.26, low, 2.45)
    if (!part) continue
    for (const [x,,z] of part) {
      const depth = width(q.s+(x-q.a.x)*q.dx+(z-q.a.z)*q.dz) - Math.abs((z-q.a.z)*q.dx - (x-q.a.x)*q.dz)
      issue(category, q, x, z, depth)
    }
  }
}

function prop(x,y,z,w,h,d,c,yaw=0,shape,pitch,roll) {
  props++
  if (![x,y,z,w,h,d,yaw].every(Number.isFinite)) throw Error('Invalid instance ' + tile.key)
  if (shape === 'foliage') return
  const { corners:footprint, rise }=volume(x,y,z,w,h,d,yaw,pitch,roll)
  color=c;shapeName=shape??'box'
  const type = layer === 'ville' ? 'détails' : layer === 'routes' ? 'ouvrages' :
    layer === 'chemins' ? 'marches' : c === 0x645343 ? 'troncs' : 'mobilier'
  for (const q of roadCandidates(footprint, -.24, .21-rise, 2.4+rise)) {
    const part = prism(footprint, q, -.24, .21-rise, 2.4+rise)
    if (!part) continue
    const depth = Math.max(...part.map(([u,,v])=>width(q.s+(u-q.a.x)*q.dx+(v-q.a.z)*q.dz) - Math.abs((v-q.a.z)*q.dx - (u-q.a.x)*q.dz)))
    issue(type, q, x, z, depth)
  }
}

function face(a,b,c,d,tint,material) {
  faces++
  color=tint;shapeName='face'
  if ([a,b,c,...(d?[d]:[])].some(p=>p.length!==3||!Number.isFinite(p[0]+p[1]+p[2]))) throw Error('Invalid face ' + tile.key)
  if (material === asphalt || layer==='mobilier') return
  if (layer === 'routes' && material===slabs) return
  const category = layer === 'ville' ? ([0x8e8073,0xb8aa98,0xa29785].includes(tint)?'ponts':'bâtiments') :
    layer === 'routes' ? 'bordures' :
    layer === 'rivages' && !material && !d && tint!==0x8e8070 ? 'terrain' : layer
  obstacle(d ? [a,b,c,d] : [a,b,c],category)
}

function analyse(t) {
  const builder={face,prop,slabs,relief(){},inspectSegment(q){owner=q}}
  layer='rivages'
  surface(t,builder)
  layer='routes'
  streets(t,builder,asphalt)
  layer='chemins'
  paths(t,builder)
  layer='ville'
  architecture(t,builder,materials)
  layer='mobilier'
  furniture(t,builder)
  for(const q of roadTiles.get(t.key)??[]) {
    segments++
    const x=(q.a.x+q.b.x)/2,z=(q.a.z+q.b.z)/2,y=(q.a.y+q.b.y)/2
    const gap=Math.abs(y-ground(x,z))
    if(!q.tunnel&&!q.bridge&&gap>2.5) issue('altitude',q,x,z,gap)
  }
}

for(let i=-24; i<30; i++)for(let j=-24;j<32;j++){
  const x = i*size, z = j*size
  if(focus.length && Math.hypot(x+size/2-focus[0],z+size/2-focus[1])>(focus[2]??500))continue
  evict(x,z)
  tile = terrain(x,z)
  if(!tile)continue
  tiles++
  analyse(tile)
  const local={}
  for(const issue of issues.values()) {
    const {category,depth}=issue
    totals[category]=(totals[category]??0)+1
    local[category]=(local[category]??0)+1
    if (depth>1) severity[category]=(severity[category]??0)+1
    const list=buckets[category]??=[]
    list.push({...issue,x:+issue.x.toFixed(2),z:+issue.z.toFixed(2),depth:+depth.toFixed(3)})
  }
  grid.push([i,j,local])
  issues.clear()
  if(tiles%300===0)console.log(tiles,'tiles')
}
for(const list of Object.values(buckets))list.sort((a,b)=>b.depth-a.depth)
const report = {tiles,faces,props,segments,totals,severity}
console.log(report)
writeFileSync(output+'/audit.json',JSON.stringify({...report,grid,buckets}))
