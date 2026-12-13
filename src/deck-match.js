import { nearbySegments } from './road.js'

// CityGML bridge records can be simple skins spanning several road levels.
// Carving the skin at each lane leaves unsupported strips. Match the whole
// shell by *area*, including the ends of the same approach beyond a bridge
// tag. A street passing below, a bore or a few coincident vertices cannot
// by themselves replace a deck.
export function deckEvidence(points, indices, roads, clearance=4.15) {
  const axes=new Set(roads.filter(q=>q.bridge&&!q.tunnel).map(q=>q.id))
  const candidates=roads.filter(q=>!q.tunnel)
  // Bound work for long bridges cutting across several neighbourhoods.
  const cells=new Map()
  for(const q of candidates) {
    const radius=Math.max(q.width,q.a.half??0,q.b.half??0)+3
    const l=Math.floor((Math.min(q.a.x,q.b.x)-radius)/24),r=Math.floor((Math.max(q.a.x,q.b.x)+radius)/24)
    const n=Math.floor((Math.min(q.a.z,q.b.z)-radius)/24),s=Math.floor((Math.max(q.a.z,q.b.z)+radius)/24)
    for(let i=l;i<=r;i++)for(let j=n;j<=s;j++){
      const key=i*10000+j
      if(!cells.has(key))cells.set(key,[])
      cells.get(key).push(q)
    }
  }
  let area=0, skin=0, flat=0, supported=0, span=0, asphalt=0, conflict=0, coveredConflict=0, flush=0
  function probe(x,y,z,weight) {
    let deck=false, approach=false, lane=false, lower=0, upper=Infinity, same=false
    for(const q of cells.get(Math.floor(x/24)*10000+Math.floor(z/24))??[]) {
      const px=x-q.a.x,pz=z-q.a.z
      const d=px*q.dx+pz*q.dz
      if(d<-.1||d>q.len+.1)continue
      const width=(q.a.half??q.width)*(1-d/q.len)+(q.b.half??q.width)*d/q.len
      const edge=Math.abs(px*q.dz-pz*q.dx)-width
      if(edge>2.65)continue
      const h=y-q.a.y-q.grade*d
      if(edge<=0&&h>1.8&&h<clearance)lower=Math.max(lower,h)
      // The survey may describe the underside of a slab. Allow for deck
      // depth plus alignment residual, but never a separate storey above.
      if(h< -2.8||h>1.05||!axes.has(q.id))continue
      upper=Math.min(upper,h)
      approach=true
      if(q.bridge)deck=true
      if(edge<=0)lane=true
      if(edge<=0&&q.bridge&&Math.abs(h)<1)same=true
    }
    if(approach)supported+=weight
    if(deck)span+=weight
    if(lane)asphalt+=weight
    if(same)flush+=weight
    if(lower)conflict+=weight
    if(lower&&lower-upper>=clearance-.35)coveredConflict+=weight
  }
  for(let i=0;i<indices.length;i+=3){
    const a=points[indices[i]],b=points[indices[i+1]],c=points[indices[i+2]]
    const x=b[0]-a[0],y=b[1]-a[1],z=b[2]-a[2]
    const u=c[0]-a[0],v=c[1]-a[1],w=c[2]-a[2]
    const face=Math.abs(x*w-z*u)/2
    const walls=Math.hypot(y*w-z*v,x*v-y*u)/2
    const surface=Math.hypot(walls,face)
    skin+=surface
    if(face<.002)continue
    area+=face
    if(walls>.3*face)continue
    flat+=surface
    // Equal-area triangular quadrature. Each point votes once even when
    // several overlapping lanes in the same interchange cover it.
    const n=Math.min(20,Math.max(2,Math.ceil(Math.sqrt(face/2))))
    const weight=face/(n*n)
    for(let j=0;j<n;j++)for(let k=0;k<n-j;k++) {
      for(let f=1;f<=(j+k===n-1?1:2);f++) {
        const s=(j+f/3)/n,t=(k+f/3)/n
        probe(a[0]+x*s+u*t,a[1]+y*s+v*t,a[2]+z*s+w*t,weight)
      }
    }
  }
  const ratio=a=>area?a/area:0
  return {area,flat:skin?flat/skin:0,support:ratio(supported),span:ratio(span),asphalt:ratio(asphalt),
    conflict:ratio(conflict),joint:ratio(coveredConflict),flush:ratio(flush)}
}

export function matchDeck(points,indices,clearance=4.15) {
  let left=Infinity,right=-Infinity,north=Infinity,south=-Infinity
  for(const [x,,z] of points){
    left=Math.min(left,x);right=Math.max(right,x)
    north=Math.min(north,z);south=Math.max(south,z)
  }
  if(!(left<right&&north<south))return
  const roads=nearbySegments((left+right)/2,(north+south)/2,Math.hypot(right-left,south-north)/2+15)
  if(!roads.some(q=>q.bridge&&!q.tunnel))return
  return deckEvidence(points,indices,roads,clearance)
}

export function duplicateDeck(e) {
  // Retain elaborate bridges (piers, parapets, arches), as well as decks
  // with no convincing vertical match. For partial overlaps require a
  // measurable obstruction on the lower level, covered by another deck.
  if(!e||e.area<10||e.flat<.96)return false
  if(e.flush>.98)return true
  return e.support>=2/3 && e.span>=.20 && e.asphalt>=.35 &&
    e.joint>=.025 && e.joint>=.5*e.conflict
}
