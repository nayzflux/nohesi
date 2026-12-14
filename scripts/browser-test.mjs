import assert from 'node:assert/strict'
import { pathToFileURL } from 'node:url'
import { chromium } from 'playwright-core'

const browser = await chromium.launch({
  channel: 'chrome',
  headless: true,
  args: ['--enable-unsafe-swiftshader']
})

try {
  const page = await browser.newPage({ viewport: { width: 1100, height: 720 } })
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', message => {
    if (message.type() === 'error' || message.text().includes('Lecture audio indisponible')) {
      errors.push(message.text())
    }
  })
  await page.addInitScript(() => {
    window.pad = {
      id: 'Test wheel',
      mapping: '',
      axes: [0, 1, 1],
      buttons: []
    }
    Object.defineProperty(navigator, 'getGamepads', { value: () => [window.pad] })
  })
  const port=Number(process.argv[2]??0)
  assert.ok(Number.isInteger(port)&&port>=0&&port<65536)
  await page.goto(port?'http://127.0.0.1:'+port+'/':pathToFileURL('dist/index.html').href)
  const ready = () => page.locator('#loading').waitFor({ state: 'hidden', timeout: 30000 })
  await ready()
  await page.locator('#welcome [data-choice=ride]').click()
  await page.waitForFunction(() => document.getElementById('zone').textContent === 'M7')
  await page.keyboard.press('v')
  await page.waitForSelector('body.inside #world')
  assert.equal(await page.locator('#cockpit').count(), 0)
  assert.ok(await page.locator('#world').evaluate(canvas => Boolean(canvas.getContext('webgl2'))))
  await page.keyboard.down('ArrowLeft')
  await page.waitForTimeout(170)
  await page.keyboard.up('ArrowLeft')
  await page.keyboard.press('t')
  assert.equal(await page.locator('#departures button').count(), 27)
  assert.equal(await page.getByRole('button', { name: 'Perrache · échangeur' }).count(), 1)
  // Zoom the plan, pick a street off the list and ask for guidance.
  await page.locator('#overview').hover({ position: { x: 200, y: 200 } })
  await page.mouse.wheel(0, -600)
  assert.ok(await page.isDisabled('#guideTo'))
  await page.locator('#overview').click({ position: { x: 260, y: 240 } })
  assert.notEqual(await page.innerText('#picked'), '')
  await page.click('#guideTo')
  // The instruction panel is filled even while the cockpit view hides the mini-map.
  await page.waitForFunction(() => !document.getElementById('guide').hidden && document.getElementById('guideText').textContent)
  await page.keyboard.press('t')
  await page.locator('#unguide').waitFor({ state: 'visible' })
  await page.getByRole('button', { name: 'Place Bellecour' }).click()
  await page.waitForFunction(() => document.getElementById('zone').textContent === 'Place Bellecour')
  await page.keyboard.press('b')
  await page.waitForSelector('#backToCar')
  await page.mouse.wheel(0,-120)
  await page.click('#backToCar')
  await page.keyboard.press('v')
  await page.waitForSelector('body:not(.inside) #world')
  await page.click('#atlas')
  await page.getByRole('button', { name: 'Rue Garibaldi' }).click()
  await page.waitForFunction(() => document.getElementById('zone').textContent === 'Rue Garibaldi')
  await page.keyboard.press('Escape')
  await page.click('[data-tab=setup]')
  assert.ok(await page.isChecked('#steeringInertia'))
  await page.click('#steeringInertia')
  await page.click('#abs')
  await page.selectOption('#weather', 'rain')
  await page.click('#quality')
  await page.selectOption('#device', 'Test wheel')
  await page.click('#calibrate')
  await page.waitForTimeout(140)
  await page.evaluate(() => { window.pad.axes = [-1, -1, -1] })
  await page.waitForTimeout(180)
  await page.evaluate(() => { window.pad.axes = [1, 1, 1] })
  await page.waitForTimeout(180)
  await page.evaluate(() => { window.pad.axes = [0, 1, 1] })
  await page.click('#calibrate')
  await page.click('#close')
  await page.evaluate(() => { window.pad.axes[1] = -1 })
  const speed = () => page.waitForFunction(() => Number(document.querySelector('#speed').textContent) > 25)
  await speed()
  await page.evaluate(() => { window.pad.axes = [0, 1, -1] })
  await page.waitForFunction(() => document.querySelector('#speed').textContent === '0')
  await page.keyboard.press('Escape')
  await page.click('#restart')
  await page.evaluate(() => {
    const data = JSON.parse(localStorage.getItem('rhone-rush'))
    localStorage.setItem('rhone-rush', JSON.stringify({ ...data, best: 7300 }))
  })
  await page.reload()
  await ready()
  await page.locator('#welcome [data-choice=ride]').click()
  assert.equal((await page.innerText('#best')).replace(/\s/g, ''), '7300')
  assert.equal(await page.isChecked('#steeringInertia'), false)
  assert.equal(await page.isChecked('#abs'), false)
  assert.equal(await page.isChecked('#tc'), true)
  assert.equal(await page.inputValue('#weather'), 'rain')
  const limits = await page.evaluate(() => JSON.parse(localStorage.getItem('rhone-rush')).limits)
  assert.deepEqual(limits.steer, { rest: 0, min: -1, max: 1 })
  await page.evaluate(() => {
    window.pad = {
      id: 'Test controller',
      mapping: 'standard',
      axes: [0],
      buttons: Array.from({ length: 10 }, (_, index) => ({ value: Number(index === 7) }))
    }
  })
  await speed()
  await page.keyboard.press('c')
  await page.keyboard.press('r')
  await page.keyboard.press('Escape')
  await page.click('#restart')
  await page.evaluate(() => { window.pad.buttons[7].value = 0 })
  await page.keyboard.down('ArrowUp')
  await speed()
  await page.keyboard.up('ArrowUp')
  await page.keyboard.down('f')
  await page.locator('#flashback').waitFor({ state: 'visible' })
  await page.waitForFunction(() => Number(document.querySelector('#speed').textContent) < 12)
  await page.keyboard.up('f')
  await page.locator('#flashback').waitFor({ state: 'hidden' })
  await page.keyboard.down('ArrowUp')
  await speed()
  await page.keyboard.up('ArrowUp')
  assert.deepEqual(errors, [])
  console.log('Offline Chrome session passed: 3D cockpit, steering inertia, Lyon map, street selection, keyboard, simulated controller and wheel, flashback, settings, record, restart.')
} finally {
  await browser.close()
}
