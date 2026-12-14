import test from 'node:test'
import assert from 'node:assert/strict'
import { RepeatWrapping, NoColorSpace } from 'three'
import { stationKit, glass } from '../src/railway-stations-kit.js'
import { perrache } from '../src/railway-stations-perrache.js'
import { beraudier } from '../src/railway-stations-part-dieu.js'
import { saintPaul } from '../src/railway-stations-saint-paul.js'
import { drawLugdunum } from '../src/lugdunum.js'
import { litPane } from '../src/window-light.js'

// Inspect the draw commands for both maps without a browser or a GPU.
function canvas(){
  const rects=[],angles=[]
  const ctx={
    rects,angles,getContext(){return this},
    createLinearGradient(){return {addColorStop(){}}},
    beginPath(){},closePath(){},moveTo(){},lineTo(){},fill(){},stroke(){},
    save(){},restore(){},translate(){},
    arc(...args){this.arch=args},
    clip(){this.clipped=this.arch},
    rotate(a){angles.push(a)},
    fillRect(...rect){rects.push([this.fillStyle,...rect])}
  }
  return ctx
}

test('Station emission reproduces the arch clip, radial bars, mullions and skylight ribs',async()=>{
  const doc=globalThis.document
  try{
    globalThis.document={createElement:canvas}
    // Other geometry tests may already have populated the headless texture
    // cache. Exercise a fresh module so the drawing commands really run.
    const {stationKit: canvasKit}=await import('../src/railway-stations-kit.js?canvas-test')
    for(const kind of ['arcade','panes','roof']){
      let material
      const kit=canvasKit({face(a,b,c,d,ink,mat){material=mat}},false,0,0,0)
      kit.wall(0,0,3,0).panel(0,3,1,6,0,glass,kind)
      const shader={uniforms:{},fragmentShader:'#include <emissivemap_fragment>'}
      material.onBeforeCompile(shader)
      const mask=shader.uniforms.roomMask.value
      assert.match(shader.fragmentShader,/texture2D\(roomMask,vMapUv\)/)
      assert.equal(material.userData.glazing,'hall')
      assert.equal(mask.colorSpace,NoColorSpace)
      for(const map of [mask,material.map]){
        assert.ok(map.isCanvasTexture)
        assert.equal(map.wrapS,RepeatWrapping)
        assert.equal(map.wrapT,RepeatWrapping)
        assert.equal(map.image.width,256)
        assert.equal(map.image.height,256)
      }
      const {rects,angles,clipped}=mask.image
      assert.deepEqual(rects[0],['#000',0,0,256,256])
      assert.deepEqual(rects[1],['#fff',1,1,254,254])
      assert.ok(rects.slice(2).every(([ink])=>ink==='#000'))
      const bars=material.map.image.rects.filter(([ink])=>ink===(kind==='arcade'?'#d1b894':'#303e44'))
      assert.equal(bars.length,kind==='arcade'?12:kind==='roof'?12:6)
      assert.equal(rects.length,bars.length+2)
      for(const [i,[,x,y,w,h]] of bars.entries()){
        const [,X,Y,W,H]=rects[i+2]
        assert.ok(X<=x&&Y<=y&&X+W>=x+w&&Y+H>=y+h)
      }
      if(kind==='arcade'){
        assert.deepEqual(clipped,[128,110,81,Math.PI,2*Math.PI])
        assert.equal(angles.length,5)
        assert.deepEqual(angles,material.map.image.angles)
      }else assert.equal(clipped,undefined)
    }
  }finally{
    if(doc===undefined)delete globalThis.document
    else globalThis.document=doc
  }
})

test('Stations share glass materials across bays and keep solid masonry, signs and clocks dark',()=>{
  for(const station of [perrache,beraudier,saintPaul]){
    const mapped=new Set(),panes=[]
    station(stationKit({prop(){},face(a,b,c,d,ink,mat){
      if(mat.userData.glazing){
        if(mat.map){
          assert.equal(ink,0xffffff)
          assert.equal(mat.alphaTest,0)
          mapped.add(mat)
        }else panes.push({a,b,c,d,ink,mat})
      }else if(mat.map)assert.ok(mat.alphaTest>0)
    }},false,-525,-922,42.1))
    assert.equal(mapped.size,station===perrache?3:2)
    const n=station===perrache?2:8
    assert.equal(panes.length,station===perrache?64:station===saintPaul?24:0)
    for(let i=0;i<panes.length;i+=n){
      const {mat,a}=panes[i]
      if(station===saintPaul)assert.equal(mat,litPane(a,'hall'))
      for(const f of panes.slice(i,i+n)){
        assert.equal(f.ink,station===perrache?glass:0x354858)
        assert.equal(f.mat,mat)
      }
    }
  }
})

test('Lugdunum illuminates light cannons, roof slots and doors separately from their surrounds',()=>{
  const fans=new Map(),doors=[]
  let roof=0,reflections=0
  drawLugdunum({key:-5002},{face(a,b,c,d,ink,mat){
    if(!mat?.userData.glazing)return
    assert.equal(mat.userData.glazing,'hall')
    if(!d){
      assert.equal(ink,0x354f60)
      assert.equal(mat,litPane(c,'hall'))
      fans.set(c,(fans.get(c)||0)+1)
    }else if(ink===0x354f60)roof++
    else if(ink===0x526d7c)reflections++
    else{
      assert.ok(ink===0x405768||ink===0x506874)
      assert.ok(a[1]>=284.9||c[1]<=284.82)
      doors.push(mat)
    }
  }})
  assert.deepEqual([...fans.values()],[20,20])
  assert.equal(doors.length,16)
  for(let i=0;i<16;i+=2)assert.equal(doors[i],doors[i+1])
  assert.equal(roof,3)
  assert.equal(reflections,2)
})
