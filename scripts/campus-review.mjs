// node scripts/campus-review.mjs [--street] [site ...]
// Compare the metric elevations against the game, from a pedestrian or
// driver's height. Temporary screenshots go to the survey cache.
import { mkdir, writeFile } from 'node:fs/promises'
import { chromium } from 'playwright-core'
import { createServer } from 'vite'

const output = process.env.LYON_CAMPUS || 'F:/lyon-work/campus'
const street = process.argv.includes('--street')
const selected = process.argv.slice(2).filter(a => a !== '--street')
await mkdir(output, { recursive: true })
const server = await createServer({ server: { host: '127.0.0.1', port: 0, hmr: false } })
await server.listen()
let browser
try {
  browser = await chromium.launch({ channel: 'chrome', args: ['--enable-unsafe-swiftshader'] })
  const page = await browser.newPage({ viewport: { width: 1080, height: 640 } })
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', e => { if(e.type()==='error')errors.push(e.text()) })
  await page.route('**/campus.html', route => route.fulfill({
    contentType: 'text/html',
    body: '<canvas></canvas><canvas id="map" width="380" height="380"></canvas><canvas id="tach"></canvas><canvas id="telemetry"></canvas><canvas id="overview"></canvas><link rel="icon" href="data:,">'
  }))
  await page.goto(server.resolvedUrls.local[0] + 'campus.html')
  await page.evaluate(() => import('/scripts/campus-studio.mjs'))
  const sites=['bu','inl','cpe','factory','insa','rot','gaston','bassi','seguin',
    'dome','pagode','haefely','graaff','atrium','condorcet','mendel','quai','halle',
    'capelle','galilee','mde','double','chaufferie']
  for (const name of selected.length ? selected : sites) {
    const data = await page.evaluate(([n,s]) => window.plate(n,s), [name,street])
    const filename = (street?'street-':'view-')+name+'.png'
    await writeFile(output+'/'+filename, Buffer.from(data, 'base64'))
    console.log(filename)
  }
  if (errors.length) throw Error(errors.join('\n'))
} finally {
  await browser?.close()
  await server.close()
}
