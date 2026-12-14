// Standalone colour and silhouette check, including walls hidden from cars.
// node scripts/landmark-review.mjs output 16 45 311 [--street] [--night]
import { mkdir, writeFile, readFile } from 'node:fs/promises'
import { join } from 'node:path'
import { chromium } from 'playwright-core'
import { inflateSync,gzipSync } from 'node:zlib'
import original from '../src/map/monuments.js'
import extraShells from '../src/map/landmark-extra.js'
import { locations } from '../src/map/landmark.js'
import { drawLandmark,drawFarLandmark } from '../src/landmark.js'
import { batch } from '../src/map-mesh.js'

const folder=process.argv[2]||'.tests/landmarks'
const night=process.argv.includes('--night')
const args=process.argv.slice(3).filter(a=>!a.startsWith('--'))
const ids=args.length ? args.map(Number) : Object.keys(locations).map(Number)
// QA camera bookmarks, never used by the game or asset generator.
const cameras={
  1411:[-1604,279,267,-1574,286,286],
  1412:[-444,172,-695,-462,179,-699],
  1413:[4189,181,881,4199,194,912],
  1414:[-361,170,-1053,-336,179,-1069],
  1415:[-293,215,-1487,-289,226,-1519],
  1416:[-196,169,264,-160,177,280],
  1417:[-411,170,-740,-433,177,-743],
  1418:[893,170,-922,927,178,-925],
  1419:[820,169,-209,861,181,-216],
  1420:[577,170,-455,602,179,-454],
  1421:[-642,252,-2005,-665,260,-2010],
  1422:[-520,171,-446,-514,177,-462],
  1423:[117,170,-715,98,177,-719],
  1424:[16,187,-1322,12,196,-1346],
  1401:[-1061,253.4,150,-1045,260,177],
  1402:[-1024,252.7,324,-1000,257,294],
  1278:[-892,241,199,-933,253,165],
  1403:[-611,225,-742,-637,232,-746],
  1404:[-566,170,-378,-582,177,-341],
  1405:[-767,250,-1458,-793,245,-1452],
  1406:[-465,224,-1591,-436,228,-1565],
  1008:[1124,169,-236,1132,178,-191],
  1036:[588,167,1331,606,172,1285],
  1047:[-1156,168,1647,-1105,173,1673],
  1088:[-434,167,3681,-414,174,3721],
  1041:[2189,174,1126,2141,180,1110],
  10:[-130,169,-212,-166,179,-234],
  25:[-19,173,-1077,52,189,-1086],
  43:[-18,173,-1108,-5,184,-1042],
  1003:[-551,168,427,-508,179,449],
  1030:[84,170,152,65,181,203],
  1068:[228,170,587,288,184,628],
  1017:[424,170,704,490,179,735],
  1310:[-505,173,1145,-543,180,1203],
  1018:[1962,172,-1040,2023,178,-1045],
  1061:[-664,170,2925,-667,176,2995],
  16:[-970,296,-531,-897,315,-503],
  45:[165,172.5,-1119,208,186,-1107],
  46:[-354,168.5,-434,-401,177,-450],
  1054:[-842,168.8,1392,-790,189,1422],
  1305:[-107,166.4,3241,-145,175,3226],
  1304:[-961,245,-2331,-986,247,-2371],
  1298:[3847,179.6,2074,3887,183,2056],
  1307:[9,169.5,-4369,4,176,-4404],
  1029:[2844,176.8,1401,2881,185.7,1418],
  1236:[4442,200,2369,4407,207,2333],
  56:[-561,169.3,-343,-519,180,-338],
  27:[331,168,-134,258,182,-102],
  62:[1645,169,-405,1564,236,-360],
  123:[1250,169,-611,1350,235,-612],
  311:[-1135,170,2690,-1185,189,2755]
}
if(process.argv.includes('--close'))Object.assign(cameras,{
  46:[-387,170,-446,-412,182,-451],
  1402:[-1004,252.5,310,-998,256,299],
  1403:[-552,214,-721,-597,219,-732],
  1405:[-750,237,-1464,-793,241,-1452],
  1041:[1996,177,1067,2047,183,1074],
  1008:[1071,169,-155,1115,177,-152]
})
await mkdir(folder,{recursive:true})
const records=[original,extraShells].flatMap(data=>JSON.parse(inflateSync(Buffer.from(data,'base64'))))

// Assemble the actual game mesh in Node. Send only this landmark to Chrome,
// never the street network or the rest of the city. No local server needed.
function model(id) {
  const [,p,idx]=records.find(row=>row[0]===id)
  const coords=Array.from({length:p.length/3},(_,i)=>p.slice(3*i,3*i+3).map(t=>t/10))
  const b=batch()
  const ok=process.argv.includes('--far')?drawFarLandmark(id,b,coords,idx):drawLandmark(id,b,false,coords,idx,undefined,[])
  if(!ok)throw Error('Missing model '+id)
  const meshes=b.finish().children.map(({geometry,material})=>{
    const mesh={geometry:geometry.toJSON()}
    if(material.userData.glazing){
      const {glazing,transmission}=material.userData
      mesh.window=[glazing,material.userData.variant??0,transmission]
    }
    if(material.map) {
      const {data,width,height}=material.map.image
      mesh.texture=[Buffer.from(data).toString('base64'),width,height]
    }
    return mesh
  })
  return gzipSync(JSON.stringify(meshes),{level:2})
}
const browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
try {
  const page=await browser.newPage()
  const origin='http://127.0.0.1/'
  const errors=[]
  page.on('console',message=>{if(message.type()==='error')errors.push(message.text())})
  page.on('pageerror',error=>errors.push(String(error)))
  let payload
  await page.route('**/*',async route=>{
    const url=route.request().url()
    if(url===origin)return route.fulfill({contentType:'text/html',body:'<canvas></canvas><link rel="icon" href="data:,">'})
    if(url===origin+'window-light.js'){
      const source=await readFile(new URL('../src/window-light.js',import.meta.url),'utf8')
      return route.fulfill({contentType:'text/javascript',body:source.replace("from 'three'","from '/three.module.js'")})
    }
    if(url===origin+'model')return route.fulfill({body:payload})
    for(const name of ['three.module.js','three.core.js'])if(url===origin+name) {
      const body=await readFile(new URL('../node_modules/three/build/'+name,import.meta.url))
      return route.fulfill({contentType:'text/javascript',body})
    }
    return route.abort()
  })
  await page.goto(origin)
  await page.evaluate(async night=>{
    const T=await import('/three.module.js')
    const {backlight,lightWindows}=await import('/window-light.js')
    lightWindows(night?1:0)
    const scene=new T.Scene()
    scene.background=new T.Color(night?0x10182b:0x9ac4df)
    scene.add(new T.HemisphereLight(night?0x91abed:0xfffaf3,night?0xc08d70:0xffdead,night?.39:1.92))
    const sun=new T.DirectionalLight(night?0x95baff:0xffefe0,night?.36:2.1)
    sun.position.set(1,1.3,1.3)
    scene.add(sun)
    const canvas=document.querySelector('canvas')
    const renderer=new T.WebGLRenderer({canvas,antialias:true,preserveDrawingBuffer:true})
    const w=1040,h=665
    renderer.setSize(w,h)
    let group
    window.prepare=async()=>{
      if(group){
        scene.remove(group)
        for(const m of group.children) {
          m.geometry.dispose()
          m.material.map?.dispose()
          m.material.dispose()
        }
      }
      group=new T.Group()
      const response=await fetch('/model')
      const data=await new Response(response.body.pipeThrough(new DecompressionStream('gzip'))).json()
      for(const {geometry,texture,window:lit} of data) {
        const mat=new T.MeshLambertMaterial({vertexColors:!texture,side:T.DoubleSide,flatShading:true})
        if(texture){
          const [encoded,w,h]=texture
          mat.map=new T.DataTexture(Uint8Array.from(atob(encoded),c=>c.charCodeAt(0)),w,h)
          mat.map.colorSpace=T.SRGBColorSpace
          mat.map.minFilter=T.LinearMipmapLinearFilter
          mat.map.magFilter=T.LinearFilter
          mat.map.generateMipmaps=true
          mat.map.needsUpdate=true
        }
        if(lit)backlight(mat,texture?'alpha':null,...lit)
        group.add(new T.Mesh(new T.BufferGeometryLoader().parse(geometry),mat))
      }
      scene.add(group)
    }
    window.street=view=>{
      const camera=new T.PerspectiveCamera(57,w/h,.3,800)
      camera.position.fromArray(view)
      camera.lookAt(...view.slice(3))
      renderer.render(scene,camera)
      return canvas.toDataURL('image/png').split(',')[1]
    }
    window.inspect=(angle=.6,tilt=.32)=>{
      const box=new T.Box3().setFromObject(group)
      const center=box.getCenter(new T.Vector3())
      const camera=new T.OrthographicCamera(-1,1,1,-1,.1,2200)
      camera.position.set(Math.sin(angle),Math.tan(tilt),Math.cos(angle)).multiplyScalar(750).add(center)
      camera.lookAt(center)
      camera.updateMatrixWorld()
      const projected=new T.Box3(),pt=new T.Vector3()
      for(const mesh of group.children) {
        const a=mesh.geometry.attributes.position
        for(let i=0;i<a.count;i++)projected.expandByPoint(pt.fromBufferAttribute(a,i).applyMatrix4(camera.matrixWorldInverse))
      }
      const half=Math.max(projected.max.x,-projected.min.x,projected.max.y*w/h,-projected.min.y*w/h)*1.16
      camera.left=-half
      camera.right=half
      camera.top=half*h/w
      camera.bottom=-camera.top
      camera.updateProjectionMatrix()
      renderer.render(scene,camera)
      return canvas.toDataURL('image/png').split(',')[1]
    }
  },night)
  for(const id of ids) {
    payload=model(id)
    await page.evaluate(()=>window.prepare())
    const street=process.argv.includes('--street')&&cameras[id]
    for(const angle of street?['front']:[.6,-2.1]) {
      const data=street?await page.evaluate(a=>window.street(a),street):await page.evaluate(a=>window.inspect(a),angle)
      if(errors.length)throw Error(errors.join('\n'))
      const name=join(folder,id+'-'+angle+'.png')
      await writeFile(name,Buffer.from(data,'base64'))
      console.log(name)
    }
  }
} finally {
  await browser.close()
}
