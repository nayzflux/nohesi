// The theatre, Odeon and museum of Roman Lyon. Bearings refer to the open
// side of each theatre. Local U runs from the orchestra towards the stage,
// V along the stage. Survey and vehicle heights are IGN69 metres.
import survey from './map/lugdunum.js'
import { texture } from './graphics.js'
import { litPane } from './window-light.js'
import { DoubleSide, MeshLambertMaterial, RepeatWrapping } from 'three'

const rad=Math.PI/180
const stone=[0xbba994,0xcab9a4,0xc4b49f,0xcdbeac,0xad9d89,0xbfab94,0xbaa890]
const shade=0x8c7967,rubble=0x93806a,cream=0xe0d5be
const materials={}
function finish(kind){
  if(materials[kind])return materials[kind]
  const map=texture(kind==='sign'?1024:256,256,ctx=>{
    if(kind==='sign'){
      ctx.fillStyle='#f9f3e5'
      ctx.textAlign='center'
      ctx.font='bold 145px Arial'
      ctx.fillText('LUGDUNUM',512,147,970)
      ctx.font='bold 53px Arial'
      ctx.fillText('MUSÉE & THÉÂTRES ROMAINS',512,220,960)
      return
    }
    let seed=127
    const rnd=()=>{seed=seed*16807%2147483647;return seed/2147483647}
    ctx.fillStyle='#a5a29b'
    ctx.fillRect(0,0,256,256)
    if(kind==='marble'){
      // Coloured porphyry, granite and Numidian yellow. A geometric
      // evocation of the Odeon's opus sectile, not a tracing of the mosaic.
      ctx.fillStyle='#f6eed9'
      ctx.fillRect(0,0,256,256)
      const stones=['#864637','#285854','#b78d49','#8b6369']
      for(let j=0;j<4;j++)for(let i=0;i<4;i++){
        ctx.save()
        ctx.translate(32+i*64,32+j*64)
        ctx.fillStyle=stones[(i*3+j)%4]
        ctx.fillRect(-28,-28,56,56)
        ctx.rotate(Math.PI/4)
        ctx.fillStyle='#eee6cf'
        ctx.fillRect(-18,-18,36,36)
        ctx.fillStyle=stones[(i*3+j+1)%4]
        ctx.fillRect(-12,-12,24,24)
        ctx.restore()
      }
    }else{
      const wood=kind==='stage',block=kind==='wall'
      const h=wood?16:block?32:128,w=wood?128:block?64:256
      for(let j=0;j<256/h;j++)for(let i=-1;i<256/w;i++){
        const x=i*w+(j%2)*w/2,y=j*h
        const g=Math.round(wood?208+26*rnd():206+46*rnd())
        ctx.fillStyle='rgb('+g+','+g+','+g+')'
        ctx.fillRect(x+1,y+1,w-(block?3:1),h-(block?3:1))
        ctx.fillStyle='#ffffff40'
        ctx.fillRect(x+1,y+1,w-3,1)
        if(wood)for(let k=0;k<6;k++){
          ctx.fillStyle='#5336210e'
          ctx.fillRect(x+rnd()*40,y+1+rnd()*14,rnd()*80+5,.75)
        }
      }
    }
    for(let i=0;i<2800;i++){
      ctx.fillStyle=rnd()>.5?'#ffffff1d':'#3e2e1f19'
      ctx.fillRect(rnd()*256,rnd()*256,rnd()*2+1,1)
    }
  })
  if(kind!=='sign')map.wrapS=map.wrapT=RepeatWrapping
  const mat=new MeshLambertMaterial({map,vertexColors:true,side:DoubleSide,alphaTest:kind==='sign'?.5:0})
  mat.userData.wall=true
  return materials[kind]=mat
}
const plans=survey.map(({x,z,yaw,rows,wall},i)=>{
  const c=Math.cos(yaw*rad),s=Math.sin(yaw*rad)
  const point=(u,y,v)=>[x+c*u-s*v,y,z+s*u+c*v]
  const local=(X,Z)=>[(X-x)*c+(Z-z)*s,(Z-z)*c-(X-x)*s]
  const at=(r,y,a)=>point(-r*Math.cos(a*rad),y,r*Math.sin(a*rad))
  const big=!i,deck=big?260.87:259.33,stage=big?11.2:10.1,end=big?35:18
  const floor=big?259.72:259.24
  const apron=big?[[9.35,259.98],[10.45,260.13],[11.55,260.28],[12.65,259.67]]:
    [[6.5,259.38],[7.5,259.53],[8.5,259.68],[9.55,259.34]]
  const outer=rows.at(-1)[0]+(big?1.12:1.75)
  const aisles=big?[-43,0,42]:[0]
  return {x,z,point,local,at,big,rows,wall,deck,stage,end,floor,apron,outer,aisles}
})

// Keep the amphitheatre as a single mesh across the tile boundary through
// the upper rows. Both theatre centres belong to -5001.
const bowlTile=-5001,museumTile=-5002
const inside=(x,z)=>x> -1130&&x< -1020&&z> -275&&z< -56
// Corners of Bernard Zehrfuss's two concrete light cannons, from the
// roof discontinuities in the 2023 survey. Their fronts look southwest.
const windows=[
  [-1032,-266.3,-1029.8,-263.5,269.52,273.78],
  [-1007.8,-253.8,-1003.8,-250.8,266.04,270.32]
].map(([x,z,X,Z,base,top])=>{
  const width=Math.hypot(X-x,Z-z),a=(X-x)/width,b=(Z-z)/width
  const point=(u,y,v)=>[x+a*u-b*v,y,z+b*u+a*v]
  return {x,z,a,b,base,top,width,point}
})

// This one footprint is OSM 190243445, the grassy crown of a vomitorium.
// The district CityGML block that includes the museum is kept intact.
export function isLugdunumFootprint(tile,rings){
  if(tile.key!==bowlTile)return false
  let h=2166136261
  for(const n of rings[0])h=Math.imul(h^(n&65535),16777619)
  return (h>>>4&0xffffff)===1594649
}

function rowAt(plan,r){
  let l=0,h=plan.rows.length
  while(l<h){
    const m=(l+h)>>1
    if(plan.rows[m][0]>r)h=m
    else l=m+1
  }
  return l-1
}
function surface(plan,u,v){
  if(u>=0&&u<=plan.stage&&Math.abs(v)<=plan.end)return plan.deck
  if(u>0)return
  const r=Math.hypot(u,v)
  if(r>plan.outer){
    if(!plan.big&&r<=31.65&&Math.abs(Math.atan2(v,-u))<=61*rad)return 265.64
    return
  }
  const i=rowAt(plan,r)
  if(i<0){
    for(let n=plan.apron.length-1;n>=0;n--)if(r>=plan.apron[n][0])return plan.apron[n][1]
    return plan.floor
  }
  const [radius,y,start,end]=plan.rows[i],angle=Math.atan2(v,-u)/rad
  if(angle<start||angle>end)return
  const outer=plan.rows[i+1]?.[0]??plan.outer
  if(plan.aisles.some(a=>Math.abs(angle-a)<=2)&&r<.5*(radius+outer))
    return .5*(y+(plan.rows[i-1]?.[1]??plan.apron.at(-1)[1]))
  return y
}

export function lugdunumSurface(x,z,h){
  if(inside(x,z))for(const plan of plans){
    const y=surface(plan,...plan.local(x,z))
    if(y!==undefined)return y
  }
  return h
}

// Drop only the support grid below the surviving treads. The rendered
// vertical faces close the difference against the surrounding hillside.
// Always evaluate in world space so both halves of a tile seam agree.
export function fitLugdunumTerrain(tile,h,stride,count){
  if(tile.key!==bowlTile&&tile.key!==museumTile)return
  for(let j=0;j<=count;j++)for(let i=0;i<=count;i++){
    const x=tile.x0+i*stride,z=tile.z0+j*stride
    const k=j*(count+1)+i
    if(z< -245&&z> -275)for(const w of windows){
      const u=(x-w.x)*w.a+(z-w.z)*w.b,v=(z-w.z)*w.a-(x-w.x)*w.b
      if(u> -1.75&&u<w.width+1.75&&v> -1.5&&v<2.1)h[k]=Math.min(h[k],w.base-.08)
    }
    if(!inside(x,z))continue
    for(const plan of plans){
      if(Math.abs(x-plan.x)>41||Math.abs(z-plan.z)>43)continue
      // Include vertices adjacent to the ring. Sampling just at the grid
      // centre would let an uphill face cut through a step in the same cell.
      for(const dx of [-1,0,1])for(const dz of [-1,0,1]){
        const [u,v]=plan.local(x+dx*stride,z+dz*stride)
        const y=surface(plan,u,v)
        if(y!==undefined)h[k]=Math.min(h[k],y-.14)
      }
    }
  }
}

export function isLugdunumFence(x,z,style){
  if(!inside(x,z)||style>3)return false
  return plans.some(plan=>{
    const [u,v]=plan.local(x,z)
    if(surface(plan,u,v)!==undefined)return true
    return !plan.big&&u< -8&&Math.abs(Math.hypot(u,v)-34)<2.8
  })
}

export function isLugdunumPath(kind,points){
  if(kind!=='steps'&&kind!=='footway')return false
  for(let i=0;i<points.length;i+=2){
    const x=points[i]/10,z=points[i+1]/10
    if(!inside(x,z))continue
    for(const plan of plans){
      const [u,v]=plan.local(x,z)
      if(kind==='steps'&&u< -5&&Math.hypot(u,v)<plan.rows[0][0]+2)return true
      if(kind==='footway'&&Math.abs(u)<2&&Math.abs(v)<plan.rows[0][0])return true
    }
  }
  return false
}

function seating(plan,batch,far){
  const {at,rows,outer,floor,apron,aisles}=plan
  const face=(...args)=>batch.face(...args)
  const cuts=new Set([-90,90])
  for(let a=-90;a<90;a+=far?12:3)cuts.add(a)
  for(const [,,l,r] of rows){cuts.add(l);cuts.add(r)}
  if(!far)for(const edge of aisles){
    cuts.add(edge-2);cuts.add(edge+2)
    for(const value of cuts)if(Math.abs(value-edge)<2)cuts.delete(value)
  }
  const ends=Array.from(cuts).sort((a,b)=>a-b)
  for(let j=1;j<ends.length;j++){
    const a=ends[j-1],b=ends[j],m=(a+b)*.5
    const aisle=!far&&aisles.some(t=>Math.abs(t-m)<2)
    const edge=(r,y,low,color)=>{
      if(Math.abs(low-y)<.005)return
      face(at(r,y,a),at(r,y,b),at(r,low,b),at(r,low,a),color)
    }
    const band=(l,r,y,color)=>face(at(l,y,a),at(l,y,b),at(r,y,b),at(r,y,a),color,
      far?undefined:finish('slab'),1,.5)
    const cheek=(r,R,y,t,low)=>face(at(r,y,t),at(R,y,t),at(R,low,t),at(r,low,t),rubble)
    const radius=apron[0][0]
    if(far)face(at(0,floor,0),at(radius,floor,a),at(radius,floor,b),null,cream)
    else{
      const size=plan.big?4.6:2.1
      const r=radius-.54
      const uv=t=>[r*Math.cos(t*rad)/size,r*Math.sin(t*rad)/size]
      face(at(0,floor,0),at(r,floor,a),at(r,floor,b),null,plan.big?cream:0xffffff,
        finish(plan.big?'slab':'marble'),1,1,[0,0,...uv(a),...uv(b)])
      const ring=(l,r,col)=>face(at(l,floor,a),at(l,floor,b),at(r,floor,b),at(r,floor,a),col)
      ring(r,r+.1,plan.big?shade:0x326057)
      ring(r+.1,r+.42,plan.big?cream:j%2?0xa35d49:0xc2a571)
      ring(r+.42,radius,plan.big?shade:0x326057)
    }
    let previous=floor
    for(let i=0;i<apron.length;i++){
      const [r,y]=apron[i],R=apron[i+1]?.[0]??rows[0][0]
      band(r,R,y,i===3?0xb7a58d:stone[(j+i)%3])
      edge(r,y,previous,shade)
      for(const t of [a,b])if(Math.abs(t)===90)cheek(r,R,y,t,floor-1.6)
      previous=y
    }
    let R=rows[0][0],open=true
    for(let i=0;i<rows.length;i++){
      const [r,y,start,end]=rows[i]
      if(m<start||m>end){
        if(open)edge(r,previous,previous-3.1,rubble)
        open=false
        continue
      }
      const joined=r===R
      open=true
      R=rows[i+1]?.[0]??outer
      const split=(r+R)*.5,half=(y+previous)*.5
      const tint=stone[(j*19+13*i+i*j)%stone.length]
      if(aisle){
        band(r,split,half,0x978d7e)
        edge(r,half,previous,shade)
        edge(split,y,half,shade)
        for(const t of [a,b])cheek(r,split,y,t,half)
      }else edge(r,y,joined?previous:y-4.9,shade)
      band(aisle?split:r,R,y,aisle?0xa9a08e:tint)
      for(const t of [a,b])if(t===start||t===end)cheek(r,R,y,t,y-4.9)
      previous=y
    }
    if(R===outer)edge(R,previous,previous-3.1,rubble)
  }
}

function stageFloor({point,stage,deck,end,big},batch,far){
  const p=(u,v)=>point(u,deck,v),q=(u,v)=>point(u,deck-9,v)
  batch.face(p(0,-end),p(stage,-end),p(stage,end),p(0,end),0xaf8868,
    far?undefined:finish('stage'),stage/4,end*.57)
  const wall=far?undefined:finish('wall')
  for(const v of [-end,end])batch.face(p(0,v),p(stage,v),q(stage,v),q(0,v),rubble,wall,stage*.32,3.8)
  for(const u of [0,stage])batch.face(p(u,-end),p(u,end),q(u,end),q(u,-end),u?rubble:cream,wall,end*.64,3.8)
  if(!far&&big){
    // Recesses in the low front wall of the pulpitum.
    for(let v=-11;v<=11;v+=2){
      const at=(d,h)=>point(-.04,deck+h,v+d)
      batch.face(at(-.67,-.97),at(.67,-.97),at(.67,-.21),at(-.67,-.21),0x756558,wall)
      batch.face(at(-.72,-.21),at(.72,-.21),at(.72,-.12),at(-.72,-.12),cream)
    }
  }
}

// Shared contact and rendering outlines. The tops of the ruins are not
// level, so derive the collision range per short panel, not per monument.
function perimeter(points){
  return points.flatMap(([x,,z])=>[x*10,z*10])
}

function ruins(plan,batch,far,add){
  const {point,at,wall,outer}=plan
  const material=far||add?undefined:finish('wall')
  const put=(p,h)=>[p[0],h,p[2]]
  function piece(corners,bottom,tint){
    if(add){
      add([perimeter(corners)],bottom,Math.max(...corners.map(p=>p[1])))
      return
    }
    batch.face(...corners,stone[1])
    for(let i=0;i<4;i++){
      const a=corners[i],b=corners[(i+1)%4]
      batch.face(a,b,put(b,bottom),put(a,bottom),tint,material,
        Math.hypot(b[0]-a[0],b[2]-a[2])/2,(a[1]+b[1]-2*bottom)*.31)
    }
  }
  function base(x,z,w,d,y,Y,tint){
    piece([point(x,Y,z),point(x+w,Y,z),point(x+w,Y,z+d),point(x,Y,z+d)],y,tint)
  }
  if(plan.big){
    // Breaks in the masonry correspond to the mapped service walks.
    // Omit the temporary seating equipment and the tent of the 2023 event.
    for(const [v,V,y] of [[-36,-29,262.55],[-29,-22,262.31],[-15,-8,261.93],
                          [7,15,262.01],[20,27,262.19],[27,35,262.45]]){
      base(24.1,v,1.9,V-v,258.45,y,rubble)
      base(23.4,v+.15,3.2,1.6,258.45,y+.23,0xa59378)
      if(!far||add)for(let q=v+2;q<V-.74;q+=1.35)
        base(24.14,q,1.8,1.32,y-.08,y+.11+.19*Math.sin(q*15),stone[5])
    }
    for(const [x,z,height] of [[23.8,-32,2.52],[23.6,-22.9,1.39],[23.8,-11.2,1.84],
                               [23.65,11.8,2.83],[23.75,22.5,1.27],[23.9,33.2,1.56]]){
      base(x-.68,z-.68,1.36,1.36,260.3,262.67,cream)
      const ring=(y,r,i)=>point(x+r*Math.cos(i*Math.PI/5),y,z+r*Math.sin(i*Math.PI/5))
      if(add){
        add([perimeter(Array.from({length:10},(_,i)=>ring(262.67,.51,i)))],262.67,262.67+height)
        continue
      }
      for(let j=0;j<10;j++){
        const low=k=>ring(262.67,.51,k)
        const high=k=>ring(262.67+height+.14*Math.sin(k*Math.PI/5),.454,k)
        batch.face(low(j),low(j+1),high(j+1),high(j),0xd6c6ab)
        batch.face(high(j),high(j+1),point(x,262.67+height,z),null,0xb7aa95)
      }
    }
    return
  }

  // The Odeon's stage rests over the eastern terrace. The retaining
  // masonry and its projecting piers continue down to the lower garden.
  for(let i=-4;i<=4;i++)base(10.03,4*i-.7,2.5+.32*Math.cos(i),1.4,251.62,
    258.03+.31*Math.cos(4*i),stone[5])
  for(const s of [-1,1]){
    base(1.48,s*19.25-1,8.52,2,252.11,260.15,rubble)
    base(2.48,s*21.35-.74,3.2,1.48,253.03,260.98,0xb8a384)
  }
  // The original wall is a series of surviving piers, interrupted by
  // access passages. Preserve the measured notches in the crest.
  const n=far&&!add?4:2
  const inner=t=>33.4+.22*Math.sin(2*t*rad)
  const rim=t=>35.96+.38*Math.cos(3*t*rad)
  for(let i=0;i<wall.length-1;i+=n){
    const j=Math.min(wall.length-1,i+n),a=i-76,b=j-76
    const y=wall[i],Y=wall[j]
    if(Math.max(y,Y)<267)continue
    const tint=stone[4+i%3]
    piece([at(inner(a),y,a),at(inner(b),Y,b),at(rim(b),Y,b),at(rim(a),y,a)],260.25,tint)
  }
  for(let i=-61;i<61;i+=2){
    const j=i+2
    const entrance=Math.abs(i+1)<3||Math.abs(i+23)<3||Math.abs(i-21)<3
    const top=entrance?266.04:268.98+.23*Math.cos(i*.145)
    piece([at(31.52,top,i),at(31.52,top,j),at(33.9,top,j),at(33.9,top,i)],262.43,rubble)
    if(add)continue
    const rise=265.64
    batch.face(at(outer,rise,i),at(outer,rise,j),at(31.65,rise,j),at(31.65,rise,i),0xaba58b,
      far?undefined:finish('slab'),.28,3.5)
    batch.face(at(outer,rise,i),at(outer,rise,j),at(outer,260,j),at(outer,260,i),rubble,material,.45,2)
    if(i===-61||j===61){
      const a=i===-61?i:j
      batch.face(at(outer,rise,a),at(31.65,rise,a),at(31.65,260,a),at(outer,260,a),rubble,material,3.5,2)
    }
  }
}

function daylight(w,batch,far,add){
  const {point,width,base,top}=w
  if(add){
    add([perimeter([point(0,base,.12),point(width,base,.12),
      point(width,base,-3.6),point(0,base,-3.6)])],base-.65,top)
    return
  }
  const n=far?1:4
  // Rounded corners are modelled on the outer lips and the recessed
  // window. The concrete trumpet flares as it disappears into the hill.
  const ring=(inset,v)=>{
    const out=[]
    for(let i=0;i<4;i++){
      const r=.68-inset*.5
      const x=i===0||i===3?width-inset-r:inset+r
      const y=i<2?top-inset-r:base+inset+r
      for(let j=0;j<=n;j++){
        const a=(i+j/n)*Math.PI/2
        out.push(point(x+r*Math.cos(a),y+r*Math.sin(a),v))
      }
    }
    return out
  }
  const front=ring(0,.29),lip=ring(.24,.29),inside=ring(.31,-.18),back=ring(-.31,-4.25)
  const mid=point(width*.5,(top+base)*.5,-.18)
  const light=far?undefined:litPane(mid,'hall')
  for(let i=0;i<front.length;i++){
    const j=(i+1)%front.length
    batch.face(back[i],back[j],front[j],front[i],0xbdb9ad)
    batch.face(front[i],front[j],lip[j],lip[i],0xe8dfce)
    batch.face(lip[i],lip[j],inside[j],inside[i],0x8c8a83)
    batch.face(inside[i],inside[j],mid,null,0x354f60,light)
  }
  if(!far){
    for(const t of [.33,.67]){
      const x=width*t
      batch.face(point(x,base+.29,-.15),point(x+.05,base+.29,-.15),
        point(x+.05,top-.29,-.15),point(x,top-.29,-.15),0x2d3539)
    }
    batch.face(point(.46,top-1.11,-.17),point(width-1.2,top-.53,-.17),
      point(width-.86,top-.56,-.17),point(.44,top-1.37,-.17),0x526d7c,light)
  }
}

// The roof and the other buildings in this CityGML block are untouched.
// Follow the measured wall axes. The concrete joints, entrance glazing
// and lettering are stylised, not traced from photographs.
function museum(batch,far,add){
  const graphite=0x323d40,frame=0x514f48,concrete=0xc4bda9
  function side(x,z,X,Z){
    const length=Math.hypot(X-x,Z-z),a=(X-x)/length,b=(Z-z)/length
    const p=(u,y,v)=>[x+a*u-b*v,y,z+b*u+a*v]
    function panel(l,r,y,Y,d,tint,material){
      batch.face(p(l,y,d),p(r,y,d),p(r,Y,d),p(l,Y,d),tint,material,1,1)
    }
    function block(l,r,y,Y,d,tint){
      panel(l,r,y,Y,d,tint)
      for(const u of [l,r])batch.face(p(u,y,0),p(u,Y,0),p(u,Y,d),p(u,y,d),tint)
      for(const h of [y,Y])batch.face(p(l,h,0),p(r,h,0),p(r,h,d),p(l,h,d),tint)
    }
    return {panel,block,length,p}
  }
  const garden=side(-1027.4,-282.8,-987,-268.8)
  // Three low skylights on the turf terrace seen in the orthophoto.
  // Use the crest and toe heights of the south-facing LiDAR profiles.
  if(!far)for(const u of [27.95,33.95,39.95]){
    const p=garden.p,y=u<30?279.17:279.03
    const top=[p(u-1.6,y,1.42),p(u+1.6,y,1.42),p(u+1.6,y-.49,3.54),p(u-1.6,y-.49,3.54)]
    if(add){
      add([perimeter(top)],277.18,y)
      continue
    }
    batch.face(...top,0xe5e3d9)
    for(let i=0;i<4;i++){
      const a=top[i],b=top[(i+1)%4]
      batch.face(a,b,[b[0],277.18,b[2]],[a[0],277.18,a[2]],i===2?graphite:0xaaa79c)
    }
    garden.panel(u-1.42,u+1.42,278.1,y-.57,3.55,0x354f60,litPane(p(u,278.1,3.55),'hall'))
  }
  if(add)return
  const street=side(-1038,-295,-1059,-300)
  street.block(0,street.length,282.7,286.38,.13,concrete)
  street.panel(.8,11.46,282.86,286.12,.15,graphite)
  street.block(.52,11.74,286.04,286.28,.6,frame)
  // The concrete ramp parapet would hide the lettering on the glazed
  // facade. Use the clear return wall to the left of the entrance.
  const entry=side(-1031.1,-292.8,-1038,-295)
  entry.block(.33,6.91,284.56,286.28,.13,0x923b28)
  garden.block(0,garden.length,277.16,283.79,.16,concrete)
  if(far)return
  entry.panel(.43,6.81,284.62,286.22,.16,0xffffff,finish('sign'))
  for(let u=12.4;u<street.length;u+=1.46)street.panel(u,u+.03,282.7,286.38,.14,0x988a77)
  for(let i=0;i<8;i++){
    const u=.8+i*1.33
    const pane=litPane(street.p(u+.06,283.16,.18),'hall')
    for(const [low,high] of [[283.16,284.82],[284.9,285.9]])
      street.panel(u+.06,u+1.32,low,high,.18,i%3?0x405768:0x506874,pane)
    street.panel(u,u+.06,282.86,286.12,.21,frame)
    street.panel(u,u+1.33,284.82,284.9,.2,cream)
  }
  for(const u of [6,6.21])street.block(u,u+.04,284.34,285.37,.28,cream)
  const pitch=garden.length/14
  for(let j=1;j<14;j++)garden.panel(j*pitch,j*pitch+.04,277.16,283.71,.19,0x8e8676)
  for(const y of [279.52,281.45,283.42])
    garden.panel(0,garden.length,y,y+.044,.18,0x857f73)
}

export function drawLugdunum(tile,batch,far=false){
  if(tile.key===museumTile){
    for(const w of windows)daylight(w,batch,far)
    museum(batch,far)
  }
  if(tile.key!==bowlTile)return
  for(const plan of plans){
    seating(plan,batch,far)
    stageFloor(plan,batch,far)
    ruins(plan,batch,far)
  }
}

export function addLugdunumSolids(tile,add){
  if(tile.key===museumTile){
    for(const w of windows)daylight(w,null,true,add)
    museum(null,false,add)
  }
  if(tile.key!==bowlTile)return
  for(const plan of plans)ruins(plan,null,true,add)
  for(const {point,stage,deck,end,big} of plans){
    const x=big?0:stage-.4
    const corners=[point(x,deck,-end),point(x+.4,deck,-end),point(x+.4,deck,end),point(x,deck,end)]
    add([corners.flatMap(([X,,Z])=>[X*10,Z*10])],deck-(big?1.3:9),deck)
  }
}
