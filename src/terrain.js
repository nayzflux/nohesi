import { raw, hasTile, release, tileId, size } from './lyon.js'
import { nearest, roadTiles, nearbySegments } from './road.js'
import { streetSurface, clearIntervals, crosswalks, paintCrosswalk } from './pavement.js'
import { polygon } from './map-mesh.js'
import * as T from 'three'

export const water=new T.ShaderMaterial({
  side:T.DoubleSide, fog:true,
  uniforms: {
    ...T.UniformsUtils.clone(T.UniformsLib.fog),
    time: { value: 0 },
    sun: { value: new T.Vector3() },
    horizon: { value: new T.Color() },
    daylight: { value: 1 },
    direct: { value: 1 },
    surfaceTag: { value: 1 }
  },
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
    uniform float time, daylight, direct, surfaceTag;
    uniform vec3 sun, horizon;
    float hash(vec2 p) {
      vec3 v = fract(p.xyx * vec3(.1031, .1030, .0973));
      v += dot(v, v.yzx + 33.33);
      return fract((v.x + v.y) * v.z);
    }
    float waves(vec2 p) {
      vec2 i = floor(p);
      vec2 f = smoothstep(0., 1., fract(p));
      return mix(mix(hash(i), hash(i + vec2(1., 0.)), f.x),
                 mix(hash(i + vec2(0., 1.)), hash(i + vec2(1.)), f.x), f.y) * 2. - 1.;
    }
    void main() {
      vec3 eye = normalize(cameraPosition - world);
      vec2 p = world.xz;
      float t = time * 1.3;
      float swell = waves(p * vec2(.23, .42) - vec2(.18, .35) * t);
      float chop = waves(p * vec2(.86, 2.35) + vec2(-.52, .31) * t + swell);
      float fine = waves(p * vec2(3.12, 6.7) - t * .92 + chop);
      float lod = 1. - smoothstep(25., 145., length(cameraPosition - world));
      vec3 n = normalize(vec3(.073 * chop + .029 * fine * lod, 1., .052 * swell + .058 * fine * lod));
      vec3 ray = reflect(-eye, n);
      float fresnel = pow(1. - max(0., dot(eye, n)), 3.);
      vec3 river = mix(vec3(.012, .089, .099), vec3(.034, .185, .171), .5 + .32 * swell + .16 * chop);
      vec3 c = mix(river * daylight, horizon * (.65 + ray.y * .24), .08 + .79 * fresnel);
      float spec = max(0., dot(ray, sun));
      c += vec3(1., .82, .56) * direct * (1.75 * pow(spec, 600.) + .24 * pow(spec, 50.));
      gl_FragColor = vec4(c, surfaceTag);
      #include <colorspace_fragment>
      #include <fog_fragment>
    }`
})

const cache=new Map()
export function terrain(x,z) {
  const key=tileId(x,z)
  if (cache.has(key)) return cache.get(key)
  if (!hasTile(key)) return
  const [step,delta,areas,buildings,paths,points]=raw(key)
  const n=size/step+1
  const x0=Math.floor(x/size)*size,z0=Math.floor(z/size)*size
  let sum=0
  const heights=Float32Array.from(delta,d=>(sum+=d)/10)
  const tile={key,step,n,heights,x0,z0,areas,buildings,paths,points}
  cache.set(key,tile)
  return tile
}
export function evict(x,z) {
  for (const [k,t] of cache) if (Math.hypot(t.x0+120-x,t.z0+120-z)>1100) {
    cache.delete(k)
    release(k)
  }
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
      const r = Math.max(width, a.half ?? 0, b.half ?? 0) + stride * 1.42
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
// Some extruded footprints below a viaduct extend through the deck.
export function roofLevel(outline, base, height) {
  let top = base + height / 10
  for (let i = 0; i < outline.length; i += 2) {
    const j = (i + 2) % outline.length
    const x = (outline[i] + outline[j]) / 20
    const z = (outline[i + 1] + outline[j + 1]) / 20
    const bridge = nearest(x, z, -1, 16, -1, undefined,
      q => q.bridge && q.a.y > base + 3, 3)
    if (bridge) top = Math.min(top, bridge.y - 1.5)
  }
  return top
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
tubeLamp.color.multiplyScalar(2.4)

function strip(batch,a,b,w,offset,color,lift=0,mat,uv=1,dy=0) {
  const dx=b[0]-a[0], dz=b[2]-a[2], len=Math.hypot(dx,dz)
  if (len<.01)return
  const pt=(p,o,y)=>[p[0]+(p[3]??-dz/len)*o,p[1]+lift+y,p[2]+(p[4]??dx/len)*o]
  batch.face(pt(a,offset-w/2,0),pt(a,offset+w/2,dy),pt(b,offset+w/2,dy),pt(b,offset-w/2,0),color,mat,uv,len/9)
}

export function streets(tile,batch,asphalt) {
  const crossings = []
  for (let i = -1; !batch.physics && i <= 1; i++) {
    for (let j = -1; j <= 1; j++) {
      const neighbour = terrain(tile.x0 + i * size, tile.z0 + j * size)
      crossings.push(...crosswalks(neighbour))
    }
  }
  if (!batch.physics) for (const crossing of crosswalks(tile)) paintCrosswalk(crossing, batch)
  for(const q of roadTiles.get(tile.key) || []) {
    const {a,b,width:w,len,lanes,dx,dz,grade,tunnel,bridge}=q
    const at=(d,o=0,y=0)=>[a.x+dx*d-dz*o,a.y+grade*d+y,a.z+dz*d+dx*o]
    const point=p=>[p.x,p.y,p.z,p.nx??-dz,p.nz??dx]
    const A=point(a),B=point(b)
    streetSurface(q, batch, asphalt, crossings)
    const mid=at(len/2)
    if(tunnel) {
      // Keep the tunnel lining below any shallow road deck crossing it.
      const above = nearest(mid[0], mid[2], q.id, w + 9, -1, undefined,
        other => other.a.y > mid[1] + 3.5 && other.a.y < mid[1] + 7)
      const roof = above ? Math.min(5.9, above.y - mid[1] - 0.6) : 5.9
      strip(batch,A,B,2*w+1,0,0x514b4c,roof)
      for(const side of [-1,1]){
        strip(batch,A,B,.02,side*(w+.15),0xc9bd9e,-.35,undefined,1,roof + 0.35)
        if (batch.physics) continue
        strip(batch,A,B,.02,side*w,0xef9243,1.12,undefined,1,.28)
        strip(batch,A,B,.38,side*w*.7,0x353336,roof - 0.1)
        for(let d=Math.floor(q.s/9)*9-q.s;d<len;d+=9){
          if (d >= 0) {
            batch.tubes ??= []
            batch.tubes.push(...at(d, side * w * 0.7, roof - 0.2))
          }
          if(d+3>0)strip(batch,at(Math.max(d,0)),at(Math.min(d+3,len)),.29,side*w*.7,0xffffff,roof - 0.14,tubeLamp)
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
          if (!rail && !bank && !bridge && kind !== 'steps') {
            const distance = Math.hypot(x - prev[0], z - prev[2])
            const roads = nearbySegments((prev[0] + x) / 2, (prev[2] + z) / 2, distance / 2 + width + 11)
            const wall = kind === 'retaining_wall'
            const point = t => prev.map((v, k) => v + (next[k] - v) * t)
            for (const [from, to] of clearIntervals(prev, next, roads, wall ? 0.3 : width / 2 + 0.15)) {
              if (wall) strip(batch, point(from), point(to), 0.14, 0, 0x988b78, -2, undefined, 1, 2.4)
              else strip(batch, point(from), point(to), width, 0, cycle ? 0xa9614c : 0xd5c8ae)
            }
          } else if (!inside || bank) strip(batch, prev, next, width, 0, rail ? 0x77766b : cycle ? 0xa9614c : 0xd5c8ae)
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
