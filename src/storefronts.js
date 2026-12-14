import { appendCommerce } from './commerce.js'
import { nearest, road, width } from './road.js'
import { clamp } from './physics.js'
import { terrain, walkHeight } from './terrain.js'
import { size, unpack } from './lyon.js'
import details from './map/shop-details.js'
import numbers from './map/commerce-numbers.js'
import { inBuilding } from './placement.js'
import { obstructs, volume } from './clearance.js'

const profiles = unpack(details)
const checkedNumbers = unpack(numbers)
const streetKey = (name = '') => name.toLowerCase().normalize('NFD')
  .replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]/g, '')

// Horizontal section of the real triangles. Never span a courtyard or an arch
// just because the two pieces of masonry happen to be in the same plane.
export function section(wall, y) {
  const segments = []
  for (const triangle of wall.triangles) {
    const cuts = []
    for (let i = 0; i < 3; i++) {
      const a = triangle[i]
      const b = triangle[(i + 1) % 3]
      if ((a[1] > y) === (b[1] > y)) continue
      const t = (y - a[1]) / (b[1] - a[1])
      const x = a[0] + (b[0] - a[0]) * t
      const z = a[2] + (b[2] - a[2]) * t
      cuts.push(x * wall.dx + z * wall.dz)
    }
    if (cuts.length === 2) segments.push(cuts.sort((a, b) => a - b))
  }
  const spans = []
  for (const [left, right] of segments.sort((a, b) => a[0] - b[0])) {
    const previous = spans.at(-1)
    if (previous && previous[1] + 0.02 >= left) previous[1] = Math.max(previous[1], right)
    else spans.push([left, right])
  }
  return spans
}

// Section endpoints move linearly between successive vertex heights. Test
// both sides of each change so a recessed bay or arch can't fall between
// a few fixed probes and leave a shop, cornice or balcony floating in air.
export function supportedSpans(wall, low, high, minWidth) {
  let spans=[[wall.left,wall.right]]
  if(low<wall.base || high>wall.top)return []
  if(!wall.triangles)return spans
  const levels=new Set([low,high-1e-5])
  for(const triangle of wall.triangles)for(const [,y] of triangle) {
    if(y>low && y<high) {
      levels.add(y-1e-5)
      levels.add(y)
    }
  }
  for(const y of levels) {
    const common=[]
    for(const [a,b] of section(wall,y))for(const [u,v] of spans) {
      const start=Math.max(a,u),end=Math.min(b,v)
      if(end-start>=minWidth)common.push([start,end])
    }
    if(!common.length)return []
    spans=common
  }
  return spans
}

export function registerFronts(fronts, wall) {
  const { left, right, base, top, dx, dz, plane } = wall
  if (right - left < 2.35 || top - base < 3.2) return
  const mid = (left + right) / 2
  const x = mid * dx - plane * dz
  const z = mid * dz + plane * dx
  // At a corner the closest centreline can be the side street running
  // straight into the end of the wall.
  const street = nearest(x, z, -1, 26, -1, undefined,
    q => !q.tunnel && !q.fast && Math.abs(q.dx*dx + q.dz*dz) > .52)
  if (!street || Math.abs(street.y - base) > 2.8) return
  const at = road(street.s)
  const normal = (at.z - z) * dx - (at.x - x) * dz
  if (Math.abs(normal) < width(street.s) + 0.45) return
  const side = Math.sign(normal)
  const y = Math.max(street.y + 0.1, base - 0.4)
  if (top < y + 3.3) return
  for (const [start, end] of supportedSpans(wall,y+.55,y+3.15,2.35)) {
    const record = wall.record
    // Keep the survey's absolute bay origin even if an arch split the wall.
    const openings=wall.bands?.flatMap(row=>row
      .filter(q=>base+q.y<y+2.35 && base+q.y+q.h>y+.8 && !(q.code&128))
      .map(q=>({u:left+q.x,w:q.w,kind:q.code&3,h:q.h,arch:q.shape&15})))
    fronts.push({ start, end, dx, dz, plane, y, side, street: street.segment.id,
      measured:!!wall.bands,openings,recess:Math.abs(wall.recess??0),
      streetKey:streetKey(street.segment.name), first:left+(record?.first ?? 0),
      pitch:record?.pitch, bays:record?.n, commercial:record?.ground >= 2 })
  }
}

// The row is the shop interior on a shared atlas. Keep the actual OSM
// name. A nameless shop only gets a generic trade description.
const trades = new Map()
for (const [row, colours, awning, labels] of [
  [1,[0x692b28,0x243f35,0x2d353d],true,{restaurant:'Restaurant',bar:'Bar',cafe:'Café',fast_food:'Restauration'}],
  [2,[0x68351f,0x824832,0x633129],true,{bakery:'Boulangerie',tea:'Maison de thé',coffee:'Torréfaction'}],
  [3,[0x115e40,0x176555,0x204940],false,{pharmacy:'Pharmacie'}],
  [4,[0x312c31,0x4f3d44,0x24344a],false,{clothes:'Mode',shoes:'Chaussures',tailor:'Tailleur',fashion:'Mode',sports:'Sport',second_hand:'Friperie'}],
  [5,[0x234d32,0x244739,0x73452d],true,{greengrocer:'Primeur',supermarket:'Supermarché',convenience:'Épicerie',deli:'Épicerie fine',cheese:'Fromagerie',grocery:'Épicerie'}],
  [6,[0x1d3d60,0x2f4353,0x592c31],false,{bank:'Banque',travel_agency:'Voyages',estate_agent:'Immobilier'}],
  [7,[0x403839,0x293f4c,0x663431],false,{hairdresser:'Coiffure',beauty:'Institut',cosmetics:'Cosmétiques',barber:'Barbier'}],
  [8,[0x293d54,0x163b40,0x52293b],false,{optician:'Optique',hearing_aids:'Audition'}],
  [9,[0x495540,0x612920,0x384356],true,{books:'Librairie',newsagent:'Presse',stationery:'Papeterie'}],
  [10,[0x5e2636,0x313336,0x522f26],false,{wine:'Caviste',alcohol:'Cave'}],
  [11,[0x145276,0x3b5961,0x326479],false,{laundry:'Laverie',dry_cleaning:'Pressing'}],
  [12,[0x612e28,0x4c3a36,0x753b49],true,{pastry:'Pâtisserie',chocolate:'Chocolaterie',confectionery:'Confiserie'}],
  [13,[0x2d2726,0x2a363e,0x43252a],false,{jewelry:'Bijouterie',watches:'Horlogerie',gold_buyer:'Or',fashion_accessories:'Accessoires'}],
  [14,[0x282e37,0x2b405b,0x61311c],false,{mobile_phone:'Téléphonie',computer:'Informatique',electronics:'Électronique'}],
  [15,[0x234d32,0x244739,0x364043],true,{florist:'Fleuriste',garden_centre:'Jardinerie'}],
  [0,[0x722725,0x80362c,0x623142],true,{butcher:'Boucherie',tobacco:'Tabac',perfumery:'Parfumerie',gift:'Cadeaux'}]
]) for(const [type,label] of Object.entries(labels)) trades.set(type,{row,colours,awning,label})

// An OSM address often falls several metres behind the front door.
// Prefer a measured display window even where the cadence above is quite
// different, and reserve the actual porte cochere as an entrance.
export function shopBay(front,left,right,desired,target) {
  let best
  const windows=front.openings??[]
  for(const a of windows){
    if(a.kind!==2 || a.w<1.78 || Math.abs(a.u-desired)>5.8)continue
    const half=Math.min(target,a.w*.5+.055,right-a.u,a.u-left)
    if(half<1.065 || 2*half<a.w-.3 && a.w<2*target+.2)continue
    if(!best || Math.abs(a.u-desired)<Math.abs(best.u-desired))
      best={u:a.u,half,opening:a,aligned:true}
  }
  if(best)return best
  let spaces=[[left,right]]
  for(const door of windows){
    if(door.kind!==1 && !door.arch)continue
    const a=door.u-door.w*.5-.16,b=door.u+door.w*.5+.16
    spaces=spaces.flatMap(([l,r])=>b<=l||a>=r?[[l,r]]:[[l,a],[b,r]])
  }
  for(const [a,b] of spaces){
    const half=Math.min(target,(b-a)*.5)
    if(half<1.06)continue
    let u=clamp(desired,a+half,b-half),aligned=false
    if(front.pitch && front.bays && !front.measured){
      const bay=clamp(Math.round((u-front.first)/front.pitch),0,front.bays-1)
      const centre=front.first+bay*front.pitch
      if(centre>=a+half && centre<=b-half && Math.abs(centre-u)<.65){
        u=centre
        aligned=true
      }
    }
    const error=Math.abs(u-desired)+.34*(target-half)
    if(!best || error<best.error)best={u,half,aligned,error}
  }
  return best
}

// Buildings are indexed by their centroid, shops by their OSM point.
export function shopLocations(tile,includeCommerce=true) {
  const fronts = []
  const candidates = []
  for (let i = -1; i <= 1; i++) {
    for (let j = -1; j <= 1; j++) {
      const neighbour = terrain(tile.x0 + i * size, tile.z0 + j * size)
      if (neighbour?.fronts) fronts.push(...neighbour.fronts)
      // Include competing points across a tile seam in the same allocation.
      // Either shop can move up to 18 m, with 3.1 m of half frontage each.
      for (const point of neighbour?.points ?? []) {
        const [kind,X,Z] = point
        if (kind!=='shop' || Math.abs(X/10-tile.x0-size/2)>size/2+43 ||
            Math.abs(Z/10-tile.z0-size/2)>size/2+43) continue
        candidates.push({point,owner:neighbour.key})
      }
    }
  }
  candidates.sort((a,b)=>a.point[1]-b.point[1] || a.point[2]-b.point[2])
  const shops = []
  for (const {point:[,X,Z,name,type],owner} of candidates) {
    const [address,number,cuisine,flags=0,full] = profiles[X+','+Z+','+type] ?? []
    if (type==='vacant' || flags&1) continue
    const streetName=streetKey(address)
    const trade=trades.get(type)
    const text=full || name || trade?.label
    if (!text) continue
    const px = X / 10
    const pz = Z / 10
    // Duplicate point records occasionally describe the same shop entrance.
    if (number && name && shops.some(s=>s.text===text && s.number===number &&
      s.wall.streetKey===streetName && Math.hypot(s.x-px,s.z-pz)<10)) continue
    const street = nearest(px, pz, -1, 30, -1, undefined, q => !q.tunnel && !q.fast)
    if (!street) continue
    let best
    for (const wall of fronts) {
      const { dx, dz, plane, y, side, start, end } = wall
      const depth = pz * dx - px * dz - plane
      if (wall.landmark && Math.abs(depth)>7)continue
      if (Math.abs(depth) > 18 || depth * side > 3.5) continue
      const desired=px*dx+pz*dz
      // Two neighbouring businesses may share a long wall. Fit the next
      // one into the free bay before considering another street.
      let left=start+.1,right=end-.1
      for (const other of shops) if (other.wall===wall) {
        const centre=other.x*dx+other.z*dz
        if (desired>centre) left=Math.max(left,centre+other.half+.06)
        else right=Math.min(right,centre-other.half-.06)
      }
      const fit=shopBay(wall,left,right,desired,type==='supermarket'?3.1:2.1)
      if(!fit)continue
      const {half,u,opening,aligned}=fit
      const x = u * dx - plane * dz
      const z = u * dz + plane * dx
      const streetMatch=!!streetName && streetName===wall.streetKey
      const distance = Math.hypot(x-px,z-pz)
      const score = distance + (streetMatch ? -3 : wall.street === street.segment.id ? 0 : 4)
        - (wall.commercial ? .7 : 0) - (opening ? 1.65 : 0)
      if (distance > 18 || score > 18 || score >= (best?.score ?? Infinity)) continue
      if (shops.some(s => Math.hypot(s.x - x, s.z - z) < s.half + half)) continue
      const yaw = Math.atan2(dz * side, dx * side)
      const margin=(wall.recess??0)+.54
      if(inBuilding(x-dz*side*margin,z+dx*side*margin,y+1,.08,.5))continue
      // Check the entire projection at corners, including the awning.
      if(obstructs(volume(x-dz*side*.5,y+1.5,z+dx*side*.5,half*2,3.3,1,yaw),.055,-.13,3.7))continue
      if(Math.abs(walkHeight(x-dz*side*.66,z+dx*side*.66,y)-y)>.6)continue
      best = { x, z, y, yaw, half, text, type, trade, score, wall, owner, aligned, opening, streetMatch,
        named:!!(full || name),
        number:streetMatch?number:'', cuisine, terrace:!!(flags&2), noATM:!!(flags&4) }
    }
    if (best) {
      // An exact sign and trade match gives a public BAN house number, but
      // does not change any OSM allocation or turn an inner bay into a shop.
      if (includeCommerce && !number && !best.wall.landmark) {
        const link = checkedNumbers[X+','+Z+','+type]
        if (link && streetKey(link[0])===best.wall.streetKey &&
            Math.hypot(best.x-link[2]/10,best.z-link[3]/10)<7) {
          best.streetMatch=true
          best.number=link[1]
          best.numberSource='ban'
        }
      }
      shops.push(best)
    }
  }
  if(includeCommerce)appendCommerce(tile,fronts,shops,trades,shopBay)
  return shops.filter(s=>s.owner===tile.key)
}

export function storefront(shop, prop, board) {
  const { x, y, z, yaw, half, text } = shop
  const dx = Math.cos(yaw)
  const dz = Math.sin(yaw)
  const index = Math.abs(Math.round(x * 10 + z * 10)) % 5
  const frame = shop.trade?.colours[index%3] ?? [0x88392e, 0x26554c, 0x26374a, 0x965227, 0x53303b][index]
  const row=shop.trade?.row
  const heritage=[2,9,10,12,13].includes(row) || (row===1 && shop.type!=='fast_food' && index%2===0)
  const style=heritage?'heritage':row===1?'bistro':row===4||row===8?'modern':'plain'
  const ink=heritage?'#ffe2ac':'#fffae5'
  const color=['#'+frame.toString(16),ink,style,shop.cuisine,shop.number].join('|')
  const span = 2 * half
  function add(u, h, out, w, height, depth, tint, pitch = 0) {
    prop(x + dx * u - dz * out, y + h, z + dz * u + dx * out,
      w, height, depth, tint, yaw, 'box', pitch)
  }
  // The backing extends into the wall. Outward distances are normal to it.
  add(0, -0.61, 0.29, span, 1.24, 0.67, 0xb9a892)
  add(0, -0.71, 0.73, span, 1.14, 0.26, 0xcbb99c)
  // Keep the glazed arch, the fanlight and the jambs visible above the sign.
  if(!shop.opening?.arch || shop.opening.h<4.2)add(0, 1.4, 0.1, span, 3.25, 0.26, frame)
  add(0, 1.31, 0.25, span - 0.22, 2.12, 0.08, 0x284152)
  add(0, 1.95, 0.3, span - 0.24, 0.66, 0.03, 0x536d78)
  for (const u of [-half + 0.08, -0.46, 0.46, half - 0.08]) {
    add(u, 1.21, 0.33, 0.1, 2.47, 0.13, frame)
  }
  add(0, 0.16, 0.28, 0.84, 0.32, 0.12, 0x284152)
  add(0.33, 1.05, 0.36, 0.032, 0.48, 0.05, 0xd7b88b)
  add(0, 2.72, 0.19, span, 0.69, 0.4, frame)
  add(0, 3.1, 0.22, span, 0.08, 0.5, 0xcbb994)
  if (shop.terrace || (shop.trade?.awning ?? (index % 2 === 0))) {
    add(0, 2.36, 0.53, span, 0.07, 0.84, frame, 0.18)
    add(0, 2.24, 0.94, span, 0.13, 0.04, frame)
    const stripes = shop.terrace || index%2===1 ? Math.round(span / .48) : 0
    for (let i = 0; i < stripes; i++) {
      const u = (i + 0.5) * span / stripes - half
      add(u, 2.408, 0.53, 0.13, 0.016, 0.84, 0xf1dfbb, 0.18)
    }
    if(!stripes)add(0,2.205,.963,span,.025,.02,0xf1dfbb)
    if(shop.terrace)for(const dir of [-1,1]){
      add(dir*(half-.12),2.13,.63,.03,.035,.68,0x443935,-.28)
    }
  } else if(heritage) {
    // Paired sign lights on short projecting bronze arms.
    for (const dir of [-1,1]) {
      add(dir*half*.58,3.09,.55,.055,.05,.47,0x655235)
      add(dir*half*.58,3.025,.77,.3,.095,.15,0x463c2d)
      add(dir*half*.58,2.97,.77,.26,.02,.12,0xffedb5)
    }
  }
  // All projecting elements remain inside the metre of checked clearance.
  const bay = (half+.46)/2, space = half-.66
  if (shop.type==='pharmacy') {
    const u=-half+.25
    add(u,2.77,.62,.055,.06,.52,0x354849)
    for (const side of [-1,1]) {
      add(u+side*.035,2.52,.72,.036,.52,.17,0x42ee84)
      add(u+side*.035,2.52,.72,.037,.17,.52,0x42ee84)
    }
    for (const v of [-1,1])add(v*bay,.68,.34,space,.14,.025,0xe2eadc)
  } else if (shop.type==='bank' && !shop.noATM) {
    const w=Math.min(space,.76)
    add(-bay,1.04,.39,w,1.64,.18,0xc3c8c8)
    add(-bay,1.37,.49,w*.71,.33,.041,0x283743)
    add(-bay,.96,.53,w*.67,.09,.21,0x69767a)
    add(-bay,.77,.49,w*.53,.053,.04,0x252930)
  } else if (row===1) {
    add(bay,1.32,.37,.45,.72,.08,0xb0834d)
    add(bay,1.32,.415,.39,.66,.025,0x233d38)
    for(let i=0;i<5;i++)add(bay,1.53-i*.10,.43,i%2?.28:.19,.017,.01,0xd3cdb3)
    for(const dir of [-1,1])add(dir*bay,.48,.36,space,.45,.08,frame)
  } else if (row===2 || row===12 || row===13) {
    for(const dir of [-1,1]) {
      add(dir*bay,.61,.38,space,.08,.17,0xae7442)
      add(dir*bay,2.05,.35,space,.055,.05,0xd8b582)
    }
  } else if (shop.type==='florist'||shop.type==='greengrocer') {
    for(const dir of [-1,1]) {
      add(dir*bay,.37,.55,space,.34,.45,0x97633f)
      for(let i=-1;i<=1;i++)add(dir*bay+space*.3*i,.62,.55,space*.31,.18,.38,i===0?0xc88031:0x789550)
    }
  } else if (row===9 || row===10) {
    // Raised timber kick panels and small brass mouldings below the display.
    for (const dir of [-1,1]){
      add(dir*bay,.49,.35,space,.39,.08,frame)
      add(dir*bay,.69,.38,space,.025,.04,0xd4b777)
    }
  } else if(row===11 || row===14){
    for(const dir of [-1,1])add(dir*bay,1.08,.34,space,.075,.025,0xdce9ea)
  }
  board(text, color, x - dz * 0.405, y + 2.74, z + dx * 0.405, yaw, span - 0.1, 0.54)
}
