import test from 'node:test'
import assert from 'node:assert/strict'
import { drawSquares, squareContact, squareOccupied } from '../src/squares.js'
import survey from '../src/map/squares.js'
import { terrain, landHeight, inWater } from '../src/terrain.js'
import { volume, obstructs, prism, roadCandidates } from '../src/clearance.js'
import { sunk } from '../src/ground.js'
import { hitEnclosures, blockedByFence } from '../src/enclosures.js'
import { placement, fixtures, inBuilding } from '../src/placement.js'

for(const name of ['bartholdi','jacobins','bellecour']) {
  const model=survey[name]
  const [x,,z]=model.center
  test(name+' — raw faces and edges clear the streets before reserve()',()=>{
    let sculpture=0,pools=0,nozzles=0,faces=0
    const site=terrain(x,z)
    drawSquares(site,{
      face(a,b,c,d,colour,material,u,v,uv,photoUV) {
        const points=d?[a,b,c,d]:[a,b,c]
        assert.ok(Number.isInteger(colour)&&colour>=0&&colour<=0xffffff)
        assert.ok(points.every(p=>p.length===3&&p.every(Number.isFinite)))
        if(photoUV)assert.equal(photoUV.length,2*points.length)
        if(faces++<model.faces&&material?.userData.wall)sculpture++
        if(material&&!material.userData.wall&&!material.transparent&&
          colour!==0xbab5ac)pools++
        for(const q of roadCandidates(points,.28,-.38,6.05))
          assert.ok(!prism(points,q,.28,-.38,q.tunnel?6.05:4.15),q.name)
      },
      prop(a,b,c,w,h,d,colour,yaw,shape) {
        assert.equal(obstructs(volume(a,b,c,w,h,d,yaw),.28,-.38,4.15),false)
        if(shape==='drum'&&w>.3)nozzles++
      }
    })
    assert.equal(sculpture+pools,model.faces)
    assert.equal(pools>0,name!=='bellecour')
    assert.equal(nozzles,name==='bartholdi'?15:0)
    drawSquares({key:site.key+1000},{face:assert.fail,prop:assert.fail})
  })

  test(name+' — firm contact at the plinth from every approach and no ghost wall upstairs',()=>{
    const y=landHeight(x,z)
    assert.ok(squareOccupied(x,z))
    for(let i=0;i<24;i++) {
      const t=i*Math.PI/12
      const car={x,y,z,yaw:t+.37}
      assert.equal(squareContact({...car,y:y+15}),undefined)
      let hit
      // Start on the open paving, inside the ring of café tables at 14 m.
      for(let d=name==='bartholdi'?12:16;d>=0&&!hit;d-=.25) {
        car.x=x+d*Math.cos(t)
        car.z=z+d*Math.sin(t)
        hit=squareContact(car)
      }
      assert.ok(hit&&hit.depth>0&&hit.depth<.26)
      assert.ok(Math.abs(Math.hypot(hit.nx,hit.nz)-1)<1e-6)
      car.x+=hit.nx*(hit.depth+.001)
      car.z+=hit.nz*(hit.depth+.001)
      assert.equal(squareContact(car),undefined)
    }
    const car={x,y,z,yaw:.7}
    let struck=false
    hitEnclosures(car,()=>{struck=true})
    assert.ok(struck)
    assert.ok(Math.hypot(car.x-x,car.z-z)>2)
  })
}

test('Jacobins pond does not trigger a river respawn',()=>{
  const [x,,z]=survey.jacobins.center
  assert.ok(inWater(x,z))
  for(let i=-13;i<=13;i++)for(let j=-13;j<=13;j++)
    assert.equal(sunk(x+i,z+j),false)
})

test('No duplicated municipal drinking fountain inside Bartholdi',()=>{
  const [x,,z]=survey.bartholdi.center
  const tile=terrain(x,z)
  const {place}=placement(tile)
  for(const p of tile.points)if(p[0]==='drinking_water'&&squareOccupied(p[1]/10,p[2]/10)) {
    assert.equal(place(p),undefined)
  }
})

test('Terreaux café islands avoid furniture, buildings, fences and lanes',()=>{
  const [x,,z]=survey.bartholdi.center
  const nearby=[...fixtures(terrain(x,z)),...fixtures(terrain(x+100,z))]
  let shades=0
  drawSquares(terrain(x,z),{face(){},prop(x,y,z,w,h,d,colour,yaw) {
    if(h!==3.22)return
    shades++
    assert.ok(squareOccupied(x,z))
    assert.ok(squareContact({x,y:y-1.6,z,yaw}))
    assert.equal(squareContact({x,y:y+4,z,yaw}),undefined)
    assert.equal(blockedByFence(x,z,y-1.6,yaw,5.7,5.7,3.2),false)
    assert.equal(inBuilding(x,z,y-1.6,4.1,3.2),false)
    assert.equal(nearby.some(f=>Math.hypot(f.x-x,f.z-z)<4.1),false)
  }})
  assert.equal(shades,18)
})
