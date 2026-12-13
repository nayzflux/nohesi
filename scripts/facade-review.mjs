// Low oblique views of chosen blocks, to compare the drawn facades with the
// photographs of the city model.
// Usage: node scripts/facade-review.mjs <folder> name=x,z[,range[,angle[,tilt[,hour]]]] ...
import { mkdir, writeFile } from 'node:fs/promises'
import { chromium } from 'playwright-core'
import { createServer } from 'vite'

const output = process.argv[2] || '.tests/facades'
const views = process.argv.slice(3).map(arg => {
  const [name, numbers] = arg.split('=')
  const [x, z, range = 70, angle = 0.6, tilt = 0.5, hour = 15] = numbers.split(',').map(Number)
  return { name, x, z, range, angle, tilt, hour }
})
await mkdir(output, { recursive: true })
const server = await createServer({ server: { host: '127.0.0.1', port: 0, hmr: false } })
await server.listen()
let browser
try {
  browser = await chromium.launch({ channel: 'chrome', args: ['--enable-unsafe-swiftshader'] })
  const page = await browser.newPage({ viewport: { width: 1100, height: 666 } })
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
  await page.evaluate(async () => {
    const { createView } = await import('/src/view.js')
    const { createGame } = await import('/src/game.js')
    const { nearest } = await import('/src/road.js')
    const canvas = document.querySelector('canvas')
    const view = createView(canvas, true)
    window.capture = async ({ x, z, range, angle, tilt, hour }) => {
      const game = createGame(0, { density: 0 }, nearest(x, z, -1, 400).s)
      view.reset()
      const started = performance.now()
      while (view.render(game, 0, 0, false, { range, angle, tilt }, { clock: hour })) await new Promise(r => setTimeout(r))
      const loaded = performance.now() - started
      const info = view.renderer?.info
      return { png: canvas.toDataURL('image/png').split(',')[1], loaded, calls: info?.render.calls, triangles: info?.render.triangles }
    }
  })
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
