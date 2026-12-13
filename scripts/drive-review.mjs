// Drive a scripted run and save a frame at chosen moments, to look at what
// the car does on kerbs, pavements, open ground and against walls.
//   node scripts/drive-review.mjs <folder> <s|x,z> "<t0-t1:gas,steer,brake> ..." <t,t,...>
import { mkdir, writeFile } from 'node:fs/promises'
import { chromium } from 'playwright-core'
import { createServer } from 'vite'

// Optional final argument on a road: lateral offset (m), yaw delta (deg), speed (km/h).
const [output = '.tests/drive', start = '0', plan = '0-4:1,0,0', shots = '1,2,3,4', initial] = process.argv.slice(2)
await mkdir(output, { recursive: true })
const server = await createServer({ server: { host: '127.0.0.1', port: 0, hmr: false } })
await server.listen()
let browser
try {
  browser = await chromium.launch({ channel: 'chrome', args: ['--enable-unsafe-swiftshader'] })
  const page = await browser.newPage({ viewport: { width: 1100, height: 666 } })
  page.on('pageerror', error => console.error(error.message))
  await page.route('**/review.html', route => route.fulfill({
    contentType: 'text/html',
    body: '<canvas></canvas><canvas id="map" width="380" height="380"></canvas><canvas id="tach"></canvas><canvas id="telemetry"></canvas><canvas id="overview"></canvas><link rel="icon" href="data:,">'
  }))
  await page.goto(server.resolvedUrls.local[0] + 'review.html')
  const frames = await page.evaluate(async ({ start, plan, shots, initial }) => {
    const { createView } = await import('/src/view.js')
    const { photosReady } = await import('/src/facades.js')
    const { createGame, advance } = await import('/src/game.js')
    const { nearest, road, locate } = await import('/src/road.js')
    const view = createView(document.querySelector('canvas'), true)
    const where = start.split(',').map(Number)
    const s = where.length === 2 ? nearest(where[0], where[1], -1, 400).s : where[0]
    const game = createGame(0, { abs: true, tc: true, density: 0 }, s)
    game.traffic = []
    if(initial){
      const [offset,angle,speed]=initial.split(',').map(Number)
      if(![offset,angle,speed].every(Number.isFinite))throw Error('Use offset,angle,speed')
      Object.assign(game.car,road(s,offset),{speed:speed/3.6})
      game.car.yaw+=angle*Math.PI/180
      game.location=locate(game.car,s)
    }
    const steps = plan.split(' ').map(part => {
      const [span, values] = part.split(':')
      const [from, to] = span.split('-').map(Number)
      const [gas, steer, brake = 0] = values.split(',').map(Number)
      return { from, to, gas, steer, brake }
    })
    const times = shots.split(',').map(Number)
    const result = []
    let time = 0
    for (const shot of times) {
      while (time < shot) {
        const step = steps.find(p => time >= p.from && time < p.to) ?? { gas: 0, steer: 0, brake: 0 }
        advance(game, { gas: step.gas, steer: step.steer, brake: step.brake, analog: true }, 1 / 60)
        time += 1 / 60
      }
      view.reset()
      let pending
      do {
        pending = view.render(game, 0, 0, false, null, { clock: 15 })
        await photosReady()
      } while (pending)
      const { car } = game
      result.push({ time: shot, png: document.querySelector('canvas').toDataURL('image/png').split(',')[1],
        state: { speed: +(car.speed * 3.6).toFixed(0), y: +car.y.toFixed(2), air: car.air, bank: +(car.bank ?? 0).toFixed(3),
          broken:game.broken.size,offset: +game.location.offset.toFixed(1), impact: game.impact && +game.impact.severity.toFixed(1) } })
    }
    return result
  }, { start, plan, shots, initial })
  for (const { time, png, state } of frames) {
    await writeFile(`${output}/t${time}.png`, Buffer.from(png, 'base64'))
    console.log(time, JSON.stringify(state))
  }
} finally {
  await browser?.close()
  await server.close()
}
