import { walk } from './map/fourviere.js'
import { quatreVentsPath } from './fourviere.js'
import { frame } from './surface.js'
import { nearbySegments } from './road.js'
import { terrain, walkHeight } from './terrain.js'
import { pathProfiles } from './path-profiles.js'
import { size } from './lyon.js'
import { treeDimensions } from './tree.js'

// A finite, sloping swept cross-section. Outward unit normals let us test
// a vertical trunk, a branch and an entire pad of leaves against the same
// volume. Keep the end cuts: a path on the far side of a bend is not an
// infinite strip. Negative distances are inside the reserved space.
export function treeDeck(a,b,depth,head) {
  const dx=b.x-a.x,dz=b.z-a.z
  const grade=(b.y-a.y)/(dx*dx+dz*dz)
  const planes=[]
  function plane(i,j,k,x,y,z) {
    const r=Math.hypot(i,k),n=Math.hypot(r,j)
    if(n>1e-6)planes.push({x:i/n,y:j/n,z:k/n,d:(i*x+j*y+k*z)/n,r:r/n})
  }
  const end=(p,w)=>[p.x+p.nx*w,p.z+p.nz*w]
  const corners=[end(a,a.left),end(b,b.left),end(b,b.right),end(a,a.right)]
  let lowX=Infinity,lowZ=Infinity,highX=-Infinity,highZ=-Infinity
  for(let i=0;i<4;i++){
    const [x,z]=corners[i],[u,v]=corners[(i+1)%4]
    lowX=Math.min(lowX,x); lowZ=Math.min(lowZ,z)
    highX=Math.max(highX,x); highZ=Math.max(highZ,z)
    plane(v-z,0,x-u,x,0,z)
  }
  // Use the extremal height residuals to include mitred ends on grades.
  const offset=p=>(dx*p.nx+dz*p.nz)*grade
  const heights=[a.left*offset(a),a.right*offset(a),b.left*offset(b),b.right*offset(b)]
  plane(-dx*grade,1,-dz*grade,a.x,a.y+head-Math.min(...heights),a.z)
  const bottom=a.y-depth-Math.max(...heights)
  plane(dx*grade,-1,dz*grade,a.x,bottom,a.z)
  return {planes,lowX,lowZ,highX,highZ,low:Math.min(a.y,b.y)-depth,high:Math.max(a.y,b.y)+head}
}

const cells=new WeakMap(),walks=new WeakMap()
function street(q,roads) {
  if(roads.has(q))return roads.get(q)
  const f=frame(q)
  const end=(p,nx,nz,w,i)=>({x:p.x,y:p.y,z:p.z,nx,nz,
    left:-w-(q.bridge?f.walk[0][i]:0),right:w+(q.bridge?f.walk[1][i]:0)})
  const deck=treeDeck(end(q.a,f.nax,f.naz,f.wa,0),end(q.b,f.nbx,f.nbz,f.wb,1),
    q.bridge?1.26:.27,4.25)
  roads.set(q,deck)
  return deck
}

// Measured asymmetric edges include the lookout and both access ramps.
const lookout=[]
{
  const [x,z]=walk.origin,[dx,dz]=walk.axis
  const point=([u,left,right,y])=>({x:x+u*dx,z:z+u*dz,y,nx:-dz,nz:dx,left,right})
  const line=walk.deck.map(point)
  for(let i=1;i<line.length;i++)lookout.push(treeDeck(line[i-1],line[i],.5,2.7))
  // The steel truss occupies a narrower strip below the boarded span.
  const [,left,,right,,bottom]=walk.pier
  const brace=u=>point([u,left,right,bottom])
  const a=walk.deck.find(p=>p[0]>=-35),b=walk.deck.findLast(p=>p[0]<=38)
  lookout.push(treeDeck(brace(a[0]),brace(b[0]),0,Math.max(a[3],b[3])-bottom))
}

function crossings(tile) {
  if(walks.has(tile))return walks.get(tile)
  const decks=[]
  for(const [kind,w,bridge,line,levels,slab] of pathProfiles(tile)){
    if(!bridge||quatreVentsPath(bridge,kind,line))continue
    const rail=kind==='rail'||kind==='tram'
    const half=(w/10||(rail?2.75:kind==='cycleway'?2.7:kind==='pedestrian'?4:kind==='steps'?2.45:1.75))/2
    // At a bend the cross-sections use the same mitres as paths.js.
    const nodes=[]
    for(let i=0;i<line.length;i+=2){
      const x=line[i]/10,z=line[i+1]/10
      const y=(levels?levels[i/2]/10:walkHeight(x,z))+.045
      const a=nodes.at(-1),b={x,y,z,left:-half,right:half}
      if(a){
        const len=Math.hypot(x-a.x,z-a.z)
        if(len<.05)continue
        const nx=(a.z-z)/len,nz=(x-a.x)/len
        const join=Math.max(1.04,1+(a.nx??nx)*nx+(a.nz??nz)*nz)
        a.nx=((a.nx??nx)+nx)/join
        a.nz=((a.nz??nz)+nz)/join
        b.nx=nx
        b.nz=nz
        const n=Math.ceil(len/(rail?4:5.5))
        for(let j=1;j<n;j++)nodes.push({...b,x:a.x+(x-a.x)*j/n,y:a.y+(y-a.y)*j/n,z:a.z+(z-a.z)*j/n})
        if(slab?.length===4){
          const [,sx,sz,width]=slab
          const edge=p=>({...p,nx:sx,nz:sz,left:-half-.2,right:width})
          const u=edge(a),v=edge(b)
          decks.push(nx*sx+nz*sz>0?treeDeck(u,v,.56,4.8):treeDeck(v,u,.56,4.8))
        }
      }
      nodes.push(b)
    }
    for(let i=1;i<nodes.length;i++)decks.push(treeDeck(nodes[i-1],nodes[i],.55,rail?4.8:2.7))
  }
  walks.set(tile,decks)
  return decks
}

// A way belongs to one source tile but can extend across its boundary.
// Placement already loads these neighbours for the platform survey. Keep
// the cache on the streamed tile, not permanently on the road graph.
function neighbourhood(tile) {
  if(cells.has(tile))return cells.get(tile)
  const decks=[]
  const {x0,z0}=tile
  for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++){
    const other=terrain(x0+i*size,z0+j*size)
    if(other)for(const d of crossings(other)){
      if(d.highX>x0-28&&d.lowX<x0+size+28&&d.highZ>z0-28&&d.lowZ<z0+size+28)decks.push(d)
    }
  }
  const cell={decks,roads:new Map()}
  cells.set(tile,cell)
  return cell
}

function distance(p,x,y,z) {
  return x*p.x+y*p.y+z*p.z-p.d
}

function outside(deck,x,y,z,r,low,high) {
  if(x+r<deck.lowX||x-r>deck.highX||z+r<deck.lowZ||z-r>deck.highZ||
     y+high<deck.low||y+low>deck.high)return true
  for(const p of deck.planes){
    if(distance(p,x,y,z)+p.y*(p.y<0?high:low)>p.r*r)return true
  }
  return false
}

// Low clumps have no trunks to relocate. Author the entire footprint
// clear of the same decks that will shape the neighbouring tree crowns.
export function clearOfDecks(tile,x,y,z,r,h) {
  const {decks,roads}=neighbourhood(tile)
  const clear=deck=>outside(deck,x,y,z,r+.1,-.28*h,h+.1)
  for(const q of nearbySegments(x,z,r+15))if(!q.tunnel&&!clear(street(q,roads)))return false
  for(const deck of decks)if(!clear(deck))return false
  if(Math.abs(x-walk.origin[0])<80+r&&Math.abs(z-walk.origin[1])<40+r)
    for(const deck of lookout)if(!clear(deck))return false
  return true
}

// Run once per prospective anchor, before adding it to the shared plan.
// Only retain references to nearby decks, not a second set of tree meshes.
export function fitTree(anchor,tile) {
  const {x,y,z,point}=anchor
  const {h,diameter,thick}=treeDimensions(point)
  const radius=thick*.8+.09,reach=diameter+.15
  let limit=h,near
  function consider(deck) {
    if(outside(deck,x,y,z,reach,Math.min(-.62,.2*h-.44*diameter),h+.4*diameter))return
    if(!outside(deck,x,y,z,radius,-.62,h)){
      // Trees growing under a high footbridge can keep their roots.
      // A trunk actually planted in its surface cannot.
      const underside=deck.planes.at(-1)
      const room=(distance(underside,x,y,z)-radius*underside.r)/-underside.y
      limit=Math.min(limit,room-.12)
    }
    ;(near??=[]).push(deck)
  }
  const {decks,roads}=neighbourhood(tile)
  for(const q of nearbySegments(x,z,reach+15))if(!q.tunnel)consider(street(q,roads))
  for(const deck of decks)consider(deck)
  if(Math.abs(x-walk.origin[0])<80+reach&&Math.abs(z-walk.origin[1])<40+reach)
    for(const deck of lookout)consider(deck)
  if(limit<Math.max(2.4,h*.45))return false
  if(limit<h){
    anchor.point=point.slice()
    anchor.point[3]=limit
    anchor.point[4]=diameter*limit/h
  }
  if(near)anchor.crownClearance=near
  return true
}

// Bounds of the instanced pad in foliage.js, including corner vertices.
// Seek one separating face for the whole bough *and* its leaves. Prefer
// translating the tuft a little to discarding it. A branch crossing the
// deck may not reappear above it even if its tip is already in free air.
export function fitBough(decks,x,y,z,dx,rise,dz,radius,height,girth) {
  // Trees in a narrow median have little lateral room on either side.
  // Keep the leader and shorten its boughs before dropping a whole pad.
  retry: for(const scale of [1,.75,.44,.22]){
    const shape=scale<.5?scale:1
    let u=dx*shape,v=rise,w=dz*shape
    const vertical=scale<.3?.62:scale
    const r=radius*.71*scale+.07,h=height*.54*vertical+.07
    for(let pass=0;pass<3;pass++){
      let moved=false
      for(const deck of decks){
        let push=Infinity,normal
        for(const p of deck.planes){
          const root=distance(p,x,y,z)
          if(root<girth)continue
          const gap=p.r*r+Math.abs(p.y)*h-root-p.x*u-p.y*v-p.z*w
          if(gap<push){push=gap;normal=p}
          if(gap<=0)break
        }
        if(push<=0)continue
        if(push>radius*.58)continue retry
        u+=normal.x*(push+.01)
        v+=normal.y*(push+.01)
        w+=normal.z*(push+.01)
        moved=true
      }
      if(!moved)return {dx:u,dz:w,rise:v,scale,vertical}
      if(v<.06||Math.hypot(u-dx*shape,v-rise,w-dz*shape)>radius*.58)break
    }
  }
  return null
}
