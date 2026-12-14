import test from 'node:test'
import assert from 'node:assert/strict'
import { balconyRelief } from '../src/facade-balconies.js'

const slab={x:7,y:8,w:9,d:.67,k:0}
const bay={x:6,y:8.7,w:1.55,h:2.1}
function render(list,rows=[[bay]],support=true,accept=true){
  const boxes=[]
  const covered=balconyRelief(list,rows,true,0xd5c8ae,0x293039,()=>support,
    (...args)=>{if(accept)boxes.push(args);return accept})
  return {boxes,covered}
}

test('no supported deck means no posts or suppression of a window balcony',()=>{
  const conflict={...bay,y:5.7,h:2.85}
  for(const instance of [render([]),render([slab],[[conflict]]),
    render([slab],[],false),render([slab],[],true,false)]){
    assert.equal(instance.boxes.length,0)
    assert.equal(instance.covered(bay),false)
  }
})

test('filant suppresses individual balconies only behind its own rail',()=>{
  const {boxes,covered}=render([slab])
  assert.equal(covered(bay),true)
  assert.equal(covered({...bay,y:5}),false)
  assert.equal(covered({...bay,x:13}),false)
  const [x,y,z,w,h,d]=boxes[0]
  assert.equal(x,slab.x)
  assert.equal(y+h/2,slab.y)
  assert.equal(w,slab.w)
  assert.ok(z-d/2<0 && Math.abs(z+d/2-slab.d)<.001)
  assert.equal(boxes.filter(b=>b[7]===false).length,2)
  assert.ok(boxes.length<=43)
})

test('a canopy has no rail, deep repeating loggias have a solid front',()=>{
  const awning=render([{...slab,k:1}])
  assert.equal(awning.covered(bay),false)
  assert.ok(awning.boxes.every(([,y,,,_h])=>y+_h/2<=slab.y))
  const solid=render([{...slab,k:2}])
  assert.ok(solid.boxes.some(([x,y,,w,h])=>x===slab.x&&y>slab.y&&w>8&&h>.65))
  const tower=render(Array.from({length:16},(_,i)=>({...slab,w:20,x:12,y:3*i+3})),[])
  assert.ok(tower.boxes.length<=260)
})
