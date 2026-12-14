import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { mkdir } from 'node:fs/promises'
import { preview } from 'vite'
import { createGameServer } from './server.mjs'
import { loadWorld } from './rooms.mjs'

async function start(){
  if(process.argv[2]==='--local'){
    const port=Number(process.argv[3]??4178)
    assert.ok(Number.isInteger(port)&&port>0&&port<65536)
    return {resolvedUrls:{local:['http://127.0.0.1:'+port+'/']}}
  }
  if(process.argv[2]!=='--server')return preview({build:{outDir:process.argv[2]??'dist'},preview:{host:'127.0.0.1',port:4192,open:false}})
  const httpServer=createGameServer({world:await loadWorld()})
  await new Promise((resolve,reject)=>httpServer.once('error',reject).listen(0,'127.0.0.1',resolve))
  return {httpServer,resolvedUrls:{local:['http://127.0.0.1:'+httpServer.address().port+'/']}}
}
const server=await start()
const browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
const errors=[]
try {
  await mkdir('.tests',{recursive:true})
  const pages=[], fleets=[new Set(),new Set()]
  for(const name of ['Camille','Alex']){
    const page=await browser.newPage({viewport:{width:1140,height:720}})
    const fleet=fleets[pages.length]
    page.on('response',async response=>{
      if(!response.url().endsWith('/api/race'))return
      if(!response.ok())errors.push('race '+response.status())
      const data=await response.json().catch(()=>null)
      for(const row of data?.traffic??[])fleet.add(row[0])
    })
    pages.push(page)
    page.setDefaultTimeout(45000)
    page.on('pageerror',e=>{errors.push(e.message);console.error(e.message)})
    await page.goto(server.resolvedUrls.local[0])
    await page.locator('#welcome [data-choice=multi]').click()
    await page.fill('#pilot',name)
  }
  const [a,b]=pages
  await a.click('[data-course=fourviere]')
  assert.ok(!await a.isChecked('#contactMode'))
  await a.check('#contactMode')
  await a.selectOption('#roomDensity','0.5')
  await a.screenshot({path:'.tests/choix.png',animations:'disabled'})
  await a.click('#hostRoom')
  await a.locator('#copyKey').waitFor()
  const key=(await a.innerText('#copyKey')).split(' ').at(-1)
  await b.goto(server.resolvedUrls.local[0]+'#salon='+key)
  await b.reload()
  await b.locator('#roomKey').waitFor()
  assert.equal(await b.inputValue('#roomKey'),key)
  await b.fill('#pilot','Alex')
  await b.click('#joinRoom')
  await a.waitForFunction(()=>document.querySelectorAll('#entrants li').length===2)
  assert.equal(await b.textContent('#trackTitle'),await a.textContent('#trackTitle'))
  assert.ok(await b.isDisabled('#startRace'))
  assert.ok(await b.isChecked('#contactMode') && await b.isDisabled('#contactMode'))
  assert.equal(await b.inputValue('#roomDensity'),'0.5')
  await a.uncheck('#contactMode')
  await b.waitForFunction(()=>!document.getElementById('contactMode').checked)
  await a.check('#contactMode')
  await b.waitForFunction(()=>document.getElementById('contactMode').checked)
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
  assert.ok([...fleets[0]].some(id=>fleets[1].has(id)),'Two pilots should see the same fleet')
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
  console.log('Deux navigateurs, invitation, collisions optionnelles, trafic partagé, départ commun, conduite, départ de l’hôte, solo mobile et retour en balade OK')
} finally {
  await browser.close()
  server.httpServer?.close()
}
