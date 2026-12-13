// Close-up renders of the street furniture and of the traffic cars.
//   node scripts/model-review.mjs <output> atlas            the shared sign sheet
//   node scripts/model-review.mjs <output> sheet            every model on a test strip
//   node scripts/model-review.mjs <output> cars             the civilian cars
//   node scripts/model-review.mjs <output> at=x,z:range:angle:tilt[:hour]
//     the game scene around a map point, with a free orbit camera
import { mkdir, writeFile } from 'node:fs/promises'
import { chromium } from 'playwright-core'
import { createServer } from 'vite'

const output = process.argv[2] || '.tests/models'
const requests = process.argv.slice(3)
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
  await page.evaluate(() => import('/scripts/model-studio.js'))
  const save = async (name, data) => {
    await writeFile(output + '/' + name + '.png', Buffer.from(data, 'base64'))
    console.log(name)
  }
  for (const request of requests) {
    if (request === 'atlas') await save('atlas', await page.evaluate(() => window.atlas()))
    else if (request === 'cars') {
      for (const [name, data] of Object.entries(await page.evaluate(() => window.cars()))) await save(name, data)
    } else if (request.startsWith('sheet')) {
      // sheet=lights or sheet=lights:from:to:height to frame a part of the row.
      const [name, ...frame] = (request.split('=')[1] ?? 'signs').split(':')
      const shots = await page.evaluate(([name, frame]) => window.sheet(name, frame), [name, frame.length === 3 ? frame.map(Number) : null])
      for (const [side, data] of Object.entries(shots)) await save('sheet-' + [name, ...frame.slice(0, 2)].join('-') + '-' + side, data)
    } else if (request.startsWith('at=')) {
      const [place, range, angle = 0.6, tilt = 0.5, hour = 15] = request.slice(3).split(':')
      const [x, z] = place.split(',').map(Number)
      const shot = { x, z, range: Number(range) || 0, angle: String(angle)[0] === 'r' ? angle : Number(angle), tilt: Number(tilt), hour: Number(hour) }
      await save('spot_' + place.replace(',', '_') + (range ? '_' + range + '_' + angle : '_g') + (shot.hour === 15 ? '' : '_h' + hour),
        await page.evaluate(shot => window.spot(shot), shot))
    } else throw new Error('Unknown request ' + request)
  }
  if (errors.length) throw new Error(errors.join('\n'))
} finally {
  await browser?.close()
  await server.close()
}
