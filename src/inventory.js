import { unzlibSync, strFromU8 } from 'fflate'
import tiles from './map/inventory.js'
import stations from './map/inventory-velov.js'
import { addStations } from './inventory-velov.js'

// Decimetre IDs are stable through furniture placement and flashback. Slot
// 7 carries the survey details, independent of OSM tags and the PCRS poles.
const kinds = {30:'drinking_water',31:'public_wc',32:'glass_bank',33:'recycling_bank',34:'rubbish_bank',35:'compost_bin'}
const type = code => code<20 ? 'bench' : code<30 ? 'waste_basket' : kinds[code]
const defaults = {
  21:[.46,1.08,.46], 22:[.49,1.03,.49], 23:[.46,1.08,1.02], 24:[.49,1.03,1.04], 25:[.54,1.03,.54],
  30:[.6,1.17,.85], 31:[1.65,2.52,2.62], 32:[1.45,1.7,1.54], 33:[.89,1.18,.98],
  34:[.89,1.18,.98], 35:[.77,1.19,.88]
}

// Only plan dimensions are surveyed. Heights, mass and break thresholds are
// gameplay estimates. The same oriented dimensions drive placement, collision
// and rendering, including backless benches and twin bins.
function definition([X,Z,code,width,depth,angle,level,dx,dz]) {
  const seat=code<20, double=code===23||code===24
  let [w,h,d]=seat ? [.55,code>10?.48:.89,1.78] : defaults[code]
  if(width && code!==30) {
    w=width/100
    d=depth/100
    if(double)d=Math.max(d,w*1.7)
    if(code===32 && d<1.10)h=1.18
  }
  const profile=[w,h,d]
  if(width)profile.push(X/10+dx/100,Z/10+dz/100)
  const stone=seat&&(code%10===2||code%10===4)
  const shape=seat ? [w*.48,d*.5,h,stone?10:3.5,stone?230:72]
    : code<30 ? [w*.49,d*.49,h,1.3,double?36:18]
    : code===30 ? [.16,.16,h,Infinity] : [w*.5,d*.5,h,Infinity]
  return {code,profile,shape,axis:angle>=0?angle*Math.PI/180:undefined,level:level/10||undefined}
}

function decode(encoded) {
  return JSON.parse(strFromU8(unzlibSync(Uint8Array.from(atob(encoded),c=>c.charCodeAt(0)))))
}

// Remote damage events carry only the stable ID. Looking it up on impact
// also works when the tile itself has already left the scenery cache.
export function inventoryVariant(hit) {
  if(!tiles[hit.key] || (hit.kind!=='bench' && hit.kind!=='waste_basket'))return
  for(const [x,z,id] of decode(tiles[hit.key])) {
    if(id>0 && hit.id===type(id)+':'+x+','+z)return id
  }
}

export function inventoryPoints(key,points) {
  if(!tiles[key]&&!stations[key])return points
  const rows=tiles[key]?decode(tiles[key]):[]
  const changes=new Map()
  // A more accurate municipal bin may be on the other side of a tile
  // boundary. Remove the older OSM marker in its original tile.
  for(const [x,z,id] of rows)if(id<0)changes.set(type(-id)+':'+x+','+z,null)
  for(const row of rows)if(row[2]>0)changes.set(type(row[2])+':'+row[0]+','+row[1],row)
  const result=[]
  for(const point of points) {
    const [kind,x,z]=point
    if(kind!=='bench'&&kind!=='waste_basket'&&kind!=='drinking_water') {
      result.push(point)
      continue
    }
    const key=kind+':'+x+','+z
    const row=changes.get(key)
    if(row===undefined)result.push(point)
    else if(row) {
      const updated=point.slice()
      updated[7]=definition(row)
      result.push(updated)
      changes.set(key,null)
    }
  }
  for(const row of changes.values())if(row) {
    const [x,z,id]=row
    const point=[type(id),x,z,'']
    point[7]=definition(row)
    result.push(point)
  }
  if(stations[key])addStations(result,stations[key])
  return result
}

export const inventoryProfile = point => point?.[7]?.profile
export const inventoryShape = point => point?.[7]?.shape

export function inventoryYaw(point,yaw,side) {
  // A measured long edge is undirected. Keep the front on the side of
  // the path, or towards the nearest road when the footpath is missing.
  const facing=side<0 ? yaw+Math.PI : yaw
  const axis=point[7].axis
  if(point[7].station)return axis
  if(axis===undefined)return facing
  return Math.cos(axis-facing)<0 ? axis+Math.PI : axis
}

export function inventoryFits(point,x,y,z,yaw,walkHeight,inBuilding) {
  const {profile,level}=point[7]
  const [w,h,d,px=point[1]/10,pz=point[2]/10]=profile
  // Do not jump a level or transport furniture from a road centreline
  // into a distant garden. A long rigid kiosk must sit on all four feet.
  if((x-px)**2+(z-pz)**2>3.25**2 || level!==undefined&&Math.abs(level-y)>2.35)return false
  if(Math.max(w,d)<.7)return true
  const c=Math.cos(yaw),s=Math.sin(yaw)
  for(const u of [-w*.43,w*.43])for(const v of [-d*.44,d*.44]) {
    const a=x+c*u+s*v,b=z+s*u-c*v
    if(Math.abs(walkHeight(a,b,y)-y)>.17 || inBuilding(a,b,y,.08,h))return false
  }
  return true
}

const dark=0x333b40, iron=0x545c60, zinc=0x98a2a3, paper=0xedece3

function seat(k,w,h,d,code) {
  const material=code%10, back=code<10
  const slab=material===2 || material===4
  const stone=material===4?0xc1ac8e:0xa7a49a
  const surface=material===3?0x566367:0x995d37
  for(const v of [-.38*d,.38*d]) {
    if(slab || material===5)k.add(0,.176,v,w*.74,.432,.145,stone)
    else {
      for(const u of [-.33*w,.33*w])k.add(u,.17,v,.045,.5,.056,dark)
      k.add(0,.399,v,w*.88,.045,.063,dark)
    }
    if(!back)continue
    k.add(.39*w,.635,v,.047,.51,.055,dark)
    if(!slab) {
      k.add(-.3*w,.55,v,.032,.17,.041,iron)
      k.add(0,.64,v,.74*w,.038,.045,iron)
    }
  }
  if(slab) {
    k.add(0,.408,0,w,.134,d,stone)
    if(back)k.add(.36*w,.672,0,.2*w,h-.475,d,stone)
    return
  }
  for(const u of [-.36,-.12,.12,.36])k.add(w*u,.449,0,w*.216,.054,d,surface)
  if(back)for(const y of [.57,.697,.821])k.add(.31*w,y,0,.049,.107,d,surface)
}

function basket(k,w,h,d,code) {
  const bag=code===21||code===23, double=code===23||code===24
  const rim=bag?0x425743:code===25?0x435f5b:0x494e51
  const span=double?d*.47:d
  for(const v of double?[-d*.258,d*.258]:[0]) {
    if(bag) {
      k.add(.39*w,.475,v,.045,1.05,.05,dark)
      k.add(-.06*w,.602,v,.8*w,.62,span*.82,0x88aa80,'taper',0,Math.PI)
      k.add(-.06*w,.918,v,.86*w,.055,span*.9,dark,'drum')
      k.add(-.06*w,.995,v,.88*w,.145,span*.91,rim,'dome')
    } else {
      k.add(0,.074,v,.73*w,.248,span*.73,dark,'drum')
      k.add(0,.495,v,.91*w,.75,span*.91,rim,code===25?'taper':'drum',0,code===25?Math.PI:0)
      k.add(0,.85,v,w,.058,span,zinc,'drum')
      k.add(0,.882,v,.78*w,.014,span*.78,0x1e2728,'drum')
      k.add(.38*w,.908,v,.044,.19,.09,dark)
      k.add(0,h-.049,v,w,.094,span,rim,'dome')
      k.add(-.456*w,.588,v,.018,.118,span*.3,0x96a6a0)
    }
  }
}

function collection(k,w,h,d,code) {
  const glass=code===32, compost=code===35
  const band=glass?0x4ca060:code===33?0xdbaa32:compost?0x9d5434:iron
  const body=glass?0x36785d:compost?0x745e50:0x929d9e
  const round=glass && h>1.3
  const form=round?'drum':'box'
  k.add(0,.034,0,w,.18,d,dark,form)
  k.add(0,.43*h,0,w*.924,.73*h,d*.954,body,form)
  if(round) {
    k.add(0,.78*h,0,w*.915,.36*h,d*.96,body,'dome')
    k.add(0,.69*h,0,w,.067,d,band,'drum')
    k.add(0,h*.956,0,.16,.13,.16,zinc,'drum')
  } else {
    k.add(0,.866*h,0,w*.945,.22*h,d*.993,band)
    k.add(0,.98*h,0,w,.04*h,d,dark)
  }
  for(const u of [-1,1]) {
    if(glass) {
      k.add(u*w*.462,h*.79,0,.292,w*.057,.292,0x91bf66,'drum',0,Math.PI/2)
      k.add(u*w*.475,h*.79,0,.206,w*.043,.206,0x152824,'drum',0,Math.PI/2)
    } else {
      k.add(u*w*.473,h*.86,0,.024,.13,d*.58,dark)
      k.add(u*w*.482,h*.91,0,.024,.02,d*.51,zinc)
    }
    k.add(u*w*.466,h*.53,0,.018,h*.218,d*.235,paper)
    k.add(u*w*.48,h*.587,0,.011,h*.064,d*.211,band)
    if(glass) {
      k.add(u*w*.481,h*.477,0,.011,h*.063,.054,body)
      k.add(u*w*.481,h*.522,0,.011,h*.032,.024,body)
    } else {
      for(const row of [.474,.506,.538]) k.add(u*w*.481,h*row,0,.011,.011,d*.157,iron)
    }
  }
  if(compost) {
    for(const v of [-1,1])k.add(-w*.466,.466*h,v*d*.432,.034,.735*h,.048,dark)
    k.add(-w*.46,.15,0,.055,.045,d*.43,zinc)
  }
}

function sanisette(k,w,h,d) {
  const shell=0xb9c2c1
  k.add(0,.035,0,w,.21,d,iron)
  k.add(0,h*.49,0,w*.855,h*.9,d*.96,shell)
  k.add(0,h*.936,0,w*.976,.137,d*.977,0x316363)
  k.add(0,h*.979,0,w,.078,d,zinc)
  for(const v of [-1,1]) {
    k.add(0,h*.49,v*d*.456,w*.88,h*.90,.091,iron)
    k.add(-.435*w,h*.5,v*d*.432,.045,h*.887,.038,0x7d8988)
  }
  k.add(-w*.436,1.135,.24,.062,2.08,d*.49,dark)
  k.add(-w*.46,1.13,.24,.03,2.01,d*.468,0xd9ddda)
  k.add(-w*.447,1.03,-.659,.075,.379,.223,iron)
  k.add(-w*.475,1.114,-.659,.028,.068,.131,0x62ad73)
  k.add(-w*.473,1.813,.24,.019,.324,.402,0x2d515f)
  for(const v of [.166,.314]) {
    k.add(-w*.483,1.891,v,.026,.047,.047,paper,'dome')
    k.add(-w*.483,1.814,v,.022,.087,.059,paper)
    for(const j of [-1,1])k.add(-w*.483,1.744,v+j*.018,.022,.077,.016,paper)
  }
  for(let i=0;i<5;i++)k.add(-w*.43,1.90+i*.048,-d*.265,.024,.021,d*.195,iron)
}

export function drawInventory(k,point) {
  const item=point?.[7]
  if(!item?.profile || item.station || item.code===30)return false
  const [w,h,d]=item.profile
  if(item.code<20)seat(k,w,h,d,item.code)
  else if(item.code<30)basket(k,w,h,d,item.code)
  else if(item.code===31)sanisette(k,w,h,d)
  else collection(k,w,h,d,item.code)
  return true
}

// Model review uses the same dimensions and variants as the streamed tiles.
export function inventoryStrip(at) {
  let x=0
  for(const code of [1,14,3,21,23,22,25,32,33,34,35,31]) {
    const item=definition([0,0,code])
    const d=item.profile[2]
    const point=[]
    point[7]=item
    drawInventory(at(x+d/2),point)
    x+=d+.42
  }
  return x
}
