import { litPane } from './window-light.js'

// Mesh recipes for the survey's compound profiles. All distances are local
// to the actual façade, including the depth of the reveals. Keep mouldings
// in the common vertex-colour batch, with no material or scene node per arch.
export function carved(batch,kind,w,h,depth,at,edge,panel,anchor,room) {
  const cream=0xf7f2e9,stone=0xe5dac7,light=0xfffff8
  const shade=0xb29679,dark=0x30414d,glass=0x52667b
  const tau=Math.PI*2
  const face=(p,q,r,s,tint,material)=>batch.face(at(...p),at(...q),at(...r),s&&at(...s),tint,material)
  const slab=(a,b,c,d,z,tint,back=-depth,material)=>{
    panel(a,b,c,d,z,tint,material)
    edge(a,b,c,b,z,back,shade)
    edge(a,d,c,d,z,back,light)
    edge(a,b,a,d,z,back,stone)
    edge(c,b,c,d,z,back,stone)
  }
  const rail=(a,b,c,d,width,z,tint)=>{
    const l=Math.hypot(c-a,d-b)
    const x=(d-b)*width/(2*l),y=(a-c)*width/(2*l)
    face([a-x,b-y,z],[a+x,b+y,z],[c+x,d+y,z],[c-x,d-y,z],tint)
  }
  function rose(x,y,r,z,count) {
    // Layered oculus with coloured petals, tracery and a pierced centre.
    const tip=(angle,R,d)=>[x+R*Math.cos(angle)*r,y+R*Math.sin(angle)*r,z+d]
    // The same mesh recipe also models the opaque carved crest of a
    // tympanum. Only real rose windows and lancet tracery transmit light.
    const m=kind===13||kind===15?litPane(anchor,'stained'):undefined
    const pane=[0x446482,0x444c6b,0x7d4a47,0x344961]
    for(let i=0;i<2*count;i++) {
      const a=i*Math.PI/count,b=(i+1)*Math.PI/count
      for(const [inner,outer,R,Z,tint] of [
        [.88,.95,.1,.23,cream],[.95,1,.23,.15,stone],[1,1.08,.15,.29,light],
        [1.08,1.09,.29,-depth-z,shade],[.17,.23,.09,.13,cream],
        [.65,.71,.1,.12,stone]
      ])face(tip(a,inner,R),tip(b,inner,R),tip(b,outer,Z),tip(a,outer,Z),tint)
      face([x,y,z],tip(a,.92,0),tip(b,.92,0),null,pane[i%4],m)
      if(i%2===0) {
        const [u,v]=tip(a,.88,0),[s,t]=tip(a,.17,0)
        rail(u,v,s,t,.038*r,z+.115,cream)
        const left=tip(a-Math.PI/count,.67,0),right=tip(a+Math.PI/count,.67,0)
        rail(u,v,left[0],left[1],.035*r,z+.124,stone)
        rail(u,v,right[0],right[1],.035*r,z+.124,stone)
      }
    }
  }

  if(kind===83||kind===84) {
    // Measured stair flight. Encode a third of the actual run to retain
    // centimetre precision in the profile format. Seal the flanks right
    // down to the apron, including the entrance landing (83).
    const run=depth*3, landing=kind===83?.37*run:0
    const n=Math.max(2,Math.round(h/.17)),step=(run-landing)/n,rise=h/n
    for(let i=0;i<n;i++) {
      const z=-i*step,y=i*rise,d=i===n-1?-run:z-step
      panel(0,y,w,y+rise,z,0xb7aa96)
      panel(0,y+rise-.044,w,y+rise,z+.012,0xf5ebd9)
      edge(0,y+rise,w,y+rise,z,d,0xd4c9b8)
      for(const x of [0,w])edge(x,0,x,y+rise,z,d,0xbcaa93)
    }
    for(const x of [0,w]) {
      const sign=x===0?-1:1,outer=x+sign*.28
      const a=[x,.13,0],b=[x,h+.35,-run+landing]
      const c=[outer,.13,0],d=[outer,h+.35,-run+landing]
      face(a,b,d,c,light)
      for(const [p,q] of [[a,b],[c,d]]){
        const X=p[0]
        face(p,q,[X,0,q[2]],[X,0,p[2]],stone)
        if(landing)edge(X,0,X,q[1],q[2],-run,stone)
      }
      if(landing)edge(x,b[1],outer,b[1],b[2],-run,light)
      panel(x,0,outer,.13,0,stone)
    }
    return
  }
  if(kind===81) {
    // Recessed Romanesque portal. The arches are semicircular even when
    // the actual timber doors are much taller than they are wide.
    const r=w*.5, spring=h-r, wood=0x493932, bronze=0x7d563d
    const arc=(a,R,z)=>[r+R*Math.cos(a),spring+R*Math.sin(a),z]
    const inner=r*.69
    panel(r-inner,0,r+inner,spring,-.34,wood)
    for(let i=0;i<16;i++){
      const a=i*Math.PI/16,b=a+Math.PI/16
      face([r,spring,-.34],arc(a,inner,-.34),arc(b,inner,-.34),null,0x443938)
      if(i%2===0)rail(r,spring,...arc(a,inner,0).slice(0,2),.052,-.288,bronze)
      for(let j=0;j<3;j++) {
        const d=inner+.107*r*j,z=j*.13-.18
        face(arc(a,d,z),arc(b,d,z),arc(b,d+.097*r,z),arc(a,d+.097*r,z),i%2?stone:cream)
        face(arc(a,d,z),arc(b,d,z),arc(b,d,z-.19),arc(a,d,z-.19),shade)
        face(arc(a,d+.097*r,z),arc(b,d+.097*r,z),arc(b,d+.097*r,-depth),arc(a,d+.097*r,-depth),stone)
      }
    }
    for(let j=0;j<3;j++) {
      const d=inner+.107*r*j,z=j*.13-.18
      for(const x of [r-d-.098*r,r+d]) {
        slab(x,0,x+.098*r,spring,z,stone)
        slab(x-.055,spring-.39,x+.098*r+.055,spring,z+.16,light)
        slab(x-.068,.04,x+.098*r+.068,.65,z+.089,stone)
      }
    }
    for(let i=0;i<4;i++) {
      const x=r-inner+i*inner*.5
      for(let j=0;j<3;j++)panel(x+.064,j*spring/3+.12,x+inner*.5-.064,(j+1)*spring/3-.13,-.31,bronze)
    }
    slab(r-.065,0,r+.065,spring,-.2,0x46342e)
    slab(r-inner,spring-.14,r+inner,spring,-.13,0x714b33)
    return
  }
  if(kind===82) {
    // Cycloscope on the left of the Loge du Change. Three concentric
    // indexing rings distinguish its calendar from the right-hand clock.
    const R=w*.45,x=w*.5,y=h*.5
    const p=(a,r,z)=>[x+R*r*Math.sin(a),y+R*r*Math.cos(a),z]
    for(let i=0;i<24;i++) {
      const a=i*tau/24,b=a+tau/24
      face([x,y,.04],p(a,.34,.04),p(b,.34,.04),null,0x9e8652)
      for(const [inner,outer,z,tint] of [[.33,.53,.06,0xead6ac],[.53,.61,.09,0x80674c],
        [.61,.79,.07,0xf6e8cd],[.79,.93,.12,0xb79a67],[.93,1.02,.16,light]]) {
        face(p(a,inner,z),p(b,inner,z),p(b,outer,z),p(a,outer,z),tint)
      }
      face(p(a,1.02,.16),p(b,1.02,.16),p(b,1.02,-depth),p(a,1.02,-depth),shade)
      if(i%2===0)rail(...p(a,.68,0).slice(0,2),...p(a,.84,0).slice(0,2),.06,.146,0x5b453b)
    }
    for(const a of [.56,2.52,4.35])rail(x,y,...p(a,.81,0).slice(0,2),.057,.18,0x3e3332)
    return
  }
  if(kind===77||kind===78) {
    // Renaissance loggia. A shallow basket arch collects the weight of
    // the solid parapet above. Layer reveals against a darker inner wall.
    const r=w*.5, rise=Math.min(r*.76,h*.46), spring=h-rise
    const render=0xd99574, moulding=0xdfab87
    const arc=(a,t,z)=>[r+(r+t)*Math.cos(a),spring+(rise+t)*Math.sin(a),z]
    for(let i=0;i<14;i++){
      const a=i*Math.PI/14,b=(i+1)*Math.PI/14
      face([r,spring,-.47],arc(a,0,-.47),arc(b,0,-.47),null,0x42353a)
      face(arc(a,0,-.47),arc(a,0,0),arc(b,0,0),arc(b,0,-.47),0x926957)
      face(arc(a,0,0),arc(b,0,0),arc(b,.115,.01),arc(a,.115,.01),i%2?moulding:render)
      face(arc(a,.115,.01),arc(b,.115,.01),arc(b,.115,-depth),arc(a,.115,-depth),render)
    }
    panel(0,0,w,spring,-.47,0x3e3130)
    panel(.12,.05,w-.12,.17,-.456,0x725244)
    for(const x of [-.105,w]) {
      slab(x,0,x+.105,spring,.01,render)
      slab(x-.055,spring-.14,x+.16,spring,.05,moulding)
      slab(x-.033,.05,x+.138,.29,.06,moulding)
    }
    if(kind===78) {
      slab(-.09,-.06,w+.09,.12,.02,render)
      slab(-.09,.12,w+.09,.19,.055,moulding)
      slab(0,1.02,w,1.11,-.14,0x43332a)
      for(let j=0;j<13;j++) {
        const x=(j+.5)*w/13
        panel(x-.018,.17,x+.018,1.04,-.15,0x514042)
      }
    }
    return
  }
  if(kind===79) {
    // Stone mullion and transom of Vieux Lyon. Vertical proportions stay
    // independent of the width, even on the short upper attic openings.
    const blond=0xe6c4a0, edgeTone=0xbe8a6c
    slab(-.1,-.04,w+.1,h+.14,-.11,edgeTone)
    panel(0,0,w,h,-.069,0x394857,litPane(anchor,'hall'))
    for(const x of [-.1,w/2-.05,w]){
      slab(x,0,x+.1,h,.069,blond)
    }
    for(const y of [0,.62*h,h])slab(-.14,y-.047,w+.14,y+.064,.083,blond)
    slab(-.2,-.12,w+.2,-.04,.135,0xf2d6b7)
    return
  }
  if(kind===80) {
    // Contrasting glazed brick diaper along the belfry cornice.
    panel(0,0,w,h,0,0xe4caa7)
    const n=Math.max(2,Math.round(w/(h*.68))),p=w/n
    for(let i=0;i<n;i++) {
      const x=(i+.5)*p
      for(const y of [.26*h,.74*h]){
        face([x-.38*p,y,.016],[x,y-.22*h,.016],[x+.38*p,y,.016],[x,y+.22*h,.016],0xa8684e)
      }
    }
    return
  }
  if(kind===76) {
    // Layered brickwork between the stone bands of the Manufacture.
    panel(0,0,w,h,0,0xc79974)
    for(let i=0;i<Math.floor(h/.83);i++) {
      const y=i*.83+.12
      panel(0,y,w,y+.36,.013,0xb08768)
    }
    return
  }
  if(kind===75) {
    // Layered limestone retaining wall. Limit the courses to the visible
    // masonry above the slope. The bond is seeded solely by the pattern.
    panel(0,0,w,h,0,0xbfae98)
    const n=Math.max(2,Math.round(h/.53))
    for(let i=0;i<n;i++) {
      const y=i*h/n
      panel(0,y,w,y+.035,.012,0x948a7c)
      for(let j=0,x=i%2?.13:.61;x<w-.69;j++,x+=1.38) {
        const c=(j*31+i*131+i*j*17)%11
        if(c<4)panel(x,y+.05,Math.min(w,x+1.29),y+h/n-.007,.018,
          [0xc5b6a4,0xb4a594,0xb7ac9f,0xcdbea9][c])
      }
    }
    return
  }
  if(kind===71) {
    // Tall glazed ring on Gerland's Palais des Sports. Dark mullions
    // and pale opaque spandrels pick up the alternating floor courses.
    const n=Math.max(2,Math.round(w/1.76)),levels=Math.max(2,Math.round(h/2.29))
    for(let i=0;i<levels;i++) {
      const y=h*i/levels
      panel(0,y,w,(i+1)*h/levels,-.16,0x597387,i%2?litPane(at(0,y),room):undefined)
      if(i%2===0)panel(0,y,w,y+h*.89/levels,-.148,0x829aa7)
      panel(0,y,w,y+.105,-.034,0x394751)
    }
    for(let j=0;j<=n;j++){
      const x=j*w/n
      panel(x-.048,0,x+.048,h,-.011,0x424e56)
      if(j===0||j===n)edge(x,0,x,h,-.011,-depth,0x30414d)
    }
    return
  }
  if(kind===72) {
    // Industrial sash with brick voussoirs and a projecting pale sill.
    panel(0,0,w,h,-.11,0x33404a,litPane(anchor,room))
    for(const x of [0,w*.5,w])panel(x-.054,0,x+.054,h,-.038,0x787777)
    for(const y of [h*.43,h*.79])panel(0,y-.045,w,y+.045,-.061,0x8c8580)
    panel(-.13,-.17,w+.13,.03,0,stone)
    edge(-.13,.03,w+.13,.03,0,-.113,cream)
    panel(-.12,h,w+.12,h+.18,-.045,0x9e6750)
    panel(w*.34,h,w*.66,h+.26,0,stone)
    return
  }
  if(kind===73) {
    // The Bourse du Travail's parapet carries a figurative mosaic.
    // Use grouped ceramic shapes and restrained colours, no raster image.
    slab(0,0,w,h,-.08,0xa18367)
    const shades=[0xc9ae7f,0x857663,0xf2dda3,0x887b71,0xe3c28e]
    for(let j=0;j<20;j++){
      const x=w*(j+.5)/20
      const u=x+w*.016*Math.cos(j*2.7),v=h*(.51+.16*Math.sin(j*1.72))
      const q=w/58
      face([x-q,h*.07,0],[x+q,h*.07,0],[u+q,v,0],[u-q*.69,v,0],shades[j%5])
      rail(u-q*.7,v*.87,u+q*1.81,h*.89,q*.53,.018,shades[(j+1)%5])
      panel(u-q*.42,v+.02,u+q*.4,v+h*.113,.046,shades[(j+2)%5])
    }
    return
  }
  if(kind===74) {
    // Red metal fascia of the ice rink. A contrasting shadow collects
    // the line between the broad, silver roof panels and the glass strip.
    slab(0,0,w,h,0,0xa64e40)
    panel(0,.01,w,h*.11,.028,0x633836)
    return
  }
  // Matching scrolls link the lower aisles to the nave wall.
  if(kind===67||kind===68)return scroll(kind===67?1:-1)
  function scroll(side) {
    const point=(t,y,z)=>[w*(side>0?t:1-t),y*h,z]
    const profile=t=>.22+.73*(1-t)*(1-t)
    for(let i=0;i<10;i++) {
      const t=i*.1,T=t+.1
      face(point(t,0,.0),point(T,0,.0),point(T,profile(T),0),point(t,profile(t),0),stone)
      face(point(t,0,-depth),point(T,0,-depth),point(T,profile(T),-depth),point(t,profile(t),-depth),shade)
      for(const [a,b,z,Z,color] of [[-.17,-.12,.025,.11,shade],[-.12,0,.11,.13,cream],[0,0,.13,-depth,light]]) {
        face(point(t,profile(t)+a,z),point(T,profile(T)+a,z),
          point(T,profile(T)+b,Z),point(t,profile(t)+b,Z),color)
      }
    }
    for(const t of [0,1])face(point(t,0,0),point(t,profile(t),0),point(t,profile(t),-depth),point(t,0,-depth),stone)
    return
  }
  if(kind===69) {
    // Plaster and sandstone base on the Chartreux Saint-Just wing.
    slab(0,0,w,h,0,0xccc6bd)
    panel(0,.01,w,.52,.014,0xa9a5a1)
    return
  }
  if(kind===70) {
    // Double glazed entrance under the white porch. Recess the panes
    // and the bronze frame relative to the two pale masonry returns.
    const inset=-.39
    panel(.01,.0,w-.01,h,inset,0x344653,litPane(anchor,'hall'))
    for(const x of [0,w])slab(x-.12,0,x+.12,h,.04,cream)
    for(const x of [.2,.5,.8])panel(w*x-.05,0,w*x+.05,h,-.33,0x9ea5a8)
    for(const y of [.07,.68,.95])panel(0,y*h-.055,w,y*h+.055,-.29,0x9ea5a8)
    for(const x of [.45,.55])slab(x*w-.026,.78,x*w+.026,1.35,-.18,cream,inset)
    slab(-.21,h,w+.21,h+.29,.93,cream)
    slab(0,h-.19,w,h,-.28,0x304459)
    return
  }
  if(kind===66) {
    // Concrete sports hall ventilation grilles, screened on the outside.
    panel(0,0,w,h,-.11,dark)
    for(let i=0;i<6;i++) {
      const y=i*h/6
      panel(0,y,w,y+h*.09,0,0x82919d)
      edge(0,y,w,y,0,-.11,0x354956)
    }
    return
  }
  if(kind===60||kind===64) {
    // Tall French light and the narrower single casements on school façades.
    // Share the wall front, window bars and bevels. A thin sill casts a
    // shadow without four extra extrusions around every small pane.
    const inset=-.13, bright=kind===60?cream:0x9ea8ad
    panel(0,0,w,h,inset,kind===60?dark:0x425669,litPane(anchor,room==='stained'?'home':room))
    for(const x of [0,w])edge(x,0,x,h,0,inset,stone)
    edge(0,h,w,h,0,inset,shade)
    panel(-.085,0,.068,h,0,bright)
    panel(w-.068,0,w+.085,h,0,bright)
    panel(-.085,h,w+.085,h+.102,0,bright)
    panel(-.136,-.126,w+.136,.02,.046,bright)
    edge(-.136,.02,w+.136,.02,.046,inset,light)
    if(w>.96)panel(w*.5-.033,.01,w*.5+.033,h,-.059,bright)
    for(const y of h<1.8?[h*.62]:[h*.32,h*.67])panel(0,y-.027,w,y+.027,-.077,bright)
    return
  }
  if(kind===61) {
    // Double round arches over the galleries of Saint-Just, with a round
    // spandrel opening and a fine central shaft between the springers.
    const r=w*.215,arc=h-r-.24,back=-.22
    const m=litPane(anchor,room)
    panel(w*.03,0,w*.97,arc,back,dark,m)
    for(const x of [w*.25,w*.75]) {
      const curve=(a,r,z)=>[x+r*Math.cos(a),arc+r*Math.sin(a),z]
      for(let i=0;i<8;i++) {
        const a=i*Math.PI/8,b=a+Math.PI/8
        face([x,arc,back],curve(a,r,back),curve(b,r,back),null,dark,m)
        face(curve(a,r,back),curve(b,r,back),curve(b,r,0),curve(a,r,0),shade)
        face(curve(a,r,0),curve(b,r,0),curve(b,r+.22,.062),curve(a,r+.22,.062),i%2?stone:cream)
      }
      for(const s of [-1,0,1]) {
        const u=x+r*s*.49
        panel(u-.034,.04,u+.034,arc+r*Math.sqrt(1-.24*s*s),-.17,0x89949b)
      }
    }
    for(const y of [arc*.48,arc])panel(w*.034,y-.035,w*.966,y+.035,-.16,0x85939c)
    for(const x of [w*.035,w*.5,w*.965]) {
      const thick=x===w*.5?.152:.216
      slab(x-thick,0,x+thick,arc-.19,.06,stone)
      slab(x-thick-.087,arc-.195,x+thick+.087,arc,.11,cream)
    }
    const oy=arc+r*.74
    for(let i=0;i<10;i++) {
      const hole=(j,s,z)=>[w*.5+s*r*Math.cos(j*tau/10),oy+s*r*Math.sin(j*tau/10),z]
      face([w*.5,oy,0],hole(i,.15,0),hole(i+1,.15,0),null,dark)
      face(hole(i,.15,0),hole(i+1,.15,0),hole(i+1,.235,.09),hole(i,.235,.09),cream)
    }
    return
  }
  if(kind===62) {
    // Cut-stone cross on a stepped plinth, closed at the back above the roof.
    for(const [x,y,X,Y,z] of [[.06,0,.94,.13,.04],[.18,.13,.82,.22,0],
      [.4,.22,.6,1,.05],[0,.68,.4,.79,.05],[.6,.68,1,.79,.05]]) {
      slab(w*x,h*y,w*X,h*Y,z,cream)
      panel(w*x,h*y,w*X,h*Y,-depth,stone)
    }
    return
  }
  if(kind===63) {
    // Pediment and cornice. Close the portions rising above the old mesh.
    for(const z of [-depth,0])face([0,0,z],[w,0,z],[w*.5,h,z],null,stone)
    for(const x of [0,w]) {
      edge(x,0,w*.5,h,.19,-depth,cream)
      rail(x,0,w*.5,h,.32,.19,light)
      rail(x,0,w*.5,h,.18,.196,cream)
      rail(x+(w*.5-x)*.12,.025,w*.5,h-.32,.088,.058,shade)
    }
    slab(-.06,-.25,w+.06,.106,.24,cream)
    return
  }
  if(kind===43||kind===48||kind===50) {
    // Radial voussoirs, a deeply recessed semicircle and the return along
    // both jambs. Iron halls have a flatter segmental arch and steel ribs.
    const metal=kind===50,oak=kind===48
    const radius=w*.5, rise=Math.min(radius*(metal?.35:1),h*.46)
    const y=h-rise
    const inset=metal?-.25:oak?-.28:-.43
    const rim=metal?.17:.29
    const trim=metal?0x718283:cream
    const pane=oak?0x433832:metal?0x33404b:0x344452
    const m=oak?undefined:litPane(anchor,room)
    const arc=(a,t,z)=>[radius+(radius+t)*Math.cos(a),y+(rise+t)*Math.sin(a),z]
    for(let i=0;i<12;i++) {
      const a=i*Math.PI/12,b=a+Math.PI/12
      face([radius,y,inset],arc(a,0,inset),arc(b,0,inset),null,pane,m)
      face(arc(a,0,inset),arc(b,0,inset),arc(b,0,0),arc(a,0,0),metal?0x1b2e35:shade)
      face(arc(a,0,0),arc(b,0,0),arc(b,rim,.11),arc(a,rim,.11),i%2&&!metal?stone:trim)
      face(arc(a,rim,.11),arc(b,rim,.11),arc(b,rim,-depth),arc(a,rim,-depth),metal?0x414d55:shade)
      if(!metal&&i%2===0) {
        const [u,v]=arc(a,0,0)
        rail(radius,y,u,v,.082,inset+.055,oak?0x98633f:0x939fa1)
      }
    }
    panel(0,0,w,y,inset,pane,m)
    for(const x of [-rim,w]) {
      slab(x,0,x+rim,y,.055,trim)
      if(!metal)slab(x-.12,y-.29,x+rim+.12,y,.21,light)
    }
    const bars=metal?7:oak?3:5
    for(let j=1;j<bars;j++) {
      const x=w*j/bars
      if(oak) {
        panel(x-.08,0,x+.08,y,inset+.048,0x714931)
      } else {
        const top=metal?y+rise*Math.sqrt(1-(2*j/bars-1)**2):y
        panel(x-.05,0,x+.05,top,inset+.027,0x839090)
      }
    }
    if(!oak) {
      for(let j=1;j<=Math.max(1,Math.ceil(y/2.5));j++) {
        const y0=y*j/Math.ceil(y/2.5)
        panel(0,y0-.08,w,y0+.018,inset+.062,0x829396)
      }
    } else {
      for(const b of [.4,.85])panel(0,y*b-.07,w,y*b+.07,inset+.089,0x886141)
      panel(radius-.038,0,radius+.038,y,inset+.081,0x2d2521)
      panel(radius-.25,y*.41,radius+.25,y*.45,inset+.105,0xe7b56d)
      slab(radius-.21,h-.10,radius+.21,h+.37,.21,light)
    }
    slab(-rim,-.1,w+rim,.04,.12,trim)
    return
  }
  if(kind===44) {
    // Glazed projecting canopy with triangular wrought-iron brackets.
    const iron=0x455b60,cover=0x8eacad
    const z=2.92
    const posts=Math.max(2,Math.round(w/3.84))
    for(let i=0;i<posts;i++) {
      const a=i*w/posts,b=(i+1)*w/posts
      face([a,.52,-1.46],[b,.52,-1.46],[b,h,z],[a,h,z],i%3?cover:0x93aeb3)
      face([a,.35,-1.46],[a+.09,.35,-1.46],[a+.09,h-.19,z],[a,h-.19,z],iron)
      if(i%2===0) {
        const x=a+.12
        face([x,-1.85,-1.35],[x,-1.63,-1.35],[x,.71,z],[x,.5,z],iron)
        face([x,-.48,.46],[x,-.23,.46],[x,h-.1,.46],[x,h-.1,.36],iron)
      }
    }
    panel(0,h-.23,w,h+.07,z+.04,iron)
    panel(0,h-.06,w,h+.074,z+.06,0x94acb3)
    return
  }
  if(kind===45) {
    // Dials in carved stone surrounds. The hands are deliberately static.
    const r=Math.min(w,h)*.43,x=w/2,y=h*.5
    const tick=(a,t,z)=>[x+r*Math.cos(a)*t,y+r*Math.sin(a)*t,z]
    for(let i=0;i<24;i++) {
      const a=i*tau/24,b=a+tau/24
      face([x,y,.04],tick(a,.83,.04),tick(b,.83,.04),null,0xffefd0)
      for(const [a0,b0,d,e,tone] of [[.82,.9,.13,.16,0x655646],[.9,1.08,.16,.3,stone],[1.08,1.16,.3,.28,light],[1.16,1.16,.28,-depth,shade]]) {
        face(tick(a,a0,d),tick(b,a0,d),tick(b,b0,e),tick(a,b0,e),tone)
      }
      if(i%2===0)rail(...tick(a,.66,.08).slice(0,2),...tick(a,.79,.08).slice(0,2),.093,.082,0x4a4240)
    }
    rail(x,y,x-.45*r,y+.26*r,.145,.12,0x403937)
    rail(x,y,x+.32*r,y+.58*r,.083,.15,0x403937)
    return
  }
  if(kind===46) {
    // Tapered engaged shaft with flutes, projecting abacus and volutes.
    for(let i=0;i<8;i++) {
      const a=i*Math.PI/8,b=a+Math.PI/8
      const ring=(angle,y,d)=>[w*(.5+d*Math.cos(angle)),y,w*d*Math.sin(angle)]
      face(ring(a,.44,.47),ring(b,.44,.47),ring(b,h-.61,.41),ring(a,h-.61,.41),i%2?stone:cream)
    }
    slab(-.08,0,w+.08,.45,.57,light)
    slab(0,h-.84,w,h-.42,.46,stone)
    slab(-.18,h-.43,w+.18,h-.22,.68,cream)
    slab(-.22,h-.22,w+.22,h,.7,light)
    for(const x of [0,w])slab(x-.12,h-.74,x+.12,h-.43,.56,cream,-.1)
    return
  }
  if(kind===47) {
    // Theatre attic, two raking cornices and a central shield.
    const centre=w*.5
    face([0,0,0],[centre,h,.01],[w,0,0],null,stone)
    for(const [x,X] of [[0,centre],[w,centre]]) {
      rail(x,0,X,h,.36,.19,light)
      edge(x,0,X,h,.15,-depth,shade)
      for(let i=1;i<7;i++) {
        const a=x+(X-x)*i/7,y=h*i/7-.35
        slab(a-.14,y-.26,a+.14,y,.23,cream,-.08)
      }
    }
    rose(centre,.42*h,Math.min(.113*w,.28*h),.24,6)
    slab(0,-.22,w,.09,.3,cream)
    return
  }
  if(kind===51) {
    const iron=0x677a7e
    panel(0,0,w,h,-.14,0x34434f,litPane(anchor,room))
    for(let i=0;i<=6;i++) {
      const x=i*w/6
      panel(x-.055,0,x+.055,h,-.092,iron)
      if(i%2===0)edge(x,0,x,h,-.14,.055,iron)
    }
    panel(0,.66*h,w,.7*h,-.05,iron)
    slab(0,h-.11,w,h,.14,iron)
    return
  }

  if(kind===57) {
    // Tall, straight attic. The relief groups are sunk into a dressed
    // stone panel with an elongated cap and vertical fasces.
    const muted=0xd4c4ae,bronze=0xb7a586
    slab(0,0,w,h,-.086,stone)
    slab(0,h-.68,w,h-.43,.04,cream)
    slab(-.21,h-.42,w+.21,h-.19,.18,stone)
    slab(-.33,h-.2,w+.33,h+.04,.29,light)
    slab(0,.18,w,.37,.11,cream)
    const n=12,cell=w/n
    for(let i=0;i<n;i++) {
      const centre=(i+.5)*cell
      const a=i*cell+.24,b=(i+1)*cell-.24
      panel(a,.61,b,h-.89,-.058,muted)
      slab(a,.62,b,.72,.01,cream,-.055)
      slab(a,h-.97,b,h-.86,.03,cream,-.055)
      for(const side of [-1,1]) {
        const x=centre+side*.84
        for(let k=-2;k<=2;k++) {
          const X=x+k*.077
          panel(X-.032,.86,X+.034,h-1.11,.019,k%2?stone:cream)
        }
        rail(x-.21,1.1,x+.21,1.1,.12,.052,bronze)
        rail(x-.21,h-1.32,x+.21,h-1.32,.12,.052,bronze)
        rail(x+side*.11,.91,x+side*1.37,h-1.33,.16,.07,cream)
        rail(x+side*.25,.95,x+side*1.21,h-1.19,.084,.093,light)
      }
      const y=.5*h-.11
      for(let j=0;j<8;j++){
        const point=(k,r,d)=>[centre+r*Math.cos(tau*k/8),y+r*Math.sin(tau*k/8),d]
        face(point(j,.34,.1),point(j+1,.34,.1),point(j+1,.49,.05),point(j,.49,.05),cream)
        face([centre,y,.22],point(j,.34,.1),point(j+1,.34,.1),null,j%2?stone:light)
      }
    }
    return
  }
  if(kind===58) {
    // The mask sits on the cornice above each actual Corinthian shaft.
    slab(0,.14,w,h*.66,-.16,stone)
    slab(0,h*.66,w,h*.79,-.025,cream)
    slab(-.09,h*.79,w+.09,h*.91,.06,stone)
    slab(-.12,h*.91,w+.12,h,.16,light)
    const count=Math.round(w/3.15)
    for(let i=0;i<count;i++) {
      const x=w*(i+.5)/count,y=.43*h
      for(let k=0;k<8;k++) {
        const point=(j,r,d)=>[x+r*Math.cos(tau*j/8),y+r*Math.sin(tau*j/8),d]
        face(point(k,.28,.09),point(k+1,.28,.09),point(k+1,.42,-.11),point(k,.42,-.11),k%2?stone:light)
        face([x,y-.09,.38],point(k,.28,.09),point(k+1,.28,.09),null,k>3?stone:cream)
      }
      for(const sign of [-1,1]) {
        rail(x+.055*sign,y+.05,x+.18*sign,y+.11,.06,.24,shade)
        slab(x+sign*.82-.06,.17,x+sign*.82+.06,h*.6,-.055,cream,-.2)
      }
      panel(x-.08,y-.16,x+.08,y-.085,.39,shade)
    }
    return
  }
  if(kind===59) {
    slab(0,0,w,h,.03,stone)
    slab(-.1,0,w+.1,.19,.16,cream)
    slab(-.14,h-.18,w+.14,h,.2,light)
    return
  }

  if(kind===53) {
    // Interwar factory glazing is read as long horizontal ribbons. The
    // concrete spandrels sit in front of the metalwork and the exposed
    // sloping decks, when present, have a separate measured direction.
    const rows=h>9?4:1,columns=Math.max(2,Math.round(w/2.6))
    const steel=0x5e7279
    for(let i=0;i<rows;i++){
      const lo=i*h/rows,hi=(i+1)*h/rows
      const sill=lo+(i?.23:.03)
      const lintel=hi-(rows===1?.26:i?.94:.38)
      const colour=i===0&&rows>1?0x28414d:i%2?0x49616f:0x3e5863
      panel(0,sill,w,lintel,-.11,colour,litPane(at(0,sill),room))
      for(let j=0;j<=columns;j++){
        const x=w*j/columns
        panel(x-.054,sill,x+.054,lintel,-.07,steel)
      }
      panel(0,lintel-.6,w,lintel-.5,-.05,0x84959a)
      slab(0,lintel,w,hi+.09,.08,cream)
      if(i)slab(0,lo,w,sill,.14,light)
    }
    edge(0,0,0,h,-.11,-depth,shade)
    edge(w,0,w,h,-.11,-depth,shade)
    return
  }
  if(kind===54) {
    // The parking ramp spans adjacent bays with a common slope and a
    // light concrete fascia. End edges continue into the outer columns.
    face([0,0,0],[w,h,0],[w,h+1.07,0],[0,1.07,0],cream)
    edge(0,0,w,h,0,-depth,shade)
    edge(0,1.07,w,h+1.07,0,-depth,light)
    rail(0,1.07,w,h+1.07,.15,.035,light)
    return
  }
  if(kind===55) {
    slab(0,0,w,h,.14,stone)
    for(let i=0;i<3;i++) {
      const x=w*(.12+i*.31)
      slab(x,1.15,x+w*.16,h-.82,.27,cream,.08)
    }
    slab(-.09,0,w+.09,1.16,.22,cream)
    slab(-.22,h-.87,w+.22,h-.59,.29,stone)
    slab(-.33,h-.59,w+.33,h,.38,light)
    return
  }
  if(kind===56) {
    const n=Math.max(2,Math.round(h/3.84))
    for(let i=0;i<n;i++) {
      const y=i*h/n,top=(i+1)*h/n
      panel(0,y,w,top-.58,-.09,i%2?0x374b56:0x445661,litPane(at(0,y),room))
      slab(0,top-.58,w,top,.09,0xb7bdba)
    }
    edge(0,0,0,h,-.085,-depth,shade)
    edge(w,0,w,h,-.085,-depth,shade)
    return
  }

  if(kind===52) {
    // Broken pediment above a pair of tall windows.
    const tip=(p,y,d)=>[p*w,y*h,d]
    for(let i=0;i<8;i++) {
      const a=i/8,b=(i+1)/8
      const y=x=>.31+.52*Math.sin(x*Math.PI)
      const l=tip(a,y(a),.18),r=tip(b,y(b),.18)
      face(tip(a,.11,.08),tip(b,.11,.08),r,l,stone)
      face(l,r,tip(b,y(b)+.17,.23),tip(a,y(a)+.17,.23),light)
      face(tip(a,y(a)+.17,.23),tip(b,y(b)+.17,.23),tip(b,y(b)+.17,-depth),tip(a,y(a)+.17,-depth),shade)
    }
    slab(-.06,.02,w+.06,.19,.28,cream)
    for(const x of [w*.12,w*.88])slab(x-.12,-.14,x+.12,.31,.3,cream,-.17)
    return
  }
  if(kind===31) {
    // Tall riverfront pilaster. Stepped bases and a capital cast shadows
    // without extending the architectural envelope into the carriageway.
    const ledge=Math.min(.73,h*.14),back=-depth
    slab(0,0,w,h,-.14,stone,back)
    slab(w*.12,ledge,w*.88,h-ledge,-.09,cream,-.165)
    for(const i of [0,1]) {
      const y=i?h-ledge:0
      slab(-w*.1,y,w*1.1,y+ledge*.37,.03,light,-.27)
      slab(-w*.035,y+ledge*.37,w*1.035,y+ledge*.81,-.03,stone,-.27)
      slab(-w*.14,y+ledge*.81,w*1.14,y+ledge,.08,cream,-.27)
    }
    for(let i=1;i<=5;i++) {
      const x=w*(.12+i*.76/6)
      panel(x-.025,ledge+.03,x+.025,h-ledge-.03,-.076,0xd3c6b5)
    }
    return
  }
  if(kind===39||kind===40) {
    // Rusticated plinth and dressed frieze. All strips stop at the edge
    // of their surveyed panel, including the returns beside the steps.
    const stone=0xddd4c6
    slab(0,0,w,h,-.069,stone)
    if(kind===39) {
      const count=Math.max(2,Math.round(h/.73))
      for(let i=1;i<count;i++) {
        const y=h*i/count
        panel(0,y-.034,w,y+.027,-.036,0xb6aea7)
        edge(0,y+.027,w,y+.027,-.036,-.069,cream)
      }
      slab(0,h-.23,w,h,.14,cream)
    } else {
      slab(0,0,w,.23,.095,light)
      slab(0,.27,w,.45,.04,cream)
      slab(0,h-.39,w,h-.14,.13,stone)
      slab(0,h-.14,w,h,.36,light)
      const n=Math.max(2,Math.round(w/.79))
      for(let i=0;i<n;i++) {
        const x=(i+.5)*w/n
        panel(x-.13,h-.65,x+.13,h-.37,.07,cream)
        edge(x-.13,h-.65,x+.13,h-.65,.07,-.08,shade)
      }
    }
    return
  }
  if(kind===32) {
    // Main bronze gateway and the raised glazed fanlight.
    const spire=h*.66
    slab(.02,0,w-.02,spire,-.43,0x26303a)
    panel(.02,spire,w-.02,h,-.43,0x26303a,litPane(anchor,room))
    edge(.02,h,w-.02,h,-.43,-depth,light)
    for(const x of [.02,w-.02])edge(x,spire,x,h,-.43,-depth,stone)
    for(let i=0;i<2;i++) {
      const x=w*i*.5
      panel(x+.06,.1,x+w*.5-.06,spire-.16,-.37,0x514138)
      for(let j=0;j<3;j++) {
        const y=.18+j*spire*.31
        panel(x+.16,y,x+w*.5-.16,y+spire*.275,-.33,0x382e2c)
      }
    }
    for(let i=1;i<9;i++)panel(w*i/9-.04,spire,w*i/9+.04,h,-.32,0xc0ad80)
    for(const t of [spire,spire+.33,h-.25])slab(-.06,t,w+.06,t+.12,-.2,0xa18b69,-.45)
    for(const x of [-.57,w]) {
      slab(x,0,x+.57,h,.05,cream)
      slab(x-.145,h-.5,x+.715,h,.16,light)
    }
    slab(-1.,h,w+1.,h+.31,.27,light)
    slab(-.72,h+.34,w+.72,h+.68,.12,stone)
    return
  }
  if(kind===33||kind===36||kind===38||kind===65) {
    const lead=kind===36
    const metal=lead?0x87959e:stone
    const d=lead?0x263038:dark
    const m=litPane(anchor,room)
    const r=w*.45,mid=h*.51
    const ry=kind===65?h*.45:r
    const point=(k,R,z)=>[w*.5+r*R*Math.cos(k*tau/16),mid+ry*R*Math.sin(k*tau/16),z]
    for(let i=0;i<16;i++) {
      face([w*.5,mid,0],point(i,.77,0),point(i+1,.77,0),null,d,m)
      for(const [a,b,z,T,c] of [
        [.74,.8,.01,.095,lead?0xd4b37b:cream],[.8,1,.095,.105,metal],
        [1,1.08,.105,.17,lead?0xa9b8c2:light],[1.08,1.08,.17,-depth,lead?dark:shade]
      ])face(point(i,a,z),point(i+1,a,z),point(i+1,b,T),point(i,b,T),c)
    }
    panel(w*.48,mid-ry*.75,w*.52,mid+ry*.75,.034,metal)
    panel(w*.17,mid-.036,w*.83,mid+.036,.032,metal)
    if(lead) {
      slab(w*.36,h*.91,w*.64,h*1.02,.16,0xc2a373)
      slab(w*.44,h*1.02,w*.56,h*1.19,.12,0xffd484)
    }
    return
  }
  if(kind===34) {
    // A scroll and shield, deliberately readable as a group at road scale.
    const centre=w*.5,mid=h*.49
    const points=[[0,.35],[.19,.28],[.15,-.1],[0,-.36],[-.15,-.1],[-.19,.28]]
    const relief=(i,k,z)=>[centre+w*k*points[i%6][0],mid+h*k*points[i%6][1],z]
    for(let i=0;i<6;i++) {
      face([centre,mid,.28],relief(i,.74,.15),relief(i+1,.74,.15),null,i%2?stone:cream)
      face(relief(i,.74,.15),relief(i+1,.74,.15),relief(i+1,1,.23),relief(i,1,.23),light)
      face(relief(i,1,.23),relief(i+1,1,.23),relief(i+1,1,-depth),relief(i,1,-depth),stone)
    }
    for(const side of [-1,1]) {
      for(let i=0;i<7;i++) {
        const k=i*Math.PI/12
        const a=centre+side*w*(.15+.31*Math.cos(k))
        const b=h*(.12+.48*Math.sin(k))
        const x=a+side*w*.078,y=b+h*(.12+.06*i)
        face([a,b,-.32],[x,y,-.15],[a+side*w*.11,b+.06,.04],null,cream)
        face([a,b,-.32],[x,y,-.15],[a-side*w*.055,b+.06,.04],null,light)
        edge(a,b,x,y,-.16,-depth,shade)
      }
    }
    slab(centre-w*.07,h*.83,centre+w*.07,h*.91,.06,stone)
    slab(centre-.09,h*.89,centre+.09,h*1.03,.095,light)
    return
  }
  if(kind===35) {
    const gold=0xf2bc59,shadow=0xab702f,glint=0xffdf83
    let prev
    for(const [y,r,tint] of [[0,.45,stone],[.18,.45,cream],[.25,.18,gold],
      [.45,.42,shadow],[.69,.33,gold],[.76,.46,glint],[.82,.16,shadow],[1,.015,gold]]) {
      const row=[]
      for(let i=0;i<8;i++)row.push([w*(.5+r*Math.cos(i*tau/8)),y*h,r*w*Math.sin(i*tau/8)])
      if(prev)for(let i=0;i<8;i++)face(prev[i],prev[(i+1)%8],row[(i+1)%8],row[i],tint)
      prev=row
    }
    return
  }
  if(kind===37) {
    const lead=0x53626b
    slab(0,.01,w,h,0,lead)
    const n=Math.max(2,Math.round(w/1.26))
    for(let i=0;i<n;i++) {
      const a=i*w/n,b=(i+1)*w/n
      panel(a+.15,h*.19,b-.15,h*.84,.046,0x1d2c37,litPane(at(a,0),room))
      slab(a-.06,h*.16,a+.09,h*.85,.165,0xa6aca9,-.08)
    }
    for(const y of [0,h*.85])slab(-.16,y,w+.16,y+.14*h,.18,0x9ca7ac,-.14)
    return
  }

  if(kind===28||kind===29) {
    // Measured stage height, arcades below, paired pilasters above.
    // The stone tympanum is built around the exact arched silhouette.
    const ground=kind===28
    const m=litPane(anchor,room)
    const radius=w*(ground?.355:.33),x=w*.5,base=ground?0:h*.143
    const spring=h*(ground?.60:.68)
    const back=ground?-.62:-.48
    const arc=(a,R,z)=>[x+R*Math.cos(a),spring+R*Math.sin(a),z]
    const metal=0x5e6462
    for(let i=0;i<10;i++) {
      const a=i*Math.PI/10,b=(i+1)*Math.PI/10
      const outer=radius+.21
      const A=arc(a,outer,-.22),B=arc(b,outer,-.22)
      face([x,spring,back],arc(a,radius,back),arc(b,radius,back),null,0x24303a,m)
      face(arc(a,radius,back),arc(b,radius,back),arc(b,radius,-.13),arc(a,radius,-.13),shade)
      face(arc(a,radius,-.13),arc(b,radius,-.13),arc(b,outer,-.13),arc(a,outer,-.13),i%2?stone:cream)
      face(arc(a,outer,-.13),arc(b,outer,-.13),B,A,stone)
      face(A,B,[B[0],h,-.22],[A[0],h,-.22],stone)
      if(i%2===0) {
        const [u,v]=arc(a,radius,back)
        rail(x,spring,u,v,.05,back+.04,metal)
      }
    }
    const l=x-radius,r=x+radius
    panel(l,base,r,spring,back,ground?0x1e2931:0x27323b,m)
    panel(l,base,l+.55,spring,back+.019,ground?0x283844:0x303f47,m)
    for(const u of [l-.02,x-.035,r-.05])panel(u,base,u+.07,spring,back+.06,metal)
    for(const t of [.38,.74,.995]) {
      const y=base+(spring-base)*t
      panel(l,y,r,y+.061,back+.065,metal)
    }
    for(const sign of [-1,1]) {
      const a=sign<0?0:r,b=sign<0?l:w
      slab(a,0,b,spring,-.2,stone)
      const u=sign<0?b-.21:a,v=u+.21
      slab(u,base,v,spring,-.11,cream)
      slab(u-.06,spring-.21,v+.06,spring,-.05,light)
      panel(sign<0?0:r+.21,spring,sign<0?l-.21:w,h,-.22,stone)
      if(sign===-1) {
        const d=w*(ground?.116:.095)
        slab(-d,0,d,spring+.3,.04,cream)
        for(const y of [.24,spring-.21,spring+.1]) {
          slab(-d-.08,y,d+.08,y+.18,.12,light)
        }
        slab(-d-.06,0,d+.06,.19,.075,stone)
      }
    }
    if(!ground) {
      slab(l-.12,.04,r+.12,base,-.16,stone)
      for(let i=0;i<10;i++) {
        const a=l+.05+i*(2*radius-.1)/9
        panel(a-.02,base,a+.02,base+.82,-.024,metal)
      }
      slab(l-.15,base+.82,r+.15,base+.9,-.016,metal,-.1)
    }
    slab(0,h-.68,w,h-.39,.09,stone)
    slab(0,h-.4,w,h-.17,.25,cream)
    slab(0,h-.185,w,h,.44,light)
    return
  }
  if(kind===30) {
    slab(0,0,w,h,-.14,0xdacdb9)
    slab(0,.12,w,.25,-.04,light)
    slab(0,h-.22,w,h,.11,cream)
    for(let i=0;i<6;i++) {
      const x=w*(i+.5)/6
      slab(x-.085,.28,x+.085,.62,.09,cream,-.17)
    }
    return
  }

  if(kind===13) {
    rose(w*.5,h*.5,w*.5,-.28,12)
    return
  }
  if(kind===14) {
    // Recessed Gothic portal. A double-centred arch runs from the jambs
    // into the apex. Nested orders remain visible from a grazing angle.
    const r=w*.5, spring=h-w*.69
    const arc=(t,R,z)=>[r+R*t,spring+R*Math.sqrt(Math.max(0,4-(1+Math.abs(t))**2))*.8,z]
    const door=-depth*.53
    const sill=spring*.75
    slab(.16*w,.04,.84*w,spring,door,0x56352f)
    for(let i=0;i<12;i++) {
      const a=i/6-1,b=(i+1)/6-1
      face([r,spring,door],arc(a,r*.69,door),arc(b,r*.69,door),null,shade)
    }
    const bronze=0x916345
    for(let i=0;i<6;i++) {
      const u=(.18+.107*i)*w
      for(let j=0;j<3;j++) {
        const y=.18+j*(sill-.23)/3
        panel(u+.04,y,u+.107*w-.04,y+(sill-.23)/3-.08,door+.035,bronze)
      }
    }
    slab(r-.11,.05,r+.11,spring,door+.17,stone,door)
    slab(w*.16,sill,w*.84,sill+.16,door+.14,stone,door)
    for(let order=0;order<4;order++) {
      const R=r*(.66+.102*order)
      const width=r*.093
      const z=door*(1-(order+1)/4)
      for(let i=0;i<12;i++) {
        const a=i/6-1,b=(i+1)/6-1
        face(arc(a,R,z),arc(b,R,z),arc(b,R+width,z),arc(a,R+width,z),order%2?light:stone)
        face(arc(a,R,z),arc(b,R,z),arc(b,R,z+door*.32),arc(a,R,z+door*.32),shade)
        face(arc(a,R+width,z),arc(b,R+width,z),arc(b,R+width,-depth),arc(a,R+width,-depth),stone)
      }
      for(const x of [r-R-width,r+R]) {
        slab(x,0,x+width,spring,z,cream)
        slab(x-.055,spring-.24,x+width+.055,spring,z+.08,light)
        slab(x-.055,0,x+width+.055,.65,z+.08,stone)
      }
    }
    // Projecting triangular hood with a carved central foil and finial.
    const apex=h+w*.56
    face([0,spring,door-.04],[r,apex,door-.04],[w,spring,door-.04],null,stone)
    for(const x of [0,w]) {
      rail(x,spring,r,apex,.32,.11,light)
      edge(x,spring,r,apex,.11,-depth,shade)
    }
    rose(r,h+w*.19,w*.123,-.16,6)
    slab(r-.14,apex-.23,r+.14,apex+.62,.15,cream)
    return
  }
  if(kind===15) {
    // Three narrow lancets under a single deeply modelled archivolt.
    const centre=w*.5, spring=h*.91
    const m=litPane(anchor,'stained')
    for(let j=0;j<3;j++) {
      const mid=w*(j+.5)/3,r=w*.119
      slab(mid-r,0,mid+r,spring,-.31,dark,-depth,m)
      for(let i=0;i<6;i++) {
        const arc=(k,R,z)=>[mid+R*Math.cos(k*Math.PI/6),spring+R*Math.sin(k*Math.PI/6),z]
        face([mid,spring,-.31],arc(i,r,-.31),arc(i+1,r,-.31),null,glass,m)
        face(arc(i,r,-.1),arc(i+1,r,-.1),arc(i+1,r+.18,-.07),arc(i,r+.18,-.07),light)
      }
      for(const x of [mid-r-.18,mid+r])slab(x,.04,x+.18,spring,-.08,light)
      for(let i=1;i<5;i++)panel(mid-r,i*spring/5.,mid+r,i*spring/5.+.064,-.29,glass)
      panel(mid-.04,.04,mid+.04,spring,-.28,glass)
    }
    for(const x of [-.24*w,1.18*w]) {
      slab(x,0,x+.31,spring,.05,cream)
      slab(x-.14,spring-.27,x+.45,spring+.15,.21,light)
    }
    for(let i=0;i<12;i++) {
      const arc=(k,R,z)=>[centre+R*Math.cos(k*Math.PI/12),spring+R*Math.sin(k*Math.PI/12),z]
      const r=w*.686
      face(arc(i,r,.02),arc(i+1,r,.02),arc(i+1,r+.41,.16),arc(i,r+.41,.16),i%2?light:cream)
      face(arc(i,r,.02),arc(i+1,r,.02),arc(i+1,r,-depth),arc(i,r,-depth),shade)
      face(arc(i,r+.41,.16),arc(i+1,r+.41,.16),arc(i+1,r+.41,-depth),arc(i,r+.41,-depth),stone)
    }
    rose(centre,h+w*.245,w*.177,-.16,8)
    slab(-.29*w,-.24,w*1.29,.04,.09,light)
    return
  }
  if(kind===16) {
    // Stone pilaster, bevelled bases, paired flutes and an abacus.
    slab(0,0,w,h,-.14,stone)
    for(const x of [w*.08,w*.62])slab(x,.4,x+w*.30,h-.29,.06,cream)
    for(const y of [.13,h*.31,h*.68,h-.26])slab(-.08,y,w+.08,y+.23,.12,light)
    slab(-.14,h-.31,w+.14,h,.2,cream)
    return
  }
  if(kind===26) {
    // Steel arch spanning the cylindrical roof. Use broad faces and a
    // dark underside to make each transverse rib legible against glass.
    const pt=(i,d,z)=>[w*.5+(w*.5+d)*Math.cos(i*Math.PI/28),
      (h+d)*Math.sin(i*Math.PI/28),z]
    for(let i=0;i<28;i++) {
      face(pt(i,.21,0),pt(i+1,.21,0),pt(i+1,.21,-depth),pt(i,.21,-depth),0x637b86)
      face(pt(i,.21,0),pt(i+1,.21,0),pt(i+1,-.22,0),pt(i,-.22,0),0x384652)
      face(pt(i,.21,-depth),pt(i+1,.21,-depth),pt(i+1,-.22,-depth),pt(i,-.22,-depth),0x455b67)
    }
    return
  }
  if(kind===27) {
    // Draped stone silhouette, measured above the opera cornice.
    slab(0,0,w,h*.24,.46,stone)
    let last
    for(const [Y,X,R,tint] of [[.23,.5,.38,stone],[.42,.51,.31,cream],[.6,.46,.22,stone],
      [.76,.48,.32,cream],[.81,.51,.15,stone],[.89,.52,.19,light],[.98,.49,.13,cream],[1,.49,.02,light]]) {
      const row=[]
      for(let j=0;j<6;j++) {
        const a=j*Math.PI/3
        row.push([(X+R*Math.cos(a))*w,Y*h,R*w*Math.sin(a)-.11])
      }
      if(last)for(let k=0;k<6;k++)face(last[k],last[(k+1)%6],row[(k+1)%6],row[k],tint)
      last=row
    }
    rail(w*.28,h*.68,w*.09,h*.46,.22,.21,light)
    rail(w*.73,h*.72,w*.85,h*.81,.18,.18,cream)
    return
  }
  if(kind===20) {
    // Landing of a split stair. Model the recessed bronze doors, fanlight
    // and a low faceted couchant lion above the lintel.
    const r=w*.46,spring=h-r-.25
    const m=litPane(anchor,room)
    slab(w*.04,0,w*.96,spring,-.09,0x354447)
    for(let i=0;i<8;i++) {
      const arc=(k,R,z)=>[w*.5+R*Math.cos(k*Math.PI/8),spring+R*Math.sin(k*Math.PI/8),z]
      face([w*.5,spring,-.09],arc(i,r,-.09),arc(i+1,r,-.09),null,0x243132,m)
      face(arc(i,r,.02),arc(i+1,r,.02),arc(i+1,r+.23,.08),arc(i,r+.23,.08),i%2?stone:cream)
    }
    for(let i=0;i<8;i++)panel((i+.76)*w/9,0,(i+.93)*w/9,spring,-.04,0x69716c)
    slab(0,h-.23,w,h,.23,cream)
    const lion=(x,y,W,H,D)=>{
      const p=(a,b,c)=>[x+a*W,y+b*H,-.7+c*D]
      for(const d of [-1,1]) {
        face(p(-.8,0,d*.8),p(.8,0,d*.8),p(.65,.8,d*.5),p(-.65,.8,d*.5),stone)
        face(p(d*.8,0,-.8),p(d*.8,0,.8),p(d*.65,.8,.5),p(d*.65,.8,-.5),cream)
      }
      face(p(-.65,.8,-.5),p(.65,.8,-.5),p(.65,.8,.5),p(-.65,.8,.5),light)
    }
    lion(w*.45,h,1.3,1,.77)
    lion(w*.67,h+.35,.64,1.37,.68)
    lion(w*.68,h+.76,.4,.51,1.07)
    return
  }
  if(kind===21) {
    // Carved tympanum. Two inclined courses, paired wings and pendants
    // articulate a triangular field under a gilded radial crest.
    const m=w*.5, accent=0xc39c56
    slab(-.21,-.19,w+.21,.13,.06,light)
    face([0,0,-.26],[m,h,-.26],[w,0,-.26],null,shade)
    for(const dir of [-1,1]) {
      const x=m+dir*m
      edge(x,0,m,h,.13,-depth,stone)
      rail(x,0,m,h,.37,.11,light)
      rail(x,-.29,m,h-.29,.17,.13,stone)
      for(let i=0;i<6;i++) {
        const a=m+dir*m*(i*.098+.23)
        const height=h*(.62-.092*i)
        const dx=.36-dir*.045
        face([a-dx,.1,-.12],[a+dx,.1,-.12],[a+.15,height,-.13],[a-.13,height,-.13],cream)
        const r=.16
        face([a-r,height,-.095],[a,height+r*1.6,-.095],[a+r,height,-.095],[a,height-r,-.095],light)
      }
      for(let i=0;i<6;i++) {
        const a=m+dir*.54,b=h*(.22+i*.045)
        rail(a,b,a+dir*(2.5-i*.1),h*(.29+i*.069),.17,.08,light)
      }
    }
    rose(m,h*.55,h*.22,-.11,8)
    slab(m-.16,h-.18,m+.16,h+1.55,.14,cream)
    slab(m-.69,h+.76,m+.69,h+.97,.18,accent)
    return
  }
  if(kind===22) {
    slab(0,0,w,h,-.29,0x887969)
    for(const y of [.12,h*.61,h-.48])slab(0,y,w,y+.21,-.14,0xb7a58f)
    return
  }
  if(kind===23||kind===24) {
    // Recesses beneath the colonnade. A dark backing emphasises the
    // entrance grille against the fluted shafts and lighter architrave.
    slab(0,0,w,h,-.09,0x18232e,-depth,litPane(anchor,room))
    for(const x of [-.21,w])slab(x,0,x+.21,h,.08,0xb9a890)
    slab(-.37,h,w+.37,h+.32,.1,stone)
    for(const y of [h*.26,h*.57,h*.83])panel(0,y,w,y+.096,.05,0x837668)
    for(let i=1;i<8;i++) {
      const x=i*w/8
      panel(x-.024,0,x+.024,h,.04,kind===23?0xc2a872:0x5d6869)
    }
    if(kind===23) {
      slab(w*.5-.045,0,w*.5+.045,h,.072,0xa28755,-.09)
      for(let i=1;i<8;i++)rail(w*.5,h*.62,i*w/8,h*.82,.05,.08,0xccab6d)
    }
    return
  }
  if(kind===18) {
    // A nosing, riser and two narrow returns, all anchored in the ramp.
    panel(0,-.045,w,h,0,0xc7bca9)
    panel(0,h-.026,w,h,.004,0xf5ebd9)
    edge(0,h,w,h,0,-depth,light)
    edge(0,-.045,0,h,0,-depth,shade)
    edge(w,-.045,w,h,0,-depth,shade)
    return
  }
  if(kind===19) {
    const iron=0x455356
    const n=Math.max(2,Math.round(w/1.26))
    for(let i=0;i<=n;i++) {
      const x=w*i/n
      slab(x-.032,-.21,x+.032,h,.04,iron,-.04)
    }
    for(const y of [h*.52,h]) {
      const gap=.034
      panel(0,y-gap,w,y+gap,.042,iron)
      edge(0,y+gap,w,y+gap,.042,-.042,iron)
      panel(0,y-gap,w,y+gap,-.042,iron)
    }
    return
  }
  if(kind===17) {
    slab(0,0,w,.17*h,.06,light)
    slab(0,h*.81,w,h,.14,cream)
    const count=Math.round(w/.81)
    for(let j=0;j<=count;j++) {
      const x=w*j/count
      panel(x-.1,h*.17,x+.1,h*.81,.05,light)
      edge(x-.1,h*.17,x-.1,h*.81,.05,-.21,shade)
      edge(x+.1,h*.17,x+.1,h*.81,.05,-.21,shade)
      panel(x-.17,h*.21,x+.17,h*.39,.057,cream)
    }
    return
  }
}
