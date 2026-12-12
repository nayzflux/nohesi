import tiles from './map/tiles.js'
import { unpack, tileId, size } from './lyon.js'
import { nearest,roadTiles } from './road.js'
import { polygon } from './map-mesh.js'
import * as T from 'three'

const water=new T.ShaderMaterial({
  side:T.DoubleSide, fog:true,
  uniforms:T.UniformsUtils.clone(T.UniformsLib.fog),
  vertexShader:`
    varying vec3 world;
    #include <fog_pars_vertex>
    void main() {
      world=position;
      vec4 mvPosition=modelViewMatrix*vec4(position,1.);
      gl_Position=projectionMatrix*mvPosition;
      #include <fog_vertex>
    }`,
  fragmentShader:`
    varying vec3 world;
    #include <fog_pars_fragment>
    void main(){
      vec3 d=normalize(cameraPosition-world);
      float ripple=sin(world.z*3.1+sin(world.x*.73))+sin(world.z*6.7+world.x*.36);
      vec3 c=mix(vec3(.029,.20,.205),vec3(.11,.38,.48),pow(1.-abs(d.y),2.));
      c+=.014*ripple+.10*smoothstep(1.86,2.,ripple);
      gl_FragColor=vec4(c,1.);
      #include <colorspace_fragment>
      #include <fog_fragment>
    }`
})

const cache=new Map()
export function terrain(x,z) {
  const key=tileId(x,z)
  if (cache.has(key)) return cache.get(key)
  if (!tiles[key]) return
  const [step,delta,areas,buildings,paths,points]=unpack(tiles[key])
  const n=size/step+1
  const x0=Math.floor(x/size)*size,z0=Math.floor(z/size)*size
  let sum=0
  const heights=Float32Array.from(delta,d=>(sum+=d)/10)
  const tile={key,step,n,heights,x0,z0,areas,buildings,paths,points}
  cache.set(key,tile)
  return tile
}
export function evict(x,z) {
  for (const [k,t] of cache) if (Math.hypot(t.x0+120-x,t.z0+120-z)>1100) cache.delete(k)
}
export function ground(x,z) {
  const tile=terrain(x,z)
  if (!tile) return 165
  const {step,n,heights:h,x0,z0}=tile
  const u=(x-x0)/step,v=(z-z0)/step
  const i=Math.min(n-2,Math.floor(u)),j=Math.min(n-2,Math.floor(v))
  const a=u-i,b=v-j,k=j*n+i
  return ((1-a)*h[k]+a*h[k+1])*(1-b)+((1-a)*h[k+n]+a*h[k+n+1])*b
}

// Lower terrain only inside road cuts. Leave the hillside above deep tunnels
// and the riverbed below viaducts intact. Use identical samples at tile seams.
function cut(tile,stride,count) {
  const {x0,z0}=tile
  const side=count+1,h=new Float32Array(side*side)
  const portals=[]
  for(let j=0;j<=count;j++) for(let i=0;i<=count;i++) {
    h[j*side+i]=ground(x0+i*stride,z0+j*stride)-.14
  }
  for(let u=-1;u<=1;u++)for(let v=-1;v<=1;v++){
    for(const q of roadTiles.get(tile.key+u*1000+v)||[]){
      const {a,b,dx,dz,len,grade,width}=q
      const r=width+stride*1.42
      if(q.tunnel)portals.push(q)
      const xMin=Math.max(0,Math.ceil((Math.min(a.x,b.x)-r-x0)/stride))
      const xMax=Math.min(count,Math.floor((Math.max(a.x,b.x)+r-x0)/stride))
      const zMin=Math.max(0,Math.ceil((Math.min(a.z,b.z)-r-z0)/stride))
      const zMax=Math.min(count,Math.floor((Math.max(a.z,b.z)+r-z0)/stride))
      for(let j=zMin;j<=zMax;j++) for(let i=xMin;i<=xMax;i++){
        const x=x0+i*stride-a.x,z=z0+j*stride-a.z
        const d=Math.min(len,Math.max(0,x*dx+z*dz))
        if((x-d*dx)**2+(z-d*dz)**2>r*r)continue
        const y=a.y+grade*d
        const k=j*side+i
        if(q.tunnel && h[k]>y+6.6)continue
        h[k]=Math.min(h[k],y-.24-Math.abs(grade)*stride*.65)
      }
    }
  }
  return {h,portals}
}

// A single heightfield cannot join a hillside to a tunnel floor. Trim the
// cells that cross the portal opening. The road, roof and lining take over.
function portalCuts(tile,stride,count,h,portals) {
  if(!portals.length)return
  const openings=new Map()
  for(const {a,b,dx,dz,grade,len,width} of portals){
    const r=width+stride*.71
    const xMin=Math.max(0,Math.floor((Math.min(a.x,b.x)-r-tile.x0)/stride))
    const xMax=Math.min(count-1,Math.floor((Math.max(a.x,b.x)+r-tile.x0)/stride))
    const zMin=Math.max(0,Math.floor((Math.min(a.z,b.z)-r-tile.z0)/stride))
    const zMax=Math.min(count-1,Math.floor((Math.max(a.z,b.z)+r-tile.z0)/stride))
    for(let j=zMin;j<=zMax;j++)for(let i=xMin;i<=xMax;i++){
      const x=tile.x0+(i+.5)*stride-a.x,z=tile.z0+(j+.5)*stride-a.z
      const t=Math.max(0,Math.min(len,x*dx+z*dz))
      if((x-dx*t)**2+(z-dz*t)**2>r*r)continue
      const k=j*(count+1)+i,y=a.y+grade*t,margin=Math.abs(grade)*stride*.72
      const corners=[h[k],h[k+1],h[k+count+1],h[k+count+2]]
      if(Math.min(...corners)<y+5.95+margin && Math.max(...corners)>y-.03-margin){
        openings.set(k,Math.min(openings.get(k)??Infinity,y-margin-.4,...corners))
      }
    }
  }
  return openings
}
export function surface(tile,batch) {
  const {x0,z0,areas}=tile
  const stride=4
  // Rasterise land use on the same triangles as the DEM. Large parks and
  // sloping squares cannot be represented by one plane across their outline.
  const count=size/stride, land=new Uint32Array(count*count)
  for(const [kind,rings] of areas) {
    if(kind==='water')continue
    const tint=kind==='green'?0x829954:kind==='bellecour'?0xd89a69:0xcbbfa7
    for(let j=0;j<count;j++){
      const z=z0+(j+.5)*stride
      const cuts=[]
      for(const r of rings)for(let k=0;k<r.length;k+=2){
        const l=(k+2)%r.length
        const a=r[k+1]/10,b=r[l+1]/10
        if((a>z)!==(b>z))cuts.push((r[k]+(r[l]-r[k])*(z-a)/(b-a))/10)
      }
      cuts.sort((a,b)=>a-b)
      for(let k=0;k<cuts.length-1;k+=2){
        const start=Math.max(0,Math.round((cuts[k]-x0)/stride))
        const end=Math.min(count,Math.round((cuts[k+1]-x0)/stride))
        land.fill(tint,j*count+start,j*count+end)
      }
    }
  }
  const {h:heights,portals}=cut(tile,stride,count)
  const color=0xb9ae95
  for(const [kind,rings,alt] of areas) {
    if (kind!=='water')continue
    const level=alt/10
    const point=p=>[p.x,level,p.y]
    polygon(rings,(a,b,c)=>batch.face(point(a),point(b),point(c),null,0xffffff,water))
    for (const r of rings) {
      for(let i=0;i<r.length;i+=2){
        const j=(i+2)%r.length,x=r[i]/10,z=r[i+1]/10,u=r[j]/10,v=r[j+1]/10
        if ((x===u&&x%size===0)||(z===v&&z%size===0)) continue
        const len=Math.hypot(u-x,v-z)
        if(len<.1)continue
        // Cut the DEM back from the exact water polygon and rebuild this
        // narrow strip along its edge instead of exposing a 4 m staircase.
        const nx=(z-v)/len,nz=(u-x)/len
        const samples=Math.ceil(len/3)
        let last
        for(let l=0;l<=samples;l++) {
          const X=x+(u-x)*l/samples,Z=z+(v-z)*l/samples
          const a=Math.max(level+.15,ground(X+nx,Z+nz))
          const lead=[X,a,Z],back=[X+nx*5.7,ground(X+nx*5.7,Z+nz*5.7)-.16,Z+nz*5.7]
          for(let row=Math.max(0,Math.floor((Z-z0)/stride)-1);row<=Math.min(count,Math.ceil((Z-z0)/stride)+1);row++){
            for(let col=Math.max(0,Math.floor((X-x0)/stride)-1);col<=Math.min(count,Math.ceil((X-x0)/stride)+1);col++){
              const k=row*(count+1)+col
              if((x0+col*stride-X)**2+(z0+row*stride-Z)**2<20)heights[k]=Math.min(heights[k],level-.12)
            }
          }
          if(last){
            batch.face(last.lead,lead,[X,level-2,Z],[last.lead[0],level-2,last.lead[2]],0x887663)
            batch.face(last.lead,lead,back,last.back,0xbfae92)
          }
          last={lead,back}
        }
      }
    }
  }
  batch.relief(x0,z0,stride,count,heights,land,color,portalCuts(tile,stride,count,heights,portals))
}

const tubeLamp=new T.MeshBasicMaterial({color:0xfff1cb,side:T.DoubleSide})
function strip(batch,a,b,w,offset,color,lift=0,mat,uv=1,dy=0) {
  const dx=b[0]-a[0], dz=b[2]-a[2], len=Math.hypot(dx,dz)
  if (len<.01)return
  const pt=(p,o,y)=>[p[0]+(p[3]??-dz/len)*o,p[1]+lift+y,p[2]+(p[4]??dx/len)*o]
  batch.face(pt(a,offset-w/2,0),pt(a,offset+w/2,dy),pt(b,offset+w/2,dy),pt(b,offset-w/2,0),color,mat,uv,len/9)
}

export function streets(tile,batch,asphalt) {
  for(const q of roadTiles.get(tile.key) || []) {
    const {a,b,width:w,len,lanes,dx,dz,grade,tunnel,bridge}=q
    const at=(d,o=0,y=0)=>[a.x+dx*d-dz*o,a.y+grade*d+y,a.z+dz*d+dx*o]
    const point=p=>[p.x,p.y,p.z,p.nx??-dz,p.nz??dx]
    const A=point(a),B=point(b)
    const edgePoint=(p,width)=>[p[0]+p[3]*width,p[1],p[2]+p[4]*width]
    const startWidth=a.half??w,endWidth=b.half??w
    batch.face(edgePoint(A,-startWidth),edgePoint(A,startWidth),edgePoint(B,endWidth),edgePoint(B,-endWidth),
      tunnel?0x99949a:0xffffff,asphalt,2*w/10,len/9)
    // Fill outside corners and junction mouths.
    if (len>1.5 && (!q.fast || a.nx===undefined)) {
      const corners=[]
      for(let i=0;i<8;i++) corners.push(at(w*Math.cos(i*Math.PI/4),w*Math.sin(i*Math.PI/4),-.018))
      for(let i=0;i<8;i++) batch.face(at(0,0,-.018),corners[i],corners[(i+1)%8],null,0x53545c)
    }
    for(let lane=1;lane<lanes;lane++){
      const offset=w*(2*lane/lanes-1)
      const period=q.fast?13:7
      for(let d=Math.floor(q.s/period)*period-q.s;d<len;d+=period) {
        const end=Math.min(d+period*.42,len)
        if(end>0) strip(batch,at(Math.max(d,0)),at(end),.135,offset,0xeee9d9,.025)
      }
    }
    const mid=at(len/2)
    if(tunnel) {
      strip(batch,A,B,2*w+1,0,0x514b4c,5.9)
      for(const side of [-1,1]){
        strip(batch,A,B,.02,side*(w+.15),0xc9bd9e,-.35,undefined,1,6.3)
        strip(batch,A,B,.02,side*w,0xef9243,1.12,undefined,1,.28)
        strip(batch,A,B,.38,side*w*.7,0x353336,5.8)
        for(let d=Math.floor(q.s/9)*9-q.s;d<len;d+=9){
          if(d+3>0)strip(batch,at(Math.max(d,0)),at(Math.min(d+3,len)),.29,side*w*.7,0xffffff,5.76,tubeLamp)
        }
        for(let d=Math.ceil(q.s/18)*18-q.s;d<len;d+=18){
          batch.prop(...at(d,side*(w+.11),2.72),.07,6.1,.12,0x827a6e,q.yaw)
          batch.prop(...at(d,side*(w+.05),.47),.1,.19,.3,0xecc568,q.yaw)
        }
      }
    }
    if(bridge) {
      strip(batch,A,B,2*w+.8,0,0x716864,-.85)
      const below=nearest(mid[0],mid[2],q.id,10,-1,undefined,s=>s.a.y<mid[1]-2)
      if(!below && Math.floor(q.s/42)!==Math.floor((q.s+len)/42)&&mid[1]>ground(mid[0],mid[2])+3)
        batch.prop(mid[0],mid[1]-5.5,mid[2],w*1.35,10,1.7,0xaa9e8d,q.yaw)
    }
    for(const side of [-1,1]){
      const curb=at(len/2,side*(w+.35))
      const other=nearest(curb[0],curb[2],q.id,12,-1,mid[1])
      const open=other && other.distance<other.segment.width+1.1 &&
        (!q.fast || Math.abs(other.segment.dx*dx+other.segment.dz*dz)<.96)
      if(q.fast || bridge || tunnel) strip(batch,A,B,.14,side*(w-.29),0xefefdd,.026)
      if(open||tunnel||Math.abs(startWidth-w)>.65||Math.abs(endWidth-w)>.65) continue
      const edge=side*(w+.09)
      if(bridge || q.fast) {
        strip(batch,A,B,.04,edge,0xb8afa4,-.92,undefined,1,1.21)
        strip(batch,A,B,.16,edge,0xadb5bc,.61,undefined,1,.29)
        strip(batch,A,B,.18,edge,0xe4e0ce,.9)
        for(let i=0;i<len;i+=4) batch.prop(...at(i,edge,.49),.15,.85,.16,0x756f68,q.yaw)
      } else {
        strip(batch,A,B,.1,edge,0xaaa090,-.45,undefined,1,.57)
        strip(batch,A,B,1.48,side*(w+.78),0xc8beac,.12)
        strip(batch,A,B,.18,edge,0xe6dac4,.14)
      }
    }
  }
}
export function paths(tile,batch) {
  for (const [kind,w,bridge,p] of tile.paths) {
    const rail=kind==='rail'||kind==='tram'
    const bank=kind==='bankCycle'||kind==='bankWalk'
    const cycle=kind==='cycleway'||kind==='bankCycle'
    const width=w/10 || (rail?2.8:cycle?2.8:kind==='pedestrian'||bank?4:1.75)
    const start=ground(p[0]/10,p[1]/10),end=ground(p.at(-2)/10,p.at(-1)/10)
    let prev,previousInside
    for(let i=0;i<p.length;i+=2){
      const x=p[i]/10,z=p[i+1]/10
      const h=bridge?start+(end-start)*i/(p.length-2):bank?Math.max(162.83,ground(x,z)):ground(x,z)
      const q=nearest(x,z,-1,12,-1,undefined,s=>!s.tunnel && (!s.bridge||Math.abs(s.a.y-h)<2))
      const inside=q && q.distance<q.segment.width+.25
      const atRoad=q && q.distance<q.segment.width+1.8
      const next=[x,atRoad&&!bridge?q.y+(inside?-.09:.14):h+.07,z]
      if(prev){
        const mid=nearest((x+prev[0])/2,(z+prev[2])/2,-1,12,-1,undefined,s=>!s.tunnel)
        const crosses=mid && mid.distance<mid.segment.width+.4
        if(rail || bank || (bridge || (!inside&&!previousInside&&!crosses)) && Math.abs(next[1]-prev[1])<4){
          if (kind==='retaining_wall') strip(batch,prev,next,.14,0,0x988b78,-2,undefined,1,2.4)
          else if (!inside||bank) strip(batch,prev,next,width,0,rail?0x77766b:cycle?0xa9614c:0xd5c8ae)
          if(bank){
            for(const side of [-1,1]) {
              strip(batch,prev,next,.12,side*width/2,0xe5dac7,.02)
              strip(batch,prev,next,.05,side*width/2,0xb6a78e,-.74,undefined,1,.75)
            }
            if(cycle&&i%4)strip(batch,prev,next,.085,0,0xffefd5,.025)
          }
          if(rail) for(const side of [-.72,.72]) strip(batch,prev,next,.115,side,0x41454b,.04)
          if(bridge) for(const side of [-1,1]) strip(batch,prev,next,.07,side*width/2,0x617177,-.4,undefined,1,1.4)
          if(kind==='steps'){
            const n=Math.max(1,Math.round(Math.abs(h-prev[1])/.18))
            for(let j=0;j<n;j++){
              const t=j/n
              batch.prop(prev[0]+(x-prev[0])*t,prev[1]+(h-prev[1])*t,prev[2]+(z-prev[2])*t,width,.16,.34,0xbdb6a4,Math.atan2(x-prev[0],prev[2]-z))
            }
          }
        }
      }
      prev=next
      previousInside=inside
    }
  }
}
