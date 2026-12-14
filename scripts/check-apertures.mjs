// node scripts/check-apertures.mjs [.geo/apertures.json] [--map .geo/apertures18.js]
// python -B scripts/geo/facade_evaluate.py --compiled .geo/apertures.json
// Add --mesh to BOTH commands for the independent photomesh holdout.
// Add --ground instead for the separate street-level crops from both years.
// Keep the holdout independent. Only its wall keys are used here, never
// the labels, crop coordinates, detector outputs or training caches.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { parseArgs } from 'node:util'
import { architecture } from '../src/architecture.js'
import { bandTable } from '../src/apertures.js'
import { frontage, openingsFor, partyWall, probe } from '../src/facades.js'
import apertures from '../src/map/apertures.js'
import { terrain, evict } from '../src/terrain.js'

const scale = 12 // facade_images.py
const work = process.env.LYON_FACADES ?? 'F:/lyon-work/facades'
const read = path => JSON.parse(readFileSync(path, 'utf8').replace(/^\uFEFF/, ''))

// The original rectified images are in the old walls/ export. In particular
// even the DIRECTION was rounded, so do not renormalize it or just subtract
// the two "left" values. The new frames/ export is for fitting, not scoring.
export function photoFrame(tile, [, group, id, slot]) {
  const building = tile[group].find(item => (item.id ?? item.key) === id)
  const edge = building?.walls[slot]
  if (!edge) throw Error(`Missing reference frame ${tile.key}/${group}/${id}/${slot}`)
  if (group === 'models') {
    const [dx, dz, plane, left, , , top] = edge
    return { dx, dz, x:left*dx - plane*dz, z:left*dz + plane*dx, top }
  }
  const [, x, z, bx, bz] = edge
  const length = Math.hypot(bx-x, bz-z)
  return { dx:(bx-x)/length, dz:(bz-z)/length, x, z, top:building.eave, clearance:building.clearance }
}

// Convert a mounted aperture to the target wall's metric UVs, clip to
// this part of a shared surface, then reproject it like facade_rectify.py.
export function project(frame, wall, surface, boxes) {
  const { dx, dz, left, plane, base, top, right } = wall
  const x = left*dx - plane*dz, z = left*dz + plane*dx
  const offset = (surface.left*surface.dx - surface.plane*surface.dz - x)*dx +
                 (surface.left*surface.dz + surface.plane*surface.dx - z)*dz
  const along = surface.dx*dx + surface.dz*dz
  const start = (x-frame.x)*frame.dx + (z-frame.z)*frame.dz
  const step = dx*frame.dx + dz*frame.dz
  const result = []
  for (const [cx, y, w, h, kind] of boxes) {
    const c = offset + cx*along, half = .5*w*Math.abs(along)
    const a = Math.max(0,c-half), b = Math.min(right-left,c+half)
    const low = Math.max(base,surface.base+y), high = Math.min(top,surface.base+y+h)
    if (b<=a || high<=low) continue
    const l = start+a*step, r = start+b*step
    const box = [Math.min(l,r)*scale, (frame.top-high)*scale, Math.max(l,r)*scale, (frame.top-low)*scale, kind]
    if (!box.every(Number.isFinite)) throw Error('Non-finite aperture')
    result.push(box)
  }
  return result
}

// Decode the same offsets, widths, unsupported masonry masks and ground
// floor rules as the original shader in facades.js. A painted storefront
// is one bay including the base and fascia, not just its glass.
export function legacy(wall, record, clearance) {
  if (!record?.n) return []
  const data = openingsFor(wall,record)
  const { n, m, pitch, first, sill, storey, ground, wh } = record
  const street = Math.max(0,(wall.street ?? wall.base)-wall.base)
  const zone = sill - .42 - street
  const shop = ground >= 2 && !clearance && zone > 2.6 && frontage(wall)
  const boxes = []
  for (let i=0; i<n; i++) {
    const x = first+i*pitch+data[i*4], width = data[i*4+1]
    if (shop) {
      const height = Math.min(zone-.12,3.45)
      const reach = n>1 ? pitch*.5-.27 : width*.5+.5
      boxes.push([x,street,2*(reach+.07),height,2])
      if (width>.3 && zone-height-.8>=.7) boxes.push([x,street+height+.45,width,zone-height-.8,0])
    } else if (ground && zone>2.3 && width>.3) {
      boxes.push([x,street+1.1,width,Math.min(zone-1.55,wh,1.9),0])
    }
    if (width<=.3) continue
    for (let j=0; j<m; j++) {
      const k = 4*(n+j)
      if (i<48 && (data[k+2+Math.floor(i/24)] & (1 << (i%24)))) continue
      boxes.push([x,sill+j*storey+data[k],width,data[k+1],0])
    }
  }
  return boxes
}

// Read the final band table rather than raw detector rows. This includes
// inferred storeys. The shader searches adjacent rows at a vertical split,
// so the separator alone must not truncate an entrance or an upper window.
export function measured(surface) {
  const data = bandTable(surface.bands,surface.right-surface.left,{r:0,g:0,b:0})
  const foot = Math.max(0,(surface.street ?? surface.base)-surface.base)-.13
  const boxes = []
  for (let j=0; j<surface.bands.length; j++) {
    const band = (j+1)*4
    let start = 0
    for (let i=0; i<data[band+2]; i++) {
      const k = data[band+1]*4+i*8
      const x=data[k], y=data[k+1], w=data[k+2], h=data[k+3]
      const left = Math.max(start,x-w*.5), right = Math.min(data[k+4],x+w*.5)
      start = data[k+4]
      const low = Math.max(y,foot), high = y+h
      if (w<.3 || h<.38 || high<=low || right<=left) continue
      boxes.push([(left+right)*.5,low,right-left,high-low,data[k+5]&3])
    }
  }
  return boxes
}

function audit(output,map,mesh,ground,holdout) {
  const names = holdout ? ['facade-holdout-'+(mesh?'2023':'2018')] : ground ? ['facade-ground-2018','facade-ground-2023'] :
                         [mesh?'facade-validation-2023':'facade-validation']
  const labels = names.flatMap(name=>read(new URL('../test/fixtures/'+name+'.json',import.meta.url)))
  // Match hand([TEST]) exactly. Numeric tile order, stable within a tile.
  const cards = labels.sort((a,b)=>a.tile-b.tile).map(({tile,group,id,slot}) =>
    ({id:[tile,group,id,slot], status:'missing', before:[], after:[]}))
  const targets = new Map(cards.map(card=>[card.id.join('/'),card]))
  if (targets.size!==cards.length) throw Error('Duplicate holdout wall')
  const tiles = new Set(cards.map(c=>c.id[0]))
  let preview
  if (map) {
    // Test a separate facade_compile.py --output file in this Node process.
    // Never silently borrow 2023 data for a tile missing in a 2018-only run.
    const text = readFileSync(map,'utf8')
    const literal = text.match(/^export default (\{[\s\S]*\})\s*$/m)
    if (!literal) throw Error('Expected the JS map generated by facade_compile.py --output')
    preview = JSON.parse(literal[1])
  }
  const material = {userData:{}}
  const materials = {stone:Array(4).fill(material), church:material, business:material,
    quays:material, hall:material, canut:material, renaissance:material}
  const builder = {face(){}, prop(){}, relief(){}}
  function collect(tile) {
    const seen = new Map()
    const bases = new Map()
    probe.model = (_,id,layout,points) => {
      let base = Infinity
      for (const point of points) base = Math.min(base,point[1])
      bases.set(id,base)
    }
    probe.wall = (tile, group, id, slot, wall, original) => {
      const card = targets.get([tile.key,group,id,slot].join('/'))
      if (!card) return
      if (seen.has(card)) throw Error('Ambiguous wall '+card.id)
      seen.set(card,{wall,original,base:group==='models' ? bases.get(id) : undefined})
    }
    if (tile) architecture(tile,builder,materials)
    return seen
  }
  const counts = {walls:cards.length, mounted:0, shared:0, previous:0, unmeasured:0, party:0, missing:0}
  for (const key of tiles) {
    const reference = read(join(work,'walls',key+'.json'))
    const {x0,z0} = reference
    evict(x0,z0)
    const tile = terrain(x0,z0)
    const saved = apertures[key]
    let seen
    try {
      if (preview) apertures[key] = preview[key]
      seen = collect(tile)
    } finally {
      if (preview) apertures[key] = saved
      delete probe.model
      delete probe.wall
    }
    // Keep references through the entire mount and party-wall pass.
    for (const card of cards) {
      if (card.id[0]!==key) continue
      const frame = photoFrame(reference,card.id)
      const view = seen.get(card)
      if (!view) {
        counts.missing++
        console.warn('Wall not built, scoring no openings:',card.id)
        continue
      }
      const {wall,original,base} = view
      // The old shader used the unstitched wall and its original party
      // test. A new measurement can rescue a formerly suppressed surface.
      const prior=wall.recess ? {...wall, ...wall.original, frontage:undefined} : wall
      if (base===undefined || !partyWall(prior,base)) {
        card.before = project(frame,prior,prior,legacy(prior,original,frame.clearance))
      }
      const surface = wall.surface ?? wall
      if (surface.party) { card.status='party'; counts.party++; continue }
      if (surface.bands?.length) {
        card.status = 'mounted'
        // A layout may have individual infill observations from the other year.
        card.layoutYear = surface.record?.scan?.recent ? 2023 : 2018
        counts.mounted++
        if (surface!==wall) counts.shared++
        card.after = project(frame,wall,surface,measured(surface))
      } else {
        card.status = surface.record ? 'previous' : 'unmeasured'
        counts[card.status]++
        card.after = project(frame,wall,surface,legacy(surface,surface.record,frame.clearance))
      }
    }
  }
  if (counts.missing===cards.length) throw Error('No holdout wall observed. Check probe.wall and the survey export.')
  mkdirSync(dirname(output),{recursive:true})
  writeFileSync(output,JSON.stringify(cards)+'\n')
  console.log(output,counts)
  console.log('Mounted survey rectangles only. Missing, party and unmeasured walls stay in the score with no survey predictions. Generic cladding, street props, view occlusion and final rasterization are not evaluated. Python scores only the hand-labelled crop.')
}

if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  const {values,positionals} = parseArgs({options:{map:{type:'string'},mesh:{type:'boolean'},ground:{type:'boolean'},holdout:{type:'boolean'}}, allowPositionals:true})
  if (positionals.length>1) throw Error('Expected at most one JSON output path')
  if (values.ground && (values.mesh || values.holdout)) throw Error('Use --ground alone')
  const suffix = values.holdout?(values.mesh?'-holdout-2023':'-holdout-2018'):values.ground?'-ground':values.mesh?'-2023':''
  audit(positionals[0] ?? '.geo/apertures'+suffix+'.json',values.map,values.mesh,values.ground,values.holdout)
}
