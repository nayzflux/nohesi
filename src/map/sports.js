// OSM, Grand Lyon 2023 orthophoto and LiDAR. See scripts/geo/sports.py.
// Local x,z in metres. Anchor the playing surfaces and structural members
// to the same centreline even where the venue straddles several tiles.
const site=(x,z,deg)=>({x,z,yaw:deg*Math.PI/180})
export const gerland=site(-109,3781,27.8)
export const astroballe=site(5734,-955,-33.63)
export const velodrome=site(1734.9,-2702,15.58)
export const straight=39.5
export const lapRadius=(333.33-4*straight)/(2*Math.PI)

// Stable footprint hashes of the stock models, not their array positions.
// Keep the storage halls, service buildings, sports palace and track next door.
export const retired={
  '-985':[8864175,1383533,8582590,1349783,6334868,9288914,12766419],
  '-984':[16645942,1777245,6102575],
  22995:[4021415],
  22996:[11726618,11494356,13246791],
}

// Gerland's central pitch lies below the entrance concourse. Its drainage
// camber comes from the actual ground. Do not put an elevated plane over it.
function rugby(ctx) {
  ctx.fillStyle='#938e85'
  ctx.beginPath()
  ctx.roundRect(-75,-152,150,304,74)
  ctx.fill()
  ctx.fillStyle='#696b68'
  ctx.fillRect(-45,-76,90,152)
  ctx.translate(.1,.6)
  ctx.fillStyle='#528346'
  ctx.fillRect(-39.6,-67.5,79.2,135)
  ctx.fillStyle='#598b4b'
  for(let i=0;i<8;i++)ctx.fillRect(-39.6,-67.5+i*16.875,79.2,8.438)
  ctx.strokeStyle='#fffee8'
  ctx.lineWidth=.25
  ctx.strokeRect(-34.2,-60,68.4,120)
  ctx.beginPath()
  for(const z of [-50,-28,0,28,50]) {
    ctx.moveTo(-34.2,z)
    ctx.lineTo(34.2,z)
  }
  ctx.stroke()
  ctx.setLineDash([5,5])
  ctx.beginPath()
  for(const z of [-45,-10,10,45]) {
    ctx.moveTo(-32.5,z)
    ctx.lineTo(32.5,z)
  }
  for(const x of [-29.2,-19.2,19.2,29.2]) {
    ctx.moveTo(x,-47.5)
    ctx.lineTo(x,47.5)
  }
  ctx.stroke()
}

function cycling(ctx) {
  ctx.translate(-.4,.95)
  // 333.33 m measured on the black line. The grass apron follows the
  // banking sampled in the game height field, including the two bends.
  const ring=(radius,colour,length=straight)=>{
    ctx.fillStyle=colour
    ctx.beginPath()
    ctx.roundRect(-radius,-radius-length,radius*2,2*(radius+length),radius)
    ctx.fill()
  }
  ring(36.15,'#625f5a')
  ring(35.55,'#dec4a3')
  ring(30.8,'#5089a5')
  ring(30.5,'#dec4a3')
  ring(28.8,'#b9554b')
  ring(28.53,'#dec4a3')
  ring(lapRadius+.13,'#514b43')
  ring(lapRadius-.13,'#dec4a3')
  ring(27.65,'#efebdf')
  ring(27.4,'#acc4ca')
  ring(26.55,'#819657')
  ring(22.65,'#aaa79e',27)
  for(const x of [-35.55,26.6]) {
    ctx.fillStyle='#ede8db'
    ctx.fillRect(x,20.2,8.95,.94)
    ctx.fillRect(x,-15.4,8.95,.35)
    ctx.fillStyle='#575555'
    ctx.fillRect(x,20.5,8.95,.26)
  }
  ctx.lineWidth=.24
  ctx.strokeStyle='#edeadd'
  ctx.fillStyle='#718a6a'
  ctx.fillRect(-15,9.5,30,26)
  for(const x of [-7.5,7.5]){
    ctx.strokeRect(x-7,10,14,25)
    ctx.beginPath()
    ctx.arc(x,22.5,1.8,0,Math.PI*2)
    ctx.moveTo(x-7,22.5)
    ctx.lineTo(x+7,22.5)
    ctx.stroke()
    for(const z of [10,30])ctx.strokeRect(x-2,z,4,5)
  }
  ctx.strokeRect(-13,-31,26,38.5)
  ctx.beginPath()
  ctx.moveTo(-13,-11.75)
  ctx.lineTo(13,-11.75)
  ctx.moveTo(-6,7.5)
  ctx.arc(0,7.5,6,Math.PI,0)
  ctx.moveTo(6,-31)
  ctx.arc(0,-31,6,0,Math.PI)
  ctx.stroke()
}

function surface(x,z,w) {
  if(x<=-6&&x+w>=-213&&z<=3927&&z+w>=3635)return gerland
  if(x<=1785&&x+w>=1684&&z<=-2625&&z+w>=-2779)return velodrome
}

export function sportsResolution(x,z,span) {
  return surface(x,z,span)?1024:0
}

export function paintSports(ctx,x,z,span) {
  const stadium=surface(x,z,span)
  if(!stadium)return
  ctx.save()
  ctx.translate(stadium.x,stadium.z)
  ctx.rotate(stadium.yaw)
  if(stadium===gerland)rugby(ctx)
  else cycling(ctx)
  ctx.restore()
}

// Preserve point ordering outside the velodrome. Inside, two light masts
// are included in the surveyed building and a grove was seeded over the
// infield, external terraces and banking from an enclosing park polygon.
export function sportsPoints(key,points) {
  if(key!==6988&&key!==6989)return points
  const {yaw,x,z}=velodrome,c=Math.cos(yaw),s=Math.sin(yaw)
  return points.filter(([kind,X,Z])=>{
    if(kind!=='wood'&&kind!=='street_lamp')return true
    const u=(X/10-x)*c+(Z/10-z)*s+.4,v=(Z/10-z)*c-(X/10-x)*s-.95
    if(kind==='street_lamp')return Math.abs(u)>3||Math.abs(Math.abs(v)-33)>2
    return (Math.abs(v)>31||Math.abs(u)>50.5)&&Math.hypot(u,Math.max(0,Math.abs(v)-39.5))>40.5
  })
}
