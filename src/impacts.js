import { playerHalfWidth, playerHalfLength, clamp } from './physics.js'
import { terrain } from './terrain.js'
import { size } from './lyon.js'
import { fixtures } from './placement.js'
import { treeProfile } from './tree.js'
import { inventoryShape } from './inventory.js'

// Half extents at bumper height, top, normal speed required to break
// the fixture (m/s), effective mass (kg). A sign stands on a narrow post.
const shapes = {
  fire_hydrant: [.20,.2,.96,8,90],
  sign: [.05,.05,2.7,2.8,24], stop: [.05,.05,2.8,2.8,24], give_way: [.05,.05,2.8,2.8,24],
  traffic_signals: [.1,.1,3.8,6,120], street_lamp: [.12,.12,6,9,175],
  waste_basket: [.24,.24,1,1.3,18], bollard: [.085,.085,1,4,50],
  bench: [.25,.89,.92,3.5,72], bicycle_parking: [.39,.69,1,5,85],
  subway_entrance: [.08,.08,3,6,80], drinking_water: [.16,.16,1.2,Infinity],
  bus_stop: [.67,1.625,2.5,Infinity], tram_stop: [.09,.36,3,6,75]
}
const stopPost = [.07,.07,2.9,3,24]
const trees = [.18,.18,4]

// Separating axes of the two rectangles in plan. Use the actual seat yaw,
// not the generous, circular space reserved around it during placement.
export function fixtureContact(car, fixture) {
  const {kind,x,y,z,yaw,platform} = fixture
  const tree = kind==='tree' || kind==='wood'
  let shape = tree ? trees : inventoryShape(fixture.point) ??
    (fixture.compact && kind!=='tram_stop' ? stopPost : shapes[kind])
  let dx=car.x-x, dz=car.z-z
  if(platform) {
    // Intersect each ramp at bumper height. The low end is flush with
    // the pavement, and the two approaches can have different slopes.
    const {width,length,ramp,tips,ends,island}=platform
    const height=car.y+.11-y
    if(height<=0) {
      const end=length/2-ramp
      // Sample the side struck by the bumper on a cambered approach.
      const u=clamp(2*(dx*Math.cos(yaw)+dz*Math.sin(yaw))/width,-1,1)
      const drop=i=>ends ? tips[i]+Math.abs(u)*(ends[i][u<0?0:1]-tips[i]) : tips[i]
      const a=end+ramp*Math.min(1,height/drop(0))
      const b=end+ramp*Math.min(1,height/drop(1))
      dx-=Math.sin(yaw)*(b-a)/2
      dz+=Math.cos(yaw)*(b-a)/2
      shape=[width/2,(a+b)/2,0,Infinity]
    } else {
      // On an island the supports run along the centre, clear of both edges.
      const back=island?.2:width>2?.28:.15
      const offset=island?0:width/2-back
      dx-=Math.cos(yaw)*offset
      dz-=Math.sin(yaw)*offset
      shape=[back,3.14,2.72,Infinity]
    }
  } else if(dx*dx+dz*dz>16)return
  if (!shape || car.y+1.1<y || car.y+.11>y+shape[2]) return
  const profile=tree ? treeProfile(fixture.point??['tree',0,0]) : null
  const across = tree ? profile.thick*.5 : shape[0]
  const along = tree ? across : shape[1]
  const c=Math.cos(car.yaw), s=Math.sin(car.yaw)
  const u=Math.cos(yaw), v=Math.sin(yaw)
  let depth=Infinity, nx, nz
  function test(a,b) {
    const gap=dx*a+dz*b
    const d=playerHalfWidth*Math.abs(a*c+b*s)+playerHalfLength*Math.abs(a*s-b*c)
      +across*Math.abs(a*u+b*v)+along*Math.abs(a*v-b*u)-Math.abs(gap)
    if(d<=0)return false
    if(d<depth){
      depth=d
      nx=gap<0?-a:a
      nz=gap<0?-b:b
    }
    return true
  }
  if(!test(c,s)||!test(s,-c)||!test(u,v)||!test(v,-u))return
  // Arcade tuning. A grazing blow only transfers its normal velocity.
  const limit=tree ? clamp(7+30*profile.thick,12,30) : shape[3]
  const mass=tree ? 130+800*profile.thick : shape[4]
  return {nx,nz,depth,arm:clamp(dz*c-dx*s,-playerHalfLength,playerHalfLength),limit,mass,tree:profile}
}

// A 120 Hz physics step advances by less than a metre even on the motorway.
// Check the complete car footprint, including moved points from adjacent
// tiles. The copy on impact lets every flashback keep its original map.
export function hitFurniture(game, vx, vz, strike) {
  const {car} = game
  let worst=0, side=1
  // A 38 m platform may be shifted 6 m along the track from its map point.
  for(let i=Math.floor((car.x-31)/size);i<=Math.floor((car.x+31)/size);i++)
    for(let j=Math.floor((car.z-31)/size);j<=Math.floor((car.z+31)/size);j++) {
      const tile=terrain(i*size,j*size)
      if(!tile)continue
      for(const fixture of fixtures(tile)) {
        const {id,x,z}=fixture
        const reach=fixture.platform ? fixture.platform.length/2+3 : 4
        if(Math.abs(x-car.x)>reach || Math.abs(z-car.z)>reach || game.broken.has(id))continue
        const hit=fixtureContact(car,fixture)
        if(!hit)continue
        const {nx,nz,depth,arm,limit,mass}=hit
        const closing=-(vx*nx+vz*nz)
        if(closing<limit) {
          car.x+=nx*depth
          car.z+=nz*depth
          strike(nx,nz,arm,.09)
          continue
        }
        const {key,kind,y,yaw}=fixture
        const event={id,key,kind,x,y,z,yaw,vx,vz,time:game.elapsed,tree:hit.tree}
        game.broken=new Map(game.broken).set(id,event)
        const loss=closing*mass/(1450+mass)
        strike(nx,nz,arm,0,loss/closing)
        const severity=Math.max(.8,loss+.09*closing)
        if(severity>worst){
          worst=severity
          side=(car.x-x)*Math.cos(car.yaw)+(car.z-z)*Math.sin(car.yaw)>0?-1:1
        }
      }
    }
  return {worst,side}
}
