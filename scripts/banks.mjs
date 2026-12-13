// Offline, identical rules on both sides of every public surface street.
import { readFileSync,writeFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { deflateSync } from 'node:zlib'
import { nearbySegments,walkWidth } from '../src/road.js'
import { roadLevels,sample } from '../src/surface.js'
import { probes } from './bank-probes.mjs'

const input=readFileSync('.geo/bank-probes.f32')
const laser=readFileSync('.geo/bank-levels.bin')
const hash=createHash('sha256').update(input).digest()
if(!laser.subarray(0,32).equals(hash)||laser.length!==32+input.length/16*10)
  throw Error('Survey and probe files disagree. Run npm run generate:banks')
const sections=[],round=x=>Math.round(x*100)/100
const stats={samples:0,ground:0,secondary:0}
function classify(p,i){
  const {q,side,x,z,y}=p
  if([x,z,p.nx,p.nz].some((v,j)=>Math.fround(v)!==input.readFloatLE(i*16+4*j)))
    throw Error('Road alignment changed. Run npm run generate:banks')
  const h=k=>laser.readUInt16LE(32+i*10+2*k)/100
  const inside=h(0),edge=h(1),near=h(2),far=h(3),other=h(4)
  const earth=Math.max(edge,near,far)
  if(earth)stats.ground++
  const divided=q.one&&(q.major||q.fast)
  if(earth<y+.3&&other<y+1&&!divided)return
  const stack=roadLevels(nearbySegments(x,z,21),x,z,11)
  let gap=Infinity,roof=Infinity,paired=false,anchor=false
  for(const layer of stack)for(const s of layer.strips){
    const r=s.q
    if(r===q||r.tunnel)continue
    const dist=Math.abs(s.offset)-s.half
    const delta=s.y-y
    const dot=r.dx*q.dx+r.dz*q.dz
    if(Math.abs(delta)<1.55 && dist<.45){p.stop=true;return}
    if(delta>1.55&&delta<9&&dist<3.2){
      anchor=true
      roof=Math.min(roof,s.y-(r.bridge?.72:.09))
    }
    if(divided&&r.one&&!r.bridge&&r.id!==q.id&&dot<-.78&&s.offset*side>0&&Math.abs(delta)<2){
      paired=true
      gap=Math.min(gap,dist-walkWidth(r,Math.sign(s.offset),sample(r,x,z).t))
    }
  }
  // Opposing carriageways can bracket an island directly beneath a flyover.
  // Never raise that island to the elevation of the crossing deck.
  if(paired&&gap<10){
    p.stop=gap<.49
    p.island=!p.stop&&gap<8.6
    p.divider=p.island&&anchor&&(gap<6.9||earth>y+1.6)
    return
  }
  // Unclassified returns are useful in the shadow of a viaduct only
  // with independent geometric support. Do not follow trees or wires.
  let cap=earth
  if(anchor&&other>y+1&&other<roof+.8&&(!earth||earth<y+.25)){
    cap=other
    stats.secondary++
  }
  // A regular hillside rises across all three bands. Require a step
  // followed by a reasonably level shelf, or an adjacent road deck.
  const shelf=near&&far&&Math.abs(near-far)<.38
  const jump=inside>0&&Math.abs(inside-y)<1.2&&shelf&&near-inside>1.65
  p.measured=earth>y+.8&&earth<y+8
  p.roof=roof
  p.strong=p.measured&&cap>y+1.45&&cap<y+9&&(jump||anchor)
  if(cap>y+.28&&cap<y+9)p.cap=Math.min(cap+.23,roof)
}
function simplify(a,l,r,out){
  let err=.045,cut=0
  for(let i=l+1;i<r;i++){
    const t=(a[i][0]-a[l][0])/(a[r][0]-a[l][0])
    const e=Math.abs(a[i][1]-a[l][1]*(1-t)-a[r][1]*t)
    if(e>err){err=e;cut=i}
  }
  if(cut){simplify(a,l,cut,out);simplify(a,cut,r,out)}
  else out.push(a[r])
}
function build(row,median){
  const seed=p=>median?p.divider:p.strong
  const valid=p=>p&&!p.stop&&(median?p.island:!p.island)
  let lastEnd=-1
  for(let i=0;i<row.length;i++){
    if(!seed(row[i]))continue
    let l=i,r=i,votes=1
    for(let j=i+1;valid(row[j])&&row[j].d-row[r].d<(median?22:44);j++){
      if(seed(row[j])){r=j;votes++}
    }
    i=r
    if(votes<5||row[r].d-row[l].d<11||votes<(r-l)*.38)continue
    if(!median&&row.slice(l,r+1).filter(p=>p.measured).length<4)continue
    const seedStart=l
    while(l>lastEnd+1&&valid(row[l-1])&&(median?row[seedStart].d-row[l].d<10:row[l-1].cap&&row[seedStart].d-row[l].d<24))l--
    while(valid(row[r+1])&&(median?row[r+1].d-row[i].d<10:row[r+1].measured&&row[r].d-row[i].d<24))r++
    i=r
    const a=row.slice(l,r+1)
    if(a.at(-1).d-a[0].d<16)continue
    lastEnd=r
    // Close short holes in the scan with a slope-limited crest. A median
    // rejects isolated returns before the envelope is propagated both ways.
    const heights=a.map((p,j)=>{
      if(median)return .96
      const window=a.slice(Math.max(0,j-2),j+3).map(v=>v.cap).filter(Boolean).sort((a,b)=>a-b)
      return window[Math.floor(window.length/2)]??p.y+.13
    })
    for(const dir of [1,-1]){
      for(let j=dir>0?1:a.length-2;a[j];j+=dir){
        const p=a[j],step=Math.abs(p.d-a[j-dir].d)
        if(median)heights[j]=Math.min(heights[j],.14+Math.min(p.d-a[0].d,a.at(-1).d-p.d)*.16)
        else heights[j]=Math.min(p.roof??Infinity,Math.max(heights[j],heights[j-dir]-.12*step))
      }
    }
    // Clip peaks next to a lower road crossing the crest without
    // displacing the lower carriageway or changing the road grade.
    if(!median)for(const dir of [1,-1])for(let j=dir>0?1:a.length-2;a[j];j+=dir){
      heights[j]=Math.min(heights[j],heights[j-dir]+.18*Math.abs(a[j].d-a[j-dir].d))
    }
    // Ease exposed ends into the verge instead of leaving a cut panel.
    if(!median)for(let j=0;j<a.length;j++){
      const p=a[j],end=Math.min(p.d-a[0].d,a.at(-1).d-p.d)
      heights[j]=Math.min(heights[j],p.y+.16+end*.36)
    }
    const raw=a.map((p,j)=>[round(p.d),round(heights[j])]),levels=[raw[0]]
    simplify(raw,0,raw.length-1,levels)
    sections.push({id:a[0].q.id,side:a[0].side,median,levels})
  }
}
let row=[]
function flush(){build(row,false);build(row,true);row=[]}
for(const p of probes()){
  const last=row.at(-1)
  if(last&&(last.q.id!==p.q.id||last.side!==p.side||p.d-last.d>2.01))flush()
  classify(p,stats.samples++)
  row.push(p)
}
flush()
if(stats.samples*16!==input.length)throw Error('Stale probes')
sections.sort((a,b)=>a.id-b.id||a.side-b.side||a.levels[0][0]-b.levels[0][0])
const raw=JSON.stringify(sections)
const data=deflateSync(raw,{level:9}).toString('base64')
const report={...stats,sections:sections.length,medians:sections.filter(p=>p.median).length,
  metres:Math.round(sections.reduce((n,p)=>n+p.levels.at(-1)[0]-p.levels[0][0],0)),bytes:data.length}
console.log(report)
writeFileSync('.geo/banks-report.json',JSON.stringify({report,sections}))
writeFileSync('src/map/banks.js',"// Generated by scripts/banks.mjs. See public/licences/lyon.txt\nexport default '"+data+"'\n")
