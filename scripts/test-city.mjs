// Smoke-test the actual packaged map and menus, including stale data
// removal. This fixture is deliberately independent of current incidents.
import assert from 'node:assert/strict'
import { mkdirSync } from 'node:fs'
import { chromium } from 'playwright-core'
import { nearest, road, axis } from '../src/road.js'
import { matchWorksites } from '../src/worksites.js'
import { street } from '../src/worksites-geometry.js'

const port=Number(process.argv[2]||4178)
const lane=axis(nearest(6703.6,-2447.9,-1,5,-1,170,q=>q.name==='Rue Condorcet').s)
const at=(s,d=0)=>{
  const {x,z}=road(lane.start+s,d)
  return [x,z]
}
const sites=[{name:street('Rue Condorcet'),closed:true,id:1,proof:'lyvia',
  ring:[at(12,-5),at(12,5),at(142,5),at(142,-5)]}]
assert.equal(matchWorksites(sites)?.closures,1)
const errors=[]
const browser=await chromium.launch({channel:'chrome',headless:true,args:['--enable-unsafe-swiftshader']})
mkdirSync('.tests',{recursive:true})
try {
  const page=await browser.newPage({viewport:{width:1440,height:890}})
  page.setDefaultTimeout(30000)
  page.on('pageerror',e=>errors.push(e.message))
  page.on('response',r=>{
    if(!r.ok()&&r.status()!==304)errors.push(new URL(r.url()).pathname+' '+r.status())
  })
  let calls=0
  await page.route('**/api/worksites',r=>{
    calls++
    const at=Date.now()
    return r.fulfill({json:{at,until:at+180000,sites}})
  })
  await page.route('**/api/live*',r=>r.fulfill({json:{traffic:{at:Date.now(),cells:[],mean:.58,length:450}}}))
  await page.goto('http://127.0.0.1:'+port+'/?s='+lane.start+'&traffic=1')
  await page.locator('#loading').waitFor({state:'hidden',timeout:90000})
  const status=page.locator('#liveInfo')
  const screenshot=tag=>page.screenshot({path:'.tests/city-'+tag+'.png'})
  const canvas=page.locator('#overview')
  const tab=label=>page.locator('[data-tab='+label+']').click()
  const colorCount=()=>canvas.evaluate(c=>{
    const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data
    let n=0
    for(let i=0;i<d.length;i+=4)if(d[i]===255&&d[i+1]===82&&d[i+2]===87)n++
    return n
  })
  await page.waitForFunction(()=>document.querySelector('#liveInfo').textContent.includes('1 coupure'))
  assert.match(await status.textContent(),/1 chantier · 1 coupure/)
  assert.ok(calls>0)
  await screenshot('construction')
  await page.keyboard.press('t')
  await page.click('#fitCity')
  await page.click('#locateCar')
  await page.click('#zoomIn')
  await page.click('#zoomIn')
  const red=await colorCount()
  assert.ok(red>20,'construction shown on map')
  const [x0,z0]=at(0),[x,z]=at(193),bounds=await canvas.boundingBox()
  // Centred on the car, two zoom steps from the locate view.
  const scale=.068*4*1.6*1.6*bounds.width/960
  await canvas.click({position:{x:bounds.width/2+(x-x0)*scale,y:bounds.height/2+(z-z0)*scale}})
  const route=page.locator('#routeInfo')
  const detour=await route.innerText()
  assert.equal(await page.locator('#picked').innerText(),'Rue Condorcet')
  assert.ok(await page.isEnabled('#guideTo'))
  await screenshot('detour')
  await tab('setup')
  const toggle=page.locator('#liveTraffic')
  await toggle.uncheck()
  await page.waitForFunction(()=>!document.querySelector('#liveInfo').textContent.match(/chantier|coupure|autour de la voiture/))
  await tab('city')
  const clear=await route.innerText()
  const metres=text=>{const m=text.match(/^([\d.,]+)\s*(km|m)/); assert.ok(m,text);return Number(m[1].replace(',','.'))*(m[2]==='km'?1000:1)}
  assert.ok(metres(detour)>metres(clear)+40,detour+' / '+clear)
  assert.equal(await colorCount(),0)
  console.log({detour,clear,red})
  await tab('setup')
  await toggle.check()
  await page.waitForFunction(()=>document.querySelector('#liveInfo').textContent.includes('1 coupure'))
  await tab('city')
  assert.equal(await route.innerText(),detour)
  assert.ok(calls>=2)
  await page.fill('#streetSearch','13 rue Jangot')
  await page.waitForFunction(()=>document.querySelector('#streetResults button')?.textContent.includes('13 Rue Jangot'))
  await page.fill('#streetSearch','court circuit')
  await page.locator('[data-shop]').first().click()
  assert.match(await page.locator('#picked').innerText(),/LE COURT CIRCUIT · 13 Rue Jangot/i)
  assert.ok(await page.isEnabled('#guideTo'))
  await screenshot('shops')
  await page.click('#timetableSwitch')
  for(const name of ['66','RX','T7','TS']){
    await page.fill('#timetable input[type=search]',name)
    assert.ok(await page.locator('#timetable .ttRow').count()>0,name)
    assert.match(await page.locator('.ttList').innerText(),/OpenStreetMap/)
    console.log(name,await page.locator('#timetable .ttRow').count(),'stations')
  }
  await screenshot('timetable')
  await page.fill('#timetable input[type=search]','D')
  assert.doesNotMatch(await page.locator('.ttList').innerText(),/OpenStreetMap/)
  await page.click('#timetableSwitch')
  await page.click('#guideTo')
  await page.locator('#guide').waitFor({state:'visible'})
  assert.deepEqual(errors,[])
  console.log('City, live switches, route refresh, business search and four timetable overlays OK.')
} finally {
  await browser.close()
}
