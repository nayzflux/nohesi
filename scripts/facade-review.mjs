// Low oblique views of chosen blocks, to compare the drawn facades with the
// photographs of the city model.
// Usage: node scripts/facade-review.mjs <folder> name=x,z[,range,angle,tilt,hour,y] ...
// y is an optional absolute altitude in metres. It disables the normal
// auto-focus on the nearest point of interest, so the exact same facade
// can be compared from the same world pose as scripts/roof-review.mjs.
import { readFile } from 'node:fs/promises'
import { mkdir, writeFile } from 'node:fs/promises'
import { chromium } from 'playwright-core'
import { createServer } from 'vite'

const output = process.argv[2] || '.tests/facades'
const views = process.argv.slice(3).map(arg => {
  const [name, numbers] = arg.split('=')
  const [x, z, range = 70, angle = 0.6, tilt = 0.5, hour = 15, y] = numbers.split(',').map(Number)
  return { name, x, z, range, angle, tilt, hour, y }
})
await mkdir(output, { recursive: true })
// The inspection hook exists only in this test server. Do not expose a
// camera override in the game or include any test data in its bundle.
const inspect = {
  name:'inspect-facades',
  enforce:'pre',
  async load(id) {
    if(process.env.LYON_OPENINGS_PREVIEW && id.replaceAll('\\','/').endsWith('/src/map/apertures.js')){
      return readFile(process.env.LYON_OPENINGS_PREVIEW,'utf8')
    }
  },
  transform(code,id){
    if (!id.replaceAll('\\','/').endsWith('/src/view.js')) return
    const focal='if (orbit) {'
    // Preserve the public view API as tools such as the free camera evolve.
    const api=/return\s*\{\s*render\s*,\s*quality\s*,\s*reset\b/
    if(!code.includes(focal)||!api.test(code))throw Error('Missing inspection hooks')
    return code.replace(focal,`if (orbit?.shot) {
      const {x,y,z,angle,range,tilt}=orbit.shot
      const radius=range*Math.cos(tilt)
      camera.position.set(x+Math.sin(angle)*radius,y+range*Math.sin(tilt),z+Math.cos(angle)*radius)
      camera.lookAt(x,y,z)
      camera.fov=51
      if(typeof aim !== 'undefined')aim={x,z}
    } else `+focal).replace(api,match=>match+', renderer')
  }
}
const server = await createServer({ configFile: false, plugins:[inspect], cacheDir: '.geo/vite-facade-review', optimizeDeps: { noDiscovery: true, include: ['three','fflate'] }, server: { host: '127.0.0.1', port: 0, hmr: false, watch: null } })
await server.listen()
let browser
try {
  browser = await chromium.launch({ channel: 'chrome', args: ['--enable-unsafe-swiftshader'] })
  const page = await browser.newPage({ viewport: { width: 1100, height: 666 } })
  page.setDefaultTimeout(180000)
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  page.on('console', message => {
    if (message.type() === 'error') errors.push(message.text())
  })
  await page.route('**/review.html', route => route.fulfill({
    contentType: 'text/html',
    body: '<canvas></canvas><canvas id="map" width="380" height="380"></canvas><canvas id="tach"></canvas><canvas id="telemetry"></canvas><canvas id="overview"></canvas><link rel="icon" href="data:,">'
  }))
  await page.goto(server.resolvedUrls.local[0] + 'review.html')
  console.log('Loading city')
  await page.evaluate(async () => {
    const { createView } = await import('/src/view.js')
    const { createGame } = await import('/src/game.js')
    const { nearest } = await import('/src/road.js')
    const canvas = document.querySelector('canvas')
    const view = createView(canvas, true)
    window.capture = async ({ x, z, range, angle, tilt, hour, y }) => {
      const shot=Number.isFinite(y)?{x,y,z,range,angle,tilt}:null
      const game = createGame(0, { density: 0 }, nearest(x, z, -1, 400).s)
      view.reset()
      const started = performance.now()
      let frames=0
      while (view.render(game, 0, 0, false, { range, angle, tilt, shot }, { clock: hour })) {
        if (++frames>900 || performance.now()-started>135000)throw Error(`World did not settle at ${x}, ${z} after ${frames} frames`)
        await new Promise(r => setTimeout(r))
      }
      const loaded = performance.now() - started
      const info = view.renderer?.info
      return { png: canvas.toDataURL('image/png').split(',')[1], loaded, calls: info?.render.calls, triangles: info?.render.triangles }
    }
  })
  console.log('Rendering')
  for (const view of views) {
    const { png, loaded, calls, triangles } = await page.evaluate(v => window.capture(v), view)
    await writeFile(output + '/' + view.name + '.png', Buffer.from(png, 'base64'))
    console.log(view.name, Math.round(loaded), 'ms', calls ?? '', triangles ?? '')
  }
  if (errors.length) throw new Error(errors.join('\n'))
} finally {
  await browser?.close()
  await server.close()
}
