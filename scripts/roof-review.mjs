// Inspect real building batches at eave level. The normal chase camera is
// down at the road and cannot see the top of an individual covered block.
// Usage: node scripts/roof-review.mjs <folder> name=x,y,z,range[,yaw,tilt]
import { mkdir, writeFile } from 'node:fs/promises'
import { createReadStream } from 'node:fs'
import { createServer } from 'node:http'
import { chromium } from 'playwright-core'

const folder=process.argv[2]??'.tests/roof'
const targets=process.argv.slice(3).map(item=>{
  const [name,values]=item.split('=')
  if (!/^[\w-]+$/.test(name)) throw Error('Invalid capture name')
  const [x,y,z,range,yaw=.65,tilt=.72]=values.split(',').map(Number)
  return {name,x,y,z,range,yaw,tilt}
})
if (!targets.length) targets.push(
  {name:'savoie',x:-141,y:189,z:-316,range:55,yaw:.7,tilt:.77},
  {name:'bellecour',x:151,y:187,z:140,range:33,yaw:1.75,tilt:.64},
  {name:'vieux',x:-636,y:226,z:-598,range:36,yaw:1.2,tilt:.63}
)
await mkdir(folder,{recursive:true})
const imports={
  three:'/node_modules/three/build/three.module.js',
  'three/addons/':'/node_modules/three/examples/jsm/',
  fflate:'/node_modules/fflate/esm/browser.js'
}
// Compare an experimental offline compilation without replacing city data.
const preview=process.env.LYON_OPENINGS_PREVIEW
if (preview && !/^\.geo\/[\w-]+\.js$/.test(preview)) throw Error('Expected local .geo/<name>.js')
const server=createServer((req,res)=>{
  if (req.url==='/') {
    res.setHeader('content-type','text/html')
    res.end('<link rel="icon" href="data:,"><script type="importmap">'+JSON.stringify({imports})+'</script>')
    return
  }
  if (!/^\/(src|node_modules\/(three|fflate))\/[\w./-]+\.js$/.test(req.url) || req.url.includes('..')) {
    res.writeHead(404).end()
    return
  }
  res.setHeader('content-type','application/javascript')
  const path=preview && req.url==='/src/map/apertures.js' ? preview : req.url.slice(1)
  createReadStream(path).on('error',()=>res.writeHead(404).end()).pipe(res)
})
await new Promise(r=>server.listen(0,'127.0.0.1',r))
let browser
try {
  browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
  const page=await browser.newPage()
  const errors=[]
  page.on('pageerror',err=>errors.push(err.message))
  page.on('console',message=>{
    if (message.type()==='error') {
      console.error(message.text())
      errors.push(message.text())
    }
  })
  await page.goto('http://127.0.0.1:'+server.address().port+'/',{timeout:120000})
  console.log('Loading game modules')
  await page.evaluate(async ()=>{
    const T=await import('three')
    const {architecture}=await import('/src/architecture.js')
    const {terrain}=await import('/src/terrain.js')
    const {batch}=await import('/src/map-mesh.js')
    const {facade}=await import('/src/facades.js')
    const materials={
      stone:[0,1,2,3].map(i=>facade('stone',i)),canut:facade('canut',2),
      renaissance:facade('renaissance',3),quays:facade('quays',0),
      business:facade('glass',1),church:facade('church'),hall:facade('hall')
    }
    const renderer=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true})
    renderer.setSize(1200,750)
    renderer.shadowMap.enabled=true
    renderer.shadowMap.type=T.PCFSoftShadowMap
    const camera=new T.PerspectiveCamera(51,1.6,.1,550)
    window.inspectBlock=({x,y,z,range,yaw,tilt})=>{
      const scene=new T.Scene()
      scene.background=new T.Color(0xd0cec5)
      const sun=new T.DirectionalLight(0xfff3df,2.4)
      sun.target.position.set(x,y,z)
      sun.position.set(x+38,y+68,z+24)
      sun.castShadow=true
      sun.shadow.mapSize.set(2048,2048)
      Object.assign(sun.shadow.camera,{left:-65,right:65,bottom:-65,top:65,near:.25,far:220})
      sun.shadow.camera.updateProjectionMatrix()
      sun.shadow.bias=-.00028
      sun.shadow.normalBias=.032
      scene.add(sun,sun.target,new T.HemisphereLight(0xd5e5ff,0xb7a087,1.56))
      const b=batch()
      for (let i=Math.floor((x-range)/240);i<=Math.floor((x+range)/240);i++)
        for (let j=Math.floor((z-range)/240);j<=Math.floor((z+range)/240);j++) {
          const tile=terrain(240*i+120,240*j+120)
          if (tile) architecture(tile,b,materials)
        }
      const group=b.finish()
      scene.add(group)
      camera.position.set(x+range*Math.sin(yaw)*Math.cos(tilt),y+range*Math.sin(tilt),z+range*Math.cos(yaw)*Math.cos(tilt))
      camera.lookAt(x,y,z)
      renderer.render(scene,camera)
      const png=renderer.domElement.toDataURL('image/png').split(',')[1]
      group.traverse(mesh=>{
        if (mesh.geometry && !mesh.isInstancedMesh) mesh.geometry.dispose()
        if (mesh.isInstancedMesh) mesh.dispose()
      })
      sun.shadow.dispose()
      return png
    }
  })
  for (const target of targets) {
    const png=await page.evaluate(t=>window.inspectBlock(t),target)
    await writeFile(folder+'/'+target.name+'.png',Buffer.from(png,'base64'))
    console.log(target.name)
  }
  if (errors.length) throw Error(errors.join('\n'))
} finally {
  await browser?.close()
  server.close()
}
