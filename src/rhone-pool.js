// Centre nautique Tony-Bertrand, Quai Claude-Bernard, after the 2015
// renovation. One set of dimensions feeds the street, skyline and collision
// meshes. No photos, terrain grids or point clouds are shipped with it.
import * as T from 'three'
import { litPane } from './window-light.js'
import { tileId } from './lyon.js'
import { poolEdge, poolUV, poolXYZ } from './rhone-pool-ground.js'
import { datum, east, west as apronEdge } from './map/rhone-pool-ground.js'
import { lights, north, south, paddling, splash, wings } from './map/rhone-pool.js'

export const rhonePoolKey=tileId(datum.x,datum.z)
const deck=datum.apron, pi=Math.PI, tau=2*pi
const white=0xf6f5eb, cement=0xddd4bf, pale=0xefe9d9, shade=0xb6ac9c,
  sand=0xe5c9ad, inox=0x99a9b0, steel=0x506270, charcoal=0x2c363e,
  aqua=0x47c3d6, dark=0x174366, cobalt=0x28649d, gold=0xe7c882
const rect=(a,b,c,d)=>[[a,b],[c,b],[c,d],[a,d]]
const disk=(u,v,r,n=12)=>Array.from({length:n},(_,i)=>[u+r*Math.cos(i*tau/n),v+r*Math.sin(i*tau/n)])
// Inside the north bend the plinth is set back from the survey breakline.
// Retain the full turning clearance at the end of the service lane.
const west=apronEdge.map(([v,u])=>[v,u+Math.max(0,1.18-Math.abs(v+209)*.172)])
const rim=west.map(([v,u])=>[u,v]).concat(east.map(([v,u])=>[u,v]).reverse())
const hall=rect(8.42,-31.25,23.92,33.76)
const ribPositions=[-14,-7.9,-1.8,4.3,10.4,16.5]
const ends=(points,f)=>{
  for(let i=1;i<points.length;i++)f(points[i-1],points[i],i)
}
const closed=points=>[...points,points[0]]
const xyz=([u,y,v])=>poolXYZ(u,y,v)
const offset=([u,v],y)=>[u,y,v]
const distance=([u,v],[p,q])=>Math.hypot(u-p,v-q)
const mix=(a,b,t)=>a.map((x,i)=>x+t*(b[i]-x))
function span(a,b,r) {
  const scale=r/distance(a,b),u=(a[1]-b[1])*scale,v=(b[0]-a[0])*scale
  return [[a[0]+u,a[1]+v],[a[0]-u,a[1]-v],[b[0]-u,b[1]-v],[b[0]+u,b[1]+v]]
}

// CityGML stores the four towers and pavilion together as one 311 m object.
// Match by measured bounds, never by order in a compressed model array.
export function isRhonePoolModel(tile,xyz) {
  if(tile.key!==rhonePoolKey)return false
  let head=Infinity,tail=-Infinity,top=-Infinity
  for(let i=0;i<xyz.length;i+=3) {
    const [u,v]=poolUV(xyz[i]/10,xyz[i+2]/10)
    if(u< -16||u>26)return false
    head=Math.min(head,v)
    tail=Math.max(tail,v)
    top=Math.max(top,xyz[i+1]/10)
  }
  return Math.abs(head+168.5)<2&&Math.abs(tail-142.8)<2&&Math.abs(top-195.1)<2
}

export function isRhonePoolFence(x,z,style) {
  if(style!==4||x<230||x>460||z<245||z>622)return false
  const [u,v]=poolUV(x,z)
  if(v< -223||v>165)return false
  if(Math.abs(v-1.3)<40&&u>20&&u<24.5)return true
  const left=poolEdge(apronEdge,v),right=poolEdge(east,v)
  return Math.abs(u-left)<2||Math.abs(u-right)<2||
    (v< -220&&u>left-2&&u<right+1)
}

// Replace only the internal stairs and the small footbridge over the entry
// channel. Public riverside walking and cycling paths keep their own grades.
export function isRhonePoolPath(kind,points) {
  if((kind!=='steps'&&kind!=='footway')||points[0]<2700||points[0]>3600||
    points[1]<4100||points[1]>5300)return false
  for(let i=0;i<points.length;i+=2) {
    const [u,v]=poolUV(points[i]/10,points[i+1]/10)
    if(!((u> -2&&u<8&&Math.abs(v-1.3)<35)||(u>7.5&&u<16&&v>57&&v<65)))return false
  }
  return true
}

// Upper landing. Follow the measured quay profile and clear the largest
// remaining DEM sample across the coping. At the south end the upper path
// drops by two metres towards Pont de l'Université.
const wallHeights=[
  [-222,170.01],[-180,169.32],[-150,168.94],[-120,168.56],[-104,168.31],
  [-90,168.24],[-72,168.12],[-38.5,168.06],[41,167.98],[80,167.92],
  [100,167.98],[120,168.04],[135.8,168.11],[140,168.23],[157,168.23],
  [159,167.46],[161,166.58],[163,166.1],[164,166.1]
]
const quay=v=>poolEdge(wallHeights,v)

const landingWidth=v=>v<=135.8?2.54:Math.min(3.35,2.54+(v-135.8)*.2)
// Only called for off-road tyre contacts. Use the same narrow concrete
// return that hides the upper bank of the DEM, including on the bend.
export function rhonePoolSurface(x,z,h) {
  if(x<231||x>456||z<250||z>614)return h
  const [u,v]=poolUV(x,z)
  if(v< -222||v>164)return h
  if(v>=-31.25&&v<=33.76&&u>=23.9&&u<=26.68) {
    const step=Math.min(4,Math.max(0,Math.floor((u-24.1)/.51)))
    return Math.max(h,168.655-step*.132)
  }
  const edge=poolEdge(east,v)
  if((v<=-38.5||v>=41)&&u>=edge-.19&&u<=edge+landingWidth(v))return Math.max(h,quay(v))
  if(u>=poolEdge(west,v)&&u<=edge)return Math.max(h,deck)
  return h
}

export function addRhonePoolSolids(tile,add) {
  if(tile.x0>460||tile.x0<0||tile.z0>620||tile.z0<240)return
  function footprint(points,base,top) {
    const ring=points.flatMap(([u,v])=>{
      const [x,,z]=poolXYZ(u,0,v)
      return [x*10,z*10]
    })
    let x=0,z=0
    for(let i=0;i<ring.length;i+=2){x+=ring[i];z+=ring[i+1]}
    if(tile.key===tileId(x/(5*ring.length),z/(5*ring.length)))add([ring],base,top)
  }
  // Foundations follow the actual outer fence. Do not collide with the
  // whole deck, the open gallery below the canopy, or an entire mast crown.
  ends(closed(rim),(a,b)=>{
    const towardsStreet=Math.min(a[0],b[0])>11.5
    const n=Math.ceil(distance(a,b)/12)
    for(let i=0;i<n;i++) {
      const p=mix(a,b,i/n),q=mix(a,b,(i+1)/n)
      const height=towardsStreet?quay((p[1]+q[1])/2)+1.2:deck+1.8
      footprint(span(p,q,towardsStreet?.22:.18),162,height)
    }
  })
  for(const [u,v] of lights)footprint(disk(u,v,1.52),deck-.28,175.1)
  for(const v of ribPositions)footprint(rect(-4.4,v-.17,3.31,v+.17),deck-.16,168.42)
  for(const z of [-2.32,4.87])footprint(rect(26.56,z-.46,26.98,z+.46),167.89,170.43)
  for(const v of [-13.53,-1.69,4.22,16.04])footprint(rect(24.57,v-.05,26.83,v+.05),168,169.5)
  for(const wing of wings)footprint(wing,deck-.32,168.61)
  footprint(hall,deck-.34,173)
  footprint(rect(3.31,-18.48,8.42,20.99),deck-.34,168.61)
  for(const sign of [-1,1]) {
    const v=1.255+32.505*sign
    footprint(rect(20.5,v,23.9,v+7.25*sign),167.45,170.8)
  }
}

// Geometry helpers take local (cross-quay, altitude, downstream) metres.
// Hardware is instanced, flat surfaces are indexed by material in the tile.
function kit(batch,far,uniforms) {
  function face(a,b,c,d,tint,material){
    batch.face(xyz(a),xyz(b),xyz(c),d?xyz(d):null,tint,material)
  }
  function box(u,y,v,w,h,d,tint,turn=0,shape='box',pitch=0,roll=0) {
    batch.prop(...poolXYZ(u,y,v),w,h,d,tint,turn+datum.bearing,shape,pitch,roll)
  }
  function bar(a,b,width,tint,thickness=width) {
    const [u,y,v]=b.map((p,i)=>p-a[i])
    const run=Math.hypot(u,v)
    box(...mix(a,b,.5),Math.hypot(run,y),thickness,width,tint,
      Math.atan2(v,u),'box',0,Math.atan2(y,run))
  }
  function panel(a,b,h,k,tint,material) {
    face(offset(a,h),offset(a,k),offset(b,k),offset(b,h),tint,material)
  }
  function pane(a,b,low,top,tint,material=litPane(xyz(offset(mix(a,b,.5),(low+top)/2)),'hall')) {
    panel(a,b,low,top,tint,material)
  }
  function splitPane(u,v,half,low,top,tint) {
    const material=litPane(poolXYZ(u,(low+top)/2,v),'hall')
    for(const s of [-1,1])pane([u,v+s*.04],[u,v+s*half],low,top,tint,material)
  }
  function lid(poly,y,tint,holes=[],material) {
    const rings=[poly,...holes].map(ring=>ring.map(([x,z])=>new T.Vector2(x,z)))
    const triangles=T.ShapeUtils.triangulateShape(rings[0],rings.slice(1))
    const points=[poly,...holes].flat().map(pt=>offset(pt,y))
    for(const [a,b,c] of triangles)face(points[a],points[c],points[b],null,tint,material)
  }
  function sides(poly,y,h,tint) {
    ends(closed(poly),(a,b)=>panel(a,b,y,h,tint))
  }
  function rail(a,b,y,h=1.04,spacing=2,tint=white) {
    bar(offset(a,y+h),offset(b,y+h),.064,tint)
    if(far)return
    const n=Math.ceil(distance(a,b)/spacing)
    bar(offset(a,y+.17),offset(b,y+.17),.036,tint)
    bar(offset(a,y+h*.54),offset(b,y+h*.54),.032,tint)
    for(let i=0;i<n;i++)box(...offset(mix(a,b,i/n),y+h/2),.052,h,.052,tint)
  }
  return {face,box,bar,panel,pane,splitPane,lid,sides,rail,far,uniforms}
}

// Shared animation and day/night uniforms from the Rhône. The pools have
// their own clear, pale, stainless-steel bottom and short ripples. Opaque
// shading avoids drawing the river, terrain or fog through the pool floor.
const materials=new WeakMap()
const still={time:{value:0},daylight:{value:1},sun:{value:new T.Vector3(0,1,0)},direct:{value:0}}
function finishes(shared=still) {
  if(materials.has(shared))return materials.get(shared)
  const surface=()=>new T.MeshLambertMaterial({vertexColors:true,side:T.DoubleSide,flatShading:true})
  const water=surface(),lit=surface(),apron=surface(),screen=surface()
  function local(shader) {
    shader.vertexShader='varying vec3 bankPoint;\n'+shader.vertexShader.replace(
      '#include <begin_vertex>','#include <begin_vertex>\n bankPoint=position;')
    shader.fragmentShader='varying vec3 bankPoint;\n'+shader.fragmentShader
  }
  // The driving shadow map covers only a 78 m square. Project these four
  // large discs analytically onto the distant apron as the sun moves, and
  // use the same positions for warm illumination after sunset.
  function lighting(shader) {
    shader.uniforms.day=shared.daylight
    shader.uniforms.sunRay=shared.sun??still.sun
    shader.uniforms.sunPower=shared.direct??still.direct
    shader.fragmentShader='uniform float day, sunPower; uniform vec3 sunRay;\n'+shader.fragmentShader
  }
  const frame=`
    vec2 delta=bankPoint.xz-vec2(${datum.x.toFixed(2)},${datum.z.toFixed(2)});
    vec2 axis=vec2(${Math.cos(datum.bearing)},${Math.sin(datum.bearing)});
    vec2 p=vec2(dot(delta,axis),dot(delta,vec2(-axis.y,axis.x)));
  `
  const project=`
    vec2 shift=vec2(dot(sunRay.xz,axis),dot(sunRay.xz,vec2(-axis.y,axis.x)))/max(.18,sunRay.y);
    vec2 onCrown=p+shift*29.2;
    float shadow=0.,lamps=0.;
    ${lights.map(([u,v])=>`{
      vec2 tower=vec2(${u},${v});
      shadow=max(shadow,1.-smoothstep(5.1,6.6,length(onCrown-tower)));
      lamps=max(lamps,1.-smoothstep(1.,46.,length(p-tower)));
    }`).join('\n')}
    outgoingLight*=1.-.32*sunPower*shadow*smoothstep(32.,48.,length(cameraPosition-bankPoint));
    outgoingLight+=diffuseColor.rgb*vec3(.39,.342,.248)*lamps*(1.-smoothstep(.15,.55,day));
  `
  // Broom-finished concrete, 4 m expansion joints and shade under the gallery.
  apron.onBeforeCompile=shader=>{
    local(shader)
    lighting(shader)
    shader.fragmentShader=shader.fragmentShader.replace('#include <color_fragment>',`
      #include <color_fragment>
      ${frame}
      vec2 joints=abs(fract(p*.25+.5)-.5)*4.;
      vec2 edgeWidth=clamp(fwidth(p),vec2(.012),vec2(.18));
      vec2 seam=1.-smoothstep(vec2(.0),edgeWidth*1.14,joints);
      float grain=fract(52.982*fract(dot(floor(p*22.),vec2(.06711,.005837))));
      float panel=fract(38.732*fract(dot(floor(p*.25),vec2(.4117,.3382))));
      float visibility=1.-smoothstep(15.,120.,length(bankPoint-cameraPosition));
      float under=(1.-smoothstep(17.,23.,abs(p.y-1.25)))*smoothstep(-11.,4.,p.x);
      diffuseColor.rgb*=.994+.04*(panel-.5)+visibility*(.077*(grain-.5)-.15*max(seam.x,seam.y))-.18*under;
    `).replace('#include <opaque_fragment>',project+'\n#include <opaque_fragment>')
  }
  // Thousands of curled anti-climb bars would cost more triangles than
  // the rest of the site. Cut slits in a folded sheet at close range.
  screen.onBeforeCompile=shader=>{
    local(shader)
    shader.fragmentShader=shader.fragmentShader.replace('#include <color_fragment>',`
      #include <color_fragment>
      ${frame}
      float strip=p.y+.31*p.x*step(126.,p.y)+.11*bankPoint.y;
      float spacing=abs(fract(strip*6.)-.5);
      if(spacing>mix(.112,.5,smoothstep(58.,108.,length(cameraPosition-bankPoint))))discard;
      diffuseColor.rgb*=mix(1.,.51,smoothstep(50.,110.,length(cameraPosition-bankPoint)));
    `)
  }
  water.onBeforeCompile=shader=>{
    local(shader)
    lighting(shader)
    shader.uniforms.seconds=shared.time
    shader.fragmentShader='uniform float seconds;\n'+
      shader.fragmentShader.replace('#include <opaque_fragment>',`
        ${frame}
        float irregular=1.42*sin(dot(p,vec2(1.47,.66))+seconds)+.55*cos(p.y*1.25-seconds*1.5);
        float ripple=sin(dot(p,vec2(4.2,3.8))+seconds*1.6+irregular)
           +sin(dot(p,vec2(-2.2,8.7))-seconds*2.7-irregular*.56);
        float fine=sin(dot(p,vec2(12.,-7.5))+seconds*2.2+ripple*2.17);
        vec3 eye=normalize(cameraPosition-bankPoint);
        float edge=pow(1.-clamp(abs(eye.y)+.018*ripple,0.,1.),4.);
        float foam=pow(max(0.,(ripple+.94*fine)/2.94),8.);
        float lod=1.-smoothstep(80.,225.,length(cameraPosition-bankPoint));
        outgoingLight=outgoingLight*(.84+.058*ripple*lod)+diffuseColor.rgb*(.14+.068*(1.-day));
        outgoingLight+=day*(vec3(.39,.5,.5)*edge+vec3(.24,.38,.42)*foam*lod);
        ${project}
        #include <opaque_fragment>`)
  }
  lit.onBeforeCompile=shader=>{
    shader.uniforms.day=shared.daylight
    shader.fragmentShader='uniform float day;\n'+shader.fragmentShader.replace(
      '#include <opaque_fragment>',
      `float lamp=1.-smoothstep(.18,.7,day);
       if(diffuseColor.r<.47)outgoingLight*=mix(vec3(1.),vec3(.39,.81,1.31),1.-lamp);
       outgoingLight+=diffuseColor.rgb*lamp*1.65;
       #include <opaque_fragment>`)
  }
  const result={water,lit,apron,screen}
  materials.set(shared,result)
  return result
}

function perimeter(k) {
  const {face,box,bar,rail,far}=k
  const wall=(a,b,h1,h2,tint)=>face(offset(a,deck),offset(b,deck),offset(b,h2),offset(a,h1),tint)
  if(far) {
    ends(west,([v,u],[q,p])=>wall([u,v],[p,q],deck+1.53,deck+1.53,shade))
    ends(east,([v,u],[q,p])=>wall([u,v],[p,q],quay(v),quay(q),cement))
    wall([west[0][1],-222],[east[0][1],-222],deck+2,deck+2,cement)
    for(const [a,b] of [[-217,-53.6],[56.19,135.8]]) {
      face([15.46,deck,a],[15.46,deck,b],[20.41,deck+1.62,b],[20.41,deck+1.62,a],pale)
    }
    return
  }
  // River side. A low concrete sill and continuous white metal screen.
  ends(west,([v,u],[q,p])=>{
    const a=[u,v],b=[p,q],h=deck+1.51
    const screen=finishes(k.uniforms).screen
    const strip=(x,y,s,t)=>face([u+x,y,v],[p+x,y,q],[p+s,t,q],[u+s,t,v],white,screen)
    bar(offset(a,deck+.19),offset(b,deck+.19),.38,pale,.43)
    strip(0,deck+.39,0,h-.39)
    strip(0,h-.39,-.21,h-.1)
    strip(-.21,h-.1,-.38,h)
    bar([u-.38,h,v],[p-.38,h,q],.058,white)
    bar([u,h-.39,v],[p,h-.39,q],.047,inox)
    const n=Math.ceil(distance(a,b)/3.35)
    for(let i=0;i<n;i++) {
      const [x,z]=mix(a,b,i/n)
      box(x-.06,deck+.71,z,.077,1.49,.077,white)
    }
  })
  // North-end screen and the bleachers against the high quay. The back
  // wall changes in height by two metres towards Pont de la Guillotière.
  const outerNorth=west[0][1]
  wall([outerNorth,-222],[20.54,-222],deck+2,deck+2,cement)
  rail([outerNorth,-222],[20.54,-222],deck+2,1.05,2.5)
  box(4.66,165.39,-220.96,29.58,2.13,2.22,cement)
  box(4.66,166.49,-220.96,29.67,.11,2.31,pale)
  for(let i=0;i<2;i++)box(9.34,165.61+i*.51,-218.2-i*.94,1.37,.64,1.03,pale)
  for(const [a,b] of [[-217,-53.6],[56.19,135.8]]) {
    for(let i=0;i<4;i++) {
      const y=deck+.195+i*.39
      box(15.85+i*.91,y-.24,(a+b)/2,.93,.87,b-a,i%2?pale:cement)
      box(15.42+i*.91,y+.18,(a+b)/2,.075,.05,b-a,white)
    }
  }
  for(let i=0;i<4;i++)box(13.71,deck+.195+i*.39,-217.45-i*.91,11.38,.39,.94,pale)
  function support(a,b) {
    // At the southern elbow, the landing becomes a wedge with the
    // riverside retaining wall. Follow its taper down to the last step.
    const n=Math.ceil(distance(a,b)/(a[1]>=135.8?1.5:7.5))
    for(let j=0;j<n;j++) {
      const p=mix(a,b,j/n),q=mix(a,b,(j+1)/n)
      const h1=quay(p[1]),h2=quay(q[1])
      const front=([u,v])=>[v<135.8?u-1.67:Math.max(poolEdge(west,v)+.04,u-2.65),v]
      const back=([u,v])=>[u+landingWidth(v),v]
      wall(front(p),front(q),h1,h2,cement)
      face(offset(front(p),h1),offset(back(p),h1),offset(back(q),h2),offset(front(q),h2),pale)
      face(offset(back(p),h1),offset(back(q),h2),offset(back(q),deck),offset(back(p),deck),shade)
      bar(offset(p,h1+.12),offset(q,h2+.12),.41,pale,.24)
      if(a[1]>=135.8)bar(offset(front(p),h1),offset(front(q),h2),.12,white,.15)
      if(j%2===0&&Math.abs(q[1]-p[1])>5) {
        const [u,v]=front(mix(p,q,.5))
        const y=(h1+h2)/2
        box(u-.03,y-.76,v,.17,1.38,.67,pale)
        box(u-.12,y-.93,v,.063,.38,.32,steel)
        box(u-.17,y-.93,v,.071,.27,.25,inox)
        bar([u-.085,y-.26,p[1]],[u-.085,y-.26,q[1]],.23,white,.18)
      }
      for(const h of [.42,.84,1.23])bar(offset(p,h1+h),offset(q,h2+h),.065,steel)
      const count=Math.ceil(distance(p,q)/1.9)
      for(let l=0;l<count;l++){
        const [u,v]=mix(p,q,l/count)
        box(u,quay(v)+.72,v,.062,1.06,.062,steel)
      }
    }
  }
  for(const [a,b] of [[-222,-38.5],[41,135.8]])support([poolEdge(east,a),a],[poolEdge(east,b),b])
  ends(east.slice(2),(a,b)=>support([a[1],a[0]],[b[1],b[0]]))
  for(const [a,b] of [[-38.5,-31.25],[33.76,41]]) {
    box(22.18,169.29,(a+b)/2,3.46,2.88,Math.abs(b-a),cement)
    box(22.18,170.74,(a+b)/2,3.67,.17,Math.abs(b-a)+.24,pale)
    for(let i=0;i<3;i++)box(23.93,169.4,Math.min(a,b)+1.55+i*2.14,.075,2.36,2,steel)
  }
}

// The supports are vertical. Six curved ribs stepping out over the gallery
// are what give the exterior its characteristic sloping silhouette.
function gallery(k) {
  const {bar,face,box,rail,far}=k
  const ribs=ribPositions
  const slope=u=>175.87-.127*u
  const fin=[[-13.16,178.97],[-11.26,176.27],[-9.09,172.91],[-6.51,169.75],
    [-4.26,168.14],[-1.93,167.66],[.12,167.79],[2.12,168.47],[3.57,168.47],
    [3.57,167.8],[1.44,166.69],[.64,165.85],[.47,165.01],[1.12,164.41],
    [-.62,164.41],[-3.14,165.53],[-5.74,167.41],[-8.3,170.27],[-10.68,174.09],[-13.51,178.93]]
  for(const v of ribs) {
    const half=.17
    const profile=fin.map(([u,y])=>new T.Vector2(u,y))
    for(const sign of [-1,1]) {
      const p=fin.map(([u,y])=>[u,y,v+sign*half])
      for(const [a,b,c] of T.ShapeUtils.triangulateShape(profile,[]))face(p[a],p[b],p[c],null,pale)
    }
    ends(closed(fin),([u,y],[x,h])=>face([u,y,v-half],[x,h,v-half],[x,h,v+half],[u,y,v+half],cement))
    bar([-11.58,slope(-11.58)+.13,v],[10.23,slope(10.23)+.13,v],.34,pale,.37)
    bar([10.23,slope(10.23)+.13,v],[14.54,172.94,v],.34,pale,.34)
  }
  const band=(a,b,c,d,material)=>{
    const top=(u,v)=>[u,slope(u),v],bottom=(u,v)=>[u,slope(u)-.42,v]
    face(top(a,b),top(a,d),top(c,d),top(c,b),material??cement)
    face(bottom(a,b),bottom(a,d),bottom(c,d),bottom(c,b),material??shade)
  }
  for(let i=-1;i<ribs.length;i++){
    const a=ribs[i]??-20.28,b=ribs[i+1]??22.78
    const outer=i===-1||i===ribs.length-1
    if(outer) {
      const left=i<0?-18.35:16.5,right=i<0?-14:20.9
      const z=x=>i<0?a+1.93*(x+11)/23.25:b-1.88*(x+11)/23.25
      const rim1=i<0?b:a
      for(const down of [0,.42]) {
        const at=(u,v)=>[u,slope(u)-down,v]
        face(at(-11,z(-11)),at(-11,rim1),at(12.25,rim1),at(12.25,z(12.25)),down?shade:cement)
      }
      bar([-11,slope(-11)-.18,z(-11)],[12.25,slope(12.25)-.18,z(12.25)],.16,pale,.47)
      if(!far)bar([12.25,174.05,left],[12.25,174.05,right],.12,steel,.47)
    }else{
      band(-11,a,-2.36,b)
      band(-2.36,a,7.99,a+1.58)
      band(-2.36,b-1.58,7.99,b)
      band(7.99,a,12.25,b)
      band(-2.36,a+1.58,7.99,b-1.58,0xb6ccd1)
      if(!far) {
        for(let l=0;l<=8;l++){
          const x=-2.36+10.35*l/8
          for(const d of [.045,-.457])bar([x,slope(x)+d,a+1.58],[x,slope(x)+d,b-1.58],.061,steel)
        }
        for(const z of [a+1.58,b-1.58])bar([-2.36,slope(-2.36)+.05,z],[7.99,slope(7.99)+.05,z],.085,steel,.1)
      }
    }
    box(-11.02,slope(-11)-.21,(a+b)/2,.17,.45,b-a,pale)
  }
  box(12.21,173.55,1.25,.25,1.58,39.27,shade)
  box(5.78,168.33,1.25,5.23,.56,39.54,pale)
  box(5.84,166.4,1.25,5.05,4.15,39.47,cement)
  if(!far)for(let i=0;i<17;i++){
    const v=-17.1+i*2.29
    k.splitPane(3.2,v,.985,165.97,167.315,steel)
    box(3.21,165.9,v,.22,.11,2.25,white)
    box(3.16,166.63,v,.09,1.37,.061,gold)
  }
  box(4.94,168.6,1.25,6.96,.14,40.5,pale)
  rail([1.52,-19],[1.52,21.5],168.64,1.17,1.34)
  if(!far)for(let i=0;i<106;i++)box(1.52,169.19,-18.8+i*.38,.027,1.06,.031,white)
}

// Enamel nameplate and directory pylons. All lettering is rendered locally.
let nameplate
function entrance(k) {
  const {box,face}=k
  for(const z of [-2.32,4.87]) {
    box(26.77,169.19,z,.27,2.38,.83,charcoal)
    box(26.93,169.15,z,.065,1.43,.67,pale)
    box(26.93,170.08,z,.062,.27,.68,cobalt)
    for(let i=0;i<5;i++)box(26.971,169.58-i*.167,z,.035,.041,.44,steel)
    box(26.77,168.12,z,.48,.21,.97,inox)
  }
  if(typeof document==='undefined')return
  if(!nameplate) {
    const canvas=document.createElement('canvas')
    canvas.width=1024
    canvas.height=96
    const ctx=canvas.getContext('2d')
    ctx.fillStyle='#efe8d9'
    ctx.fillRect(0,0,1024,96)
    ctx.fillStyle='#304f59'
    ctx.textAlign='center'
    ctx.font='600 55px Arial, sans-serif'
    ctx.fillText('CENTRE NAUTIQUE  TONY BERTRAND',512,68,972)
    const map=new T.CanvasTexture(canvas)
    map.colorSpace=T.SRGBColorSpace
    nameplate=new T.MeshLambertMaterial({map})
  }
  face([24.37,172.36,3.98],[24.37,172.36,-1.47],[24.37,172.88,-1.47],[24.37,172.88,3.98],white,nameplate)
}

function pavilion(k) {
  const {lid,sides,rail,bar,box,far}=k
  for(const [index,wing] of wings.entries()) {
    const sign=index?1:-1
    const roof=index?0xddd0b6:0x687d50
    lid(wing,168.61,roof)
    sides(wing,deck-.35,168.61,pale)
    if(far)continue
    const outer=wing.slice(0,-1)
    ends(outer,(a,b,i)=>{
      bar(offset(a,168.46),offset(b,168.46),.36,white,.43)
      bar(offset(a,164.64),offset(b,164.64),.25,cement,.4)
      rail(a,b,168.64,1.05,1.48)
      const spanLength=distance(a,b)
      if(i===1) {
        const n=7
        for(let l=0;l<n;l++) {
          const [u,v]=mix(a,b,(l+.5)/n)
          k.splitPane(u-.083,v,1.19,166.24,167.37,0x6a8083)
          box(u-.09,166.18,v,.19,.09,2.52,white)
          box(u-.091,166.78,v,.11,1.17,.063,gold)
        }
      }else if(spanLength>1.3) {
        if(index&&i===10)return
        const angle=Math.atan2(b[1]-a[1],b[0]-a[0])
        const edge=t=>{
          const [u,v]=mix(a,b,t)
          return [u-sign*.085*Math.sin(angle),v+sign*.085*Math.cos(angle)]
        }
        k.pane(edge(.19/spanLength),edge(1-.19/spanLength),166.31,167.115,steel)
        box(...offset(mix(a,b,.5),166.25),spanLength-.2,.09,.22,white,angle)
      }
    })
    // Outside bridges link the upper changing rooms to the lower apron.
    const start=1.255+sign*20.32
    const n=24
    for(let i=0;i<n;i++) {
      const v=start+sign*(i+.5)*14.62/n
      const y=168.59-(i+1)*4.14/n
      box(.37,y-.15,v,2.15,.31,14.62/n+.013,cement)
      if(i%3===0)for(const u of [-.67,1.41])box(u,y+.51,v,.046,1.04,.046,steel)
    }
    for(const u of [-.69,1.43]){
      bar([u,168.31,start],[u,164.17,start+sign*14.62],.21,pale,.61)
      bar([u,169.61,start],[u,165.47,start+sign*14.62],.053,steel)
    }
    box(1.34,168.43,start-sign*.98,4.14,.36,2.12,pale)
    if(!index)continue
    // Round rooflight above the water entrance. The low colonnade below
    // shadows the canal leading into the outdoor 50 m pool.
    box(11.98,166.16,56.21,3.54,3.47,.16,dark)
    box(11.98,168.11,56.4,4.14,.36,.83,pale)
    box(11.98,169.04,47.41,4.91,.87,4.91,pale,0,'drum')
    // The circular rooflight sits over the indoor channel. The large
    // skylights in the outdoor gallery have no room beneath them.
    const centre=[11.98,169.516,47.41],sky=litPane(xyz(centre),'hall')
    const pt=(t,r)=>[centre[0]+r*Math.cos(t),centre[1],centre[2]+r*Math.sin(t)]
    for(let i=0;i<8;i++){
      const t=i*pi/4
      const a=pt(t+.015,2.19),b=pt(t+pi/8,2.19),c=pt(t+pi/4-.015,2.19)
      const inner=pt(t+pi/8,.095)
      k.face(inner,c,b,a,0x7fadb9,sky)
    }
    for(let i=0;i<4;i++) {
      const t=i*pi/4
      box(11.98,169.55,47.41,4.5,.06,.052,white,t)
    }
    for(const x of [6.9,15.95])for(const v of [36.5,39.8,43.1]){
      box(x,169.11,v,.92,.79,2.9,0x9f907c)
      for(let i=0;i<4;i++)box(x+(i%2-.5)*.51,169.47,v+Math.floor(i/2)*1.3-.68,.88,.92,1.34,0x758749,.21*i,'crown')
    }
    for(let j=0;j<3;j++) {
      const v=35.55+j*4.06
      box(10.98,169.42,v,1.51,.112,1.51,pale)
      box(10.98,169.02,v,.12,.87,.12,inox)
      for(let i=0;i<4;i++)box(10.98+Math.cos(i*pi/2)*1.13,169.02,v+Math.sin(i*pi/2)*1.13,.53,.74,.53,0x806344)
    }
  }
  // Street-facing vestibule. Slim champagne-coloured glazing bars are set
  // behind the projecting concrete fins, with a shallower mullion rhythm
  // along the secondary entrance. Thermal panels sit on top of the roof.
  lid(hall,172.94,0xccc6bc)
  sides(hall,deck-.45,172.94,cement)
  box(23.94,170.38,1.255,.13,3.62,64.99,steel)
  box(23.96,172.62,1.255,.79,.96,65.12,pale)
  box(24.18,172.14,1.255,.65,.16,65.15,white)
  if(far) {
    box(8.33,171.16,1.26,.2,5.16,39.48,0x4a626b)
    box(17.16,174.03,1.28,10.26,2.19,4.67,charcoal)
    for(const v of [-10.54,13.04])box(17.03,173.55,v,6.3,.16,16.9,steel)
    gallery(k)
    return
  }
  for(let i=0;i<=11;i++) {
    const v=-31.245+i*65/11
    box(24.03,170.61,v,1.34,5.63,.37,pale)
    box(21.86,173.08,v,5.16,.41,.37,pale)
    if(i===11)continue
    for(let j=0;j<6;j++) {
      const z=v+.676+.909*j
      const door=i===5&&j>=1&&j<=4
      const tint=door?0x37484e:((i+j)%3===1?0x57727a:0x65818a)
      box(24.1,170.31,z-.45,.141,3.53,.074,gold)
      // One interior per bay. Keep the low tinted glass, vision band
      // and transom together with gaps at the rails and door kick plate.
      const material=litPane(poolXYZ(24.078,170.3,z),'hall')
      const pane=(lo,hi,colour)=>k.panel([24.078,z+.406],[24.078,z-.406],lo,hi,colour,material)
      if(door){
        pane(168.99,169.56,0x395458)
        pane(169.62,170.06,0x395458)
      }else pane(168.69,170.16,0x4d6265)
      pane(door?170.06:170.3,170.884,tint)
      pane(171.005,171.92,door?0x788786:(j+i)%3===1?0x889390:0x6c8284)
      if(!door)box(24.08,170.23,z,.021,.12,.87,0x899e9d)
      if(door){
        box(24.15,169.59,z,.1,.047,.89,0xe5ca81)
        box(24.11,168.78,z,.09,.4,.9,0x927c58)
        box(24.188,169.71,z+(j%2?.32:-.32),.077,.64,.059,gold)
      }
    }
    box(24.1,170.94,v+2.96,.136,.092,5.54,gold)
    box(24.1,171.97,v+2.96,.136,.08,5.54,gold)
    box(24.36,172.22,v+2.96,.61,.12,5.38,white)
    if(i===5)continue
    const x=i<2||i>7?14.16:18.49
    box(x,173.54,v+3.25,6.34,.14,5.18,0x475465,0,'box',.063)
    for(let j=-2;j<=2;j++)box(x,173.63-j*.066,v+3.25+j*1.03,6.34,.034,.05,inox)
    for(const a of [-2.84,2.84])box(x+a,173.24,v+3.25,.1,.68,4.25,steel)
  }
  // The street landing is above the play area by more than four metres.
  for(let i=0;i<5;i++){
    const u=24.36+i*.51
    box(u,168.5-i*.132,1.26,.54,.31,65.05,cement)
    box(u+.226,168.642-i*.132,1.26,.07,.04,65.05,white)
  }
  for(const v of [-13.53,-1.69,4.22,16.04]) {
    bar([24.58,169.66,v],[26.8,169.04,v],.067,white)
    for(const u of [24.58,26.8])box(u,169.11-(u-24.58)*.28,v,.061,1.12,.061,white)
  }
  rail([24.61,-13.51],[24.61,-1.69],168.64,1.03)
  rail([24.61,4.22],[24.61,16.05],168.64,1.03)
  entrance(k)
  // Black louvred ventilation lantern at the apex of the hall.
  box(17.16,174.03,1.28,10.26,2.19,4.67,charcoal)
  for(let j=0;j<13;j++)box(17.16,173.22+j*.157,1.28,10.42,.049,4.84,steel)
  for(const sign of [-1,1]) {
    const v=1.255+sign*32.56
    for(let j=0;j<12;j++){
      const x=9+j*1.29
      box(x,170.37,v,.102,2.65,.18,gold)
      if(j<11)k.pane([x+.06,v+.04*sign],[x+1.23,v+.04*sign],169.065,171.675,0x73949b)
    }
  }
  // Ribbon of glazing under the river canopy.
  box(8.33,171.16,1.26,.2,5.16,39.48,0x4a626b)
  for(const v of [-24.57,27.07]) {
    for(let i=-5;i<=5;i++)box(8.28,170.47,v+i*1.04,.17,3.27,.063,inox)
    for(let i=-5;i<5;i++){
      const z=v+i*1.04,material=litPane(poolXYZ(8.3,170.46,z+.52),'hall')
      for(const [a,b] of [[168.855,171.18],[171.3,172.065]])
        k.panel([8.3,z+.043],[8.3,z+.997],a,b,0x567172,material)
    }
    box(8.27,171.24,v,.16,.098,11.68,white)
  }
  for(let i=0;i<=32;i++)box(8.21,171.16,-18.46+i*1.23,.14,5.16,.078,white)
  for(let i=0;i<3;i++)box(8.22,169.29+i*1.78,1.26,.16,.091,39.41,white)
  for(let i=0;i<32;i++) {
    const z=-18.46+i*1.23
    const material=litPane(poolXYZ(8.19,171.16,z+.615),'hall')
    for(const [a,b] of [[168.7,169.23],[169.35,171.01],[171.14,172.78],[172.91,173.69]])
      k.panel([8.17,z+.05],[8.17,z+1.18],a,b,i%6===0?0x597274:0x52727d,material)
  }
  gallery(k)
}

function mast(k,[u,v],index) {
  const {far,box,bar,face}=k
  const radial=(r,y,t)=>[u+Math.cos(t)*r,y,v+Math.sin(t)*r]
  // Four solid fluted bases open into slender concrete piers. The metal
  // lantern has a 12 m diameter, a tapered roof and a separate flagstaff.
  box(u,164.63,v,4.14,.36,4.14,cement,0,'drum')
  box(u,166.39,v,3,3.38,3,white,0,'drum')
  box(u,171.57,v,2.88,7.26,2.88,pale,0,'drum')
  for(let i=0;i<4;i++) {
    const yaw=pi*i/2
    box(...radial(1.34,171.53,yaw),.88,7.29,1.34,white,yaw)
    box(...radial(1.04,182.44,yaw),.51,14.67,.56,white,yaw)
    if(!far)box(...radial(1.78,171.53,yaw),.061,7.29,.17,cement,yaw)
  }
  for(const y of [175.26,181.85,187.33])box(u,y,v,2.41,.33,2.41,white,pi/4)
  if(!far) {
    for(let i=0;i<2;i++)box(u+i*.49-.24,182.65,v,.062,15.1,.07,inox)
    for(let i=0;i<30;i++)box(u,175.61+i*.485,v,.52,.034,.051,inox)
  }
  box(u,191.15,v,2.85,4.23,2.85,white,0,'drum')
  if(!far)for(let i=0;i<3;i++)for(let j=0;j<4;j++) {
    const yaw=j*pi/2
    box(...radial(1.43,190.18+i*.9,yaw),.051,.45,.53,steel,yaw)
  }
  const n=far?12:36
  for(let i=0;i<n;i++) {
    const a=i*tau/n,b=(i+1)*tau/n
    face(radial(0,193,a),radial(6,193,a),radial(6,193,b),null,pale)
    face(radial(6,193,a),radial(6,194.64,a),radial(6,194.64,b),radial(6,193,b),white)
    face(radial(6,194.64,a),radial(6,194.64,b),radial(0,195.39,b),null,white)
    if(!far)face(radial(5.18,192.97,a),radial(5.18,192.97,b),radial(6,192.97,b),radial(6,192.97,a),charcoal)
    face(radial(6.018,193,a),radial(6.018,193.105,a),radial(6.018,193.105,b),radial(6.018,193,b),0xd3be96,finishes(k.uniforms).lit)
  }
  const {lit}=finishes(k.uniforms)
  for(const [r,count,radius] of (far?[[5.44,12,.49]]:[[5.59,48,.21],[4.32,16,.31],[2.98,9,.42]])) {
    for(let i=0;i<count;i++) {
      const a=i*tau/count+.11,rim=radius*1.14
      const [x,y,z]=radial(r,192.93,a)
      if(!far)box(x,y,z,2*rim,.11,2*rim,charcoal,a)
      face([x-radius,192.86,z-radius],[x+radius,192.86,z-radius],
        [x+radius,192.86,z+radius],[x-radius,192.86,z+radius],0xffe6b6,lit)
    }
  }
  box(u,195.32,v,4.42,.34,4.42,pale,0,'drum')
  box(u,200.16,v,.148,10.43,.148,inox)
  if(!far) {
    box(u,205.36,v,.34,.34,.34,gold,0,'dome')
    for(let i=0;i<16;i++)bar(radial(2.16,195.5,i*pi/8),radial(2.16,195.5,(i+1)*pi/8),.07,steel)
  }
  const tricolour=index%2===1
  const flag=(x,y)=>[u-.06-1.56*x+.37*Math.sin(x*9)*x,
    204.83-5.31*y-1.55*x+.23*Math.sin(5.4*x)*y,
    v+2.55*x+.54*Math.sin(x*8)*x+.33*y*x]
  const folds=far?3:12
  for(let i=0;i<folds;i++){
    const a=i/folds,b=(i+1)/folds
    const tint=tricolour?[0x245ca0,white,0xeb3c42][Math.floor(a*3)]:0x2758a5
    face(flag(a,0),flag(a,1),flag(b,1),flag(b,0),tint)
  }
  if(!far&&!tricolour)for(let j=0;j<12;j++){
    const t=j*pi/6
    box(...flag(.48+.26*Math.cos(t),.51+.17*Math.sin(t)),.15,.16,.15,0xf6d04e,.37,'crown')
  }
}

const poolLevel=deck-.045
function bridge(k) {
  // Shallow removable bridge spanning the indoor access lane.
  const {box,bar,face}=k
  const arch=t=>deck+.1+.78*Math.sin(t*pi)
  let prev
  for(let i=0;i<=12;i++) {
    const t=i/12,u=8.31+t*6.92,y=arch(t),v=61.28+(u-8.31)*.29
    if(prev) {
      const [x,h,z]=prev
      face([x,h,z-.81],[u,y,v-.81],[u,y,v+.81],[x,h,z+.81],cement)
      for(const sign of [-1,1]) {
        const q=sign*.81
        bar([x,h-.08,z+q],[u,y-.08,v+q],.12,inox,.17)
        bar([x,h+1.04,z+q],[u,y+1.04,v+q],.059,inox)
        box(u,y+.51,v+q,.043,1.04,.043,inox)
      }
    }
    prev=[u,y,v]
  }
}

function ladder(k,u,v,side) {
  const {bar,box}=k
  for(const z of [-.28,.28]) {
    const bends=[[.55,0],[.55,.61],[.38,.83],[-.08,.83],[-.25,.67],[-.25,-.08]]
    ends(bends,([x,y],[p,q])=>bar([u+x*side,deck+y,v+z],[u+p*side,deck+q,v+z],.052,inox))
  }
  box(u+.31*side,deck+.037,v,.6,.068,.95,steel)
}

function chair(k,u,v,side) {
  const {box,bar}=k
  for(const x of [-.64,.64])for(const z of [-.68,.68]){
    bar([u+x,deck,v+z],[u+x*.72,deck+2.35,v+z*.74],.067,inox)
  }
  box(u,deck+1.85,v,1.21,.17,1.29,white)
  box(u+.34*side,deck+2.26,v,.16,.81,1.23,aqua)
  for(const z of [-.52,.52])bar([u+.44*side,deck+2.09,v+z],[u+.44*side,deck+3.68,v+z],.061,inox)
  box(u,deck+3.8,v,1.76,.11,1.88,0x88c4cf,0,'box',.05,-.16*side)
  for(let i=0;i<5;i++)box(u+.63*side,deck+.35+i*.32,v,.18,.047,1.07,steel)
}

function olympic(k) {
  const {box,bar,lid,far}=k
  const {water}=finishes(k.uniforms)
  const ink=(x,v,w,d)=>lid(rect(x-w/2,v-d/2,x+w/2,v+d/2),poolLevel+.019,dark,[],water)
  // Eight 2.5 m lanes in the measured 50 x 21 m basin. Dark Ts suggest
  // submerged markings through the water, distinct from the buoy ropes.
  for(let i=0;i<8;i++){
    const x=-8.79+i*2.5
    ink(x,96.22,.202,46.84)
    if(far)continue
    for(const sign of [-1,1]) {
      const v=96.22+25.44*sign
      ink(x,96.22+23.32*sign,.99,.201)
      if(sign===1&&i===6)continue // space taken by the springboard
      box(x,deck+.34,v,.38,.68,.43,inox)
      box(x,deck+.69,v,.63,.108,.62,0xf2cc48,0,'box',-.07*sign)
      box(x,deck+.33,v+.23*sign,.29,.26,.048,white)
      bar([x-.31,deck+.39,v-.36*sign],[x+.31,deck+.39,v-.36*sign],.048,inox)
    }
  }
  if(far)return
  for(let i=1;i<8;i++) {
    const x=-10.04+2.5*i
    const tint=i<2||i>6?0x287a82:i>=3&&i<=5?0xf8c43c:cobalt
    for(let j=0;j<10;j++) {
      const v=73.72+5*j
      box(x,poolLevel+.064,v,.084,.085,5,j===0||j===9?0xdc4936:tint)
      if(j>0)box(x,poolLevel+.071,v-2.5,.117,.11,.44,white)
    }
  }
  for(const u of [-10.54,10.46])for(const v of [76.85,96.22,115.7])ladder(k,u,v,Math.sign(u))
  for(const v of [84,109])chair(k,13.43,v,1)
  for(const v of [76.22,116.22]) {
    for(const u of [-11.01,10.92])box(u,deck+1.07,v,.059,2.14,.059,inox)
    bar([-11,deck+2.13,v],[10.92,deck+2.13,v],.025,inox)
    for(let i=0;i<31;i++){
      const x=-10.59+i*.69
      k.face([x-.21,deck+2.13,v],[x+.21,deck+2.13,v],[x,deck+1.81,v+.043],null,i%2?white:cobalt)
    }
  }
  // Springboard on the southern deck. Folded aluminium truss and side
  // rails follow the small platform seen in the 2023 survey.
  const u=6.32
  for(const x of [u-.67,u+.67]){
    box(x,deck+.69,123.43,.091,1.39,.12,inox)
    bar([x,deck,125],[x,deck+1.37,123.43],.067,steel)
    bar([x,deck+1.31,125],[x,deck+2.28,123.43],.055,inox)
    bar([x,deck+2.28,123.43],[x,deck+2.28,122.25],.055,inox)
    box(x,deck+1.81,122.25,.051,.99,.051,inox)
  }
  for(let i=0;i<5;i++)box(u,deck+.14+.27*i,124.87-.34*i,1.31,.1,.33,steel)
  box(u,deck+1.29,122.67,1.49,.18,2.59,white)
  box(u,deck+1.48,121.57,.79,.146,4.14,cobalt)
  box(u,deck+1.48,119.54,.8,.156,.18,white)
  for(const [x,v,a] of [[9.97,56.2,60.9],[13.62,56.19,62.01],[13.62,63.89,74.9],
    [9.97,62.85,70.99]])k.rail([x,v],[x,a],deck,.94,1.51,inox)
  for(const x of [10.22,13.28])box(x,poolLevel+.052,65.19,.15,.13,17.2,cobalt)
  box(11.98,166.01,56.34,2.84,2.24,.15,0x356474)
  box(11.98,165.09,56.47,2.68,.74,.15,0x588e98)
  box(15.06,167.59,56.36,2.11,.86,.12,charcoal)
  for(let i=0;i<3;i++)box(15.06,167.83-.22*i,56.43,.98,.054,.04,0xc84844)
  bridge(k)
}

function leisure(k) {
  const {box,bar,face,rail,far}=k
  // Four-lane stainless slide. The changing slope eases into a straight
  // run-out that ends below the waterline, with a stair on the west side.
  const profile=[[-53.85,168.23],[-55.5,168.23],[-58,167.59],[-65.3,165.97],
    [-68,165.41],[-70.6,164.74],[-72.95,164.47],[-74.6,164.36]]
  ends(profile,([v,y],[q,h])=>{
    for(let i=0;i<4;i++){
      const x=4.26+1.313*i
      face([x,y,v],[x+1.313,y,v],[x+1.313,h,q],[x,h,q],i%2?0xa4b4be:0xbccccf)
    }
    for(let i=0;i<=4;i++) {
      const x=4.26+1.313*i
      bar([x,y+.067,v],[x,h+.067,q],.152,white,.174)
    }
    for(const x of [4.23,9.52])face([x,deck,v],[x,y,v],[x,h,q],[x,deck,q],steel)
  })
  box(6.31,168.08,-54.23,7.09,.29,2.64,pale)
  for(const x of [3.23,9.3])box(x,166.28,-54.96,.21,3.8,.21,steel)
  rail([2.81,-53.12],[9.91,-53.12],168.2,1.03)
  rail([9.91,-53.12],[9.91,-55.66],168.2,1.03)
  if(far)return
  for(let i=0;i<19;i++)box(3.49,168.11-i*.197,-55.68-.366*i,1.28,.12,.375,inox)
  for(const x of [2.83,4.14]){
    for(const y of [168.01,169.21])bar([x,y,-55.6],[x,y-3.74,-62.59],.089,inox)
    for(let i=0;i<=4;i++)box(x,168.61-.93*i,-55.6-i*1.74,.048,1.23,.048,inox)
  }
  for(const x of [4.2,9.59])for(const v of [-62.6,-71.14])box(x,deck+1.49,v,.096,2.97,.096,steel)
  // Dividers and hydromassage alcoves in the family basin.
  function divider(pts) {
    ends(pts,(a,b)=>{
      bar(offset(a,deck+.094),offset(b,deck+.094),.43,steel,.31)
      bar(offset(a,deck+.261),offset(b,deck+.261),.41,pale,.063)
    })
  }
  const arc=(u,v,r,a,b,n)=>Array.from({length:n+1},(_,i)=>{
    const t=a+i*(b-a)/n
    return [u+Math.cos(t)*r,v+Math.sin(t)*r]
  })
  divider([[1.26,-133.47],[.42,-131.9],[-.01,-128.6],[-.02,-101.7],[.46,-99.41],[1.22,-97.85]])
  for(const v of [-128.16,-123.81,-116.11,-108.15,-103.85]){
    divider(arc(2.17,v,2.03,-pi*.14,pi,9))
    box(2.13,poolLevel+.013,v,2.92,.025,2.92,0xb6e5e9,0,'drum')
  }
  for(const v of [-126.15,-115.52,-104.82]){
    box(7.43,deck+.045,v,1.56,.31,5.61,inox)
    for(let i=0;i<7;i++){
      const z=v-2.43+i*.81
      box(7.43,deck+.21,z,1.53,.129,.15,steel)
      box(7.78,deck+.46,z,.18,.5,.069,white)
    }
  }
  divider([[1.77,-73.02],[1.75,-89.87],[2.12,-91.09],[3.3,-91.91],[4.58,-91.76],[10,-89.12]])
  for(let i=0;i<2;i++)divider([[2.03,-87.22+i*3.48],[9.73,-83.47+i*3.48]])
  for(const v of [-133.97,-111.92,-92.79,-81.75])ladder(k,11.67,v,1)
  for(const v of [-120.1,-92.34])chair(k,13.78,v,1)
  chair(k,-18.05,-129,-1)
  for(const x of [5.55,7.14]){
    box(x,165.37,-134.1,.14,1.98,.14,inox)
    box(x,166.34,-134.1,2.03,.22,2.03,cobalt,0,'drum')
  }
}

function splashPad(k) {
  const {box,bar,far}=k
  // Four small shaded areas beside the rubberised play surface.
  for(let i=0;i<4;i++){
    const u=-18.28+.86*i,v=-199.35+9.04*i
    box(u,167.21,v,4.8,.16,4.34,white,-.074,'box',0,.12)
    for(const z of [-1.85,1.85])for(const x of [-2,2])
      box(u+x,165.82+x*.06,v+z,.085,2.76+x*.12,.085,inox)
    if(!far) {
      box(u,deck+.4,v,1.38,.14,3.11,0xc49b76)
      for(const z of [-1.19,1.19])box(u,deck+.18,v+z,1.17,.41,.13,steel)
    }
  }
  for(const v of [-200.1,-176.76]) {
    box(9.58,deck+1.84,v,.18,3.68,.18,inox)
    box(9.58,deck+3.68,v,2.78,.41,2.78,0xe29d3e,0,'taper',pi)
    box(9.58,deck+3.94,v,.73,.19,.73,aqua,0,'drum')
    box(9.58,deck+.24,v,1.68,.35,1.68,0x479ec3,0,'drum')
  }
  if(far)return
  // A pair of warm-coloured splash islands, with sprays low to the ground.
  for(let i=0;i<2;i++){
    const u=-5.57,v=-199.34+i*18.49
    box(u,deck+.009,v,1.94,.04,2.83,0xeb7754,.4,'drum')
    for(const a of [-1,1]) {
      box(u+.7*a,deck+.031,v-.25,.98,.039,1.07,0xf4a949,0,'drum')
      box(u-.28*a,deck+.054,v-.65,.32,.052,.32,pale,0,'drum')
    }
  }
  for(let i=0;i<7;i++) {
    const v=-200+i*3.86,u=-5.44+Math.sin(i*1.65)*1.23
    box(u,deck+.027,v,.35,.043,.35,inox,0,'drum')
    for(const side of [-1,1]) {
      const top=[u+side*.19,deck+.67+.16*Math.cos(i),v+.12]
      bar([u,deck+.05,v],top,.027,0xbce9ef)
      box(...top,.073,.105,.068,white,0,'crown')
    }
  }
  // Entry steps and blue play rails in the shallow channel.
  for(let i=0;i<3;i++)box(8.42,deck+.009,-209.28+i*1.14,2.13,.061,.14,0x8db0b6)
  for(const v of [-190,-184])for(let i=0;i<8;i++){
    const arch=t=>[9.57+1.42*Math.cos(t),deck+1.54*Math.sin(t),v]
    bar(arch(i*pi/8),arch((i+1)*pi/8),.095,i<4?0xf4a832:cobalt)
  }
  // A shallow square foot bath and steel grating on the north landing.
  box(.1,deck+.02,-219.16,4.88,.085,3.21,0x93d9df)
  for(let i=0;i<8;i++)box(5.47+i*.36,deck+.04,-219.21,.23,.09,3.16,shade)
}

function decks(k) {
  const {box,bar,far}=k
  if(far)return
  for(const pool of [north,south,paddling])ends(closed(pool),(a,b)=>{
    bar(offset(a,deck),offset(b,deck),.29,cobalt,.07)
    bar(offset(a,deck+.036),offset(b,deck+.036),.081,inox,.036)
  })
  // Low slatted loungers are scattered along the wide strips seen on the
  // aerial survey. Use the actual river-side bend to stay within the fence.
  const palette=[0xfff7ee,0x368392,0xe36f52,0xc4d8dd,0xebb651]
  function chaise(x,z,yaw,i) {
    const tint=palette[(7*i+2)%palette.length]
    const c=Math.cos(yaw),s=Math.sin(yaw)
    box(x,deck+.27,z,1.35,.105,.72,white,yaw)
    box(x-.91*c,deck+.48,z-.91*s,.69,.1,.72,white,yaw,'box',0,-.63)
    for(const d of [-.54,.53])box(x+d*c,deck+.131,z+d*s,.089,.261,.67,shade,yaw)
    if(i%4) {
      box(x,deck+.341,z,1.18,.057,.59,tint,yaw)
      box(x+.37*c,deck+.377,z+.37*s,.101,.025,.59,white,yaw)
    }
  }
  for(let i=0;i<17;i++) {
    const z=-154+i*5.79
    if(Math.abs(z+129)<2.86)continue
    chaise(poolEdge(west,z)+1.83,z,.07*Math.cos(i*1.79),i)
  }
  for(let i=0;i<9;i++)chaise(-12.72,68.18+6.84*i,.06*Math.sin(i*2.7),i+2)
  for(let i=0;i<5;i++)chaise(-17+i*.87,-206.36+9.18*i,.69,i+5)
  for(let i=0;i<3;i++)chaise(-10+i*3.34,132.16+i*4.44,-.51,i)
  // Drainage strips, deck showers and summer access ropes.
  for(const v of [-160.3,-68.39,-52.22,57.16,68.61,127.59]){
    const end=v===57.16||v===-52.22||v===68.61?2.16:11.86
    const left=poolEdge(west,v)+.5
    box((left+end)/2,deck+.006,v,end-left,.023,.172,shade)
  }
  for(const [x,z] of [[-2.22,39.11],[-3.29,-41.43],[-1.42,-148.25],[9.2,131.01]]){
    box(x,deck+.048,z,2.16,.128,2.16,0xbdc8c8)
    box(x,deck+1.19,z,.13,2.38,.13,inox)
    for(const side of [-1,1]) {
      bar([x,deck+2.35,z],[x+.54*side,deck+2.27,z],.086,inox)
      box(x+.54*side,deck+2.21,z,.24,.084,.24,steel,0,'drum')
    }
  }
}

export function drawRhonePool(tile,batch,far=false,uniforms) {
  if(tile.key!==rhonePoolKey)return
  const k=kit(batch,far,uniforms)
  k.lid(rim,deck,sand,[north,south,paddling,splash],finishes(uniforms).apron)
  k.sides(rim,162.6,deck,shade)
  for(const pool of [north,south,paddling,splash]) {
    k.lid(pool,poolLevel,pool===splash?0x5782ac:pool===south?0x54b1ca:0x79becb,[],
      pool===splash?undefined:finishes(uniforms).water)
    k.sides(pool,deck-.1,deck,steel)
  }
  perimeter(k)
  pavilion(k)
  olympic(k)
  leisure(k)
  splashPad(k)
  decks(k)
  lights.forEach((point,i)=>mast(k,point,i))
}
