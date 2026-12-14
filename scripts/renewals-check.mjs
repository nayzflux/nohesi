// Run from the repo root. --constraints is the offline bridge to renewals.py:
// use the actual PCRS outlines, curved pavements, rail axes and transit points.
import { readFileSync } from 'node:fs'
import { architecture, detailed } from '../src/architecture.js'
import { prism, roadCandidates } from '../src/clearance.js'
import { footprintKey, probe } from '../src/facades.js'
import { raw, size } from '../src/lyon.js'
import { polygon } from '../src/map-mesh.js'
import { traces } from '../src/map/platforms.js'
import renewals from '../src/map/renewals.js'
import { pathProfiles } from '../src/path-profiles.js'
import { shapes } from '../src/pavement.js'
import { inBuilding } from '../src/placement.js'
import { nearbySegments } from '../src/road.js'
import { stationTracks, crossesTrack } from '../src/stations.js'
import { terrain, evict } from '../src/terrain.js'

function constraints([left,top,right,bottom]) {
  const x=(left+right)/2,z=(top+bottom)/2
  evict(x,z)
  const out=[]
  function add(w,points) {
    const d=w+1
    if(points.every(p=>p[0]<left-d)||points.every(p=>p[0]>right+d)||
        points.every(p=>p[1]<top-d)||points.every(p=>p[1]>bottom+d))return
    out.push([w,points])
  }
  for(const q of new Set(nearbySegments(x,z,Math.hypot(right-x,bottom-z)+32))) {
    const {lane,walk}=shapes(q)
    for(const {p} of [...lane,...walk])add(0,p.map(([a,b])=>[a,b]))
    // The clipping prism also includes the road ends and the outside of
    // short mitres. Reserve that volume even under cantilever candidates.
    add(Math.max(q.width,q.a.half??0,q.b.half??0)+.46,[[q.a.x,q.a.z],[q.b.x,q.b.z]])
  }
  for(const m of detailed) {
    const xs=m.coords.map(p=>p[0]),zs=m.coords.map(p=>p[2])
    const a=xs.reduce((u,v)=>Math.min(u,v)),b=xs.reduce((u,v)=>Math.max(u,v))
    const c=zs.reduce((u,v)=>Math.min(u,v)),d=zs.reduce((u,v)=>Math.max(u,v))
    add(0,[[a,c],[b,c],[b,d],[a,d]])
  }
  for(const [,underground,line] of traces)if(!underground) {
    const closed=line[0][0]===line.at(-1)[0]&&line[0][1]===line.at(-1)[1]
    add(closed?0:3,line.map(([a,b])=>[a/10,b/10]))
  }
  for(let i=Math.floor(left/size)-1;i<=Math.floor(right/size)+1;i++)
    for(let j=Math.floor(top/size)-1;j<=Math.floor(bottom/size)+1;j++) {
      const t=terrain(i*size,j*size)
      if(!t)continue
      for(const [kind,w,,line,,,survey] of pathProfiles(t)) {
        const half=survey?.width/2||w/20||1
        const width=kind==='rail'?Math.max(1.8,half):kind==='tram'?Math.max(1.5,half):half
        const points=survey?.points??line
        for(let k=2;k<points.length;k+=2)add(width,[
          [points[k-2]/10,points[k-1]/10],[points[k]/10,points[k+1]/10]])
      }
      for(const [kind,a,b] of t.points) {
        if(kind==='tram_stop'||kind==='bus_stop'||kind==='subway_entrance')
          add(kind==='tram_stop'?4:2.5,[[a/10,b/10]])
      }
    }
  return out
}

function inspect(data) {
  const tally={tiles:0,buildings:0,raised:0,faces:0,streetFaces:0,materials:{},failures:[]}
  const materials={}
  for(const name of ['quays','business','hall','church','canut','renaissance'])
    materials[name]={name,userData:{}}
  materials.stone=Array.from({length:4},()=>({name:'stone',userData:{}}))
  for(const [key,records] of Object.entries(data)) {
    const i=Math.round(+key/1000),j=+key-1000*i
    const x=(i+.5)*size,z=(j+.5)*size
    evict(x,z)
    const tile=terrain(x,z)
    const tracks=stationTracks(tile)
    const original=raw(+key)[3]
    const existing=new Set(original.map(b=>footprintKey(b[3])))
    if(data===renewals && (tile.buildings.length!==original.length+records.length ||
       original.some((r,i)=>tile.buildings[i]!==r) ||
       records.some((r,i)=>tile.buildings[original.length+i]!==r)))throw Error('Stale tile '+key)
    tally.tiles++
    let current
    const fail=reason=>current.errors.add(reason)
    function road(points) {
      for(const q of roadCandidates(points,.28,-.38,6.05))
        if(prism(points,q,.28,-.38,q.tunnel?6.05:4.15))fail('road')
    }
    probe.footprint=(_,rings,{base,top,clearance})=>{
      const id=footprintKey(rings)
      current={key:+key,id,base,top,errors:new Set(),cap:0,expected:0,street:0}
      if(existing.has(id))fail('identity')
      existing.add(id)
      if(clearance)tally.raised++
      if(!(top-base>(clearance?1.5:3)&&top-base<150))fail('height')
      let widest=0,inside
      polygon(rings,(a,b,c)=>{
        const area=Math.abs((b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x))*.5
        current.expected+=area
        if(area>widest) {
          widest=area
          inside=[(a.x+b.x+c.x)/3,(a.y+b.y+c.y)/3]
        }
        const corners=[a,b,c].map(p=>[p.x,base,p.y])
        if(crossesTrack({corners},tracks))fail('rail')
        road(corners)
      })
      if(data===renewals&&(!inside||!inBuilding(...inside,(base+top)/2,.05,.1)))fail('collision')
      // Do this on the intended prism before any carving by reserve().
      for(const ring of rings)for(let k=0;k<ring.length;k+=2) {
        const ax=ring[k]/10,az=ring[k+1]/10,bx=ring[(k+2)%ring.length]/10,bz=ring[(k+3)%ring.length]/10
        const low=clearance?base:base-3
        road([[ax,low,az],[bx,low,bz],[bx,top,bz],[ax,top,az]])
      }
    }
    const batch={face(a,b,c,d,colour,material) {
      if(!current)return
      const points=d?[a,b,c,d]:[a,b,c]
      if(points.some(p=>!p.slice(0,3).every(Number.isFinite)))fail('non-finite')
      road(points)
      tally.faces++
      const {top,base}=current
      if(points.every(p=>Math.abs(p[1]-top)<.01))
        current.cap+=Math.abs((b[0]-a[0])*(c[2]-a[2])-(b[2]-a[2])*(c[0]-a[0]))*.5
      const sample=base+Math.min(2,(top-base)*.5)
      if(material&&points.some(p=>p[1]<sample)&&points.some(p=>p[1]>sample)) {
        current.street++
        tally.streetFaces++
        const name=material.name||'survey'
        tally.materials[name]=(tally.materials[name]??0)+1
      }
    },prop(){},decoration(){},relief(){}}
    for(const record of records) {
      current=null
      // Render through the shipped architecture code, whether or not
      // terrain has been wired to this revision of the additions yet.
      architecture({...tile,models:[],buildings:[record]},batch,materials)
      if(!current)throw Error('Missing footprint')
      if(current.expected<20||current.cap<current.expected*.99)fail('cap')
      if(!current.street)fail('street material')
      if(current.errors.size)tally.failures.push([current.key,current.id,...current.errors])
      tally.buildings++
    }
  }
  delete probe.footprint
  return tally
}

const mode=process.argv[2]
if(mode==='--constraints') {
  console.log(JSON.stringify(JSON.parse(readFileSync(0,'utf8')).map(constraints)))
} else {
  const tally=inspect(mode==='--verify'?JSON.parse(readFileSync(0,'utf8')):renewals)
  console.log(JSON.stringify(tally))
  if(mode!=='--verify'&&(tally.failures.length||!tally.buildings))process.exitCode=1
}
