import stores from './map/commerce.js'
import { walkHeight } from './terrain.js'
import { inBuilding } from './placement.js'
import { obstructs, volume } from './clearance.js'

const key = name => name.toLowerCase().normalize('NFD')
  .replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]/g,'')

// The numbered entrance is a reference point, not the centre of a shop.
// Recheck the selected display against the live building and prior OSM shops.
export function merchantBay([px,pz,street,number,type,text,zone], fronts, shops, shopBay) {
  const streetKey = key(street)
  let best
  for (const wall of fronts) {
    if (wall.landmark || wall.streetKey !== streetKey) continue
    const { dx,dz,plane,side,start,end,y } = wall
    const depth = (pz*dx-px*dz-plane)*side
    const desired = px*dx+pz*dz
    if (depth < -4 || depth > 3 || desired < start-1 || desired > end+1) continue
    const fit = shopBay(wall,start+.1,end-.1,desired,type==='supermarket' ? 3.1 : 2.1)
    if (!fit) continue
    const {half,u,opening,aligned} = fit
    // Neither zoning alone nor a measured residential window constitutes
    // evidence of a shop. Never draw across the adjacent door or window.
    if (!opening && (wall.measured || !zone || !wall.commercial)) continue
    if (wall.openings?.some(a=>a!==opening && Math.abs(a.u-u)<a.w/2+half+.025)) continue
    const x = u*dx-plane*dz, z = u*dz+plane*dx
    const distance = Math.hypot(x-px,z-pz)
    if (distance > (opening ? 6 : 3.5)) continue
    const score = distance - (opening ? 1.65 : 0)
    if (best && best.score <= score) continue
    if (shops.some(s=>Math.hypot(s.x-x,s.z-z)<s.half+half+.1)) continue
    const yaw = Math.atan2(dz*side,dx*side)
    const margin = (wall.recess??0)+.54
    if (inBuilding(x-dz*side*margin,z+dx*side*margin,y+1,.08,.5)) continue
    if (obstructs(volume(x-dz*side*.5,y+1.5,z+dx*side*.5,half*2,3.3,1,yaw),.055,-.13,3.7)) continue
    if (Math.abs(walkHeight(x-dz*side*.66,z+dx*side*.66,y)-y)>.6) continue
    best = {x,z,y,yaw,half,text,type,score,wall,aligned,opening,streetMatch:true,number,source:'sirene'}
  }
  return best
}

export function appendCommerce(tile,fronts,shops,trades,shopBay) {
  for (const row of stores[tile.key] ?? []) {
    const fit = merchantBay(row,fronts,shops,shopBay)
    // If a wall disappears across a seam, do not transfer the shop to
    // another house on that block. Wait for the approved bay.
    if (!fit || Math.hypot(fit.x-row[7],fit.z-row[8])>.05) continue
    shops.push({...fit,owner:tile.key,trade:trades.get(fit.type)})
  }
}
