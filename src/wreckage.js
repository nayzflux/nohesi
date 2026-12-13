import { clamp, playerHalfLength, playerHalfWidth, trafficHalfLength, trafficHalfWidth } from './physics.js'
import { groundAt } from './ground.js'
import { inBuilding } from './placement.js'

// One bounded set shared by drawing, drivers and player contacts. Broken IDs
// survive eviction (the original fixture must not reappear). Damage maps and
// their events are snapshots, so cached poses can also be reused on rewind.
export const wreckageLimit = 48
const lists = new WeakMap(), poses = new WeakMap()
const empty = []

function settle(hit) {
  const {x,y,z,tree,kind,vx,vz} = hit
  const guard = kind === 'guard'
  const speed = Math.hypot(vx,vz)
  let yaw = Math.atan2(vx,-vz)
  const radius = tree ? tree.thick*.5 : guard ? .17 : .1
  const length = tree ? tree.h*.65 : guard ? hit.len ?? 3.2 : kind==='street_lamp' ? 6.4 : 3.36
  const duration = guard ? .8 : .56+Math.sqrt(length)*.135
  let ax=x, az=z, ay=y+Math.max(radius,.14)
  if (guard) {
    // A rail is already nearly horizontal. Slide the whole panel obliquely
    // and twist it around the torn post, keeping its actual section length.
    const slide = clamp(speed*.062,.4,3.8)
    ax += Math.sin(yaw)*slide
    az -= Math.cos(yaw)*slide
    yaw = hit.yaw + .38*Math.sin(yaw-hit.yaw)
    ax -= Math.sin(yaw)*length*.5
    az += Math.cos(yaw)*length*.5
  }
  let dx=Math.sin(yaw), dz=-Math.cos(yaw)
  const support = (x,z) => groundAt(x,z,y,1.6,1.8).y
  const anchored = Math.abs(support(x,z)-y)<1.1
  // Stay on the same deck. At a wall or parapet, a falling post can glance
  // sideways. A panel leaving the deck drops clear rather than floating.
  if (anchored) {
    let clear=false
    for (const turn of guard ? [0] : [0,.45,-.45,.95,-.95,1.5,-1.5]) {
      dx=Math.sin(yaw+turn)
      dz=-Math.cos(yaw+turn)
      clear=true
      for (let k=0;k<=4;k++) {
        const px=ax+dx*length*k/4, pz=az+dz*length*k/4
        const base=support(px,pz)
        if (Math.abs(base-y)>1.8 || inBuilding(px,pz,base,radius,.55)) {
          clear=false
          break
        }
      }
      if (clear) break
    }
    if (!clear) return null
    if (guard) ay=support(ax,az)+radius
  }
  const end = anchored ? support(ax+dx*length,az+dz*length) : y
  const tip = tree ? Math.max(radius,tree.diameter*.20) : .17
  const rise=clamp(end+tip-ay,-length*.5,length*.5)
  const span=Math.sqrt(length*length-rise*rise)
  return {hit,ax,ay,az,dx,dz,rise,span,length,radius,duration,
    ready:hit.time+duration, tilt:Math.atan2(span,rise)}
}

export function wreckage(broken) {
  if (!broken?.size) return empty
  const cached=lists.get(broken)
  if (cached?.size===broken.size) return cached.items
  const hits=[]
  for (const hit of broken.values()) {
    if (hit.tree || hit.kind==='street_lamp' || hit.kind==='traffic_signals' || hit.kind==='guard') hits.push(hit)
  }
  // Server acknowledgements and local hits may arrive in different orders.
  hits.sort((a,b)=>b.time-a.time || (a.id<b.id?-1:a.id>b.id?1:0))
  const items=[]
  for (const hit of hits.slice(0,wreckageLimit)) {
    if (!poses.has(hit)) poses.set(hit,settle(hit))
    const pose=poses.get(hit)
    if (pose) items.push(pose)
  }
  lists.set(broken,{size:broken.size,items})
  return items
}

// Clip the actual inclined shaft to the lane's width and height before
// projecting onto the travel axis. A diagonal pole can span two lanes but
// its near tip in the other lane must not trigger early braking here.
function gap(piece,p,s,c,direction,range,width,length) {
  const x=piece.ax-p.x, z=piece.az-p.z
  const {dx,dz,span,radius}=piece
  if (Math.abs(x)>range+span+3 || Math.abs(z)>range+span+3) return Infinity
  const along=x*s-z*c, advance=(dx*s-dz*c)*span
  let lo=0, hi=1
  function clip(start,delta,min,max) {
    if (Math.abs(delta)<1e-8) return start>=min && start<=max
    const a=(min-start)/delta, b=(max-start)/delta
    lo=Math.max(lo,Math.min(a,b))
    hi=Math.min(hi,Math.max(a,b))
    return lo<=hi
  }
  width+=radius
  const grade=p.grade??0
  if (!clip(x*c+z*s,(dx*c+dz*s)*span,-width,width) ||
      !clip(piece.ay-p.y-grade*along,piece.rise-grade*advance,.05-radius,1.15+radius)) return Infinity
  const a=direction*(along+advance*lo), b=direction*(along+advance*hi)
  const near=Math.min(a,b)-radius
  if (near>range || Math.max(a,b)+radius < -length) return Infinity
  return near-length
}

export function obstacleGap(game,p,direction,range) {
  const parts=wreckage(game.broken)
  if (!parts.length) return Infinity
  const s=Math.sin(p.yaw), c=Math.cos(p.yaw)
  let nearest=Infinity
  for (const piece of parts) {
    if (game.elapsed<piece.ready) continue
    nearest=Math.min(nearest,gap(piece,p,s,c,direction,range,trafficHalfWidth+.2,trafficHalfLength))
  }
  return nearest
}

// A loose obstacle jars the chassis as the wheels cross it. Do not pin
// the player to a low pole, or charge the same impact on every substep.
// The contact list is replaced, never mutated, so flashbacks stay valid.
export function hitWreckage(game,vx,vz,strike) {
  const parts=wreckage(game.broken)
  if (!parts.length && !game.onWreckage) return
  const {car}=game, s=Math.sin(car.yaw), c=Math.cos(car.yaw)
  const speed=Math.hypot(vx,vz)
  let touching
  for (const piece of parts) {
    if (game.elapsed<piece.ready) continue
    const distance=gap(piece,car,s,c,1,playerHalfLength,playerHalfWidth,playerHalfLength)
    if (distance===Infinity) continue
    const {hit}=piece
    touching??=[]
    touching.push(hit.id)
    if (speed<.4 || game.onWreckage?.includes(hit.id)) continue
    const mass=hit.tree ? 120+700*hit.tree.thick : hit.kind==='guard' ? 125 : hit.kind==='street_lamp' ? 98 : 58
    const arm=clamp(distance+playerHalfLength,-playerHalfLength,playerHalfLength)
    strike(-vx/speed,-vz/speed,arm,0,mass/(1450+mass))
  }
  game.onWreckage=touching
}
