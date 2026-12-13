import {network, road, width, segmentAt, walkWidth} from '../src/road.js'
import {mkdirSync,writeFileSync} from 'node:fs'

// Sample the actual shoulder rather than the centre of each terrain cell.
// Chainage is measured along the fitted curve, independent of tile cuts.
export function* probes() {
  for(const route of network)for(const side of [-1,1]) {
    const n=Math.ceil(route.size/2)
    for(let i=0;i<n;i++) {
      const d=(i+.5)*route.size/n,s=route.start+d,q=segmentAt(s)
      if(q.bridge||q.tunnel||q.private||q.width<1.6)continue
      const w=width(s)+Math.max(.36,walkWidth(q,side,(s-q.s)/q.len))
      const p=road(s,w*side)
      yield {q,d,side,x:p.x,z:p.z,y:p.y,w,nx:-q.dz*side,nz:q.dx*side}
    }
  }
}

if(process.argv.includes('--probes')){
  mkdirSync('.geo',{recursive:true})
  const rows=new Float32Array(network.reduce((n,r)=>n+Math.ceil(r.size/2)*8,0))
  let i=0
  for(const {x,z,nx,nz} of probes()){
    rows[i++]=x;rows[i++]=z;rows[i++]=nx;rows[i++]=nz
  }
  writeFileSync('.geo/bank-probes.f32',rows.subarray(0,i))
  console.log(i/4,'cross sections')
}
