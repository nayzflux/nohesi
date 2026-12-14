import { datum, west, east } from './map/rhone-pool-ground.js'

const c=Math.cos(datum.bearing),s=Math.sin(datum.bearing)
export const poolUV=(x,z)=>[c*(x-datum.x)+s*(z-datum.z),c*(z-datum.z)-s*(x-datum.x)]
export const poolXYZ=(u,y,v)=>[datum.x+c*u-s*v,y,datum.z+s*u+c*v]

export function poolEdge(profile,v) {
  let j=0,k=profile.length-1
  if(v<=profile[j][0])return profile[j][1]
  if(v>=profile[k][0])return profile[k][1]
  while(k>j+1) {
    const m=(j+k)>>1
    if(profile[m][0]<v)j=m
    else k=m
  }
  const [a,u]=profile[j],[b,w]=profile[k]
  return u+(w-u)*(v-a)/(b-a)
}

// The DEM bridges the swimming channel, gallery and changing rooms. Restore
// the apron *inside* the enclosure only. The bank path and upper street keep
// their surveyed levels. Centre samples are shared by both tiles on a seam.
export function fitRhonePoolTerrain(tile,h,stride,count) {
  const {x0,z0}=tile
  if(x0>460||x0+stride*count<240||z0>620||z0+stride*count<245)return
  for(let j=0;j<=count;j++)for(let i=0;i<=count;i++) {
    const [u,v]=poolUV(x0+i*stride,z0+j*stride)
    if(v<west[0][0]||v>west.at(-1)[0]||u>20.6||u< -26.7)continue
    const fromLeft=u-poolEdge(west,v),fromRight=poolEdge(east,v)-u
    if(fromLeft<0||fromRight<0)continue
    // Seat the concrete under the deck and leave a lip behind the upper
    // stands. Any cut on the far side would affect the promenade above.
    const floor=datum.apron-.23
    const rim=v<136?Math.max(0,Math.min(1,(u-16)/3.2))*1.41:0
    const k=j*(count+1)+i
    h[k]=Math.min(h[k],floor+rim)
  }
}
