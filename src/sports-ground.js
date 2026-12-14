// Four pedestrian galleries over the service entrances of Gerland.
// The two eastern portals are closed in the terrain grid. Laser sections
// show both the lower lane (163.2–163.4 m) and the upper walk (168.8 m).
// Western returns already enter the lower lane, but retain steep wedges
// of the grassy bank on either side of the arch.
import { gerland, velodrome, straight } from './map/sports.js'

const c=Math.cos(gerland.yaw),s=Math.sin(gerland.yaw)
export const stadiumGate={inside:70.86,outside:82.48,centre:68.2,half:9.78,top:168.92,bottom:168.18}

// Measured sections through the banking at radii 27, 28, 30, 32, 34
// and 36 m. Negative stations are on the approach, positive stations
// on the 35 m outer arc. The line reaches full banking gradually.
const bank=[
  [-20,167.52,167.54,167.69,167.90,168.11,168.28],
  [-14,167.52,167.54,167.72,167.97,168.23,168.44],
  [ -9,167.51,167.52,167.78,168.12,168.46,168.66],
  [ -4,167.5,167.53,167.96,168.44,168.9,169.18],
  [  0,167.51,167.61,168.28,168.91,169.5,169.71],
  [  6,167.53,167.89,168.78,169.69,170.49,170.79],
  [ 12,167.55,168.02,169.16,170.29,171.13,171.91],
  [ 18,167.53,167.98,169.36,170.73,171.67,172.22],
  [ 27,167.49,167.66,169.28,170.96,172.08,172.69],
  [ 37,167.48,167.52,168.86,170.63,172.07,172.76],
  [ 46,167.49,167.51,168.53,170.35,171.97,172.73],
  [ 55,167.49,167.51,168.41,170.24,171.94,172.68],
]

export function trackHeight(x,z) {
  const u=Math.abs(x+.4),v=Math.abs(z-.95)-straight
  const station=v>0?35*Math.atan2(v,u):Math.max(-20,v)
  let i=1
  while(station>bank[i][0])i++
  const a=bank[i-1],b=bank[i],t=(station-a[0])/(b[0]-a[0])
  const radius=Math.min(36,Math.max(27,Math.hypot(u,Math.max(0,v))))
  const f=radius<28?radius-26:2+(radius-28)/2
  const j=Math.min(5,Math.floor(f)),d=f-j
  return (a[j]+d*(a[j+1]-a[j]))*(1-t)+(b[j]+d*(b[j+1]-b[j]))*t
}

function banking({x0,z0},h,stride,count) {
  const size=stride*count
  if(x0>1789||x0+size<1680||z0> -2619||z0+size< -2786)return
  const a=Math.cos(velodrome.yaw),b=Math.sin(velodrome.yaw)
  for(let j=0;j<=count;j++)for(let i=0;i<=count;i++) {
    const dx=x0+i*stride-velodrome.x,dz=z0+j*stride-velodrome.z
    const u=dx*a+dz*b,v=dz*a-dx*b
    const r=Math.hypot(u+.4,Math.max(0,Math.abs(v-.95)-straight))
    if(r<=24||r>=38.5)continue
    const k=j*(count+1)+i
    const blend=Math.min(1,(r-24)/2.8,(38.5-r)/2.55)
    h[k]+=blend*(trackHeight(u,v)-h[k])
  }
}

export function fitStadiumTerrain({x0,z0},h,stride,count) {
  banking({x0,z0},h,stride,count)
  const size=stride*count
  if(x0>12||z0>3900||x0+size< -230||z0+size<3662)return
  for(let j=0;j<=count;j++)for(let i=0;i<=count;i++){
    const dx=x0+i*stride-gerland.x,dz=z0+j*stride-gerland.z
    const east=dx*c+dz*s,u=Math.abs(east),v=dz*c-dx*s
    if(u<63||u>90)continue
    const gap=Math.abs(Math.abs(v)-stadiumGate.centre)
    if(gap>=13)continue
    const index=j*(count+1)+i
    // Keep the grassy banks beyond the four exterior stair landings.
    // The last two metres under each pier transition to the upper walk.
    const lane=(east<0?163.32:v<0?163.35:163.21)+.006*(u-76)
    const blend=Math.max(0,Math.min(1,(8.55-gap)/2.15,(u-63)/4,(90-u)/4))
    const landing=Math.max(0,Math.min(1,(u-70)/4,(84-u)/3,(13-gap)/2,(gap-6.4)/2))
    const upper=h[index]+landing*Math.max(0,168.78-h[index])
    h[index]=upper+blend*(lane-upper)
  }
}

export function stadiumSurface(x,z,h,level) {
  if(x< -220||x>3||z<3671||z>3892||!(level>166.88))return h
  const dx=x-gerland.x,dz=z-gerland.z
  const u=Math.abs(dx*c+dz*s),v=Math.abs(dz*c-dx*s)
  const {inside,outside,centre,half,top}=stadiumGate
  return u>=inside&&u<=outside&&Math.abs(v-centre)<=half?Math.max(h,top):h
}
