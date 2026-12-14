// Exercise all the actual meshes, including the HTTP fallback geometry.
// node scripts/landmark-lights.mjs
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { inflateSync } from 'node:zlib'
import { drawLandmark,drawFarLandmark } from '../src/landmark.js'
import { carved } from '../src/landmark-trim.js'
import { litPane } from '../src/window-light.js'
import original from '../src/map/monuments.js'
import extra from '../src/map/landmark-extra.js'
import models from '../src/map/landmark.js'

const names=JSON.parse(readFileSync(new URL('./geo/landmark-names.json',import.meta.url)))
const types=new Set(['home','office','shop','hall','stained'])
const anchor=[-317.82,180.07,38.52]
const active=new Set([13,15,20,23,24,28,29,32,33,36,37,38,43,50,51,53,56,60,61,64,65,70,71,72,79])
// An oak door can be made out of exactly the same arch mesh as a window.
// Likewise the stone foil in a pediment shares its geometry with the rose.
for(let kind=13;kind<=84;kind++){
  const w=4,h=7,lit=[],opaque=[]
  const at=(x,y,d=0)=>[x,y,d]
  const batch={face(a,b,c,d,ink,material){
    const target=material?lit:opaque
    target.push({pts:d?[a,b,c,d]:[a,b,c],ink,material})
  }}
  const panel=(x,y,X,Y,z,ink,m)=>batch.face(at(x,y,z),at(X,y,z),at(X,Y,z),at(x,Y,z),ink,m)
  const edge=(x,y,X,Y,z,Z,ink)=>batch.face(at(x,y,z),at(X,Y,z),at(X,Y,Z),at(x,y,Z),ink)
  carved(batch,kind,w,h,.51,at,edge,panel,anchor,'hall')
  assert.equal(!!lit.length,active.has(kind),'Unexpected glass assignment in profile '+kind)
  if(lit.length)assert.ok(opaque.length,'Every window needs opaque framing '+kind)
  for(const {pts,material} of lit) {
    // All carved panes are frontal, unlike the splayed jambs and mouldings.
    assert.ok(pts.every(p=>p[2]===pts[0][2]),'Glowing reveal in '+kind)
    if(kind===20)assert.ok(pts.every(p=>p[1]>=h-w*.46-.25))
    if(kind===32)assert.ok(pts.every(p=>p[1]>=h*.66))
    if(kind===13||kind===15)assert.equal(material,litPane(anchor,'stained'))
    else if(![37,53,56,71].includes(kind))assert.equal(material,litPane(anchor,'hall'))
  }
}
const unpack=encoded=>JSON.parse(inflateSync(Buffer.from(encoded,'base64')))
const stock=new Set(),distant=new Set()
let count=0,allTexels=0,allGlass=0,allLit=0,allFar=0
const present=[]
for(const [id,p,idx] of [...unpack(original),...unpack(extra)]) {
  if(!models[id])continue
  const coords=Array.from({length:p.length/3},(_,i)=>p.slice(3*i,3*i+3).map(t=>t/10))
  let glass=0,lit=0,far=0,texels=0,atlas
  const batch={face(a,b,c,d,tint,m){
    if(!m)return
    assert.ok(types.has(m.userData.glazing))
    assert.ok(!m.transparent&&!m.alphaTest)
    if(m.map){
      if(atlas)assert.equal(atlas,m)
      atlas=m
      return
    }
    stock.add(m)
    glass++
    if(m.userData.transmission>0)lit++
  }}
  assert.ok(drawLandmark(id,batch,false,coords,idx,undefined,[]))
  const data=atlas.map.image.data
  for(let i=3;i<data.length;i+=4)if(data[i]>0)texels++
  atlas.map.dispose()
  atlas.dispose()
  assert.ok(drawFarLandmark(id,{face(a,b,c,d,tint,m){
    if(!m)return
    assert.ok(!m.map&&m.userData.transmission>0)
    distant.add(m)
    far++
  }},coords,idx))
  if([62,64,66,123].includes(id))assert.ok(far>=50,'Missing tower lights '+id)
  assert.ok(texels||lit,'No visible lighting in '+id)
  assert.ok(names[id])
  present.push({id,name:names[id],glassFaces:glass,onFaces:lit,atlasTexels:texels,farFaces:far})
  count++
  allTexels+=texels
  allGlass+=glass
  allLit+=lit
  allFar+=far
}
assert.equal(count,Object.keys(models).length)
assert.ok(stock.size<=25)
assert.equal(distant.size,1)
if(process.argv.includes('--json'))console.log(JSON.stringify(present,null,2))
else {
  for(const {id,name,glassFaces,onFaces,atlasTexels,farFaces} of present){
    console.log(id,onFaces+'/'+glassFaces,'lit glass faces,',atlasTexels,'atlas texels,',farFaces,'far panels',name)
  }
  console.log({count,allTexels,allGlass,allLit,allFar,materials:stock.size})
}
