import {
  DataTexture, DoubleSide, LinearFilter, LinearMipmapLinearFilter,
  MeshLambertMaterial, SRGBColorSpace
} from 'three'
import { unzlibSync } from 'fflate'
import { roadCandidates } from './clearance.js'
import { carved } from './landmark-trim.js'
import { backlight,litPane } from './window-light.js'
import { registerFronts } from './storefronts.js'
import { landmarkData } from './building-data.js'
import distant from './map/landmark-far.js'

// Six steps per material, darkest glass/reveal to sunlit cornice. The atlas
// stores a material index and a glazing mask. The sun and room light stay live.
const palette = [
  0x354552,0x706962,0xb99f83,0xe4c59f,0xf6ddb9,0xfff0cd,
  0x354552,0x726e6b,0xb6aea2,0xded7cd,0xf3f0e9,0xfffdf5,
  0x263440,0x425260,0x546979,0x728995,0x98acb2,0xbbc7c9,
  0x354754,0x5e7481,0x8396a0,0xa9b9be,0xc4ced1,0xe0e5e6,
  0x1e3443,0x354f61,0x557688,0x7b9dad,0xa6c4ce,0xd7e9ee,
  0x453c41,0x784d41,0xa75f49,0xc37f59,0xe0a674,0xf0c394,
  0x704827,0xa16627,0xc98a34,0xe4ad44,0xfbd16b,0xfff1a6,
  0x284544,0x586532,0x849a38,0xa8bf42,0xc9db70,0xe0e8a5
]

// The upper two bits of each atlas index are an occupancy level sampled
// inside its measured glazing. Old packets have no high bits and stay dark.
// Build the four variants once. No auxiliary texture or second render pass.
const colors=new Uint32Array(Uint8Array.from(
  Array.from({length:256},(_,i)=>{
    const c=palette[i&63]
    return [c>>16,c>>8,c,(i>>6)*85]
  }).flat()
).buffer)

const sanctuaries=new Set([13,16,55,56,57,58,297,1003,1054,1236,1298,1304,1305,
  1307,1401,1411,1413,1414,1415,1416,1418,1419,1420,1421,1424])
const offices=new Set([7,49,62,64,66,69,123,299,300,1017,1030,1036,1041,
  1068,1278,1310,1402,1403,1404,1405,1406])
const roomType=id=>sanctuaries.has(id)?'stained':offices.has(id)?'office':
  id===87||id===309?'shop':id===27?'home':'hall'

function surface(data,w,h,room) {
  const rgba=new Uint8Array(w*h*4)
  const pixels=new Uint32Array(rgba.buffer)
  for(let i=0;i<data.length;i++)pixels[i]=colors[data[i]]
  const map=new DataTexture(rgba,w,h)
  map.colorSpace=SRGBColorSpace
  map.magFilter=LinearFilter
  map.minFilter=LinearMipmapLinearFilter
  map.generateMipmaps=true
  map.needsUpdate=true
  const mat=new MeshLambertMaterial({map,side:DoubleSide,flatShading:true})
  mat.userData.wall=true
  mat.userData.local=true
  return backlight(mat,'alpha',room)
}

// A profile is a measured rectangle in 3D. Generate its reveals, sill and
// arch locally instead of shipping dozens of vertices per stone or opening.
function profile(batch,base,u,v,thickness,kind,tint,fronts,room) {
  const w=Math.hypot(...u), h=Math.hypot(...v)
  const n=u.map((_,i)=>{
    const a=(i+1)%3,b=(i+2)%3
    return (u[a]*v[b]-u[b]*v[a])/(w*h)
  })
  const at=(x,y,d=0)=>base.map((t,i)=>t+u[i]*x/w+v[i]*y/h+n[i]*d)
  const edge=(x,y,X,Y,z,D,color)=>
    batch.face(at(x,y,z),at(X,Y,z),at(X,Y,D),at(x,y,D),color)
  const panel=(x,y,X,Y,z,color,material)=>
    batch.face(at(x,y,z),at(X,y,z),at(X,Y,z),at(x,Y,z),color,material)
  const dark=palette[tint], side=palette[tint+2]
  const stone=palette[tint+4], cap=palette[tint+5]
  if(fronts?.length&&(kind===0||kind===1||kind===12||kind===32)) {
    // Measured openings constrain OSM signs in exactly the same way as on
    // ordinary façades. Don't assign a shop across an adjacent stone arch.
    const x=base[0]+u[0]*.5,z=base[2]+u[2]*.5
    for(const front of fronts) {
      const along=x*front.dx+z*front.dz
      if(along-w*.5<front.start||along+w*.5>front.end)continue
      if((front.dx*u[0]+front.dz*u[2])<w*.994)continue
      if(Math.abs(z*front.dx-x*front.dz-front.plane)>.66)continue
      if(base[1]>front.y+2.35||base[1]+h<front.y+.8)continue
      front.measured=true
      const arch=kind===0?0:1
      front.openings??=[]
      front.openings.push({u:along,w,h,kind:kind===32?1:w>=2.06?2:arch,arch})
    }
  }
  if(kind>=13)return carved(batch,kind,w,h,thickness,at,edge,panel,base,room)
  if(kind===11) {
    // Pre-validated continuous rectangle. The stock OSM storefront allocator
    // remains responsible for the business, name, awning and clearance.
    if(!fronts)return
    const [x,y,z]=base
    const along=Math.hypot(u[0],u[2])
    const dx=u[0]/along,dz=u[2]/along,left=x*dx+z*dz
    const candidates=[]
    registerFronts(candidates,{
      dx,dz,left,right:left+along,base:y,top:y+h,plane:z*dx-x*dz
    })
    for(const front of candidates) {
      // Only accept the street on the outward side of this piece of wall.
      if(front.side!==1)continue
      front.landmark=true
      fronts.push(front)
      if(tint!==24)continue
      // A shared set of glass bays and slender mullions remains behind the
      // shops. The overhanging transom is restricted to that same wall span.
      const rise=front.y-y
      const top=rise+3.24
      const bays=Math.max(2,Math.round(w/2.1))
      const steel=0x9ca5a6,iron=0x364651
      panel(0,.1,w,top,.035,0x243b4c)
      for(let i=0;i<bays;i++) {
        const a=i*w/bays,b=(i+1)*w/bays
        const m=litPane(at(a,rise),'shop')
        panel(a+.07,Math.max(.22,rise+.23),b-.07,top-.84,.05,i%3?0x354858:0x455b68,m)
        panel(a+.07,top-.75,b-.07,top-.16,.055,i%5?0x577183:0xa79376,m)
        panel(a,.1,a+.095,top,.087,steel)
        edge(a,.1,a,top,.087,-thickness,iron)
      }
      panel(0,top-.12,w,top,.13,iron)
      edge(0,top,w,top,.13,-thickness,steel)
      edge(0,top-.12,w,top-.12,.13,-thickness,iron)
    }
    return
  }
  if(kind===10) {
    // Tall glazed towers have deep, bevelled terracotta fins.
    const inset=w*.18
    panel(inset,0,w-inset,h,0,palette[tint+3])
    for(const x of [0,w]) {
      const t=x?x-inset:inset
      batch.face(at(x,0,-.08),at(x,h,-.08),at(t,h),at(t,0),x?stone:side)
      edge(x,0,x,h,-.08,-thickness,side)
    }
    edge(0,h,w,h,0,-thickness,stone)
    return
  }
  if(kind===9) {
    // Folded mantle, extended arms and crown on an isolated gilded figure.
    // The survey sets the principal axis, height and span of the silhouette.
    const gold=0xffce65,bright=0xffe691,bronze=0xc88433
    const lathe=(rows,steps=10)=>{
      let last
      for(const [x,y,width,depth,tone] of rows) {
        const loop=[]
        for(let i=0;i<steps;i++) {
          const t=i*tau/steps
          const fold=i%2?.91:1
          loop.push(at(w*(x+width*fold*Math.cos(t)),h*y,w*depth*fold*Math.sin(t)))
        }
        if(last)band(batch,last,loop,tone)
        last=loop
      }
    }
    lathe([
      [0,-.045,.35,.35],[0,.03,.35,.35,bright],[0,.08,.28,.26,bronze],
      [0,.16,.29,.26,gold],[0,.52,.19,.18,gold],[0,.64,.24,.18,bright],
      [0,.74,.22,.17,gold],[0,.79,.11,.13,bronze],[0,.82,.13,.14,gold],
      [0,.89,.147,.145,bright],[0,.94,.13,.13,gold],[0,.96,.16,.16,bronze],
      [0,1,.18,.18,bright],[0,.989,.005,.005,gold]
    ],14)
    for(const dir of [-1,1])lathe([
      [.44*dir,.26,.007,.007],[.44*dir,.29,.052,.054,bright],
      [.43*dir,.36,.065,.057,gold],[.42*dir,.4,.11,.09,bronze],
      [.34*dir,.48,.12,.1,bright],[.21*dir,.69,.113,.11,gold],[.115*dir,.76,.06,.085,gold]
    ],7)
    return
  }
  if(kind===8) {
    // Tall round-headed portico. The compiler tests the backing wall at
    // three elevations, so an open arcade never receives these door panels.
    const inset=-thickness,warm=0x664238,trim=0x9b6950
    const radius=w*.5, lip=.39
    const doorHeight=h*.56
    const fanlight=litPane(base,room)
    panel(0,0,w,doorHeight,inset,dark)
    panel(0,doorHeight,w,h,inset,dark,fanlight)
    panel(.12,.1,w-.12,doorHeight,inset+.04,warm)
    for(let i=0;i<4;i++) {
      const strip=(w-.42)/4
      const x=.21+i*strip
      for(let j=0;j<4;j++) {
        const y=.2+(doorHeight-.4)*j/4
        panel(x+.06,y+.06,x+strip-.06,y+(doorHeight-.4)/4-.06,inset+.09,trim)
      }
    }
    const arc=(a,r)=>[radius+r*Math.cos(a),h+r*Math.sin(a)]
    for(let i=0;i<10;i++) {
      const a=i*Math.PI/10,b=(i+1)*Math.PI/10
      const A=arc(a,radius),B=arc(b,radius),C=arc(b,radius+lip),D=arc(a,radius+lip)
      batch.face(at(...A),at(...B),at(...C),at(...D),i%2?stone:cap)
      batch.face(at(radius,h,inset),at(...A,inset),at(...B,inset),null,dark,fanlight)
      edge(...A,...B,0,inset,side)
      edge(...C,...D,0,-.55,side)
    }
    for(const x of [-lip,w]) {
      panel(x,0,x+lip,h,0,stone)
      const inner=x<0?0:w
      edge(inner,0,inner,h,0,inset,side)
      const outer=x<0?x:x+lip
      edge(outer,0,outer,h,0,-.55,side)
      panel(x-.1,h-.49,x+lip+.1,h,.09,cap)
      panel(x-.1,0,x+lip+.1,.82,.09,side)
      const axis=x+lip/2
      let previous
      for(const [rise,diameter,tone] of [
        [.12,.36,side],[.65,.36,cap],[.78,.29,stone],[.96,.237,side],
        [h-1.08,.226,0x9e9589],[h-.97,.275,stone],[h-.61,.375,side],
        [h-.32,.39,stone],[h,.48,cap]
      ]) {
        const row=Array.from({length:8},(_,k)=>at(axis+diameter*Math.cos(k*tau/8),
          rise,.16+diameter*Math.sin(k*tau/8)))
        if(previous)band(batch,previous,row,tone)
        previous=row
      }
    }
    panel(0,doorHeight,w,doorHeight+.19,inset+.14,side)
    return
  }
  if(kind===7) {
    // Colonnades are measured in horizontal sections of the original solid.
    // The local diameter can vary slightly from one surveyed pier to the next.
    const [x,y,z]=base
    let previous
    const drumRadius=w+.078
    for(const [rise,scale,tone] of [
      [0,1.32,side],[.22,1.32,stone],[.32,1.2,side],[.5,1.14,cap],
      [.67,1,palette[tint+3]],[h-.84,.96,stone],[h-.65,1.1,side],
      [h-.32,1.24,stone],[h-.21,1.36,side],[h,1.36,cap]
    ]) {
      const row=ring(x,z,y+rise,drumRadius*scale,drumRadius*scale,0,false,12)
      if(previous)band(batch,previous,row,tone)
      previous=row
    }
    // Narrow flutes and two tiers of folded acanthus leaves. Capitals
    // follow each measured shaft, including its local radius and height.
    for(let i=0;i<12;i++){
      const a=i*tau/12,c=Math.cos(a),s=Math.sin(a)
      const point=(u,height,d)=>[x+drumRadius*(d*c-u*s),y+height,z+drumRadius*(d*s+u*c)]
      const light=palette[tint+5]
      batch.face(point(-.034,.72,1.005),point(.034,.72,1.005),
                 point(.029,h-1.02,.973),point(-.029,h-1.02,.973),0xcabeae)
      const stem=point(0,h-1.09,1.)
      const l=point(-.24,h-.73,1.14),r=point(.24,h-.73,1.14)
      const fold=point(0,h-.68,1.32),tip=point(0,h-.43,1.41)
      batch.face(stem,l,tip,fold,stone)
      batch.face(stem,fold,tip,r,light)
      if(i%2===0) {
        batch.face(point(-.24,h-.49,1.23),point(.24,h-.49,1.23),
          point(.26,h-.27,1.44),point(-.26,h-.27,1.44),light)
        batch.face(point(-.26,h-.27,1.44),point(.26,h-.27,1.44),
          point(.19,h-.14,1.32),point(-.19,h-.14,1.32),stone)
      }
    }
    return
  }
  if(kind===4) {
    // Measured group of lancets. Keep the original tracery visible through
    // this taller enclosing archivolt, with two recessed springing points.
    const crown=w*.5, lip=Math.min(w*.08,.32)
    const arc=(a,r)=>[crown+r*Math.cos(a),h+r*Math.sin(a)*.68]
    for(let i=0;i<8;i++) {
      const a=i*Math.PI/8,b=(i+1)*Math.PI/8
      const A=arc(a,crown),B=arc(b,crown),C=arc(b,crown-lip),D=arc(a,crown-lip)
      batch.face(at(...A),at(...B),at(...C),at(...D),i%2?stone:cap)
      edge(...A,...B,0,-thickness,side)
      edge(...C,...D,0,-thickness,side)
    }
    for(const x of [0,w-lip]) {
      panel(x,0,x+lip,h,0,stone)
      edge(x,0,x,h,0,-thickness,side)
      edge(x+lip,0,x+lip,h,0,-thickness,side)
      panel(x-.08,h-.18,x+lip+.08,h+.07,.04,cap)
    }
    return
  }
  if(kind>=2&&kind!==12) {
    // Measured cornice or upright buttress, anchored inside the shell.
    panel(0,0,w,h,0,kind===6?palette[tint+2]:kind===5?cap:stone)
    edge(0,0,w,0,0,-thickness,side)
    edge(0,h,w,h,0,-thickness,cap)
    edge(0,0,0,h,0,-thickness,side)
    edge(w,0,w,h,0,-thickness,side)
    if(kind===5) {
      panel(0,h*.45,w,h*.7,.024,stone)
      edge(0,h*.45,w,h*.45,.024,0,side)
    }
    if(kind===3&&h>2.8) {
      panel(-.07,0,w+.07,.24,.055,side)
      panel(-.1,h-.27,w+.1,h,.055,cap)
    }
    return
  }
  const lip=Math.min(w*.135,.17)
  const radius=kind===1||kind===12?w*.5:0
  const spring=h-radius
  const z=-Math.min(.11,thickness*.25)
  const rim=(a,b,c,d)=>{
    batch.face(at(...a),at(...b),at(...c),at(...d),stone)
    edge(...a,...b,0,z,side)
    edge(...c,...d,0,-thickness,side)
  }
  const pane=litPane(base,kind===12?'shop':room)
  panel(0,0,w,spring,z,dark,pane)
  rim([0,0],[0,spring],[-lip,spring],[-lip,0])
  rim([w,0],[w,spring],[w+lip,spring],[w+lip,0])
  if(radius) {
    const arc=(a,r)=>[w*.5+r*Math.cos(a),spring+r*Math.sin(a)]
    const steps=w>2.32?12:8
    for(let i=0;i<steps;i++) {
      const a=i*Math.PI/steps,b=(i+1)*Math.PI/steps
      const l=arc(a,radius),r=arc(b,radius)
      batch.face(at(radius,spring,z),at(...l,z),at(...r,z),null,dark,pane)
      rim(l,r,arc(b,radius+lip),arc(a,radius+lip))
    }
  } else rim([0,h],[w,h],[w+lip,h+lip],[-lip,h+lip])
  panel(-lip,-lip,w+lip,0,.025,cap)
  edge(-lip,0,w+lip,0,.025,-thickness,stone)
  edge(-lip,-lip,w+lip,-lip,.025,-thickness,side)
  if(w>1.25)panel(w*.47,0,w*.53,spring,z+.035,side)
  if(kind===12&&spring>1.3) {
    // High street fanlights on a measured, wide arched opening. Keep this
    // trim shallow enough for the independent OSM storefront module.
    const metal=0x9e8863,frame=0x52483e
    panel(.07,.08,w-.07,.42,z+.042,frame)
    panel(0,spring-.08,w,spring,z+.06,metal)
    for(const factor of [.25,.75])panel(w*factor-.035,.13,w*factor+.035,spring,z+.053,frame)
    for(let i=1;i<6;i++) {
      const t=i*Math.PI/6,c=Math.cos(t),s=Math.sin(t)
      const ray=(r,a)=>at(radius+c*r+s*a,spring+s*r-c*a,z+.07)
      batch.face(ray(.06,-.035),ray(radius,-.035),ray(radius,.035),ray(.06,.035),metal)
    }
  }
  if(spring>1.6)panel(0,spring*.61,w,spring*.61+.075,z+.04,side)
}

// The connected height contours of the aerial survey give us two roof types.
// Both the radius and the section widths are measured at each elevation.
// Keep the original roof underneath to guarantee a sealed junction.
const tau=2*Math.PI
function ring(x,z,y,a,b,angle,box,count) {
  const c=Math.cos(angle),s=Math.sin(angle)
  const points=[]
  for(let i=0;i<count;i++) {
    const t=i*tau/count
    const u=Math.cos(t),v=Math.sin(t)
    // Octagonal hip roofs on a rectangular drum have short diagonal hips
    // and long folded faces. The scanner supplies each half-span separately.
    const d=box?Math.max(Math.abs(u),Math.abs(v),.716):1
    points.push([x+(c*a*u-s*b*v)/d,y,z+(s*a*u+c*b*v)/d])
  }
  return points
}

function band(batch,lower,upper,color) {
  for(let i=0,j=lower.length-1;i<lower.length;j=i++) {
    batch.face(lower[j],upper[j],upper[i],lower[i],color)
  }
}

function drum(batch,x,z,n,angle,r,base,sill,top,ledge,far) {
  const stone=0xf7f5ef,accent=0xe6e1d6,shadow=0xb6aa97
  const loop=(y,R)=>ring(x,z,y,R,R,angle,false,n*2)
  const line=far?[
    [base,r,stone],[sill,r,accent],[top,r,stone],[ledge,r+.4,accent]
  ]:[
    [base,r-.61,shadow],[base+.45,r,accent],[base+.83,r,stone],
    [sill-17.5,r,accent],[sill-17.3,r+.15,shadow],[sill-16.94,r+.15,stone],
    [sill-16.8,r,accent],[sill-.97,r,stone],[sill-.68,r+.20,shadow],
    [sill-.35,r+.20,stone],
    [sill,r,accent],[top,r,stone],[top+.46,r+.15,accent],
    [ledge-.65,r+.14,accent],[ledge-.4,r+.38,shadow],[ledge,r+.4,stone]
  ]
  let last
  for(const [y,R,tint] of line) {
    const row=loop(y,R)
    if(last)band(batch,last,row,tint)
    last=row
  }
  // The number and orientation of the bays come from a common harmonic in
  // scan depth and intensity. Each pair of shafts straddles a measured pier.
  const w=r*tau/n*.54
  for(let i=0;i<n;i++) {
    const t=angle+tau*i/n,c=Math.cos(t),s=Math.sin(t)
    const at=(u,y,v)=>[x+c*(r+v)+s*u,y,z+s*(r+v)-c*u]
    if(far) {
      batch.face(at(-w*.5,sill,.14),at(w*.5,sill,.14),at(w*.5,top,.14),at(-w*.5,top,.14),0x354552)
      continue
    }
    profile(batch,at(-w*.5,sill,.18),[s*w,0,-c*w],[0,top-sill,0],.47,1,6)
    const a=t+Math.PI/n,cos=Math.cos(a),sin=Math.sin(a)
    for(const offset of [-.29,.29]) {
      const px=x+r*cos+offset*sin,pz=z+r*sin-offset*cos
      let previous
      for(const [y,radius,col] of [
        [sill-.25,.29,shadow],[sill+.18,.29,accent],[sill+.38,.18,stone],
        [top-.5,.17,accent],[top-.25,.29,stone],[top+.08,.31,accent]
      ]) {
        const points=ring(px,pz,y,radius,radius,a,false,5)
        if(previous)band(batch,previous,points,col)
        previous=points
      }
    }
    // The tiny openwork gallery crowns the bell chamber. Build individual
    // stone uprights under its cap, with a projecting pier between bays.
    for(let k=0;k<4;k++) {
      const t=angle+tau*(i+(k+.5)/4)/n
      const a=Math.cos(t),b=Math.sin(t)
      const point=(u,y,R)=>[x+a*R+b*u,y,z+b*R-a*u]
      const y0=ledge-1.84,y1=ledge-.69
      const lip=r+.25
      const face=(u,v,Y,Z,R,tint)=>batch.face(point(u,Y,R),point(v,Y,R),point(v,Z,R),point(u,Z,R),tint)
      face(-.31,.31,y0,y1,lip,0x776d60)
      for(const d of [-1,1]) {
        const u=.32*d
        face(u-.073,u+.073,y0,y1,lip+.095,stone)
        batch.face(point(u,y0,lip-.22),point(u,y1,lip-.22),point(u,y1,lip+.095),point(u,y0,lip+.095),accent)
      }
      face(-.35,.35,y1-.19,y1+.08,lip+.13,stone)
      face(-.35,.35,y0-.12,y0+.11,lip+.13,accent)
    }
    const width=.58
    const p=(u,y,d)=>[x+cos*(r+d)+sin*u,y,z+sin*(r+d)-cos*u]
    profile(batch,p(-width/2,base+.5,.14),[sin*width,0,-cos*width],[0,sill-base-1.42,0],.29,3,6)
  }
}

function crown(batch,coords,read,cm,far=false) {
  const x=coords[0][0]+cm(),z=coords[0][2]+cm(),angle=cm()/10
  const box=read(),levels=read(),bays=read()
  const y=()=>coords[0][1]+cm()
  if(bays)drum(batch,x,z,bays,cm()/10,cm(),y(),y(),y(),y(),far)
  let prev,tint
  const count=box?8:16
  for(let j=0;j<levels;j++) {
    const height=y(),a=cm(),b=cm()
    const row=ring(x,z,height,a,b,angle,box,count)
    if(prev) {
      band(batch,prev,row,tint)
      // Standing seams follow the measured roof curve and converge into the
      // lantern. Short, narrow ribs create a glint on otherwise flat panels.
      if(!far&&a>1.3)for(let k=box?1:0;k<count;k+=2) {
        const edge=(pt,f)=>[
          pt[0]+(pt[0]-x)*.009-(pt[2]-z)*f,
          pt[1]+.045,
          pt[2]+(pt[2]-z)*.009+(pt[0]-x)*f
        ]
        batch.face(edge(prev[k],-.013),edge(row[k],-.013),
          edge(row[k],.013),edge(prev[k],.013),0xaeb6ad)
      }
    }
    if(!prev||j===levels-1) {
      const centre=[x,height,z]
      for(let k=0;k<count;k++)batch.face(centre,row[k],row[(k+1)%count],null,j?0xeabc59:0xa59983)
    }
    prev=row
    tint=palette[read()]
    if(bays&&j===levels-1) {
      // The public surface bakes a narrow crossbar into the profile. Give
      // the gilded terminal its horizontal arm instead of a circular lip.
      const gold=0xffce65
      const c=Math.cos(angle),s=Math.sin(angle)
      const at=(u,y,v)=>[x+u*c-v*s,height+y,z+u*s+v*c]
      for(const [w,y,h] of [[.42,-3.1,3.15],[2.22,-1.32,.37]]) {
        const a=-w*.5,b=w*.5
        if(!far)profile(batch,at(a,y,.24),[c*w,0,s*w],[0,h,0],.48,6,36)
        for(const z of [-.25,.25])batch.face(at(a,y,z),at(b,y,z),at(b,y+h,z),at(a,y+h,z),gold)
      }
    }
  }
}

// The skyline has no atlas or street clipping. All lit rectangles of one
// sector share a single warm Lambert batch. In particular sampled office
// strips already carry their occupancy, so don't re-roll their room hash.
const highWindows=backlight(new MeshLambertMaterial({
  vertexColors:true,side:DoubleSide,flatShading:true
}),null,'hall',0,.66)
const distantGlass=new Set([0,1,12,13,15,23,24,28,29,37,43,50,51,60,61,64,65,70,72,79])
function skylinePane(origin,room) {
  return litPane(origin,room).userData.transmission>0?highWindows:undefined
}

// The skyline uses no texture, per-building materials or street clipping. It
// shares every shell vertex with the near mesh, apart from interior relief.
// A single front quad suffices for large dark bays at this distance.
// The complete decoded skyline occupies only a few hundred kB. Decode each
// monument once, including if its detailed tile is still in flight.
const silhouettes=new Map()
export function drawFarLandmark(id,batch,coords,idx) {
  let data=silhouettes.get(id)
  if(!data) {
    const encoded=distant[id]
    if(!encoded)return false
    const raw=atob(encoded), bytes=new Uint8Array(raw.length)
    for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i)
    data=unzlibSync(bytes)
    silhouettes.set(id,data)
  }
  const view=new DataView(data.buffer,data.byteOffset,data.byteLength)
  let pos=0
  const read=()=>data[pos++]
  const u16=()=>{pos+=2;return view.getUint16(pos-2,true)}
  const cm=()=>{pos+=2;return view.getInt16(pos-2,true)/100}
  const point=()=>coords[0].map(x=>x+cm())
  const count=u16(),extras=u16(),shifts=u16(),room=roomType(id)
  if(count*3!==idx.length)return false
  if(shifts) {
    coords=coords.slice()
    for(let i=0;i<shifts;i++) {
      const k=u16()
      coords[k]=coords[k].map(x=>x+cm())
    }
  }
  for(let i=0,j=0;i<count;i++,j+=3)
    batch.face(coords[idx[j]],coords[idx[j+1]],coords[idx[j+2]],null,palette[read()])
  for(let i=0;i<extras;i++) {
    const origin=point(),u=[cm(),cm(),cm()],v=[cm(),cm(),cm()]
    const kind=read(),tint=read()
    const accent=kind===71?0x688196:kind===10?palette[tint+3]:kind===9?0xf9cd6c:kind===42?palette[tint]:0x334452
    const at=(a,b)=>origin.map((x,j)=>x+u[j]*a+v[j]*b)
    if(kind===85) {
      batch.face(at(0,0),at(1,0),at(1,1),at(0,1),palette[tint],highWindows)
      continue
    }
    if(kind===62||kind===63) {
      // The belfry crosses stand above the roofline even in the skyline.
      if(kind===63)batch.face(at(0,0),at(1,0),at(.5,1),null,0xded3bf)
      else {
        batch.face(at(.37,0),at(.63,0),at(.63,1),at(.37,1),0xf3e7d4)
        batch.face(at(0,.66),at(1,.66),at(1,.8),at(0,.8),0xf3e7d4)
      }
      continue
    }
    if(kind===53||kind===56) {
      // Screens and ribbons must not merge into one opaque black panel
      // when the camera drops to the distant mesh.
      const fins=kind===56
      const rows=fins?Math.max(3,Math.round(Math.hypot(...u)/2.54)):Math.max(1,Math.round(Math.hypot(...v)/5))
      for(let j=0;j<rows;j++){
        const l=(j+.03)/rows,r=(j+(fins?.68:.82))/rows
        if(fins)batch.face(at(l,0),at(r,0),at(r,1),at(l,1),0x526576)
        else batch.face(at(0,l),at(1,l),at(1,r),at(0,r),0x4c636f)
      }
      continue
    }
    const inset=(kind===14||kind===15||kind===29||kind===28||kind===8) ? .19 : 0
    const top=inset ? .75 : .98
    // Suppress features with mixed materials, such as a solid door with a
    // bright fanlight, when there is only one quad for the whole bay.
    const use=kind===12?'shop':kind===13||kind===15?'stained':kind===70||kind===79?'hall':
      (kind===60||kind===64)&&room==='stained'?'home':room
    const light=distantGlass.has(kind)?skylinePane(origin,use):undefined
    batch.face(at(inset,.015),at(1-inset,.015),at(1-inset,top),at(inset,top),accent,light)
    if(kind===9) {
      const side=(a,b)=>{const p=at(.5,b);p[0]-=u[2]*a;p[2]+=u[0]*a;return p}
      batch.face(side(-.28,.01),side(.28,.01),side(.18,top),side(-.18,top),accent)
    }
  }
  const crowns=read()
  for(let i=0;i<crowns;i++)crown(batch,coords,read,cm,true)
  if(pos!==data.length)throw Error('Invalid skyline packet for '+id)
  return true
}

// Cull road checks only *above every level* of the expanded volume. The
// generator keeps relief within 4 m horizontally and 6 m vertically of
// the input bounds. Include the larger clearance and all elevated roads.
function upperFloors(batch,raw,coords) {
  if(!raw||raw===batch)return batch
  const streets=roadCandidates(coords,5,-8,14)
  if(!streets.length)return raw
  let top=-Infinity
  for(const q of streets)top=Math.max(top,q.a.y+7,q.b.y+7)
  return {face(a,b,c,d,tint,material,u,v,uv) {
    const target=a[1]>top&&b[1]>top&&c[1]>top&&(!d||d[1]>top)?raw:batch
    target.face(a,b,c,d,tint,material,u,v,uv)
  }}
}

// The original CityGML shell doubles as the far model and the safe fallback
// if a survey is missing. Per-island refinements reuse its exact outer edges.
export function drawLandmark(id,batch,far,coords,idx,rawBatch,fronts) {
  if(far)return false
  const encoded=landmarkData(id)
  if(!encoded)return drawFarLandmark(id,batch,coords,idx)
  const raw=atob(encoded), bytes=new Uint8Array(raw.length)
  for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i)
  const data=unzlibSync(bytes)
  const view=new DataView(data.buffer,data.byteOffset,data.byteLength)
  let pos=0
  const u16=()=>{pos+=2;return view.getUint16(pos-2,true)}
  const cm=()=>{pos+=2;return view.getInt16(pos-2,true)/100}
  const point=()=>coords[0].map(x=>x+cm())
  const version=u16(), count=u16(), w=u16(), h=u16(), shells=u16(), extras=u16()
  if((version<1||version>3)||count*3!==idx.length||!w||!h||data.length<pos+count+w*h)return false
  if(version===3) {
    // All faces, including those around the edited patch, share one copy.
    // The original array is still used by the far model.
    coords=coords.slice()
    const n=u16()
    for(let i=0;i<n;i++) {
      const k=u16()
      coords[k]=coords[k].map(x=>x+cm())
    }
  }
  batch=upperFloors(batch,rawBatch,coords)
  const room=roomType(id)
  const material=surface(data.subarray(data.length-w*h),w,h,room)
  const uv=()=>[u16()/(8*w),u16()/(8*h)]
  const textured=(a,b,c,A,B,C)=>batch.face(a,b,c,null,0xffffff,material,1,1,[...A,...B,...C])
  const shades=data.subarray(pos,pos+count)
  pos+=count
  for(let i=0,j=0;i<count;i++,j+=3) {
    const tint=shades[i]
    if(tint===255)continue
    const a=coords[idx[j]],b=coords[idx[j+1]],c=coords[idx[j+2]]
    if(tint===254)textured(a,b,c,uv(),uv(),uv())
    else batch.face(a,b,c,null,palette[tint])
  }
  for(let i=0;i<shells;i++) {
    const anchors=u16(),n=u16(),faces=u16()
    const vertices=[], tex=[]
    for(let j=0;j<n;j++)vertices.push(j<anchors?coords[u16()]:point())
    for(let j=0;j<n;j++)tex.push(uv())
    for(let j=0;j<faces;j++) {
      const a=u16(),b=u16(),c=u16()
      textured(vertices[a],vertices[b],vertices[c],tex[a],tex[b],tex[c])
    }
  }
  const localFronts=fronts?[]:null
  for(let i=0;i<extras;i++) {
    profile(batch,point(),[cm(),cm(),cm()],[cm(),cm(),cm()],data[pos++]/100,data[pos++],data[pos++],localFronts,room)
  }
  if(localFronts)fronts.push(...localFronts)
  if(version>=2) {
    const read=()=>data[pos++],count=read()
    for(let i=0;i<count;i++)crown(batch,coords,read,cm)
  }
  if(pos+w*h!==data.length)throw Error('Invalid landmark packet for '+id)
  return true
}
