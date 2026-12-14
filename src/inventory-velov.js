// A station's reported capacity is independent of the number of visible
// docks. The compact game row samples up to twelve across both sides of
// the kiosk. Docking posts without a bike have their own narrow hitbox.
export const stationSlots = [-1,1,-2,2,-3,3,-4,4,-5,5,-6,6]
const sizes = [[.44,2.14,.68],[.27,.83,.26],[1.84,1.14,.60]]

export function stationPart(row,slot=0,occupied=false) {
  const [station,capacity,X,Z,a,source]=row
  const axis=a/1000,c=Math.cos(axis),s=Math.sin(axis)
  const v=slot*.76+Math.sign(slot)*.15, u=occupied?-.52:0
  const x=X/100+c*u+s*v, z=Z/100+s*u-c*v
  const role=slot===0?0:occupied?2:1
  const [w,h,d]=sizes[role]
  const point=['velov',Math.round(x*10),Math.round(z*10),station]
  point[7]={station,capacity,source,slot,role,axis,profile:[w,h,d,x,z],shape:[w/2,d/2,h,Infinity]}
  return point
}

export function addStations(points,rows) {
  for(const row of rows) {
    points.push(stationPart(row))
    for(let i=0;i<stationSlots.length;i++) {
      if(row[6] & (1<<i))points.push(stationPart(row,stationSlots[i],!!(row[7] & (1<<i))))
    }
  }
}

const red=0xd8203b, dark=0x30363c, rubber=0x1e2227, cast=0x858e91, alloy=0xb3bbbd, ivory=0xf5f2e9

// Each spoke and tube has thickness even in a head-on view. The whole row
// uses the existing box/cylinder instances and the local sign atlas.
function cycle(k) {
  function bar(x,y,u,v,r,color,w=0,depth=r) {
    k.add((x+u)/2,(y+v)/2,w,Math.hypot(u-x,v-y),r,depth,color,'box',0,Math.atan2(v-y,u-x))
  }
  for(const x of [-.516,.516]) {
    const r=.311, y=.329
    for(let i=0;i<12;i++){
      const a=i*Math.PI/6, b=a+Math.PI/6
      bar(x+r*Math.cos(a),y+r*Math.sin(a),x+r*Math.cos(b),y+r*Math.sin(b),.045,rubber,0,.052)
    }
    for(let i=0;i<4;i++){
      const u=Math.cos(i*Math.PI/4)*.296, v=Math.sin(i*Math.PI/4)*.296
      bar(x-u,y-v,x+u,y+v,.008,alloy)
    }
    k.add(x,y,0,.085,.12,.085,cast,'drum',Math.PI/2)
  }
  // Pressed rear mudguard, skirt and reflector.
  for(let i=0;i<7;i++){
    const a=i*Math.PI/7,b=(i+1)*Math.PI/7
    bar(-.516+.358*Math.cos(a),.33+.358*Math.sin(a),
      -.516+.358*Math.cos(b),.33+.358*Math.sin(b),.06,red,0,.127)
  }
  for(const side of [-.051,.051]) {
    k.panel([-.823,.425,side],[-.225,.425,side],[-.315,.621,side],[-.716,.621,side],red)
    k.label("Vélo'v",'#d8203b',-.536,.534,side*1.22,.297,.102,side>0?Math.PI:0,.009)
  }
  k.add(-.882,.421,0,.035,.064,.073,0xfe7553)
  bar(-.52,.329,-.039,.306,.05,cast)
  bar(-.52,.329,-.23,.744,.039,cast)
  bar(-.249,.916,-.039,.303,.046,alloy)
  bar(-.071,.352,.343,.76,.101,red,0,.113)
  bar(.32,.748,.516,.33,.045,alloy)
  bar(.33,.74,.297,1.016,.053,dark)
  k.add(-.055,.305,0,.169,.138,.169,dark,'drum',Math.PI/2)
  for(const s of [-1,1]) {
    bar(-.055,.305,-.055+.065*s,.305-.106*s,.024,cast,s*.083)
    k.add(-.055+.065*s,.305-.106*s,s*.143,.076,.025,.113,rubber)
    k.add(.28,1.01,s*.207,.047,.044,.155,rubber)
  }
  k.add(.3,1.01,0,.036,.035,.47,alloy)
  k.add(-.263,.937,0,.251,.06,.154,dark,'box',0,-.045)
  // Open front basket and its fork brace.
  bar(.383,.636,.581,.76,.038,cast)
  k.add(.573,.764,0,.337,.036,.386,dark)
  for(const s of [-1,1]){
    k.add(.573,.856,.186*s,.336,.177,.019,cast)
    k.add(.573+.162*s,.856,0,.02,.177,.387,cast)
    k.add(.573,.948,.186*s,.35,.017,.026,dark)
    k.add(.573+.162*s,.948,0,.026,.017,.387,dark)
  }
  k.add(.766,.813,0,.05,.058,.118,ivory)
}

export function drawVelov(k,{role,station}) {
  if(!role) {
    k.add(0,.045,0,.43,.20,.662,dark)
    k.add(0,1.054,0,.356,1.898,.592,cast)
    k.add(0,1.985,0,.399,.27,.651,red)
    for(const s of [-1,1]) {
      k.label("Vélo'v",'#c91734',s*.208,1.992,0,.531,.176,-s*Math.PI/2,.014)
      k.add(0,1.088,s*.296,.37,1.835,.034,alloy)
    }
    k.add(-.181,1.42,0,.04,.601,.487,dark)
    k.label("Vélo'v",'@velov',-.211,1.466,0,.39,.315,Math.PI/2,.006)
    k.add(-.206,1.205,-.128,.014,.038,.061,0x63b990)
    k.add(-.182,.97,0,.056,.105,.242,dark)
    k.label(String(station),'#35383e',-.191,.667,0,.36,.099,Math.PI/2,.004)
    k.add(.181,1.282,0,.025,.659,.425,ivory)
    k.add(.198,1.425,0,.019,.24,.373,0x718c9c)
    return
  }
  const u=role===2?.52:0,v=role===2?.146:0
  k.add(u,.048,v,.261,.155,.238,dark)
  k.add(u,.403,v,.192,.653,.181,cast)
  k.add(u,.743,v,.226,.155,.215,red)
  k.add(u-.115,.685,v,.036,.102,.136,dark)
  k.add(u-.088,.791,v,.033,.026,.067,role===2?0x54d490:ivory)
  if(role===2)cycle(k)
}
