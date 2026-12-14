import test from 'node:test'
import assert from 'node:assert/strict'
import { walk } from '../src/map/fourviere.js'
import { terrain } from '../src/terrain.js'
import { fixtures } from '../src/placement.js'
import { pathProfiles } from '../src/path-profiles.js'
import { drawTree } from '../src/tree-model.js'
import { fitTree, fitBough, treeDeck } from '../src/tree-clearance.js'
import { canopy } from '../src/foliage.js'
import { treeProfile } from '../src/tree.js'
import { network } from '../src/road.js'

test('Boughs stay clear of sloped decks, including a branch whose tip grows through to the other side',()=>{
  const section=(x,y)=>({x,y,z:0,left:-2,right:3,nx:0,nz:1})
  const d=treeDeck(section(0,200),section(10,202),.5,2.7)
  const fit=(x,y,dz)=>fitBough([d],x,y,-3,0,.8,dz,1,1,.08)
  const moved=fit(5,201,.6)
  assert.ok(moved && moved.dz<.3 && moved.scale>=.75)
  assert.equal(fit(5,201,7),null)
  for(const [x,y] of [[5,195],[5,205],[12,201],[-2,201]]){
    assert.deepEqual(fit(x,y,7),{dx:0,dz:7,rise:.8,scale:1,vertical:1})
  }
})

test('A tree in a narrow median keeps a crown within the two traffic clearances',()=>{
  function side(left,right) {
    const node=x=>({x,y:180,z:0,left,right,nx:0,nz:1})
    return treeDeck(node(-8),node(8),.27,4.25)
  }
  const tree={x:0,y:180,z:0,point:['tree',40446,42034,5,4],
    crownClearance:[side(-8,-.4),side(.64,8)]}
  let count=0
  drawTree(tree,'tree',()=>{},(x,y,z,w,h,d)=>{
    const r=.71*Math.max(w,d)
    if(y-h*.54<=184.25)assert.ok(z-r>-.4&&z+r<.64)
    count++
  })
  assert.ok(count>=3)
})

test('Surface trees cannot take root in a carriageway or a measured footbridge',()=>{
  const q=network.find(r=>r.segments[0]?.name==='Montée des Génovefains').segments[0]
  const x=(q.a.x+q.b.x)/2,z=(q.a.z+q.b.z)/2,y=(q.a.y+q.b.y)/2
  assert.ok(!fitTree({x,y,z,point:['tree',x*10,z*10,8,4]},terrain(x,z)))
  const t=terrain(0,500)
  const [, , ,line,levels]=pathProfiles(t).find(([kind,,bridge])=>kind==='footway'&&bridge)
  const a=(line[0]+line[2])/20,b=(line[1]+line[3])/20,h=(levels[0]+levels[1])/20
  const point=['wood',a*10,b*10,11,8]
  assert.ok(!fitTree({x:a,y:h,z:b,point},t))
  const lower={x:a,y:h-9,z:b,point}
  assert.ok(fitTree(lower,t))
  assert.ok(treeProfile(lower.point).h<8.5)
  assert.equal(point[3],11)
})

test('Quatre-Vents keeps the grove without any foliage vertices in the deck, lookout or walkway',()=>{
  const [x0,z0]=walk.origin,[dx,dz]=walk.axis
  const tile=terrain(x0,z0)
  const trees=fixtures(tile).filter(a=>a.kind==='wood'||a.kind==='tree')
  assert.ok(trees.length>190)
  const pad=canopy().geometry.attributes.position
  // Independent projection of the actual instance vertices into the
  // asymmetric measured deck. Replay the source profiles as a control.
  function inside(x,y,z){
    const u=(x-x0)*dx+(z-z0)*dz,v=(z-z0)*dx-(x-x0)*dz
    if(Math.abs(v)>6||u<walk.deck[0][0]||u>walk.deck.at(-1)[0])return false
    const j=walk.deck.findIndex(p=>p[0]>=u)
    if(j<1)return false
    const a=walk.deck[j-1],b=walk.deck[j]
    const value=i=>a[i]+(b[i]-a[i])*(u-a[0])/(b[0]-a[0])
    return v>=value(1)&&v<=value(2)&&y>=value(3)-.46&&y<value(3)+2.6
  }
  function inspect(anchor) {
    let hits=0,tufts=0
    function wood(x,y,z,w,h,d,ink,angle,shape,pitch,roll=0){
      for(let j=0;j<=16;j++){
        const s=(j/16-.5)*h
        const reach=-s*Math.sin(roll)
        if(inside(x+reach*Math.cos(angle),y+s*Math.cos(roll),z+reach*Math.sin(angle)))hits++
      }
    }
    function leaf(x,y,z,w,h,d,ink,angle){
      tufts++
      const c=Math.cos(angle),s=Math.sin(angle)
      for(let i=0;i<pad.count;i++){
        const a=pad.getX(i)*w,b=pad.getZ(i)*d
        if(inside(x+c*a-s*b,y+pad.getY(i)*h,z+s*a+c*b))hits++
      }
    }
    drawTree(anchor,anchor.kind,wood,leaf)
    return {hits,tufts}
  }
  let before=0,after=0,old=0,current=0
  for(const a of trees) {
    if(Math.hypot(a.x-x0,a.z-z0)>80)continue
    const point=tile.points.find(([kind,x,z])=>kind+':'+x+','+z===a.id)
    const control=inspect({...a,point,crownClearance:null})
    const result=inspect(a)
    before+=control.hits
    after+=result.hits
    old+=control.tufts
    current+=result.tufts
  }
  assert.ok(before>100)
  assert.equal(after,0)
  assert.ok(current>old*.95)
})
