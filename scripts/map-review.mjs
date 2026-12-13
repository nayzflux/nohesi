import { gallery } from './map-gallery.mjs'
import { mkdir, writeFile } from 'node:fs/promises'
import { chromium } from 'playwright-core'
import { createServer } from 'vite'

const output = process.argv[2] || '.tests/map'
const names = process.argv.slice(3)
const reviewed = []
const shops = new Set()
const views = [
  ['depart', 0],
  ['bellecour', 2],
  ['gambetta', 4],
  ['garibaldi', 6],
  ['part-dieu', 16],
  ['croix-rousse', 17],
  ['vieux-lyon', 18],
  ['terreaux', 19],
  ['confluence', 15],
  ['fourviere', 11],
  ['tunnel', 20],
  ['pont', 1],
  ['carrefour', 4, true],
  ['carrefour-sol', 4],
  ['nuit', 2],
  ['pluie', 2, false, 23, 'rain'],
  ['averse', 0, false, 15, 'rain'],
  ['habitacle', 1, false, 15, 'rain', 3],
  ['crepuscule', 4, false, 17.5],
  ['couvert', 1, false, 14, 'cloudy'],
  ['quais', 1, true, 16],
  ['circulation', 1, false, 17.5, 'clear'],
  ['essuie-glaces', 1, false, 15, 'rain', 3],
  ['tunnel-pluie', 20, false, 15, 'rain'],
  ['pluie-eco', 2, false, 15, 'rain']
]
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
    if (message.type() === 'error') {
      console.error(message.text())
      errors.push(message.text())
    }
  })
  await page.route('**/review.html', route => route.fulfill({
    contentType: 'text/html',
    body: '<canvas></canvas><canvas id="map" width="380" height="380"></canvas><canvas id="tach"></canvas><canvas id="telemetry"></canvas><canvas id="overview"></canvas><link rel="icon" href="data:,">'
  }))
  await page.goto(server.resolvedUrls.local[0] + 'review.html')
  await page.evaluate(async () => {
    const { minimap } = await import('/src/hud.js')
    const { createView } = await import('/src/view.js')
    const { photosReady } = await import('/src/facades.js')
    const { createGame } = await import('/src/game.js')
    const { shopLocations, storefront } = await import('/src/storefronts.js')
    const { terrain } = await import('/src/terrain.js')
    const { destinations, nearest } = await import('/src/road.js')
    const canvas = document.querySelector('canvas')
    const view = createView(canvas)
    const check = document.createElement('canvas')
    check.width = 110
    check.height = 66
    const context = check.getContext('2d', { willReadFrequently: true })
    const frames = new Map()
    function verifyImage(name) {
      context.drawImage(canvas, 0, 0, check.width, check.height)
      const pixels = context.getImageData(0, 0, check.width, check.height).data
      const values = []
      for (let i = 0; i < pixels.length; i += 4) {
        values.push((pixels[i] + pixels[i + 1] + pixels[i + 2]) / 3)
      }
      if (Math.max(...values) - Math.min(...values) < 40) throw new Error('Empty frame ' + name)
      if (name === 'quais') {
        const river = values.filter((_, i) => i % check.width > 84 && Math.floor(i / check.width) > 46)
        if (river.every(value => value > 242)) throw new Error('White river in aerial view')
      }
      frames.set(name, values)
      const reference = { nuit: 'bellecour', averse: 'depart', pluie: 'nuit', 'essuie-glaces': 'habitacle' }[name]
      const before = frames.get(reference)
      if (!before) return
      const changed = values.filter((value, i) => Math.abs(value - before[i]) > 8)
      if (changed.length < 20) throw new Error('No visible change between ' + reference + ' and ' + name)
    }
    window.capture = async ([name, index, overhead, hour, weather, mode = 0]) => {
      const start = destinations[index]
      const crossing = nearest(1558.6, 689.4, -1, 25, -1, undefined, q => q.name === 'Cours Gambetta')
      const s = name.startsWith('carrefour') ? crossing.s - (overhead ? 0 : 17) : start.s
      const density = name === 'circulation' ? 1 : 0
      const game = createGame(0, { density }, s, start.reverse)
      if (mode === 3) minimap(game)
      if (name === 'essuie-glaces') game.elapsed = 0.51
      view.quality(name !== 'pluie-eco')
      const orbit = name === 'quais'
        ? { range: 105, angle: 0.35, tilt: 0.55 }
        : overhead ? { range: 74, angle: 0, tilt: 1.4 } : null
      view.reset()
      let pending
      do {
        const clock = hour ?? (name === 'nuit' ? 23 : 15)
        pending = view.render(game, mode, 0, false, orbit, { clock, weather })
        await photosReady()
      } while (pending)
      const signs = []
      const current = terrain(game.car.x, game.car.z)
      for (const shop of shopLocations(current)) {
        const { dx, dz, plane, start, end, side } = shop.wall
        const check = (text, color, x, y, z, yaw, width) => {
          const distance = (z * dx - x * dz - plane) * side
          const centre = x * dx + z * dz
          const aligned = Math.cos(yaw) * dx + Math.sin(yaw) * dz
          if (Math.abs(distance - 0.405) > 0.001 || aligned * side < 0.999 ||
              centre - width / 2 < start || centre + width / 2 > end) {
            throw new Error('Unsupported sign: ' + text)
          }
          signs.push([text, x, z].join('/'))
        }
        storefront(shop, () => {}, check)
      }
      verifyImage(name)
      const png = canvas.toDataURL('image/png').split(',')[1]
      return { png, signs }
    }
  })
  for (const view of views) {
    if (names.length && !names.includes(view[0])) continue
    const { png, signs } = await page.evaluate(view => window.capture(view), view)
    for (const sign of signs) shops.add(sign)
    reviewed.push(view[0])
    await writeFile(output + '/' + view[0] + '.png', Buffer.from(png, 'base64'))
    console.log(view[0])
  }
  if (!reviewed.length) throw new Error('No matching viewpoint')
  if (!names.length && !shops.size) throw new Error('No storefronts found')
  console.log(shops.size, 'distinct storefront anchors checked')
  await gallery(output, reviewed, shops.size)
  if (errors.length) throw new Error(errors.join('\n'))
} finally {
  await browser?.close()
  await server.close()
}
