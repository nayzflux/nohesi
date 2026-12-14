import { unzlibSync } from 'fflate'
import { apertureData } from './building-data.js'
import { supportedSpans } from './storefronts.js'

// Binary schema in scripts/geo/facade_compile.py. Keep an index of wall
// records, not a city-wide graph of individual windows. A detached terrain
// tile is sufficient to let the entire table be collected.
const index = new WeakMap()

function rgb565(c) {
  const r=c>>11,g=c>>5&63,b=c&31
  return ((r<<3|r>>2)<<16) | ((g<<2|g>>4)<<8) | (b<<3|b>>2)
}

export function readSurvey(encoded) {
  const raw=atob(encoded), packed=new Uint8Array(raw.length)
  for(let i=0;i<raw.length;i++) packed[i]=raw.charCodeAt(i)
  const data=unzlibSync(packed)
  const view=new DataView(data.buffer,data.byteOffset,data.byteLength)
  const u16=i=>view.getUint16(i,true)
  const lookup=new Map()
  if(data[0]<3 || data[0]>5)throw Error('Unknown opening survey')
  let pos=3
  for(let n=u16(1);n>0;n--){
    const id=view.getUint32(pos,true), count=u16(pos+4), number=u16(pos+6)
    pos+=8
    if(number>count || lookup.has(id))throw Error('Invalid building entry')
    const slots=new Map()
    lookup.set(id,{count,slots})
    for(let i=0;i<number;i++){
      const slot=u16(pos)
      if(slot>=count || slots.has(slot))throw Error('Invalid survey wall')
      slots.set(slot,pos+2)
      const rows=data[pos+15]
      pos+=16
      if(!rows)throw Error('Missing opening rows')
      for(let j=0;j<rows;j++){
        const count=data[pos+2]
        if(!count)throw Error('Empty opening row')
        pos+=3+(data[0]>=5?9:8)*count
      }
      pos+=1+4*data[pos]
      if(data[0]>=4)pos+=1+7*data[pos]
    }
  }
  if(pos!==data.length)throw Error('Truncated opening survey')
  return {data,view,u16,lookup}
}

function readFace({data,view,u16},pos) {
  const width=u16(pos)*.05
  const base=view.getInt16(pos+2,true)*.1
  const height=u16(pos+4)*.1
  const tint=rgb565(u16(pos+6)),trim=rgb565(u16(pos+8)),plinth=rgb565(u16(pos+10))
  const flags=data[pos+12],n=data[pos+13]
  const rows=[]
  let commercial=false
  pos+=14
  for(let j=0;j<n;j++){
    const row=[], bottom=u16(pos), count=data[pos+2]
    pos+=3
    let x=0
    for(let i=0;i<count;i++){
      x+=u16(pos)
      const code=data[pos+5]
      row.push({x:x*.05,y:(bottom+data[pos+2])*.05,w:data[pos+3]*.05,h:data[pos+4]*.05,
        code,depth:data[pos+6],shape:data[pos+7],motif:data[0]>=5?data[pos+8]:0})
      commercial ||= (code&3)===2
      pos+=data[0]>=5?9:8
    }
    rows.push(row)
  }
  const members=[]
  for(let n=data[pos++];n>0;n--,pos+=4){
    const code=u16(pos)
    members.push({ledge:!!(code&1),at:(code>>1)*.05,w:data[pos+2]*.01,d:data[pos+3]*.01})
  }
  const slabs=[]
  if(data[0]>=4)for(let n=data[pos++];n>0;n--,pos+=7){
    const y=u16(pos+2)
    slabs.push({x:u16(pos)*.05,y:(y&16383)*.05,w:u16(pos+4)*.05,d:data[pos+6]*.01,k:y>>14})
  }
  return {width,base,height,tint,trim,plinth,rows,members,slabs,style:flags&7,era:flags>>3&7,
    recent:!!(flags&64),side:flags&128?1:-1,commercial}
}

// Summary for provenance in the compiled tile. Inspect only the flags in
// each indexed header, without materialising all windows a second time.
export function observationCounts(survey,id) {
  const entry=survey?.lookup.get(id)
  if(!entry)return [0,0,0]
  let recent=0
  for(const position of entry.slots.values())if(survey.data[position+12]&64)recent++
  return [entry.count,entry.slots.size,recent]
}

export function readings(tile) {
  const cached=index.get(tile)
  if(cached)return cached
  const data=apertureData(tile)
  if(!data)return null
  const survey=readSurvey(data)
  index.set(tile,survey)
  return survey
}

// Keep the older survey for blind/obstructed walls and mixed-resolution
// areas. A photograph of just the first few storeys is not a scaling rule.
export function observedBuilding(tile,id,count,previous) {
  const survey=readings(tile)
  const entry=survey?.lookup.get(id)
  if(!entry || entry.count!==count)return previous
  const cache=[]
  return {...previous,wall(i) {
    if(cache[i]!==undefined)return cache[i]
    const fallback=previous?.wall(i)??null
    const at=entry.slots.get(i)
    if(at===undefined)return cache[i]=fallback
    const scan=readFace(survey,at)
    const row=scan.rows.reduce((a,b)=>a.length>b.length?a:b)
    const first=row[0]
    const pitch=row.length===1 ? scan.width : (row.at(-1).x-first.x)/(row.length-1)
    const floors=scan.rows.length
    const storey=floors===1 ? fallback?.storey??3.3 :
      Math.max(2.2,(scan.rows.at(-1)[0].y-scan.rows[0][0].y)/(floors-1))
    return cache[i]={scan,fallback,source:scan.recent?5:4,era:scan.era,style:scan.style,tint:scan.tint,
      ground:scan.commercial?2:fallback?.ground??1,seed:fallback?.seed??id%997,
      first:first.x,pitch,ww:first.w,wh:first.h,m:floors,n:row.length,storey,sill:scan.rows[0][0].y}
  }}
}

const mid = values => values.sort((a,b)=>a-b)[values.length>>1]

// Intersect observations with the actual triangles after roof fitting.
// Endpoints of all masonry spans are tested on both sides of each vertex
// height by supportedSpans, so a balcony never closes an arch or a courtyard.
export function mountedBands(wall,scan) {
  const width=wall.right-wall.left,h=wall.top-wall.base
  const delta=scan.base-wall.base
  if(Math.abs(scan.width-width)>.065 || Math.abs(delta)>1.8)return []
  // Rectangles are by far the most frequent case.
  const full=!wall.triangles||supportedSpans(wall,wall.base,wall.top,width-.02).length===1
  const rows=[]
  for(const source of scan.rows) {
    const row=[]
    for(const bay of source) {
      const x=bay.x,w=bay.w
      let y=bay.y+delta,height=bay.h
      if(y<0){height+=y;y=0}
      height=Math.min(height,h-y-.04)
      if(x-w/2<.018 || x+w/2>width-.018 || height<.45 || height<bay.h*.79)continue
      if(!full) {
        const spans=supportedSpans(wall,wall.base+y,wall.base+y+height,w-.01)
        const left=wall.left+x-w*.5
        if(!spans.some(([a,b])=>left>=a-.004 && left+w<=b+.004))continue
      }
      const balcony=scan.slabs?.some(a=>a.k!==1 && bay.y-a.y>=-.08 && bay.y-a.y<1.17 &&
        Math.abs(bay.x-a.x)<(a.w+w)*.5)
      row.push({...bay,y,h:height,balcony})
    }
    if(row.length)rows.push(row)
  }
  if(!rows.length)return rows
  // Only continue a sequence behind an occlusion when two neighbouring
  // storeys independently establish its height. Never duplicate shops.
  const centres=rows.map(r=>mid(r.map(b=>b.y+b.h*.5)))
  const pitches=centres.slice(1).map((v,i)=>v-centres[i]).filter(g=>g>2.42&&g<4.96)
  const floor=pitches.length?mid(pitches):0
  if(full && floor && rows.length>=2) {
    for(let j=rows.length-1;j>=0;j--){
      const source=rows[j]
      if(source.length<2 || source.some(b=>b.code&3))continue
      const centre=centres[j], lower=j>0?centres[j-1]+floor*.68:Math.max(3.55,(wall.street??wall.base)-wall.base+3.1)
      for(let dy=floor;centre-dy>lower && dy<=floor*4;dy+=floor) {
        const add=source.filter(b=>b.y-dy>=.95).map(b=>({...b,y:b.y-dy,depth:0,code:128,balcony:false}))
        if(add.length)rows.splice(j,0,add)
      }
    }
  }
  return rows
}

export function mount(wall,record) {
  if(!record?.scan)return record
  const rows=mountedBands(wall,record.scan)
  if(!rows.length)return record.fallback
  wall.bands=rows
  return record
}

// A monotone index with physical split points. The shader does a binary
// search through the storeys and then along just that storey. Variable rows
// can have different counts, offsets, wide doors and blank masonry piers.
export function bandTable(rows,width,plinth) {
  const data=[plinth.r,plinth.g,plinth.b,width,...Array(4*rows.length).fill(0)]
  const low=rows.map(r=>Math.min(...r.map(b=>b.y)))
  const high=rows.map(r=>Math.max(...r.map(b=>b.y+b.h)))
  let floor=-10
  for(let j=0;j<rows.length;j++) {
    const row=rows[j], at=(j+1)*4
    const ceiling=j+1<rows.length ? Math.max(floor+.05,(high[j]+low[j+1])*.5) : 1e4
    data[at]=ceiling
    data[at+1]=data.length/4
    data[at+2]=row.length
    data[at+3]=mid(row.map(b=>b.y))
    for(let i=0;i<row.length;i++) {
      const q=row[i],r=row[i+1]
      const split=r?(q.x+q.w*.5+r.x-r.w*.5)*.5:width+2
      data.push(q.x,q.y,q.w,q.h,split,q.code,(q.shape??0)*256+q.depth+(q.reveal?128:0),
        i+(q.motif??0)*256+(q.balcony?65536:0))
    }
    floor=ceiling
  }
  return data
}
