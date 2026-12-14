import { paintArrows } from './roadpaint.js'
import { fitStadiumTerrain } from './sports-ground.js'
import { fitLugdunumTerrain } from './lugdunum.js'
import { raw, hasTile, release, tileId, size } from './lyon.js'
import corrections from './map/relief.js'
import renewals from './map/renewals.js'
import { fitRhonePoolTerrain } from './rhone-pool-ground.js'
import { unzlibSync } from 'fflate'
import { nearest, roadTiles, nearbySegments, walkWidth, width as roadWidth } from './road.js'
import { reserve, prism } from './clearance.js'
import { surfaceY } from './surface.js'
import { shapes, streetSurface, crosswalks, paintCrosswalk } from './pavement.js'
import { structure } from './structures.js'
import { borders, vergeHeight } from './verge.js'
import { borderSteps } from './verge.js'
import { priorities, paint } from './markings.js'
import { polygon } from './map-mesh.js'
import { bankMesh, bankPatch, bankSample, bankHeight } from './quays.js'
import * as T from 'three'

export const water=new T.ShaderMaterial({
  side:T.DoubleSide, fog:true,
  uniforms: {
    ...T.UniformsUtils.clone(T.UniformsLib.fog),
    time: { value: 0 },
    sun: { value: new T.Vector3() },
    horizon: { value: new T.Color() },
    // The sky well above the horizon, for what the water mirrors at a steeper angle.
    sky: { value: new T.Color(0x4a93dd) },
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
    uniform vec3 sun, horizon, sky;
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
    // Height of the surface: a long swell down the stream, the chop the wind
    // lays across it, ripples riding on both.
    float surface(vec2 p, float t, float detail) {
      float h = .55 * waves(p * vec2(.21, .38) - vec2(.16, .31) * t);
      h += .28 * waves(p * vec2(.74, 1.9) + vec2(-.47, .28) * t + h);
      return h + .13 * detail * waves(p * vec2(2.9, 5.6) - t * .85 + h * 2.);
    }
    void main() {
      vec3 eye = normalize(cameraPosition - world);
      float far = length(cameraPosition - world);
      vec2 p = world.xz;
      float t = time * 1.3;
      // The slope of that surface gives the mirror its tilt. Far away the
      // ripples are smaller than a pixel: they are left out rather than left to sparkle.
      float detail = 1. - smoothstep(30., 170., far);
      float e = .14 + far * .003;
      float h = surface(p, t, detail);
      vec3 n = normalize(vec3(h - surface(p + vec2(e, 0.), t, detail), e * 3.1, h - surface(p + vec2(0., e), t, detail)));
      n = normalize(mix(n, vec3(0., 1., 0.), .8 * smoothstep(90., 520., far)));
      vec3 ray = reflect(-eye, n);
      float cosine = max(0., dot(eye, n));
      // Water mirrors little seen from above and almost everything at a glancing angle.
      float fresnel = .025 + .975 * pow(1. - cosine, 5.);
      vec3 mirrored = mix(horizon, sky, clamp(ray.y * 1.7, 0., 1.));
      // Its own colour, the grey-green of a wide river, deeper straight down.
      vec3 river = mix(vec3(.034, .118, .104), vec3(.011, .058, .064), cosine) * (1. + .22 * h) * daylight;
      vec3 c = mix(river, mirrored, .05 + .9 * fresnel);
      // The sun: one tight glint, and under it a path of light broken into sparkles.
      float spec = max(0., dot(ray, sun));
      float sparkle = step(.55, waves(p * 7.3 + vec2(1.7, -2.3) * t)) * detail;
      c += vec3(1., .85, .6) * direct * (2.4 * pow(spec, 800.) + pow(spec, 70.) * (.12 + .5 * sparkle));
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
  const [step,delta,areas,buildings,paths,points,shore]=raw(key)
  const n=size/step+1
  const x0=Math.floor(x/size)*size,z0=Math.floor(z/size)*size
  let sum=0
  const heights=Float32Array.from(delta,d=>(sum+=d)/10)
  // Append measured infill only. Keep the source indices of the static
  // block stable for all atlases, surveys and archived third-party tools.
  const tile={key,step,n,heights,x0,z0,areas,paths,points,shore,
    buildings:renewals[key]?buildings.concat(renewals[key]):buildings}
  if(corrections[key]){
    const bytes=unzlibSync(Uint8Array.from(atob(corrections[key]), c=>c.charCodeAt(0)))
    tile.correction=new Int16Array(bytes.buffer,bytes.byteOffset,bytes.byteLength/2)
  }
  cache.set(key,tile)
  return tile
}
export function evict(x,z) {
  for (const [k,t] of cache) if (Math.hypot(t.x0+120-x,t.z0+120-z)>1100) {
    cache.delete(k)
    for (const q of roadTiles.get(k)??[]) {
      q.shapes=undefined
      q.around=undefined
      q.reach=undefined
    }
    release(k)
  }
}
export function ground(x,z) {
  const tile=terrain(x,z)
  if (!tile) {
    const u=Math.max(-5760,Math.min(7199.99,x)),v=Math.max(-5760,Math.min(7679.99,z))
    return u===x && v===z ? 165 : ground(u,v)
  }
  const {step,n,heights:h,x0,z0}=tile
  const u=(x-x0)/step,v=(z-z0)/step
  const i=Math.min(n-2,Math.floor(u)),j=Math.min(n-2,Math.floor(v))
  const a=u-i,b=v-j,k=j*n+i
  return ((1-a)*h[k]+a*h[k+1])*(1-b)+((1-a)*h[k+n]+a*h[k+n+1])*b
}

// Lower terrain only inside road cuts. Leave the hillside above deep tunnels
// and the riverbed below viaducts intact. Use identical samples at tile seams.
// A cell the river bank runs through. Its ground is the top of the quay, not
// a slope from the street down to the water: the wall drops from its edge.
function shoreCell(x,z) {
  const tile=terrain(x,z)
  if(!tile?.shore?.length)return false
  tile.banks??=new Set(tile.shore.map(([id])=>id))
  const cells=size/4
  return tile.banks.has(Math.floor((z-tile.z0)/4)*cells+Math.floor((x-tile.x0)/4))
}
function quay(x,z,stride) {
  const support=bankSample(x,z)
  if(support)return bankHeight(support)
  let level=-Infinity
  for(const u of [-stride,0])for(const v of [-stride,0]){
    const cx=x+u,cz=z+v
    if(!shoreCell(cx+stride/2,cz+stride/2))continue
    for(const a of [0,stride])for(const b of [0,stride])level=Math.max(level,ground(cx+a,cz+b))
  }
  return level
}

// A sample only influences its six incident terrain triangles. Their union
// is a hexagon bounded by x, z and x-z, not a circle round the road axis.
// Test both sets of separating axes, including the mitred ends and turn
// fans. This lets a sunken driveway stop at its head wall without gouging
// the neighbouring terrace, while still clearing every triangle it touches.
export function reachesStreet(outlines,x,z,step) {
  for(const {p,box:[l,r,t,b]} of outlines){
    if(x+step<l||x-step>r||z+step<t||z-step>b)continue
    let low=Infinity,high=-Infinity,apart=false
    for(let i=0,j=p.length-1;i<p.length;j=i++){
      const a=p[j],v=p[i],nx=a[1]-v[1],nz=v[0]-a[0]
      const reach=step*Math.max(Math.abs(nx),Math.abs(nz),Math.abs(nx+nz))
      if((x-a[0])*nx+(z-a[1])*nz < -reach){apart=true;break}
      const d=v[0]-v[1]
      low=Math.min(low,d)
      high=Math.max(high,d)
    }
    if(!apart && x-z+step>=low && x-z-step<=high)return true
  }
  return false
}

function cut(tile,stride,count) {
  const {x0,z0}=tile
  const side=count+1,h=new Float32Array(side*side)
  const ceiling=new Float32Array(h.length).fill(Infinity)
  const bed=new Float32Array(h.length).fill(-Infinity)
  // Level of the nearest street and how strongly it settles the ground.
  const street=new Float32Array(h.length),pull=new Float32Array(h.length)
  const portals=[]
  let wet=false
  for(let u=-1;u<=1&&!wet;u++)for(let v=-1;v<=1;v++){
    if(terrain(x0+(u+.5)*size,z0+(v+.5)*size)?.shore?.length)wet=true
  }
  for(let j=0;j<=count;j++) for(let i=0;i<=count;i++) {
    const x=x0+i*stride,z=z0+j*stride
    // Remove isolated survey spikes, retaining planar slopes and quays.
    const raw=survey(x,z)
    const mean=(survey(x-stride,z)+survey(x+stride,z)+survey(x,z-stride)+survey(x,z+stride))*.25
    const residual=raw-mean
    const filtered=Math.abs(residual)<.21 ? raw : mean+Math.sign(residual)*(.21+.18*(Math.abs(residual)-.21))
    h[j*side+i]=Math.max(filtered,wet?quay(x,z,stride):-Infinity)-.025
  }
  for(let u=-1;u<=1;u++)for(let v=-1;v<=1;v++){
    for(const q of roadTiles.get(tile.key+u*1000+v)||[]){
      const {a,b,dx,dz,len,grade,width}=q
      const r = Math.max(width, a.half ?? 0, b.half ?? 0) + stride * 1.42
      if(q.tunnel)portals.push(q)
      // Beyond the cut, city ground keeps to the level of its streets for a
      // while before it returns to the lie of the land.
      const settle = q.tunnel || q.bridge ? 0 : 11
      const R = r + settle
      const xMin=Math.max(0,Math.ceil((Math.min(a.x,b.x)-R-x0)/stride))
      const xMax=Math.min(count,Math.floor((Math.max(a.x,b.x)+R-x0)/stride))
      const zMin=Math.max(0,Math.ceil((Math.min(a.z,b.z)-R-z0)/stride))
      const zMax=Math.min(count,Math.floor((Math.max(a.z,b.z)+R-z0)/stride))
      for(let j=zMin;j<=zMax;j++) for(let i=xMin;i<=xMax;i++){
        const x=x0+i*stride-a.x,z=z0+j*stride-a.z
        const along=x*dx+z*dz
        const d=Math.min(len,Math.max(0,along))
        const square=(x-d*dx)**2+(z-d*dz)**2
        if(square>R*R)continue
        const y=a.y+grade*d
        const k=j*side+i
        const rise=h[k]-y
        if(square>r*r || (settle && rise>.42 &&
            !reachesStreet(shapes(q).lane,x+a.x,z+a.z,stride+.04))){
          // A separate higher shelf is a measured discontinuity. Reduce
          // the smoothing radius there instead of erasing the upper path.
          const gap=Math.max(0,Math.sqrt(square)-r)
          const w=(1-gap/settle)**2*(rise>.42
            ? Math.max(0,1-(rise-.42)/1.4)**2
            : Math.max(0,Math.min(1,(4+rise)/2.6)))
          if(w>pull[k]){pull[k]=w;street[k]=y-.075}
          continue
        }
        if(q.tunnel && h[k]>y+6.6)continue
        let floor=y
        if(q.tunnel){
          // Parallel bores can share a shoulder. The final asphalt at
          // its edge can be lower than either nominal profile sampled
          // along the centreline. Reserve the blended surface as well.
          const w=(a.half??width)*(1-d/len)+(b.half??width)*d/len
          const c=Math.max(-w,Math.min(w,z*dx-x*dz))
          floor=Math.min(y,surfaceY(q,a.x+d*dx-c*dz,a.z+d*dz+c*dx))
        }
        const cutY=floor-((q.tunnel||q.bridge) ? .38 : .075)-Math.abs(grade)*stride*.76
        ceiling[k]=Math.min(ceiling[k],cutY)
        // Backfill spurious troughs next to surface roads. Never fill the
        // bed of a river or the gap below an elevated approach.
        if(!q.bridge && !q.tunnel && h[k]<cutY && h[k]>y-2.7){
          const gap=Math.sqrt(square)-width
          const weight=Math.max(0,Math.min(1,(6.4-gap)/3.3))
          bed[k]=Math.max(bed[k],h[k]+(cutY-h[k])*weight)
        }
      }
    }
  }
  for(let i=0;i<h.length;i++){
    if(ceiling[i]===Infinity && pull[i])h[i]+=(street[i]-h[i])*pull[i]
    h[i]=Math.min(ceiling[i],Math.max(h[i],bed[i]))
  }
  return {h,portals}
}

// A single heightfield cannot join a hillside to a tunnel floor. Trim the
// cells that cross the portal opening. The road, roof and lining take over.
function portalCuts(tile,stride,count,h,portals) {
  if(!portals.length)return
  const openings=new Map(),floors=new Map()
  for(const q of portals){
    const {a,b,dx,dz,grade,len,width}=q
    const r=Math.max(width,a.half??0,b.half??0)+stride*.71
    const xMin=Math.max(0,Math.floor((Math.min(a.x,b.x)-r-tile.x0)/stride))
    const xMax=Math.min(count-1,Math.floor((Math.max(a.x,b.x)+r-tile.x0)/stride))
    const zMin=Math.max(0,Math.floor((Math.min(a.z,b.z)-r-tile.z0)/stride))
    const zMax=Math.min(count-1,Math.floor((Math.max(a.z,b.z)+r-tile.z0)/stride))
    for(let j=zMin;j<=zMax;j++)for(let i=xMin;i<=xMax;i++){
      const x=tile.x0+(i+.5)*stride-a.x,z=tile.z0+(j+.5)*stride-a.z
      const t=Math.max(0,Math.min(len,x*dx+z*dz))
      if((x-dx*t)**2+(z-dz*t)**2>r*r)continue
      const k=j*(count+1)+i,y=a.y+grade*t,margin=Math.abs(grade)*stride*.72
      // The portal's last few cells can be touched by several segments on
      // a slope. Each open floor must clear the lowest part of every one.
      floors.set(k,Math.min(floors.get(k)??Infinity,y-margin-.36))
      const corners=[h[k],h[k+1],h[k+count+1],h[k+count+2]]
      if(Math.min(...corners)<y+5.95+margin && Math.max(...corners)>y-.03-margin){
        const u=tile.x0+i*stride,v=tile.z0+j*stride
        const area=[[u,0,v],[u+stride,0,v],[u+stride,0,v+stride],[u,0,v+stride]]
        if(prism(area,q,.12,-Infinity,Infinity))openings.set(k,Math.min(...corners))
      }
    }
  }
  for (const [k,y] of openings) openings.set(k,Math.min(y,floors.get(k)))
  return openings
}
export const stride=2
const count=size/stride
function survey(x,z) {
  const t=terrain(x,z)
  const delta=t?.correction?.[((z-t.z0)/stride)*(count+1)+(x-t.x0)/stride]??0
  return ground(x,z)+delta/20
}
function relief(tile) {
  if (tile.tin) return tile.tin
  const {h,portals}=cut(tile,stride,count)
  fitRhonePoolTerrain(tile,h,stride,count)
  fitStadiumTerrain(tile,h,stride,count)
  fitLugdunumTerrain(tile,h,stride,count)
  const openings=portalCuts(tile,stride,count,h,portals)
  tile.tin={h,openings,stride}
  return tile.tin
}

export function streetBorders(tile) {
  const {h,openings}=relief(tile)
  return tile.borders ??= borders(tile,h,openings,stride,count)
}

// The same cuts, worked out a few streets at a time while a tile is being
// built. A call to streetBorders() in the meantime does the whole job at once
// and this one gives up.
export function* streetBorderSteps(tile) {
  if(tile.borders)return
  const {h,openings}=relief(tile)
  const found=yield* borderSteps(tile,h,openings,stride,count,()=>!!tile.borders)
  if(found)tile.borders??=found
}

// Same triangle diagonal as map-mesh.js. Bilinear interpolation of the
// unmodified DEM can put posts and staircases metres above a road cut.
export function landHeight(x,z,trimmed=true) {
  const tile=terrain(x,z)
  if(!tile) return ground(x,z)
  const {h,openings}=relief(tile)
  const u=(x-tile.x0)/stride,v=(z-tile.z0)/stride
  // A point a hair inside the far edge of the tile rounds onto that edge.
  const i=Math.min(count-1,Math.floor(u)),j=Math.min(count-1,Math.floor(v)),a=u-i,b=v-j,k=i+j*(count+1)
  if(openings?.has(k))return openings.get(k)
  const tris=trimmed && tile.borders?.get(k)
  if(tris?.length) {
    const y=vergeHeight(tris,x,z)
    if(y!==undefined)return y
  }
  return h[k]*(1-Math.max(a,b))+h[k+count+2]*Math.min(a,b)+(a>b?h[k+1]:h[k+count+1])*Math.abs(b-a)
}

export function walkHeight(x,z,level=ground(x,z),trimmed=true) {
  const h=landHeight(x,z,trimmed)
  const p=nearest(x,z,-1,17,-1,undefined,q=>!q.tunnel && (!q.bridge||Math.abs(q.a.y-level)<1.9))
  if (!p || Math.abs(p.y-level)>3.2) return h
  const gap=p.distance-roadWidth(p.s)
  if(gap<=0)return p.y
  const q=p.segment
  const walk=walkWidth(q,Math.sign(p.offset),(p.s-q.s)/q.len)
  return walk>.1 && gap<=walk+.1 ? p.y+.13-.02*gap/walk : h
}

function paintArea(tile, rings, fill) {
  for(let j=0;j<count;j++){
    const z=tile.z0+(j+.5)*stride
    const cuts=[]
    for(const r of rings)for(let k=0;k<r.length;k+=2){
      const l=(k+2)%r.length
      const a=r[k+1]/10,b=r[l+1]/10
      if((a>z)!==(b>z))cuts.push((r[k]+(r[l]-r[k])*(z-a)/(b-a))/10)
    }
    cuts.sort((a,b)=>a-b)
    for(let k=0;k<cuts.length-1;k+=2){
      const start=Math.max(0,Math.round((cuts[k]-tile.x0)/stride))
      const end=Math.min(count,Math.round((cuts[k+1]-tile.x0)/stride))
      fill(j,start,end)
    }
  }
}

// Cells of open water, for whatever leaves the quays.
export function inWater(x,z) {
  const tile=terrain(x,z)
  if(!tile)return false
  if(!tile.wet){
    tile.wet=new Set()
    for(const [kind,rings] of tile.areas){
      if(kind==='water')paintArea(tile,rings,(j,start,end)=>{for(let i=start;i<end;i++)tile.wet.add(j*count+i)})
    }
  }
  if(!tile.wet.size)return false
  return tile.wet.has(Math.floor((z-tile.z0)/stride)*count+Math.floor((x-tile.x0)/stride))
}

function bank(tile,batch,land,hidden,waterways,cuts) {
  const clearance={margin:.05,bottom:-.42,tunnelTop:6.05}
  const clipped=reserve(batch,clearance)
  const mesh=batch.terrainMesh?bankMesh(tile,hidden,cuts,clearance):null
  // Slope alone paints grass on vertical masonry, in alternating triangles
  // along diagonal banks. Keep mapped parks and gardens untouched.
  for(let k=0;k<land.length;k++){
    if(land[k]!==0x98a26c && land[k]!==0x86975a)continue
    const x=tile.x0+(k%count)*stride,z=tile.z0+Math.floor(k/count)*stride
    if((bankSample(x,z)|bankSample(x+stride,z)|bankSample(x,z+stride)|bankSample(x+stride,z+stride))&32768)
      land[k]=0xb9ae95
  }
  const levelAt=(water,z)=>(water[2]+((water[3]??water[2])-water[2])*(z-tile.z0)/size)/10
  for(const entry of waterways){
    const point=p=>[p.x,levelAt(entry,p.y),p.y]
    polygon(entry[1],(a,b,c)=>clipped.face(point(a),point(b),point(c),null,0xffffff,water))
    paintArea(tile,entry[1],(j,start,end)=>{
      for(let i=start;i<end;i++) hidden.add(j*(count+1)+i)
    })
  }
  for(const [id,pieces] of tile.shore??[]) {
    // The source shoreline is clipped into 4 m cells, independent of the DEM.
    const ratio=4/stride,cells=size/4
    const i=(id%cells)*ratio,j=Math.floor(id/cells)*ratio
    const u=tile.x0+i*stride,v=tile.z0+j*stride
    for(let dz=0;dz<ratio;dz++)for(let dx=0;dx<ratio;dx++)hidden.add((j+dz)*(count+1)+i+dx)
    // Select the water polygon nearest this cell (separate harbour basins
    // and lock chambers can have entirely different water levels).
    let entry=waterways[0],distance=Infinity
    if(waterways.length>1)for(const w of waterways)for(const r of w[1]){
      for(let k=0;k<r.length;k+=2){
        const l=(k+2)%r.length
        const dx=r[l]/10-r[k]/10,dz=r[l+1]/10-r[k+1]/10
        const x=u+2-r[k]/10,z=v+2-r[k+1]/10
        const f=Math.max(0,Math.min(1,(x*dx+z*dz)/(dx*dx+dz*dz||1)))
        const d=(x-dx*f)**2+(z-dz*f)**2
        if(d<distance){entry=w;distance=d}
      }
    }
    // Sample the original TIN independently of the neighbour's load order.
    // The clipping stage always reserves the actual road volume.
    const height=(x,z)=>landHeight(x,z,false)
    for(const rings of pieces) {
      bankPatch(rings,u,v,height,z=>levelAt(entry,z),clipped,land[j*count+i]||0xbbae92,mesh?.top)
    }
  }
  return mesh?.finish()??cuts
}

// In small steps, so the ground of a tile can be laid over several frames.
export function* surfaceSteps(tile,batch) {
  const {x0,z0,areas}=tile
  const land=new Uint32Array(count*count)
  const waterways=[]
  for(const entry of areas) {
    const [kind,rings]=entry
    if(kind==='water'){waterways.push(entry);continue}
    const tint=kind==='green'?0x829954:kind==='bellecour'?0xd89a69:0xcbbfa7
    paintArea(tile,rings,(j,a,b)=>land.fill(tint,j*count+a,j*count+b))
  }
  const {h,openings}=relief(tile)
  // Unmapped ground that slopes is a bank, a garden or a hillside: grass.
  // Level ground between streets stays paved or gravelled.
  for(let j=0;j<count;j++)for(let i=0;i<count;i++){
    if(land[j*count+i])continue
    const k=j*(count+1)+i
    const low=Math.min(h[k],h[k+1],h[k+count+1],h[k+count+2])
    const high=Math.max(h[k],h[k+1],h[k+count+1],h[k+count+2])
    if(high-low>.42)land[j*count+i]=high-low>1.1?0x86975a:0x98a26c
  }
  const hidden=new Set()
  yield
  let cuts=streetBorders(tile)
  if (waterways.length) {
    cuts=bank(tile,batch,land,hidden,waterways,cuts)
    yield
  }
  let laid=0
  if(!batch.terrainMesh)for(const [k,tris] of cuts) {
    if(++laid%48===0)yield
    if(hidden.has(k)||openings?.has(k))continue
    hidden.add(k)
    const tint=land[Math.floor(k/(count+1))*count+k%(count+1)]||0xb9ae95
    for(let i=0;i<tris.length;i+=3)batch.face(tris[i],tris[i+1],tris[i+2],null,tint)
  }
  yield
  batch.relief(x0,z0,stride,count,h,land,0xb9ae95,openings,hidden,cuts,areas)
}

export function surface(tile,batch) {
  for(const step of surfaceSteps(tile,batch));
}

// Foundations must always reach the original bed, independently of the
// order in which the adjacent tiles have arrived.
const foundation=(x,z)=>landHeight(x,z,false)
// In small steps, so a tile can be built over several frames.
export function* streetSteps(tile,batch,asphalt) {
  const crossings = []
  for (let i = -1; i <= 1; i++) {
    for (let j = -1; j <= 1; j++) {
      const neighbour = terrain(tile.x0 + i * size, tile.z0 + j * size)
      crossings.push(...crosswalks(neighbour))
    }
  }
  for (const crossing of crosswalks(tile)) paintCrosswalk(crossing, batch)
  batch.stencils = paint
  paintArrows(tile,batch,crossings)
  priorities(tile,batch,crossings)
  let n=0
  for(const q of roadTiles.get(tile.key) || []) {
    batch.inspectSegment?.(q)
    streetSurface(q, batch, asphalt, crossings, foundation)
    if(q.bridge||q.tunnel)structure(q,batch,foundation)
    if(++n%5===0)yield
  }
}
export function streets(tile,batch,asphalt) {
  for(const step of streetSteps(tile,batch,asphalt));
}
export { paths, pathSteps } from './paths.js'
