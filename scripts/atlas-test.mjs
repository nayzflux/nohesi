import { chromium } from 'playwright-core'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { strict as assert } from 'node:assert'

const [input='rapports/facades.html',dir='.tests'] = process.argv.slice(2)
const browser=await chromium.launch({channel:'chrome'})
const errors=[]
try{
  const page=await browser.newPage({viewport:{width:1480,height:1040}})
  page.on('pageerror',err=>errors.push(err.message))
  page.on('console',msg=>{if(msg.type()==='error')errors.push(msg.text())})
  await page.goto(pathToFileURL(resolve(input)).href)
  await page.waitForFunction(()=>document.querySelector('#error').hidden || document.querySelector('#error').textContent.startsWith('Ouverture'))
  assert.deepEqual(errors,[])
  const check=async label=>{
    await page.waitForFunction(()=>document.querySelector('#big').textContent.includes('%'))
    await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))
    const data=await page.evaluate(()=>{
      const c=document.querySelector('canvas'),s=c.getContext('2d').getImageData(0,0,c.width,c.height).data
      let n=0
      for(let i=3;i<s.length;i+=64)if(s[i])n++
      return [document.querySelector('#big').textContent,document.querySelector('#ratio').textContent,n,document.documentElement.scrollWidth-innerWidth,document.querySelector('#zone').textContent]
    })
    console.log(label,data)
    assert.ok(data[2]>500)
    assert.ok(data[3]<2)
    if(label)await page.screenshot({path:dir+'/facades-'+label+'.png'})
    return data
  }
  const first=await check('lyon')
  const select=page.locator('#region')
  await select.selectOption('lyon')
  const lyon=await check('ville')
  assert.notEqual(first[1],lyon[1])
  await page.locator('#mode').selectOption('7')
  const latest=await check('scan')
  assert.notEqual(lyon[1],latest[1])
  await page.locator('#mode').selectOption('8')
  await select.selectOption({label:'Lyon 5e'})
  await check('cinquieme')
  const target=page.locator('#canvas')
  const box=await target.boundingBox()
  await target.click({position:{x:box.width*.64,y:box.height*.52}})
  await page.locator('#plus').click()
  await check('rue')
  let picked=false
  for(let i=0;i<60&&!picked;i++){
    await page.mouse.move(box.x+box.width*.35+(i%10)*25,box.y+box.height*.31+Math.floor(i/10)*30)
    picked=await page.locator('#zone').innerText().then(s=>/EMPRISE|MAQUETTE/i.test(s))
  }
  assert.ok(picked,'No address selected')
  await check('detail')
  await page.locator('#browse').click()
  assert.ok(await page.locator('#results button').count()>=84)
  await check('catalogue')
  await page.locator('#find').fill('prepa cpe')
  assert.equal(await page.locator('#results button').count(),1)
  await page.locator('#results button').first().click()
  assert.match(await page.locator('#heading').innerText(),/Chartreux/)
  await check('chartreux')
  await page.locator('#browse').click()
  await page.locator('#find').clear()
  await page.locator('#heritage').click()
  assert.ok(await page.locator('#results button').count()>=1705)
  await page.locator('#district').selectOption({label:'Lyon 5e'})
  await page.locator('#find').fill('Gadagne')
  assert.ok(await page.locator('#results button').count()>0)
  await page.setViewportSize({width:390,height:860})
  await check('catalogue-mobile')
  await page.locator('#leave').click()
  await select.selectOption('all')
  await check('mobile')
  assert.deepEqual(errors,[])
}finally{
  await browser.close()
}
