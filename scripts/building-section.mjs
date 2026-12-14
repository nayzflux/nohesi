// Sample the rendered roof, not the height field that was used to fit it.
// Run on any map rectangle with a 240 m halo to catch cross-sector owners.
// node scripts/building-section.mjs output.f32 xMin zMin columns rows step
import { writeFileSync } from 'node:fs'
import { Euler, Vector3 } from 'three'
import { architecture } from '../src/architecture.js'
import { terrain, evict } from '../src/terrain.js'
import { size } from '../src/lyon.js'

const [output,...args]=process.argv.slice(2)
const [x0,z0,w,h,step]=args.map(Number)
if(!output || ![x0,z0,step].every(Number.isFinite) || step<=0 ||
   !Number.isInteger(w) || !Number.isInteger(h) || w*h>30000000 || Math.min(w,h)<1)
  throw new Error('Expected output.f32 xMin zMin columns rows step')
const tops=new Float32Array(w*h)
let emitted=0,objects=0
function triangle(a,b,c) {
  const x=b[0]-a[0],z=b[2]-a[2],u=c[0]-a[0],v=c[2]-a[2]
  const det=x*v-z*u
  if(!Number.isFinite(det))throw Error('Non-finite projected area')
  if(Math.abs(det)<.01)return
  const i0=Math.max(0,Math.ceil((Math.min(a[0],b[0],c[0])-x0)/step))
  const i1=Math.min(w-1,Math.floor((Math.max(a[0],b[0],c[0])-x0)/step))
  const j0=Math.max(0,Math.ceil((Math.min(a[2],b[2],c[2])-z0)/step))
  const j1=Math.min(h-1,Math.floor((Math.max(a[2],b[2],c[2])-z0)/step))
  if(i0>i1||j0>j1)return
  emitted++
  for(let j=j0;j<=j1;j++)for(let i=i0;i<=i1;i++) {
    const dx=x0+i*step-a[0],dz=z0+j*step-a[2]
    const s=(dx*v-dz*u)/det,t=(dz*x-dx*z)/det
    if(s< -1e-8||t< -1e-8||s+t>1+1e-8)continue
    const y=a[1]+(b[1]-a[1])*s+(c[1]-a[1])*t
    if(!Number.isFinite(y))throw Error('Non-finite roof height')
    if(y>tops[j*w+i])tops[j*w+i]=y
  }
}
function face(a,b,c,d) {
  triangle(a,b,c)
  if(d)triangle(a,c,d)
}
function prop(x,y,z,w,h,d,_ink,yaw=0,shape='box',pitch=0,roll=0) {
  // Retain rectangular roof caps and ducts modelled with instancing.
  if(w*d<.06 || shape!=='box')return
  const basis = new Euler(pitch,-yaw,roll,'YXZ')
  const point=(u,t,v)=>new Vector3(u*w*.5,t*h*.5,v*d*.5).applyEuler(basis).add({x,y,z}).toArray()
  const corners=[[-1,-1],[1,-1],[1,1],[-1,1]]
  const cap=corners.map(([u,v])=>point(u,1,v))
  face(...cap)
  if(pitch||roll){
    const base=corners.map(([u,v])=>point(u,-1,v))
    face(...base)
    for(let i=0;i<4;i++){const j=(i+1)%4;face(cap[i],cap[j],base[j],base[i])}
  }
}
const wall={userData:{}}
const palette={stone:Array(4).fill(wall),church:wall,business:wall,quays:wall,hall:wall,canut:wall,renaissance:wall}
for(let i=Math.floor(x0/size)-1;i<=Math.floor((x0+step*w)/size)+1;i++) {
  for(let j=Math.floor(z0/size)-1;j<=Math.floor((z0+step*h)/size)+1;j++) {
    const x=(i+.5)*size,z=(j+.5)*size
    evict(x,z)
    const tile=terrain(x,z)
    if(tile) {
      architecture(tile,{face,prop},palette)
      objects++
    }
  }
}
writeFileSync(output,new Uint8Array(tops.buffer))
console.log(JSON.stringify({objects,emitted,points:tops.length}))
