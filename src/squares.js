import * as T from 'three'
import { unzlibSync } from 'fflate'
import survey from './map/squares.js'
import { landHeight, water, stride } from './terrain.js'
import { nearbySegments, walkWidth } from './road.js'
import { playerHalfLength, playerHalfWidth, clamp } from './physics.js'
import { tileId } from './lyon.js'
import { clip } from './polygons.js'
import { gardenObstacles, drawGarden } from './squares-garden.js'

const {bartholdi,jacobins,bellecour,axis}=survey
const squares=[bartholdi,jacobins,bellecour]
const sites=new Map()
const tau=2*Math.PI

// Terrace rectangles in decimetres along the measured water axis. Together
// the outer tables and planters form a single contact per seating island,
// rather than many mutually opposing impacts against the individual chairs.
const terraces=survey.terraces.map(([l,t,w,h,cols,rows])=>{
  const [x,z,dx,dz]=axis,pitch=Math.hypot(dx,dz)
  const offset=(u,v)=>[(u*dx-v*dz)/pitch,(u*dz+v*dx)/pitch]
  const [a,b]=offset((l+w/2)/10,(t+h/2)/10)
  function corners(u,v) {
    return [offset(-u,-v),offset(u,-v),offset(u,v),offset(-u,v)]
  }
  const foot=corners(w*5,h*5)
  const hull=corners(w*5-36,h*5-36)
  return {center:[x+a,bartholdi.center[1],z+b],foot,hull,cols,rows,w:w/10,h:h/10,offset}
})
const obstacles=[...squares,...terraces,...gardenObstacles]

// Take up any disagreement with the surveyed street on the side next to
// the kerb. Keep the opposite lip in its surveyed position. Apply the same
// affine transform to the statuary, the foundation and the collision hull.
function setback(x,base,z,outline) {
  let fit=null
  for(const q of nearbySegments(x,z,22)) {
    if(q.bridge||q.tunnel||Math.abs(q.a.y-base)>2.5)continue
    const u=x-q.a.x,v=z-q.a.z
    const t=u*q.dx+v*q.dz
    if(t<-.5||t>q.len+.5)continue
    const side=Math.sign(v*q.dx-u*q.dz)
    const nx=-q.dz*side,nz=q.dx*side
    const d=u*nx+v*nz
    const edge=(q.a.half??q.width)+walkWidth(q,side,clamp(t/q.len,0,1))+.15
    const offset=outline.map(([a,b])=>(a*nx+b*nz)/100)
    const near=Math.min(...offset),far=Math.max(...offset)
    const squeeze=(edge-d-near)/(far-near)
    if(squeeze>0&&squeeze<.27&&(!fit||fit.squeeze<squeeze))fit={squeeze,nx,nz,far}
  }
  return (a,b)=>{
    if(!fit)return [x+a,z+b]
    const {nx,nz,squeeze,far}=fit
    const shift=(far-a*nx-b*nz)*squeeze
    return [x+a+nx*shift,z+b+nz*shift]
  }
}

function site(model) {
  if(sites.has(model))return sites.get(model)
  const [x,y,z]=model.center
  const transform=model.top?(u,v)=>[u+x,v+z]:setback(x,y,z,model.cols?model.foot:model.hull)
  const project=([a,b])=>transform(a/100,b/100)
  const foot=model.foot.map(project),hull=model.hull.map(project)
  const levels=foot.map(([a,b])=>landHeight(a,b,false)).sort((a,b)=>a-b)
  let base=levels[Math.floor(levels.length*.82)]+.035
  if(model===jacobins) {
    // The DEM contains the foot of the fountain itself. Keep both
    // horizontal water tables clear without raising a drum of earth.
    for(let i=0;i<48;i++)for(const r of [2.7,4.4,6,7.5,8.75]) {
      const h=landHeight(x+r*Math.cos(i*tau/48),z+r*Math.sin(i*tau/48),false)
      base=Math.max(base,h-(r<5.4?.83:.16))
    }
  }
  const axes=hull.map(([a,b],i)=>{
    const [c,d]=hull[(i+1)%hull.length],len=Math.hypot(a-c,b-d)
    return [(b-d)/len,(c-a)/len]
  })
  const result={base,foot,hull,axes,transform}
  sites.set(model,result)
  return result
}

// The outer ring of the Jacobins is a small mapped body of water.
// Cars hit its masonry. It must not be treated as a sunken riverbed.
export function squarePool(x,z) {
  const [a,,b]=jacobins.center
  return (x-a)**2+(z-b)**2<14**2
}

function span(hull,x,z,a,b) {
  let low=Infinity,high=-Infinity
  for(const [u,v] of hull) {
    const d=(u-x)*a+(v-z)*b
    low=Math.min(low,d)
    high=Math.max(high,d)
  }
  return [low,high]
}

export function squareOccupied(x,z,radius=0) {
  return obstacles.some(model=>{
    const [a,,b]=model.center
    if(Math.abs(x-a)>16+radius||Math.abs(z-b)>16+radius)return false
    const {axes,hull}=site(model)
    return axes.every(([u,v])=>{
      const [low,high]=span(hull,x,z,u,v)
      return low<=radius&&high>=-radius
    })
  })
}

// A filled convex base prevents tunnelling through the middle. SAT against
// the player box gives the same contact convention as hitEnclosures().
export function squareContact(car) {
  let best
  obstacle:for(const model of obstacles) {
    const [x,,z]=model.center
    if(Math.abs(car.x-x)>17||Math.abs(car.z-z)>17)continue
    const {hull,axes,base}=site(model)
    const top=model.top??(model===bellecour?5:1.55)
    if(car.y+1.12<base-1||car.y+.12>base+top)continue obstacle
    const c=Math.cos(car.yaw),s=Math.sin(car.yaw)
    let depth=Infinity,nx,nz
    for(const [a,b] of [...axes,[c,s],[s,-c]]) {
      const [low,high]=span(hull,car.x,car.z,a,b)
      const reach=playerHalfWidth*Math.abs(a*c+b*s)+playerHalfLength*Math.abs(a*s-b*c)
      const overlap=reach+Math.min(high,-low)
      if(overlap<=0)continue obstacle
      if(overlap<depth) {
        const sign=high < -low ? 1 : -1
        depth=overlap
        nx=sign*a
        nz=sign*b
      }
    }
    const arm=clamp((z-car.z)*c-(x-car.x)*s,-playerHalfLength,playerHalfLength)
    if(!best||best.depth<depth)best={depth,nx,nz,arm}
  }
  return best
}

// Four baked contact tones per material, shared by the three sculptures.
const colors=[0xbcae9c,0xebe0cb,0xd7cec0,0x557973,0x7d9383,0x445850,
  0xe9dfca,0xfff1de,0xc9baa8,0xe6e1d8,0xf5f2e7,0xb5b0a7,0x79bdbd]
const palette=colors.flatMap(c=>[1,.935,.84,.72].map(t=>{
  const part=n=>Math.round((c>>n&255)*t)
  return part(16)<<16|part(8)<<8|part(0)
}))

let finishes
function materials() {
  if(finishes)return finishes
  const surface=()=>new T.MeshLambertMaterial({side:T.DoubleSide,vertexColors:true,flatShading:true})
  const sculpture=surface(),pool=surface(),paving=surface(),spray=surface()
  sculpture.userData.wall=true
  spray.transparent=true
  spray.depthWrite=false
  function local(shader) {
    shader.uniforms.seconds=water.uniforms.time
    shader.uniforms.day=water.uniforms.daylight
    shader.vertexShader='varying vec3 plaza;\n'+shader.vertexShader.replace(
      '#include <begin_vertex>','#include <begin_vertex>\n plaza=position;')
    shader.fragmentShader='varying vec3 plaza; uniform float seconds,day;\n'+shader.fragmentShader
  }
  pool.onBeforeCompile=shader=>{
    local(shader)
    shader.fragmentShader=shader.fragmentShader.replace('#include <opaque_fragment>',`
      vec2 p=plaza.xz;
      float swirl=sin(dot(p,vec2(1.7,-.82))+seconds*.86)+sin(p.y*3.-seconds*1.4);
      float wave=sin(p.x*4.+p.y*6.+seconds*2.15+swirl*1.65)
                +cos(p.y*7.-p.x*3.+seconds*1.35+sin(p.x*5.-seconds*.8));
      float rim=pow(1.-abs(normalize(cameraPosition-plaza).y),3.);
      float spark=pow(max(0.,wave*.5),9.)*(1.-smoothstep(25.,78.,length(cameraPosition-plaza)));
      outgoingLight=outgoingLight*(.88+wave*.035)+day*vec3(.44,.55,.63)*(.45*rim+.42*spark)
                    +vec3(.045,.15,.17)*(1.-day);
      #include <opaque_fragment>`)
  }
  spray.onBeforeCompile=shader=>{
    local(shader)
    shader.vertexShader='attribute vec2 photoUV; uniform float seconds; varying vec2 plume;\n'+shader.vertexShader.replace(
      'plaza=position;',`
       plume=photoUV;
       if(plume.y>=0.) transformed.y+=plume.x*(.31*sin(seconds*2.2+plume.y)+.075*sin(seconds*7.2+plume.y));
       plaza=transformed;`)
    shader.fragmentShader='varying vec2 plume;\n'+shader.fragmentShader.replace('#include <opaque_fragment>',`
      float sparkle=.5+.5*sin(dot(plaza,vec3(6.,22.,-2.))+seconds*15.);
      if(plume.y<0.) {
        float fall=-plume.y-1.;
        float u=plume.x+.026*sin(11.*fall-seconds*4.+plume.x*27.);
        float ripple=sin(21.*u+cos(3.*u)*1.8)*.21+sin(62.*u+fall)*.13;
        float foam=smoothstep(.86,1.,fall+.045*sparkle);
        outgoingLight=outgoingLight*.63+vec3(.28,.35,.37)*(.72+sparkle*.38+foam);
        diffuseColor.a=clamp(.42+ripple+.08*sparkle+foam*.6,.08,.91);
      }else{
        outgoingLight+=vec3(.23,.41,.42)*(.55+.55*sparkle);
        diffuseColor.a=.83;
      }
      #include <opaque_fragment>`)
  }
  paving.onBeforeCompile=shader=>{
    local(shader)
    shader.uniforms.axis={value:new T.Vector4(...axis)}
    shader.fragmentShader='uniform vec4 axis;\n'+shader.fragmentShader.replace('#include <color_fragment>',`
      #include <color_fragment>
      vec2 v=plaza.xz-axis.xy;
      float pitch=length(axis.zw);
      vec2 tangent=axis.zw/pitch;
      vec2 p=vec2(dot(tangent,v),dot(vec2(-tangent.y,tangent.x),v));
      vec2 uv=p/vec2(pitch/6.,pitch/9.);
      vec2 joint=abs(fract(uv)-.5);
      float lod=1.-smoothstep(26.,95.,length(cameraPosition-plaza));
      float grout=smoothstep(.472,.497,max(joint.x,joint.y));
      float variation=fract(sin(dot(mod(floor(uv),37.),vec2(12.,18.)))*127.);
      float band=abs(fract(p.x/pitch+.5)-.5)*pitch;
      float course=abs(fract(p.y/pitch+.5)-.5)*pitch;
      diffuseColor.rgb*=.94+variation*.09-grout*.16*lod;
      diffuseColor.rgb+=vec3(.081)*(1.-smoothstep(.07,.135,min(course,band)));
      float radius=length(vec2(p.x-pitch*clamp(floor(p.x/pitch+.5),0.,14.),p.y));
      float wet=1.-smoothstep(1.7,2.1,radius);
      diffuseColor.rgb*=1.-.41*wet;
      diffuseColor.rgb+=wet*vec3(.065,.098,.1)*pow(max(0.,sin(radius*21.-seconds*5.)),8.);`)
  }
  return finishes={sculpture,pool,paving,spray}
}

function monument(model,batch) {
  const {base,foot,transform}=site(model)
  const {sculpture,pool}=materials()
  const decoded=unzlibSync(Uint8Array.from(atob(model.data),c=>c.charCodeAt(0)))
  const data=new DataView(decoded.buffer,decoded.byteOffset,decoded.byteLength)
  const points=[]
  for(let i=0;i<model.vertices*6;i+=6) {
    const [x,z]=transform(data.getInt16(i,true)/200,data.getInt16(i+4,true)/200)
    points.push([x,base+data.getInt16(i+2,true)/200,z])
  }
  const start=model.vertices*6,paint=start+model.faces*6
  for(let k=0;k<model.faces;k++) {
    const i=start+6*k,tone=data.getUint8(paint+k)
    const vertex=d=>points[data.getUint16(i+d,true)]
    batch.face(vertex(0),vertex(2),vertex(4),null,palette[tone],tone>=48?pool:sculpture)
  }
  // Extend the continuous surveyed foot down through the pavement.
  for(let i=0;i<foot.length;i++) {
    const [a,b]=foot[i],[c,d]=foot[(i+1)%foot.length]
    const floor=Math.min(base-.2,landHeight(a,b,false)-.2,landHeight(c,d,false)-.2)
    batch.face([a,floor,b],[c,floor,d],[c,base+.008,d],[a,base+.008,b],
      model===bellecour?0xb7aea1:0xab987f)
  }
  if(model===bellecour)inscription(batch,points,base)
  else spills(batch,model,transform,base)
}

// Carrara marble and gilded lettering after the 2024 restoration.
// https://www.grandlyon.com/actualite/louis-xiv-se-remet-en-selle-place-bellecour
let gold
function inscription(batch,points,base) {
  if(typeof document==='undefined')return
  if(!gold) {
    const canvas=document.createElement('canvas')
    canvas.width=1024
    canvas.height=384
    const ctx=canvas.getContext('2d')
    ctx.textAlign='center'
    ctx.textBaseline='middle'
    for(const [text,h,y] of [['LOVIS XIV',133,85],['ROI DE FRANCE',83,212],['1638    1715',68,314]]) {
      ctx.font='bold '+h+'px Georgia, serif'
      ctx.fillStyle='#75532a'
      ctx.fillText(text,515,y+6)
      ctx.fillStyle='#e2b14e'
      ctx.fillText(text,512,y)
    }
    const map=new T.CanvasTexture(canvas)
    map.colorSpace=T.SRGBColorSpace
    gold=new T.MeshLambertMaterial({map,transparent:true,side:T.DoubleSide,depthWrite:false})
  }
  // Recover the long marble faces directly from the four top corners.
  const top=points.filter(p=>Math.abs(p[1]-base-3.985)<.002)
  for(let i=0;i<top.length;i++)for(let j=i+1;j<top.length;j++) {
    const [x,y,z]=top[i],[X,,Z]=top[j]
    const len=Math.hypot(X-x,Z-z)
    if(len<5.4||len>5.6)continue
    const side=(x+X)/2>bellecour.center[0]?1:-1
    const dx=(Z>z?-side:side)*(X-x)/len,dz=(Z>z?-side:side)*(Z-z)/len
    const pt=(u,v)=>[(x+X)/2+dx*u-dz*.018,y-v,(z+Z)/2+dz*u+dx*.018]
    batch.face(pt(-1.6,1.56),pt(1.6,1.56),pt(1.6,.36),pt(-1.6,.36),0xffffff,gold)
  }
}

function groundDetail(outline,batch,material,color,minimum=-Infinity) {
  const xs=outline.map(p=>p[0]),zs=outline.map(p=>p[1])
  const x0=Math.floor(Math.min(...xs)/stride)*stride,z0=Math.floor(Math.min(...zs)/stride)*stride
  const x1=Math.max(...xs),z1=Math.max(...zs)
  for(let x=x0;x<x1;x+=stride)for(let z=z0;z<z1;z+=stride) {
    const a=[x,z],b=[x+stride,z],c=[x+stride,z+stride],d=[x,z+stride]
    for(const tri of [[a,b,c],[a,c,d]]) {
      const cut=clip(tri,outline)
      if(!cut)continue
      const points=cut.map(([u,v])=>[u,Math.max(minimum,landHeight(u,v,false))+.027,v])
      for(let k=1;k+1<points.length;k++)batch.face(points[0],points[k+1],points[k],null,color,material)
    }
  }
}

// Short falling sheets around the chariot and beneath each upper bowl.
// These are stylised spills over the static measured lips. They are never
// used as vehicles' water contacts.
function spills(batch,model,transform,base) {
  function sheet(angle,width,start,end,high,low,phase) {
    function point(t,a) {
      const r=start+(end-start)*t
      const [x,z]=transform(r*Math.sin(a),r*Math.cos(a))
      return [x,base+high-(high-low)*t*t,z]
    }
    for(let i=0;i<5;i++) {
      const t=i/5,v=(i+1)/5,a=angle-width,b=angle+width
      batch.face(point(t,a),point(t,b),point(v,b),point(v,a),0x97cbcb,
        materials().spray,1,1,undefined,[phase,-1-t,phase+1,-1-t,phase+1,-1-v,phase,-1-v])
    }
  }
  if(model===bartholdi) {
    for(let k=-8;k<=8;k++) {
      const a=.142*k+.14
      sheet(a,.071,2.55,4.14+.16*Math.cos(k*4),1.05,.26,k)
    }
  } else {
    for(let i=0;i<4;i++) {
      const angle=Math.PI*i/2
      for(let j=-2;j<=2;j++) {
        sheet(angle+.11*j,.055,2.4,3.54+.1*Math.cos(j*2),2.44,.89,j)
        const r=i%2?5.76:6.06
        sheet(angle+.047*j,.0235,r-.23,r+.54,.92,.19,j)
      }
    }
  }
}

// Tapering streams. photoUV carries the height envelope and phase per
// vertex so the spray animates in the same timebase as the rivers.
function stream(batch,a,b,r,height,pulse=0,phase=0) {
  const [[x,y,z],[X,Y,Z]]=[a,b]
  const steps=height>.1?7:4
  function point(i,j) {
    const t=i/steps,angle=tau*j/4
    const width=r*(1-.45*t)
    return [x+(X-x)*t+width*Math.cos(angle),y+(Y-y)*t+4*height*t*(1-t),
      z+(Z-z)*t+width*Math.sin(angle)]
  }
  for(let i=0;i<steps;i++)for(let j=0;j<4;j++) {
    const p=pulse*i/steps,q=pulse*(i+1)/steps
    batch.face(point(i,j),point(i,j+1),point(i+1,j+1),point(i+1,j),0xcdeff0,
      materials().spray,1,1,undefined,[p,phase,p,phase,q,phase,q,phase])
  }
}

function terreaux(batch) {
  const [x,z,dx,dz]=axis
  const p=(u,v)=>[x+u*dx-v*dz,z+u*dz+v*dx]
  groundDetail([p(-.84,-4.07),p(14.55,-4.07),p(14.55,1.8),p(-.84,1.8)],
    batch,materials().paving,0xbab5ac)
  for(let i=0;i<15;i++) {
    const [a,b]=p(i,0),y=landHeight(a,b,false)+.031
    batch.prop(a,y,b,.39,.028,.39,0x46525a,0,'drum')
    batch.prop(a,y+.017,b,.225,.02,.225,0xb9c6b8,0,'drum')
    stream(batch,[a,y,b],[a+.09,y+.97,b+.06],.067,.01,1,i*.67)
    for(let j=0;j<4;j++) {
      const angle=tau*(j+.2*i)/4
      stream(batch,[a,y+.09,b],[a+Math.cos(angle)*.48,y,b+Math.sin(angle)*.48],.026,.31)
    }
  }
  for(const model of terraces)terrace(batch,model)
}

// Only the awning positions and extents are visible from above. Infer
// removable café furniture beneath them, leaving both aisles unobstructed.
function terrace(batch,model) {
  const {w,h,cols,rows,offset}=model
  const {transform}=site(model)
  const at=(u,v)=>transform(...offset(u,v))
  const metal=0x3c4748,wood=0x9a5c3c,linen=0xf5ebd6
  const yaw=Math.atan2(axis[3],axis[2])
  const face=(a,b,c,d,tint)=>batch.face(a,b,c,d,tint,materials().sculpture)
  const box=(u,v,y,du,dy,dv,tint)=>{
    const [x,z]=at(u,v)
    batch.prop(x,landHeight(x,z,false)+y,z,du,dy,dv,tint,yaw)
  }
  for(let i=0;i<cols;i++)for(let j=0;j<rows;j++) {
    const u=w*((i+.5)/cols-.5),v=h*((j+.5)/rows-.5)
    const [x,z]=at(u,v),ground=landHeight(x,z,false)
    const p=(a,b,y)=>{
      const [x,z]=at(u+a,v+b)
      return [x,ground+y,z]
    }
    const a=w/(2*cols)-.085,b=h/(2*rows)-.085
    const rim=[[-a,-b],[0,-b],[a,-b],[a,0],[a,b],[0,b],[-a,b],[-a,0]]
    for(let k=0;k<8;k++) {
      const [s,t]=rim[k],[S,T]=rim[(k+1)%8]
      const A=p(s,t,2.52),B=p(S,T,2.52)
      face(A,B,p(0,0,3.18),null,k%2?linen:0xe6d7bd)
      face(A,B,p(S,T,2.36),p(s,t,2.36),0xd3c2a3)
      face(p(0,0,3.16),A,p(s,t,2.47),p(0,0,3.11),0x897661)
    }
    box(u,v,1.58,.11,3.22,.11,metal)
    box(u,v,.07,.63,.17,.63,metal)
    for(const su of [-1,1])for(const sv of [-1,1]) {
      const U=u+su*a*.51,V=v+sv*b*.53
      box(U,V,.35,.08,.8,.08,metal)
      box(U,V,.755,.66,.065,.66,0xe5cc9c)
      for(const side of [-1,1]) {
        const A=U+side*.64
        box(A,V,.45,.43,.06,.47,wood)
        box(A+side*.19,V,.72,.055,.5,.47,wood)
        const [X,Z]=at(A,V),seat=landHeight(X,Z,false)
        const leg=(a,b,h)=>{
          const [x,z]=at(A+a,V+b)
          return [x,seat+h,z]
        }
        for(const s of [-1,1]) {
          const d=s*.16
          face(leg(d,-.2,-.03),leg(d,-.14,-.03),leg(d,.2,.44),leg(d,.14,.44),metal)
          face(leg(d,.2,-.03),leg(d,.14,-.03),leg(d,-.2,.44),leg(d,-.14,.44),metal)
        }
      }
    }
  }
  for(const a of [-1,1])for(const b of [-1,1]) {
    const u=a*(w/2-.49),v=b*(h/2-.56)
    box(u,v,.22,.46,.5,.84,0x55403a)
    box(u,v,.55,.49,.3,.86,0x668552)
  }
}

export function drawSquares(tile,batch) {
  drawGarden(tile,batch,groundDetail)
  for(const model of squares) {
    const [x,,z]=model.center
    if(tile.key!==tileId(x,z))continue
    monument(model,batch)
    if(model===bartholdi)terreaux(batch)
    if(model===jacobins) {
      const circle=Array.from({length:48},(_,i)=>[x+12.1*Math.cos(i*tau/48),z+12.1*Math.sin(i*tau/48)])
      groundDetail(circle,batch,undefined,0xdbcfb8,site(model).base-.25)
    }
  }
}
