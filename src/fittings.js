import { strFromU8, unzlibSync } from 'fflate'
import { points, panels } from './map/fittings.js'

const charcoal=0x303940, aluminium=0x96a3a5, ivory=0xe6e5dc, ochre=0xc89949
const posters=['poster-rhone','poster-lumieres','poster-guignol']

// Local -u faces the road. The long side follows the measured rectangle.
// The inventory distinguishes taxi, advertising and simple shelters.
function shelter(k,w,d,taxi,ads,name,seed) {
  const end=d/2-.095,rear=w/2-.08,front=-w/2
  const head=taxi?0x264154:0xc52c35, glass=.22
  const label=taxi?'TAXI':name
  for(const z of [-end,0,end]){
    k.add(rear,1.18,z,.071,2.52,.066,charcoal)
    k.add(rear,.037,z,.124,.14,.121,aluminium)
  }
  for(const side of [-1,1]){
    k.pane(rear,side*.038,rear,side*(end-.036),glass,2.35)
    k.add(rear,glass,side*end/2,.055,.064,end,charcoal)
    k.add(rear,1,side*end/2,.032,.024,end,ivory)
    k.add(0,2.344,side*end,w-.12,.078,.073,charcoal)
  }
  k.add(0,2.41,0,w,.072,d,charcoal)
  k.add(.015,2.46,0,w-.11,.037,d-.13,aluminium)
  k.add(front+.041,2.343,0,.066,.102,d-.036,charcoal)
  k.add(front+.041,2.296,0,.069,.021,d-.036,head)
  k.add(front+.26,2.359,0,.085,.021,d*.64,0xffedc4)
  // Keep the BUS badge clear of the lettering on the shortest roofs.
  if(label)k.label(label,'@stop',front+.024,2.574,taxi?0:.146,
    taxi?1.27:Math.min(d-.54,2.83),.211,Math.PI/2,.043)
  if(!taxi){
    k.add(front+.047,2.565,-end+.103,.065,.275,.267,head)
    k.show('bus',front+.012,2.565,-end+.103,{turn:Math.PI/2,width:.25,height:.25})
  }
  // Three timber slats, two cantilevers, two short arm rests.
  const length=Math.min(d*.59,1.86)
  for(const side of [-1,1]){
    k.add(rear-.24,.218,side*length*.36,.073,.504,.076,charcoal)
    k.add(rear-.25,.395,side*length*.36,.412,.064,.068,charcoal)
    k.add(rear-.197,.552,side*length*.459,.047,.186,.045,aluminium)
    k.add(rear-.24,.65,side*length*.459,.308,.038,.045,charcoal)
  }
  for(let i=0;i<3;i++)k.add(rear-.105-.119*i,.456,0,.111,.063,length,0x96643d)
  const size=Math.min(.57,end*.5)
  k.add(rear-.039,1.562,-end/2,.066,.841,size+.12,charcoal)
  if(taxi){
    k.add(rear-.074,1.562,-end/2,.017,.783,size+.062,ivory)
    k.label('TAXI','@stop',rear-.098,1.815,-end/2,size,.145,Math.PI/2,.026)
    for(let i=0;i<5;i++)k.add(rear-.088,1.386+i*.065,-end/2,.012,.016,size*.73,charcoal)
    k.add(rear-.081,1.259,-end/2,.019,.042,size,ochre)
  }else k.show('timetable',rear-.074,1.562,-end/2,{turn:Math.PI/2,width:size,height:.75})
  if(!taxi){
    k.add(rear-.038,1.562,end/2,.066,.841,size+.08,charcoal)
    k.show('plan',rear-.073,1.562,end/2,{turn:Math.PI/2,width:size,height:.75})
  }
  if(ads){
    const l=w-.12
    k.add(0,1.29,end,l,1.923,.124,charcoal)
    for(const dir of [-1,1]){
      k.add(dir*l*.415,.16,end,.067,.41,.068,charcoal)
      k.show(posters[(seed+(dir>0?1:0))%3],0,1.29,end+.065*dir,
        {turn:dir===1?Math.PI:0,width:l-.079,height:1.805})
    }
  }else{
    k.pane(rear,end,front+.13,end,glass,2.33)
    k.add(front+.13,1.18,end,.057,2.38,.064,charcoal)
    k.add(0,glass,end,w-.22,.052,.054,charcoal)
  }
}

function info(k,w,h,d,code,seed) {
  const large=code===6,top=large?2.36:1.94
  const base=h-top
  k.add(0,.044,0,w,.196,d*.51,charcoal)
  k.add(0,base*.49,0,w*.68,base+.048,d*(large?.17:.21),aluminium)
  k.add(0,h-top/2,0,w,top,d,charcoal)
  k.add(0,h-.065,0,w,.024,d,aluminium)
  for(const sign of [-1,1]){
    const turn=-sign*Math.PI/2
    const plan=code===7&&sign>0
    // Two portrait faces fit the aspect of the 8 m² units.
    for(const slot of large?[-1,1]:[0]){
      const art=posters[(seed+(sign>0?1:0)+(slot>0?1:0))%3]
      k.show(plan?'plan':art,sign*(w/2+.003),h-top/2,slot*(d-.11)/4,
        {width:large?d/2-.086:d-.132,height:top-.186,turn})
    }
    if(plan)k.add(sign*(w/2-.009),base+.072,0,.018,.062,d-.155,0xc73131)
  }
}

// Decorative jet and carved basin. A flush splash pad carries no rigid
// body. Individual nozzles use the same positions as the inventory.
function water(k,w,d,code,seed) {
  const spray=0xb3e1ec,stone=0xb9ae95
  if(code===8){
    k.add(0,.01,0,w,.052,d,charcoal,'drum')
    k.add(0,.043,0,.233,.029,.233,aluminium,'drum')
    k.add(0,.071,0,.119,.052,.119,charcoal,'drum')
    const h=.41+.088*(seed%8)
    k.add(0,.074+h/2,0,.052,h,.052,spray,'taper')
    k.add(0,h+.062,0,.088,.093,.088,ivory,'dome')
    return
  }
  const shape=code===10?'box':'drum'
  k.add(0,.057,0,w*.938,.36,d*.938,0x897e70,shape)
  k.add(0,.292,0,w*.973,.239,d*.973,stone,shape)
  k.add(0,.428,0,w,.096,d,0xd4cab5,shape)
  k.add(0,.487,0,w-.22,.028,d-.22,0x429399,shape)
  k.add(0,.516,0,w-.32,.032,d-.32,0x619c9c,shape)
  k.add(0,.753,0,.315,.51,.315,stone,'taper')
  k.add(0,1.022,0,.444,.087,.444,0x8d7e63,'drum')
  k.add(0,1.131,0,.686,.155,.686,0xd3c2a4,'taper',0,Math.PI)
  k.add(0,1.218,0,.56,.035,.56,0x589993,'drum')
  k.add(0,1.26,0,.137,.071,.137,ochre,'drum')
  k.add(0,1.485,0,.053,.404,.053,spray,'taper')
  for(const r of [-.29,.29])k.add(0,.854,r,.026,.655,.026,spray,'drum')
}

export function drawFitting(k,anchor,extra,seed) {
  const item=anchor.point?.[7], code=item?.fitting
  if(!code||anchor.compact)return false
  const [w,h,d]=item.profile
  if(code<=4)shelter(k,w,d,code>=3,code===1||code===3,extra,seed)
  else if(code<=7)info(k,w,h,d,code,seed)
  else if(code<=10)water(k,w,d,code,seed)
  else if(code===11){
    k.add(0,.47,0,.102,1.068,.102,charcoal,'drum')
    k.add(0,.873,0,.112,.104,.112,ivory,'drum')
    k.add(0,1.024,0,.124,.135,.124,charcoal,'dome')
  }else if(code===12){
    for(const u of [-.375,.375]){
      k.add(u,.404,0,.052,.876,.052,charcoal,'drum')
      k.add(u,.023,0,.097,.083,.097,aluminium,'drum')
    }
    k.add(0,.817,0,.803,.053,.052,charcoal)
    k.add(0,.414,0,.788,.032,.041,charcoal)
  }
  return true
}

function decode(data) {
  return JSON.parse(strFromU8(unzlibSync(Uint8Array.from(atob(data),c=>c.charCodeAt(0)))))
}

// Rows store the stable point identity (dm), a surveyed centre (cm) and
// undirected long axis (tenths of a degree). A measured abri updates the
// existing stop, even if its roof centre belongs to the neighbouring tile.
const types=['bus_stop','bus_stop','bus_stop','taxi_shelter','taxi_shelter',
  'info_panel','info_panel','info_panel','water_jet','fountain','fountain',
  'bollard','bicycle_parking','drinking_water']

export function fittingPoint(row,source) {
  const [code,X,Z,x=X*10,z=Z*10,axis=-1,w=0,d=0,name='',level=0]=row
  const p=source?source.slice():[types[code],X,Z,name]
  if(code===13)return p
  if(code===0){p[5]=0;return p}
  const [width,h,length]=code<=4 ? [w/100||1.35,2.77,d/100||3.58]
    : code<=7 ? [w/100,code===6?4.1:2.55,d/100]
    : code===11 ? [.2,1.12,.2] : code===12 ? [.86,.9,.13]
    : [w/100,code===8?1.18:1.75,d/100]
  // The posts and hoops use standard multiplayer damage kinds. A flush
  // jet has no solid above ground, but placement reserves its spray.
  const shape=code===8 ? [0,0,-Infinity,Infinity] :
    code===6 ? [width*.34,length*.085,h,Infinity] : // elevated case, one central foot
    code===11 ? [.071,.071,h,4,50] :
    code===12 ? [.42,.051,h,5,45] :
    [width*.49,length*.49,h,Infinity]
  if(code<=2)p[5]=1
  p[7]={fitting:code,profile:[width,h,length,x/100,z/100],shape,
    axis:axis<0?undefined:axis*Math.PI/1800, level:level?level/10:undefined}
  return p
}

export function fittingPoints(key,input,data=points[key]) {
  if(!data)return input
  const result=input.slice()
  const stops=new Map()
  input.forEach(([kind,x,z],i)=>{
    if(kind==='bus_stop')stops.set(x+','+z,i)
  })
  for(const row of decode(data)) {
    const [code,x,z]=row
    const i=code<=2?stops.get(x+','+z):undefined
    if(i!==undefined)result[i]=fittingPoint(row,input[i])
    else if(code>2||row[8])result.push(fittingPoint(row))
  }
  return result
}

export const hasFittingPanels=key=>!!panels[key]

export function fittingPanel([style,X,Z,A,B,h],walkHeight) {
  // Always use the same reference plane as the build, independent of the
  // order in which the surrounding pavement meshes finish loading.
  const point=(x,z)=>[x/10,walkHeight(x/10,z/10,undefined,false),z/10]
  const p=point(X,Z),r=point(A,B),len=Math.hypot(X-A,Z-B)/10
  return {p,r,len,dx:(A-X)/(10*len),dz:(B-Z)/(10*len),style,radius:style===7?.38:.052,
    height:h/10,variation:Math.abs(X+Z)%4,foot:-.22,start:true,end:true,fitting:true}
}

export function fittingPanels(key,walkHeight) {
  return panels[key]?decode(panels[key]).map(row=>fittingPanel(row,walkHeight)):[]
}
