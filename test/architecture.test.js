import test from 'node:test'
import assert from 'node:assert/strict'
import { architecture, missingFaces, streetWalls } from '../src/architecture.js'
import { supportedSpans } from '../src/storefronts.js'
import { trim } from '../src/facades.js'
import { buildings } from '../src/placement.js'
import { deckEvidence, matchDeck, duplicateDeck } from '../src/deck-match.js'
import { terrain } from '../src/terrain.js'
import { prism, reserve, roadCandidates } from '../src/clearance.js'
import { segmentAt, road, width } from '../src/road.js'

const box=[[0,0,0],[6,0,0],[6,0,5],[0,0,5],[0,9,0],[6,9,0],[6,9,5],[0,9,5]]
const floor=[0,1,2,2,3,0], roof=[4,5,6,6,7,4]
const front=[0,1,5,5,4,0], back=[2,3,7,7,6,2]
const ends=[1,2,6,6,5,1,3,0,4,4,7,3]
const sides=[...front,...back,...ends]

test('repair the actual missing roof and wall faces without changing source indices',()=>{
  assert.deepEqual(missingFaces(box,[...roof,...sides,...floor],0),[])
  const open=[...sides,...floor,4,5,6]
  const snapshot=open.slice()
  const cap=missingFaces(box,open,0)
  assert.deepEqual(open,snapshot)
  assert.deepEqual(new Set(cap),new Set([box[4],box[6],box[7]]))
  const wall=missingFaces(box,[...roof,...back,...ends,...floor],0)
  assert.equal(wall.length,6)
  assert.ok(wall.every(p=>p[2]===0))
  // Quantisation can merge distinct indices into the same point.
  const repeated=[...box,[...box[0]]]
  assert.deepEqual(missingFaces(repeated,[...sides,...roof,8,...floor.slice(1)],0),[])
})

test('courtyards and through-passages have no opposite skin to stitch to',()=>{
  assert.deepEqual(missingFaces(box,sides,0),[])
  assert.deepEqual(missingFaces(box,[...floor,...roof,...ends],0),[])
  const outer=box.map(([x,y,z])=>[x*2-3,y,z*2-2.5])
  const indices=sides.map(i=>i+8)
  for(let i=0;i<4;i++) {
    const j=(i+1)%4
    // Both slabs go around the well. Leave its inside edges open.
    for(const k of [0,4])indices.push(i+k,j+k,j+k+8,j+k+8,i+k+8,i+k)
  }
  assert.deepEqual(missingFaces([...box,...outer],indices,0),[])
})

test('repair a gable and roof meeting only at one corner as separate loops',()=>{
  const indices=[...floor,...front,...back,...ends.slice(0,6),4,7,3,6,7,4]
  const patches=missingFaces(box,indices,0)
  assert.equal(patches.length,6)
  const ids=p=>p.map(v=>box.indexOf(v)).sort().join(',')
  assert.deepEqual([ids(patches.slice(0,3)),ids(patches.slice(3))].sort(),['0,3,4','4,5,6'])
})

test('a repaired wall still passes through the road and tunnel cutting stage',()=>{
  const q={a:{x:3,y:0,z:-2},b:{x:3,y:0,z:2},tunnel:true,len:4,dx:0,dz:1,width:1,grade:0}
  const faces=[]
  const batch=reserve({face:(a,b,c)=>faces.push([a,b,c])},{roads:[q],tunnelTop:6.05,margin:.28})
  const wall=missingFaces(box,[...roof,...back,...ends,...floor],0)
  for(let i=0;i<wall.length;i+=3)batch.face(...wall.slice(i,i+3))
  assert.ok(faces.length>2)
  for(const tri of faces)assert.equal(prism(tri,q,.27,0,6.04),null)
})

const clearance={margin:.28,bottom:-.38,top:4.15,tunnelTop:6.05}
const wallMaterial={userData:{}}
const materials={stone:Array(4).fill(wallMaterial),business:wallMaterial,church:wallMaterial,
  hall:wallMaterial,quays:wallMaterial,renaissance:wallMaterial,canut:wallMaterial}

test('street-level rays meet the rendered façades at Rue de Savoie and in Vieux Lyon',()=>{
  const sites=[
    [508300006,[1]], // Rue Montcharmont
    [513900012,[-1,1]], // Rue de Pazzi
    [517300155,[-1,1]], // Rue du Bœuf
    [618700022,[-1,1]] // Rue Ferrachat
  ]
  for(const [s,sides] of sites) {
    const {x,y,z}=road(s),q=segmentAt(s)
    const hits=[1,2.4,3.8].map(h=>({h}))
    const along=p=>(p[0]-x)*q.dx+(p[2]-z)*q.dz
    const offset=p=>(p[2]-z)*q.dx-(p[0]-x)*q.dz
    function triangle(a,b,c) {
      const ax=along(a),bx=along(b)-ax,cx=along(c)-ax
      const by=b[1]-a[1],cy=c[1]-a[1],det=bx*cy-cx*by
      if(Math.abs(det)<.00001)return
      for(const row of hits) {
        const height=y+row.h-a[1]
        const u=(-ax*cy-height*cx)/det,v=(height*bx+ax*by)/det
        if(u<0||v<0||u+v>1)continue
        const depth=offset(a)*(1-u-v)+offset(b)*u+offset(c)*v
        const side=Math.sign(depth)
        row[side]=Math.min(row[side]??Infinity,Math.abs(depth))
      }
    }
    architecture(terrain(x,z),{prop(){},face(a,b,c,d){
      triangle(a,b,c)
      if(d)triangle(a,c,d)
    }},materials)
    for(const row of hits)for(const side of sides) {
      assert.ok(row[side]>=width(s)&&row[side]<4.5,
        q.name+' at '+row.h+' m, side '+side+' wall distance '+row[side])
    }
  }
})

test('street cut preserves wall UV, survey ID, overhead return and a tapered road',()=>{
  const q={a:{x:0,y:0,z:0,half:2},b:{x:10,y:1,z:0,half:3},len:10,dx:1,dz:0,grade:.1}
  const material={}
  const faces=[]
  const raw={face(...args){faces.push(args)}}
  const walls=streetWalls(raw,reserve(raw,{...clearance,roads:[q]}),[q])
  const points=[[0,-1,1.9],[10,-1,1.9],[10,10,1.9],[0,10,1.9]]
  walls.face(...points,0xffffff,material,1,1,[0,-1,10,-1,10,10,0,10],[82,0,82,0,82,0,82,0])
  let recessed=0,returns=0
  for(const [a,b,c,d,,mat,,,uv,row] of faces) {
    const tri=d?[a,b,c,d]:[a,b,c]
    assert.equal(prism(tri,q,.27,-.37,4.14),null)
    if(!mat) {
      if(tri.every(([x,y])=>Math.abs(y-.1*x-4.16)<1e-6))returns++
      continue
    }
    if(a[2]<2)continue
    recessed++
    assert.equal(mat,material)
    for(const [i,[x,y,z]] of tri.entries()) {
      assert.ok(Math.abs(z-2.29-.1*x)<1e-6)
      assert.ok(Math.abs(uv[2*i]-x)<1e-6&&Math.abs(uv[2*i+1]-y)<1e-6)
      assert.equal(row[2*i],82)
    }
  }
  assert.ok(recessed>0&&returns>0)
})

test('real recessed walls follow bends without being clipped by the next road segment',()=>{
  // Four open cuts at Part-Dieu and Perrache, plus oblique walls at
  // Rue des Templiers and on two consecutive short links in the east.
  const fixtures=[
    [5998,4,246,495100104,1],
    [-2997,13,2142,701100087,1],[-2997,13,2145,701100087,1],[-2997,13,2148,701100087,1],
    [-2001,26,213,615600065,-1],[7998,6,45,1923600080,1]
  ]
  for(const [key,model,i,s,side] of fixtures) {
    const [,xyz,indices]=buildings({key})[model]
    const points=[]
    for(let j=0;j<xyz.length;j+=3)points.push(xyz.slice(j,j+3).map(v=>v/10))
    const q=segmentAt(s)
    const tri=indices.slice(i,i+3).map(j=>points[j])
    const cut=prism(tri,q,.28,-.38,4.15)
    assert.ok(cut)
    const centre=k=>cut.reduce((sum,p)=>sum+p[k],0)/cut.length
    const along=p=>(p[0]-centre(0))*q.dx+(p[2]-centre(2))*q.dz
    const offset=p=>(p[2]-q.a.z)*q.dx-(p[0]-q.a.x)*q.dz
    let hit=false
    const raw={face(a,b,c,d,colour,material,u,v,uv,row) {
      const polygon=d?[a,b,c,d]:[a,b,c]
      for(const r of roadCandidates(polygon,.26,-.36,6.03)) {
        assert.equal(prism(polygon,r,.26,-.36,r.tunnel?6.03:4.13),null)
      }
      if(!material)return
      const ax=along(a),bx=along(b)-ax,cx=along(c)-ax
      const by=b[1]-a[1],cy=c[1]-a[1],det=bx*cy-cx*by
      if(Math.abs(det)<1e-5)return
      const h=centre(1)-a[1]
      const r=(-ax*cy-h*cx)/det,t=(h*bx+ax*by)/det
      if(r<0||t<0||r+t>1)return
      const depth=offset(a)*(1-r-t)+offset(b)*r+offset(c)*t
      if(side*depth<=0)return
      assert.equal(material,wallMaterial)
      assert.ok(uv.every(Number.isFinite))
      assert.deepEqual(row,[17,0,17,0,17,0])
      hit=true
    }}
    const walls=streetWalls(raw,reserve(raw,clearance))
    walls.model(points,indices,Math.min(...points.map(p=>p[1])))
    walls.face(...tri,null,0xffffff,wallMaterial,1,1,[0,0,1,0,1,1],[17,0,17,0,17,0])
    assert.ok(hit,'missing textured return on '+s+' triangle index '+i)
  }
})

test('a hollow corner is backed only under the roof and over the floor of its block',()=>{
  const q={a:{x:0,y:0,z:0},b:{x:6,y:0,z:0},len:6,dx:1,dz:0,width:1,grade:0}
  const faces=[]
  const raw={face:(...args)=>faces.push(args)}
  const walls=streetWalls(raw,reserve(raw,{...clearance,roads:[q]}),[q])
  // Only one of the two triangular roof panels. Its diagonal meets the kerb
  // at x=6*z/5. No lining should extend past that edge into the opening.
  walls.model(box,[...floor,4,5,6,...sides],0)
  walls.face(box[0],box[1],box[5],box[4],0xffffff,wallMaterial)
  const lining=faces.filter(([a,b,c])=>[a,b,c].every(p=>Math.abs(p[2]-1.33)<1e-5))
  assert.ok(lining.length)
  for(const [a,b,c,d] of lining) {
    const points=d?[a,b,c,d]:[a,b,c]
    assert.ok(points.every(p=>p[0]>=6*p[2]/5-1e-6&&p[0]<=6))
    assert.equal(prism(points,q,.28,-.38,4.15),null)
  }
  faces.length=0
  walls.model(box,[...roof,...sides],0)
  walls.face(box[0],box[1],box[5],box[4],0xffffff,wallMaterial)
  assert.ok(faces.every(([a,b,c])=>[a,b,c].every(p=>p[2]===0)))
})

test('a passage across a block is not lined across its entrance',()=>{
  const q={a:{x:3,y:0,z:-2},b:{x:3,y:0,z:2},len:4,dx:0,dz:1,width:1,grade:0}
  const faces=[]
  const raw={face:(...args)=>faces.push(args)}
  const wall=streetWalls(raw,reserve(raw,{...clearance,roads:[q]}),[q])
  wall.face(box[0],box[1],box[5],box[4],0xffffff)
  assert.ok(faces.length)
  for(const [a,b,c] of faces) {
    assert.equal(prism([a,b,c],q,.27,0,4.14),null)
    assert.ok([a,b,c].every(p=>p[2]===0))
  }
})

test('Gailleton and Galliéni do not draw obsolete bridge shells above the lower lanes',()=>{
  for(const [x,z,ids] of [[-281,1090,[16,17,18]],[-215,1000,[2]]]){
    const tile=terrain(x,z)
    const old=new Set()
    for(const id of ids){
      const [bridge,xyz,indices]=buildings(tile)[id]
      assert.ok(bridge)
      const points=[]
      for(let i=0;i<xyz.length;i+=3){
        const p=xyz.slice(i,i+3).map(v=>v/10)
        old.add(p.join(','))
        points.push(p)
      }
      assert.equal(duplicateDeck(matchDeck(points,indices)),true)
      // Reindex and reverse winding as after a fresh CityGML conversion.
      assert.equal(duplicateDeck(matchDeck(points.reverse(),indices.map(i=>points.length-1-i).reverse())),true)
    }
    let faces=0
    architecture(tile,{prop(){},face(a,b,c,d,color){
      faces++
      if(color===0xb8aa98||color===0x8e8073)
        assert.ok(![a,b,c].some(p=>old.has(p.join(','))),'duplicate deck at '+a)
    }},materials)
    assert.ok(faces>0)
  }
})

test('Only a matching bridge can replace a shell, with no votes from tunnels or other levels',()=>{
  const shell=[[0,10,0],[40,10,0],[40,10,6],[0,10,6]]
  const flat=[0,1,2,2,3,0]
  const deck={id:1,a:{x:0,y:10,z:3},b:{x:40,y:10,z:3},dx:1,dz:0,len:40,grade:0,width:3,bridge:true}
  const matches=(roads,p=shell,idx=flat)=>duplicateDeck(deckEvidence(p,idx,roads))
  assert.ok(matches([deck]))
  assert.ok(!matches([{...deck,bridge:false}]))
  assert.ok(!matches([{...deck,tunnel:true}]))
  assert.ok(!matches([{...deck,a:{...deck.a,y:16},b:{...deck.b,y:16}}]))
  // Several coincident short bridges do not add up to a longer one.
  const spur={...deck,b:{...deck.b,x:11},len:11}
  assert.ok(!matches([spur,spur,spur,spur]))
  // Real parapets and piers must not be discarded with a flat slab.
  assert.ok(!matches([deck],[...shell,[0,14,0],[40,14,0]],[...flat,0,1,5,0,5,4]))
  const crossing={...deck,id:2,a:{x:20,y:7,z:-4},b:{x:20,y:7,z:10},dx:0,dz:1,len:14,bridge:false}
  assert.ok(!matches([crossing]))
  assert.ok(!matches([crossing,spur]))
  const high={...deck,a:{...deck.a,y:12},b:{...deck.b,y:12}}
  assert.ok(!matches([high]))
  assert.ok(matches([high,crossing]))
})

test('Farges model 58 receives its missing roof triangle in the rendered batch',()=>{
  const tile=terrain(-925,30)
  const [,xyz]=buildings(tile)[58]
  const vertices=[9,11,50].map(i=>xyz.slice(3*i,3*i+3).map(v=>v/10).join(',')).sort().join('/')
  let matches=0
  architecture(tile,{prop(){},face(a,b,c,d,colour,material){
    if(!d&&!material&&[a,b,c].sort().join('/')===vertices)matches++
  }},materials)
  assert.equal(matches,1)
})

test('a gap between sample heights interrupts storefronts and cornices',()=>{
  const triangles=[]
  function rect(x,y,r,t) {
    const a=[x,y,0],b=[r,y,0],c=[r,t,0],d=[x,t,0]
    triangles.push([a,b,c],[a,c,d])
  }
  rect(0,0,4,10)
  rect(6,0,10,10)
  rect(4,0,6,1)
  rect(4,2,6,9)
  rect(4,9.3,6,10)
  const wall={left:0,right:10,dx:1,dz:0,base:0,top:10,triangles,
    frontage:{q:{y:0},side:1,x:10000,z:10000}}
  assert.deepEqual(supportedSpans(wall,.55,3.15,2.35),[[0,4],[6,10]])
  const props=[]
  const draw=()=>trim({prop:(...args)=>props.push(args)},wall,0,false,{userData:{}})
  draw()
  assert.equal(props.length,0)
  rect(4,9,6,9.3)
  draw()
  assert.equal(props.length,1)
  assert.equal(props[0][1],9.69)
})
