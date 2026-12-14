import * as T from 'three'
import { unzlibSync } from 'fflate'
import sites from './map/gardens.js'
import { tileId, size } from './lyon.js'
import { landHeight, stride, terrain, streetBorders } from './terrain.js'
import { area, clip, isConvex } from './polygons.js'
import { nearbySegments, walkWidth } from './road.js'
import { reserve } from './clearance.js'

const {gaules,voraces,jean,rosa,souvenir}=sites
const tau=2*Math.PI
const ground=(x,z)=>landHeight(x,z,false)
const mix=(a,b,t)=>a.map((v,i)=>v+(b[i]-v)*t)
const stone=[0xa9957c,0xb7a58f,0x998e7c,0xc0ad95,0xb1a28e,0xb8a285]
const lime=0xd4c0a3,ash=0x93806b,iron=0x424d4e
const aged=new T.MeshLambertMaterial({vertexColors:true,side:T.DoubleSide,flatShading:true})
aged.userData.wall=true
const sand=new T.MeshLambertMaterial({vertexColors:true,side:T.DoubleSide})
sand.onBeforeCompile=shader=>{
  shader.vertexShader='varying vec2 soil;\n'+shader.vertexShader.replace(
    '#include <begin_vertex>','#include <begin_vertex>\nsoil=position.xz;')
  shader.fragmentShader='varying vec2 soil;\n'+shader.fragmentShader.replace(
    '#include <color_fragment>',`
    #include <color_fragment>
    float grain=fract(52.982*fract(dot(floor(soil*29.),vec2(.06711,.00584))));
    diffuseColor.rgb*=1.+.26*(grain-.5)*(1.-smoothstep(.007,.06,length(fwidth(soil))));`)
}

// Rejoin adjacent triangles into convex pieces to limit the number of
// slivers on long, almost straight archaeological boundaries.
function pieces(outline) {
  const ring=outline.map(([x,z])=>new T.Vector2(x,z))
  const parts=T.ShapeUtils.triangulateShape(ring,[]).map(ids=>{
    const piece=ids.map(i=>outline[i])
    return area(piece)>0?piece:piece.reverse()
  })
  for(let i=0;i<parts.length;i++) {
    let again=true
    while(again) {
      again=false
      const a=parts[i]
      for(let j=i+1;j<parts.length;j++) {
        const b=parts[j]
        const u=a.findIndex((p,k)=>{
          const v=b.indexOf(a[(k+1)%a.length])
          return v!==-1&&b[(v+1)%b.length]===p
        })
        if(u===-1)continue
        const v=b.indexOf(a[u])
        const p=[...a.slice(u+1),...a.slice(0,u+1)]
        for(let l=1;l<b.length-1;l++)p.push(b[(v+l)%b.length])
        if(!isConvex(p))continue
        parts[i]=p
        parts.splice(j,1)
        again=true
        break
      }
    }
  }
  return parts
}

// Some cells have a much finer, locally refitted TIN after the road and
// retaining-wall cuts. Sample the finished triangles, not the coarse DEM.
function paintCell(batch,tint,outline,a,b,c) {
  const cell=[a,b,c].map(([x,,z])=>[x,z])
  const p=clip(cell,outline)
  if(!p||Math.abs(area(p))<.00001)return
  const u=b[0]-a[0],v=b[2]-a[2],r=c[0]-a[0],s=c[2]-a[2],den=u*s-v*r
  if(Math.abs(den)<.00001)return
  const projected=p.map(([x,z])=>{
    const dx=x-a[0],dz=z-a[2]
    const y=a[1]+((b[1]-a[1])*(dx*s-dz*r)+(c[1]-a[1])*(dz*u-dx*v))/den
    return [x,y+.035,z]
  })
  for(let i=1;i+1<p.length;i++)batch.face(projected[0],projected[i+1],projected[i],null,tint,sand)
}

function paving(batch,outline,tint) {
  if(batch===noop)return
  for(const tri of pieces(outline)) {
    const xs=tri.map(p=>p[0]),zs=tri.map(p=>p[1])
    const x0=Math.floor(Math.min(...xs)/stride)*stride,z0=Math.floor(Math.min(...zs)/stride)*stride
    for(let x=x0;x<Math.max(...xs);x+=stride)for(let z=z0;z<Math.max(...zs);z+=stride) {
      const tile=terrain(x,z)
      const k=(z-tile.z0)/stride*(size/stride+1)+(x-tile.x0)/stride
      const cut=streetBorders(tile).get(k)
      if(cut) {
        for(let j=0;j<cut.length;j+=3)paintCell(batch,tint,tri,cut[j],cut[j+1],cut[j+2])
        continue
      }
      const point=(u,v)=>[u,ground(u,v),v]
      const a=point(x,z),b=point(x+stride,z),c=point(x+stride,z+stride),d=point(x,z+stride)
      paintCell(batch,tint,tri,a,b,c)
      paintCell(batch,tint,tri,a,c,d)
    }
  }
}

function frame([x,z],[a,b]) {
  const length=Math.hypot(a-x,b-z),dx=(a-x)/length,dz=(b-z)/length
  const xy=(u,v)=>[x+dx*u-dz*v,z+dz*u+dx*v]
  const at=(u,v,y)=>[x+dx*u-dz*v,y,z+dz*u+dx*v]
  const yaw=Math.atan2(dz,dx)
  const box=batch=>(u,v,y,w,h,d,color,roll=0,shape='box')=>
    batch.prop(...at(u,v,y),w,h,d,color,yaw,shape,0,roll)
  return {length,dx,dz,xy,at,yaw,box}
}

// Contacts use the same local axes as the renderer and the same finite
// vertical interval as the masonry. Split long walls on the measured profile.
function barrier(panels,a,b,radius,topA,topB=topA,bottom=undefined) {
  const {length:len,dx,dz}=frame(a,b)
  const low=bottom??Math.min(ground(...a),ground(...b))-.3
  const height=Math.max(topA,topB)-low
  if(len<.02||height<=.05)return
  const p=[a[0],topA-height,a[1]],r=[b[0],topB-height,b[1]]
  panels.push({p,r,dx,dz,len,radius,height,foot:low-p[1],footEnd:low-r[1]})
}

function pillar(panels,[x,z],w,d,yaw,top) {
  const a=Math.cos(yaw)*w/2,b=Math.sin(yaw)*w/2
  barrier(panels,[x-a,z-b],[x+a,z+b],d/2,top)
}

function remains(batch,panels,sections) {
  // A weathered coping, darker edge courses and irregular stone below.
  // Never extrapolate missing points across a gallery or entrance.
  let k=0
  for(const [w,line] of sections) {
    for(let i=1;i<line.length;i++) {
      const a=line[i-1],b=line[i]
      const f=frame(a,b),{at,length}=f
      const crown=([x,z,y])=>Math.max(ground(x,z)+.31,y+.07)
      const h=crown(a),g=crown(b)
      const foot=Math.min(...[0,length/2,length].flatMap(u=>
        [-w/2,w/2].map(v=>ground(...f.xy(u,v)))))-.14
      barrier(panels,a,b,w/2,h,g,foot)
      if(batch===noop)continue
      const run=Math.ceil(length/.78)
      for(let j=0;j<run;j++,k++) {
        const u=length*j/run,v=length*(j+1)/run
        const p=(s,t,d)=>at(s,t,h+(g-h)*s/length+d)
        const r=w/2+.028,top=(k*7%5)*.014
        const cap=(u,v,a,b,y,tint)=>batch.face(p(u,a,y),p(u,b,y),p(v,b,y),p(v,a,y),tint,aged)
        cap(u-.018,v+.018,-r,r,top,stone[k*7%6])
        for(const s of [-1,1]) {
          const wall=(low,high,tint)=>batch.face(
            p(u-.018,s*r,low),p(v+.018,s*r,low),p(v+.018,s*r,high),p(u-.018,s*r,high),tint,aged)
          wall(-.17,top,stone[(k+4)%6])
          wall(-.225,-.17,0x86755f)
          batch.face(at(u-.015,s*w/2,foot),at(v+.015,s*w/2,foot),
            p(v+.015,s*r,-.225),p(u-.015,s*r,-.225),stone[k*5%6],aged)
        }
        // Block ends also close mitres at curved and broken ends.
        for(const s of [u,v])batch.face(at(s,-r,foot),at(s,r,foot),
          p(s,r,top),p(s,-r,top),stone[(k+2)%6],aged)
      }
    }
  }
}

// Omit only OSM wall centre-lines replaced by surveyed stonework.
// The park fence, street retaining walls and entrance stay in service.
let replacements
export function isGardenMasonry(x,z,style) {
  if(style!==0)return false
  if(!replacements) {
    replacements=new Map()
    for(const path of gaules.replace)for(let i=1;i<path.length;i++){
      const a=path[i-1],b=path[i],f=frame(a,b)
      for(let j=0;j<=Math.ceil(f.length);j++){
        const [u,v]=f.xy(Math.min(f.length,j),0)
        const key=tileId(u,v)
        if(!replacements.has(key))replacements.set(key,new Set())
        replacements.get(key).add(f)
      }
    }
  }
  for(const f of replacements.get(tileId(x,z))??[]) {
    const [a,b]=f.xy(0,0),u=x-a,v=z-b,d=f.dx*u+f.dz*v
    if(d>=-.14&&d<f.length+.14&&Math.abs(u*f.dz-v*f.dx)<.15)return true
  }
  return false
}

// Keep the other stairways active, in particular both approaches to
// the amphitheatre and the access down to the island's sunken shelter.
export function isGardenPath(kind,p) {
  const paths=kind==='steps'?[voraces.step,souvenir.stairs]:kind==='footway'?gaules.walks:null
  if(!paths)return false
  for(const path of paths) {
    const a=path[0],b=kind==='steps'?path[1]:path.at(-1)
    if(Math.hypot(p[0]/10-a[0],p[1]/10-a[1])<.17&&
       Math.hypot(p.at(-2)/10-b[0],p.at(-1)/10-b[1])<.17)return true
  }
  return false
}

function amphitheatre(batch,panels) {
  paving(batch,gaules.arena,0xc2987c)
  remains(batch,panels,gaules.stone)
  if(batch===noop)return
  // Keep the entire walk between each pair of rails, including where a
  // steep cut through the hill changed the terrain triangle diagonal.
  for(const path of gaules.walks) {
    const side=s=>path.map((point,i)=>{
      const {dx,dz}=frame(path[Math.max(0,i-1)],path[Math.min(path.length-1,i+1)])
      return [point[0]-dz*s,point[1]+dx*s]
    })
    paving(batch,[...side(.98),...side(-.98).reverse()],0xc8b69d)
  }
  // Low tiers of eroded rubble. Use the higher of the laser surface and
  // the final sloping ground in-game so that no edge cuts through the hill.
  let k=0
  for(const fan of gaules.fans) {
    const level=([x,z,y])=>Math.max((y??0)+.07,ground(x,z)+.12)
    for(let i=1;i<fan.length;i++)for(let j=1;j<fan[i].length;j++) {
      const a=fan[i-1][j-1],b=fan[i-1][j],c=fan[i][j],d=fan[i][j-1]
      const low=(a,b,t)=>level(a)*(1-t)+level(b)*t
      const step=(u,v,t)=>{
        const [x,z]=mix(u,v,t)
        return [x,Math.max(ground(x,z)+.09,low(u,v,t)),z]
      }
      const segments=Math.ceil(frame(a,b).length/1.26)
      for(let n=0;n<segments;n++,k++) {
        const point=(t,front)=>{
          const p=step(a,b,t),q=step(d,c,t)
          if(!front)return q
          p[1]+=Math.max(0,Math.min(.43,(q[1]-p[1])*.77))
          return p
        }
        const u=n/segments,v=(n+1)/segments
        const p=point(u,true),q=point(v,true),r=point(v,false),s=point(u,false)
        batch.face(p,q,r,s,stone[(k*7+i)%6],aged)
        for(const [a,b] of [[p,q],[q,r],[s,p],[r,s]]) {
          const base=pt=>[pt[0],ground(pt[0],pt[2])-.27,pt[2]]
          batch.face(base(a),base(b),b,a,stone[(k+1)%6],aged)
        }
      }
    }
  }
  // The repeated fragments south of the arena rest on the grass.
  const row=frame(gaules.arena[0],gaules.arena.at(-3))
  for(let i=0;i<12;i++)for(let j=0;j<3;j++) {
    if((i*3+j)%7===0)continue
    const [x,z]=row.xy(i*1.25,2.38+j*1.33)
    const y=ground(x,z)
    batch.prop(x,y+.045,z,.48,.175,.94,stone[(i+j)%6],row.yaw+.05*Math.sin(i+j))
  }
}

function traboule(batch,panels) {
  const {step,flight,levels,court}=voraces
  const [high,low]=levels
  const approach=frame(step[0],step[1])
  const stair=approach.box(batch)
  const {at,xy}=approach
  const L=approach.length,pitch=L/step[2],rise=(high-low)/step[2]
  const angle=Math.atan2(low-high,L)
  // Two raised stone courts beside a central run of 36 steps. End the
  // overhead planes at the real descent, keeping the alley at its full width.
  function platform(poly) {
    for(let i=0;i<poly.length;i++) {
      const a=poly[i],b=poly[(i+1)%poly.length]
      const top=p=>[p[0],high,p[1]]
      const base=p=>[p[0],ground(...p)-.4,p[1]]
      batch.face(base(a),base(b),top(b),top(a),0xb3987b,aged)
      if(i>0&&i<poly.length-1)batch.face(top(poly[0]),top(a),top(b),null,0xdac6a6,aged)
    }
  }
  platform([court[3],court[0],xy(0,-1.13),xy(0,1.13)])
  for(const s of [-1,1]) {
    const corner=s>0?court[5]:court[11]
    const end=mix(corner,xy(L*.505,0),.21)
    const start=s>0?court[3]:court[0]
    const left=xy(0,s*1.13),right=xy(L*.505,s*1.13)
    platform([start,corner,right,left])
    barrier(panels,left,right,.095,high+1)
    barrier(panels,corner,right,.11,high+1)
    const f=frame(end,right),box=f.box(batch)
    for(const [length,place] of [[L*.505,(u,y,w,h,d,c)=>stair(u,s*1.13,y,w,h,d,c)],
                                  [f.length,(u,y,w,h,d,c)=>box(u,0,y,w,h,d,c)]]) {
      for(let j=0;j<=16;j++)place(j*length/16,high+.48,.028,.97,.034,iron)
      for(const h of [.11,.89,.98])place(length/2,high+h,length,.045,.058,iron)
    }
    const run=Math.hypot(L,high-low)
    stair(L/2,1.03*s,(high+low)/2+.95,run,.068,.07,iron,angle)
    stair(L/2,1.03*s,(high+low)/2+.18,run,.083,.086,ash,angle)
    for(let i=0;i<=step[2];i++)stair(i*pitch,1.03*s,high-i*rise+.48,.034,.92,.034,iron)
    barrier(panels,xy(L*.505,s*1.03),xy(L,s*1.03),.055,
      high+.97-(high-low)*.505,low+.97)
  }
  for(let i=0;i<step[2];i++) {
    const u=pitch*(i+.5),h=high-rise*i
    stair(u,0,h-.101,pitch+.009,.2,2.18,i%5?lime:0xbfae96)
    stair(u+pitch*.45,0,h-.025,.056,.05,2.2,0xe3d6c3)
  }
  for(const side of [-1,1])batch.face(at(0,side*1.08,low-1),at(L,side*1.08,low-1),
    at(L,side*1.08,low),at(0,side*1.08,high),0xbba68c,aged)
  batch.face(at(L,-1.08,low-1),at(L,1.08,low-1),at(L,1.08,low+.02),at(L,-1.08,low+.02),ash,aged)
  // No hollow under the approach or access from the wrong level.
  barrier(panels,xy(.1,-1.06),xy(.1,1.06),.11,high)
  barrier(panels,xy(L*.51,-1.06),xy(L*.51,1.06),.11,(high+low)/2)

  // Six repeating diagonal flights along the surveyed back elevation.
  // Leave the doorway clear and the landings separated by a shadow joint.
  const f=frame(flight[0],flight[1]),box=f.box(batch)
  const span=f.length-2.16,height=3.37,run=span-1.42
  const slope=Math.atan2(height,run),len=Math.hypot(height,run)
  const wall=-1.24,front=wall-1.04
  const plaster=0xbb9072,edge=0xd9b592
  const west=-.41,east=west+span
  const middle=(west+east)/2
  box(middle,wall-.49,low-.51,span+.64,.99,1.19,ash)
  for(let i=0;i<=6;i++) {
    const base=low+i*height
    box(middle,wall,base+height*.45,span+.6,height+.015,.11,0x866754)
    // Recesses leading into the gallery.
    for(const x of [west+.35,east-.35]) {
      box(x,wall-.07,base+1.24,.8,2.48,.085,0x3e3531)
      box(x,wall-.129,base+1.04,.63,2.02,.049,0x585649)
      box(x,wall-.134,base+2.25,.64,.31,.043,0x5c7580)
      box(x+.21,wall-.16,base+1.07,.052,.09,.04,0xcda95e)
      box(x,wall-.115,base+2.53,.95,.1,.09,edge)
      box(x,wall-.53,base-.074,1,.161,1.18,edge)
      box(x,front,base+.43,.94,.85,.132,plaster)
      box(x,front,base+.89,.96,.08,.173,lime)
      box(x,front,base+.98,.97,.038,.057,iron)
    }
    for(const x of [west-.21,east+.21]) {
      box(x,front,base+height*.45,.265,height+.1,.33,edge)
      box(x,front,base+.18,.32,.115,.39,0xc49874)
    }
    if(i===6)break
    for(let j=0;j<flight[2];j++) {
      box(west+.71+run*(j+.5)/flight[2],wall-.52,base+height*(j+1)/flight[2]-.115,
        run/flight[2]+.01,.23,.96,0xa7876a)
    }
    const y=base+height/2
    box(middle,wall-.55,y-.094,len,.238,1.09,0x90684b,slope)
    box(middle,front,y+.384,len+.12,.96,.142,plaster,slope)
    box(middle,front,y+.91,len+.095,.083,.185,lime,slope)
    box(middle,front,y+.995,len+.12,.036,.055,iron,slope)
    for(let j=0;j<9;j++)box(west+.71+run*j/8,front,base+height*j/8+.95,.024,.1,.026,iron)
  }
  const ridge=low+6*height+2.74
  box(middle,wall-.55,ridge,span+1.04,.215,1.65,0xa85338)
  for(let i=0;i<14;i++)box(west-.2+i*(span+.4)/13,wall-.54,ridge-.17,.095,.15,1.69,0x684b37)
  barrier(panels,f.xy(west-.35,front+.42),f.xy(east+.35,front+.42),.59,ridge)
}

function garden(batch,panels) {
  // The mosaics are interpreted as pale shell rosettes, pebble medallions
  // and ochre fragments. The creepers leave the central alley uncovered.
  const beams=rosa.axes.map((row,i)=>i?row:row.map((p,j)=>mix(p,rosa.axes[1][j],.13)))
  const gravel=0xac9578,pearl=0xebd8b8,pebble=0x8c7661
  const greens=[0x697635,0x809750,0x636e35,0x529060,0x8c9948]
  const height=p=>Math.max(ground(p[0],p[1])+2.24,Math.min(p[2]??247.15,247.66))
  const exists=(i,j)=>!(i===3&&(j===0||j>2))&&!(j===0&&i>=2)
  paving(batch,rosa.area,0xb6a080)
  function beam(a,b) {
    const f=frame(a,b),box=f.box(batch)
    const ha=height(a),hb=height(b),roll=Math.atan2(hb-ha,f.length)
    box(f.length/2,0,(ha+hb)/2,Math.hypot(f.length,ha-hb),.36,.41,gravel,roll)
    box(f.length/2,0,(ha+hb)/2+.21,Math.hypot(f.length,ha-hb),.08,.46,pearl,roll)
    for(let i=1;i<9;i++) {
      const t=i/9,y=ha+(hb-ha)*t
      box(f.length*t,0,y+.34,.5,.24,.46,greens[i%5],roll,'crown')
      for(const s of [-1,1])box(f.length*t,.23*s,y,.21,.128,.045,i%2?pearl:pebble,roll)
    }
  }
  for(const [i,row] of beams.entries())for(const [j,p] of row.entries()) {
    if(!exists(i,j))continue
    const [x,z]=p,y=ground(x,z),h=height(p),r=.198
    const disk=(u,v,a,w,b,c,shape='drum')=>batch.prop(x+u,a,z+v,w,b,w,c,0,shape)
    disk(0,0,(h+y)/2,r*2,h-y+.14,gravel)
    disk(0,0,y+.12,.54,.27,pebble)
    disk(0,0,h-.23,.56,.14,pearl)
    for(let k=0;k<6;k++) {
      const a=k*tau/6,t=(k%3)*.51+y+.56
      disk(r*Math.cos(a),r*Math.sin(a),t,.123,.36,pearl,'crown')
      disk(r*Math.cos(a),r*Math.sin(a),t+.45,.143,.27,pebble,'crown')
    }
    const flower=(i+j)%3===0
    disk(0,0,h+.25,flower?.86:.54,.23,pearl)
    disk(0,0,h+.49,flower?1.09:.8,.73,greens[(i+j)%5],'crown')
    if(flower)for(let k=0;k<7;k++) {
      const a=k*tau/7
      disk(.38*Math.sin(a),.38*Math.cos(a),h+.61,.19,.3,k%3?0xce655b:0xf0b552,'crown')
    }
    pillar(panels,p,.48,.48,0,h+.3)
    if(i>0&&exists(i-1,j)&&(j!==2||i===2))beam(beams[i-1][j],p)
    if(j>0&&exists(i,j-1))beam(row[j-1],p)
  }
  const b=frame(beams[0][0],beams[0][4]),box=b.box(batch)
  for(const [u,v] of [[2.3,2],[5.3,2.1],[7.54,2.25],[9.6,2.3],[13.88,2.55],[5.58,8.52],[7.51,8.53]]) {
    const origin=b.xy(u,v),y=ground(...origin)
    box(u,v,y+.34,.64,.78,.64,gravel,0,'drum')
    box(u,v,y+.73,1.02,.16,1.02,pearl,0,'drum')
    for(let i=0;i<8;i++){
      const a=i*tau/8
      box(u+.31*Math.cos(a),v+.31*Math.sin(a),y+.92,.45,.58,.47,greens[i%5],a,'crown')
    }
    pillar(panels,origin,.79,.79,b.yaw,y+.79)
  }
}

// Keep measured edges continuous even when effective street widths exceed
// the historic parcel. Move both the masonry and its contact centreline by
// the same amount, with a little room behind the kerb where space permits.
function setback([x,z,h],width) {
  const y=ground(x,z)
  const roads=nearbySegments(x,z,11)
  for(let pass=0;pass<2;pass++)for(const q of roads) {
    if(q.bridge||q.tunnel)continue
    const u=x-q.a.x,v=z-q.a.z
    const along=u*q.dx+v*q.dz
    if(along< -1.2||along>q.len+1.2||Math.abs(q.a.y+q.grade*along-y)>3)continue
    const t=Math.max(0,Math.min(1,along/q.len))
    const across=q.dx*v-q.dz*u,side=across<0?-1:1
    const road=(q.a.half??q.width)*(1-t)+(q.b.half??q.width)*t
    const walk=Math.min(walkWidth(q,side,t),1.1)
    const shift=road+walk+width/2+.46-Math.abs(across)
    if(shift<=0)continue
    x-=side*q.dz*shift
    z+=side*q.dx*shift
  }
  return [x,z,h]
}

function ruins(batch,panels) {
  const {arch,font,area:boundary}=jean
  if(batch!==noop)paving(reserve(batch,{margin:.72,bottom:-.42,top:4.25}),
    boundary.map(p=>setback(p,0)),0xc3b091)
  remains(batch,panels,jean.stone.map(([w,line])=>[w,line.map(p=>setback(p,w))]))
  // Two clustered piers and a surviving arch, following the actual top
  // line sampled at 17 points. The opening is also open in the collision.
  const f=frame(arch[0],arch.at(-1)),box=f.box(batch)
  for(const u of [-.35,f.length+.35]) {
    const [x,z]=f.xy(u,0),bottom=ground(x,z)-.35,top=172.94
    box(u,0,(top+bottom)/2,1.05,top-bottom,1.08,0xb1997c)
    for(const i of [-1,1])for(const j of [-1,1]) {
      box(u+.48*i,.48*j,(top+bottom)/2,.48,top-bottom-.1,.48,0xcbb591,0,'drum')
    }
    for(const [y,w,h] of [[167.31,1.95,.56],[167.66,1.66,.19],[172.56,1.46,.21],
                          [172.75,1.7,.18],[172.92,1.89,.18]])box(u,0,y,w,h,w,lime)
    pillar(panels,[x,z],1.79,1.79,f.yaw,top)
  }
  for(let i=1;i<arch.length;i++) {
    const cut=(j,s,offset)=>{
      const [x,z,y]=arch[j]
      return [x-f.dz*s,y-offset,z+f.dx*s]
    }
    const a=i-1,b=i
    for(const s of [-.45,.45]) {
      batch.face(cut(a,s,0),cut(b,s,0),cut(b,s,.49),cut(a,s,.49),stone[i%6],aged)
      const n=s*1.1
      batch.face(cut(a,n,.35),cut(b,n,.35),cut(b,n,.45),cut(a,n,.45),lime,aged)
    }
    for(const h of [0,.49])batch.face(cut(a,-.45,h),cut(b,-.45,h),
      cut(b,.45,h),cut(a,.45,h),h?ash:lime,aged)
  }
  const [x,z]=font,top=ground(x,z)+.39
  // The early baptistery, its octagonal surround and sunken interior.
  for(let i=0;i<8;i++) {
    const a=i*tau/8+.41,c=Math.cos(a),s=Math.sin(a)
    const run=frame([x+2.55*c+1.07*s,z+2.55*s-1.07*c],[x+2.55*c-1.07*s,z+2.55*s+1.07*c])
    const b=run.box(batch),y=ground(...run.xy(1.07,0))
    b(1.07,0,y+.11,2.27,.55,.44,stone[i%6])
    b(1.07,0,y+.405,2.33,.115,.49,lime)
    barrier(panels,run.xy(0,0),run.xy(2.14,0),.24,y+.46)
  }
  batch.prop(x,top-.24,z,2.12,.36,2.12,ash,0,'drum')
  batch.prop(x,top-.029,z,1.79,.07,1.79,0x847664,0,'drum')
}

function monument(batch,panels) {
  const {center:[x,y,z],v,t,data}=souvenir
  const [a,b,count]=souvenir.stairs
  const f=frame(a,b),heading=f.yaw
  const axis=frame([x,z],a)
  for(let j=-4;j<=4;j++) {
    const half=4.18*Math.sqrt(1-(j/5.4)**2)
    barrier(panels,axis.xy(j-1,0),axis.xy(j+1,0),half,y+1.56)
  }
  pillar(panels,[x,z],6.44,4.24,heading,y+9.13)
  if(batch===noop)return
  const bytes=unzlibSync(Uint8Array.from(atob(data),s=>s.charCodeAt(0)))
  const vertices=new Int16Array(bytes.buffer,bytes.byteOffset,3*v)
  const faces=new Uint16Array(bytes.buffer,bytes.byteOffset+6*v,3*t)
  const tones=[0x585651,0x686661,0x79776e,0x868379,0x918e85,
    0xa39f92,0xb6b2a3,0xc6c2b2,0xd7d1c2,0xe3decd]
  const points=Array.from({length:v},(_,i)=>
    [x+vertices[3*i]/100,y+vertices[3*i+1]/100,z+vertices[3*i+2]/100])
  for(let i=0;i<t;i++)batch.face(points[faces[3*i]],points[faces[3*i+1]],points[faces[3*i+2]],
    null,tones[bytes[6*(v+t)+i]],aged)
  // Oval steps below the sculpture, oriented along the island avenue.
  for(let i=0;i<3;i++) {
    const w=11.39-i*.38,d=9.19-i*.38
    const h=y+.27-i*.19
    batch.prop(x,h-.63,z,w,1.26,d,stone[4-i],heading,'drum')
  }
  // The head of the terrace descends on a half-octagon. Use the actual
  // stair direction, width of the run and step count recorded by OSM.
  const outer=axis.length+f.length
  const level=ground(...b)
  const corners=[-4,-3,-1,1,3,4].map(i=>i*Math.PI/8)
  function ring(t) {
    const r=(axis.length+f.length*t)/Math.cos(Math.PI/8)
    return corners.map(angle=>axis.xy(r*Math.cos(angle),r*Math.sin(angle)))
  }
  const pavingEdge=ring(0)
  const apron=pavingEdge.map(p=>mix([x,z],p,.57))
  paving(batch,[axis.xy(-5.4,-9.6),...apron,axis.xy(-5.4,9.6)],0xcdbc9e)
  const edge=(p,dy=0)=>[p[0],ground(...p)+dy,p[1]]
  for(let i=1;i<apron.length;i++) {
    const high=p=>[p[0],y,p[1]]
    batch.face(edge(apron[i-1],.035),edge(apron[i],.035),high(pavingEdge[i]),high(pavingEdge[i-1]),
      0xcdbc9e,aged)
  }
  for(let j=0;j<count;j++) {
    const inner=ring(j/count),rim=ring((j+1)/count)
    const h=y+(level-y)*j/count
    function pt([x,z],dy=0) {
      return [x,Math.max(h,ground(x,z)+.064)+dy,z]
    }
    for(let i=1;i<corners.length;i++) {
      const u=inner[i-1],v=inner[i],p=rim[i-1],q=rim[i]
      batch.face(pt(u),pt(v),pt(q),pt(p),j%3===0?0xc0b29f:0xb8ab99,aged)
      batch.face(pt(p),pt(q),edge(q,-.2),edge(p,-.2),ash,aged)
      if(i===1)batch.face(pt(u),pt(p),edge(p,-.2),edge(u,-.2),ash,aged)
      if(i===corners.length-1)batch.face(pt(v),pt(q),edge(q,-.2),edge(v,-.2),ash,aged)
      if(!j) {
        batch.face(pt(u),pt(v),pt(v,-1.62),pt(u,-1.62),ash,aged)
        if(i===1)batch.face(pt(u),edge(apron[i-1],.035),edge(apron[i-1],-.2),edge(u,-.2),ash,aged)
        if(i===corners.length-1)batch.face(pt(v),edge(apron[i],.035),edge(apron[i],-.2),edge(v,-.2),ash,aged)
      }
    }
  }
}

const plans=[
  [amphitheatre,gaules.area],
  [traboule,voraces.court],
  [garden,rosa.area],
  [ruins,jean.area],
  [monument,[[souvenir.center[0],souvenir.center[2]]]]
]

const empty=[]
let registry
function jobs(key) {
  if(!registry) {
    registry=new Map()
    for(const [build,points] of plans) {
      const xs=points.map(a=>a[0]),zs=points.map(a=>a[1])
      const a=Math.min(...xs),b=Math.max(...xs),c=Math.min(...zs),d=Math.max(...zs)
      const job={build,owner:tileId((a+b)/2,(c+d)/2)}
      for(const x of [a-12,b+12])for(const z of [c-12,d+12]) {
        const k=tileId(x,z)
        if(!registry.has(k))registry.set(k,new Set())
        registry.get(k).add(job)
      }
    }
  }
  return registry.get(key)??empty
}

export function drawGardens(tile,batch) {
  for(const job of jobs(tile.key))if(job.owner===tile.key) {
    const panels=[]
    job.build(batch,panels)
    job.panels=panels
  }
}

// A teleport can request collisions before the first frame of the mesh.
// Keep only contacts cached, never the temporary render geometry.
const noop={face(){},prop(){}}
const contacts=new Map()
export function gardenPanels(tile) {
  if(!tile)return empty
  if(contacts.has(tile.key))return contacts.get(tile.key)
  const result=[]
  for(const job of jobs(tile.key)) {
    if(!job.panels) {
      const panels=[]
      job.build(noop,panels)
      job.panels=panels
    }
    for(const w of job.panels)
      if(tileId((w.p[0]+w.r[0])/2,(w.p[2]+w.r[2])/2)===tile.key)result.push(w)
  }
  if(result.length)contacts.set(tile.key,result)
  return result.length?result:empty
}
