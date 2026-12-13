import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { mkdir } from 'node:fs/promises'
import { preview } from 'vite'

const server=await preview({build:{outDir:process.argv[2]??'dist'},preview:{host:'127.0.0.1',port:4192,open:false}})
const browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
const errors=[]
try {
  await mkdir('.tests',{recursive:true})
  const pages=[]
  for(const name of ['Camille','Alex']){
    const page=await browser.newPage({viewport:{width:1140,height:720}})
    pages.push(page)
    page.setDefaultTimeout(45000)
    page.on('pageerror',e=>{errors.push(e.message);console.error(e.message)})
    await page.goto(server.resolvedUrls.local[0])
    await page.locator('#welcome [data-choice=multi]').click()
    await page.fill('#pilot',name)
  }
  const [a,b]=pages
  await a.click('[data-course=fourviere]')
  await a.screenshot({path:'.tests/choix.png',animations:'disabled'})
  await a.click('#hostRoom')
  await a.locator('#copyKey').waitFor()
  const key=(await a.innerText('#copyKey')).split(' ').at(-1)
  await b.fill('#roomKey',key)
  await b.click('#joinRoom')
  await a.waitForFunction(()=>document.querySelectorAll('#entrants li').length===2)
  assert.equal(await b.textContent('#trackTitle'),await a.textContent('#trackTitle'))
  assert.ok(await b.isDisabled('#startRace'))
  await a.click('#startRace')
  for(const p of pages){
    await p.locator('body.racing #raceClock').waitFor()
    await p.waitForFunction(()=>document.getElementById('stopwatch').textContent!=='00:00,00')
    assert.equal(await p.locator('#positionBoard div').count(),2)
  }
  await a.keyboard.down('ArrowUp')
  await a.waitForFunction(()=>Number(document.getElementById('speed').textContent)>19)
  await a.keyboard.up('ArrowUp')
  await b.waitForTimeout(1400)
  await b.screenshot({path:'.tests/course.png'})
  await a.click('#races')
  await a.click('#exitRoom')
  await b.click('#races')
  await b.waitForFunction(()=>document.querySelectorAll('#entrants li').length===1 && document.getElementById('startRace').textContent==='Retour au salon')
  await b.click('#exitRoom')
  await a.click('[data-course=free]')
  await a.click('#hostRoom')
  await a.locator('#copyKey').waitFor()
  await b.fill('#roomKey',(await a.innerText('#copyKey')).split(' ').at(-1))
  await b.click('#joinRoom')
  await b.waitForFunction(()=>document.querySelectorAll('#entrants li').length===2)
  for(const p of pages){
    assert.equal(await p.textContent('#startRace'),'Prendre la route')
    await p.click('#startRace')
    await p.locator('#raceClock').waitFor()
    assert.equal(await p.locator('body.racing').count(),0)
    await p.click('#races')
    await p.click('#exitRoom')
  }
  await b.click('#soloMode')
  await b.setViewportSize({width:390,height:844})
  await b.screenshot({path:'.tests/solo-mobile.png'})
  await b.click('#timeTrial')
  await b.locator('body.racing #raceClock').waitFor()
  await b.waitForFunction(()=>document.getElementById('stopwatch').textContent!=='00:00,00')
  await b.keyboard.press('r')
  await b.click('#races')
  await b.click('#exitRoom')
  await b.click('#close')
  assert.equal(await b.locator('body.racing').count(),0)
  assert.deepEqual(errors,[])
  console.log('Deux navigateurs, départ commun, conduite, départ de l’hôte, solo mobile et retour en balade OK')
} finally {
  await browser.close()
  server.httpServer.close()
}
