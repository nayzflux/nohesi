import records,{ taxa } from './map/canopy-species.js'

// Look up the original decimal-metre trunk, never its nudged placement.
// The raw source and damage IDs stay intact. No species is guessed for
// a neighbour, an unnamed wood sample or an unconfirmed alignment.
const resident=new Map()
export function treeRecord([kind,x,z]) {
  if(kind!=='tree')return
  const i=Math.floor(x/2400),j=Math.floor(z/2400),key=i*1000+j
  if(!records[key])return
  let tile=resident.get(key)
  if(!tile){
    const bytes=atob(records[key])
    const read=n=>bytes.charCodeAt(n)|(bytes.charCodeAt(n+1)<<8)|(bytes.charCodeAt(n+2)<<16)
    tile=new Map()
    for(let n=0;n<bytes.length;n+=6){
      const code=read(n+3)
      const [genus,species,variety]=taxa[code&1023]
      tile.set(read(n),{genus,species,variety,bole:(code>>10)&15,form:(code>>14)&3,site:code>>16})
    }
    if(resident.size>=96)resident.delete(resident.keys().next().value)
    resident.set(key,tile)
  }
  return tile.get((x-i*2400)|((z-j*2400)<<12))
}

// Summer palette and silhouette families. Keep the two existing materials
// for all taxa, from exposed avenue planes to shaded evergreen conifers.
const habits={
  Platanus:['plane',0x839d55,0xa49a7c], Acer:['round',0x75964f,0x6a5849],
  Tilia:['heart',0x8ca859,0x6c6152], Quercus:['oak',0x688645,0x584c42],
  Celtis:['vase',0x869f57,0x857867], Fraxinus:['open',0x94ac59,0x7d7463],
  Prunus:['orchard',0x819449,0x694837], Sophora:['open',0x91aa58,0x69543e],
  Pirus:['heart',0x718848,0x685142], Pyrus:['heart',0x718848,0x685142],
  Gleditsia:['open',0x9eb257,0x5d503e], Alnus:['heart',0x6f904b,0x695440],
  Ulmus:['vase',0x728a47,0x5f4e3b], Corylus:['heart',0x748e52,0x786855],
  Zelkova:['vase',0x91aa5b,0x86745d], Koelreuteria:['open',0xa2ac4f,0x68533f],
  Aesculus:['round',0x698846,0x665342], Malus:['orchard',0x879a50,0x614d44],
  Carpinus:['heart',0x769850,0x887d70], Ginkgo:['vase',0x9cb654,0x736555],
  Populus:['heart',0x849f62,0x928775], Betula:['light',0x9eb864,0xd4c9b2],
  Robinia:['open',0x97ad54,0x60513e], Cercis:['orchard',0x7d964c,0x624736],
  Fagus:['oak',0x70834a,0x8c867a], Morus:['umbrella',0x78914b,0x725942],
  Salix:['willow',0x91aa69,0x70634b], Pinus:['pine',0x4e774e,0x815439],
  Cedrus:['cedar',0x567c68,0x635042], Abies:['spire',0x537550,0x75614d],
  Picea:['spire',0x44694f,0x795b41], Pseudotsuga:['spire',0x526e53,0x785941],
  Calocedrus:['spire',0x547b55,0x805740], Taxus:['spire',0x456b42,0x754836],
  Metasequoia:['spire',0x6e9a5d,0x8a5c43], Sequoia:['spire',0x537652,0x874934],
  Cupressus:['column',0x42694c,0x745d43], Cupressocyparis:['spire',0x597c4f,0x735639],
  Thuya:['column',0x5d8046,0x755139]
}
const common=['round',0x829e56,0x70604f]

export function treeHabit({genus,species,variety,form,bole,site},h) {
  let [shape,tint,bark]=habits[genus]??common
  if(/fastigiat|columnar|stricta|italica|pyramidalis/i.test(variety))shape='column'
  if(/chanticleer|greenspire|lobel/i.test(variety))shape='heart'
  if(/green vase|skyline/i.test(variety))shape='vase'
  if(/pendula|weeping/i.test(variety)||species==='babylonica')shape='willow'
  if(/purpurea|pissardii|nigra|royal red|crimson king|atropurpureum/i.test(variety))tint=0x875453
  if(genus==='Prunus'&&species==='cerasifera'&&variety==='Pissardii')tint=0x793f48
  if(genus==='Fraxinus'&&variety==='Raywood')tint=0x708e53
  if(genus==='Pirus'&&variety==='Chanticleer')tint=0x62844b
  if(genus==='Pinus'&&species==='pinea')shape='umbrella'
  if(genus==='Quercus'&&species==='ilex')tint=0x596f47
  if(genus==='Tilia'&&species==='tomentosa')tint=0x93aa69
  if(genus==='Acer'&&species==='saccharinum')tint=0x8da869
  if(genus==='Cedrus'&&/glauca/i.test(variety))tint=0x5f8680
  // A maintained head, a pollarded tree or a pine umbrella starts
  // higher up. A surveyed clear bole supersedes the environmental prior.
  const trained=form===3
  const column=shape==='column'||shape==='spire'
  const natural=column?.21:shape==='pine'||shape==='umbrella'?.52:site===3?.27:.36
  const base=Math.min(.65,Math.max(column?.19:.23,trained?.48:0,bole?bole/h:natural))
  return {shape,tint,bark,base,column,trained,managed:form===2||site===1||site===2||site===5}
}

// In units of crown height and measured diameter. Keep centre + leaf
// radius inside the envelope used by fitTree, even for weeping branches.
export function crownPad(habit,t,jitter) {
  const {shape,trained,managed}=habit
  let level=.14+.69*t,reach=.85,size=.56,aspect=.87,drop=.1
  if(trained){
    level=.26+.43*t
    reach=.66
    size=.57
    aspect=.85
  }else if(shape==='spire'){
    level=.1+.82*t
    reach=.86*(1-t)
    size=.65-.41*t
    aspect=.77+.5*t
  }else if(shape==='column'){
    level=.07+.85*t
    reach=.35-.23*t
    size=.62-.21*t
    aspect=1.38
  }else if(shape==='pine'||shape==='umbrella'){
    level=.28+.38*t
    reach=.98
    size=.61
    aspect=shape==='pine'?.67:.56
    drop=.04
  }else if(shape==='cedar'){
    level=.18+.69*t
    reach=1-.42*t
    size=.64-.2*t
    aspect=.52
  }else if(shape==='plane'||shape==='oak'){
    level=.16+.55*t
    reach=.98
    size=.62
    aspect=.85
  }else if(shape==='vase'||shape==='open'){
    level=.19+.58*t
    reach=.66+.32*t
    size=shape==='open'?.47:.54
    aspect=.76
  }else if(shape==='willow'||shape==='light'){
    level=.21+.5*t
    reach=.98
    size=.48
    aspect=shape==='willow'?1.29:1.04
    drop=shape==='willow'?.46:.25
  }else if(shape==='heart'){
    reach=.98-.48*t
    size=.59-.09*t
    aspect=1
  }else if(shape==='orchard'){
    level=.23+.5*t
    reach=.91
    aspect=.75
  }
  return {level:level+(jitter-.5)*(trained?.04:.09),reach:reach*(managed?.93:1),
    size,aspect,drop}
}
