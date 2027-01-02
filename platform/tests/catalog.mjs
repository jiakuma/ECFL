import {screenshotDir} from './screenshots.mjs'
const dir=screenshotDir('catalog')
import {chromium} from 'playwright-core'
import assert from 'node:assert/strict'
const b=await chromium.launch({channel:'msedge'})
const p=await b.newPage({reducedMotion:'reduce'})
p.setDefaultTimeout(9000)
const click=name=>p.getByRole('button',{name,exact:true}).first().click()
const errors=[]
p.on('pageerror',e=>errors.push(e.message))
try{
 await p.goto(process.env.BOARD_URL||'http://127.0.0.1:8775')
 await p.locator('.loginRow').first().click()
 await click('专病库')
 const cards=p.locator('.frames button')
 await cards.first().waitFor()
 for(const width of [1190,1440,1920]){
  await p.setViewportSize({width,height:width===1190?760:960})
  await p.getByLabel('关联依据',{exact:true}).selectOption('有据鳞癌')
  await p.locator('.frames img').nth(2).waitFor()
  assert.equal(await cards.count(),3)
  assert.match(await p.locator('.totals').innerText(),/1 位患者/)
  assert.match(await p.locator('.totals').innerText(),/1 个已定位病灶/)
  await cards.filter({hasText:'F05'}).click()
  await p.locator('.proof .db-trail').waitFor()
  assert.match(await p.locator('.proof').innerText(),/S02/)
  await p.screenshot({path:dir+'/proof'+width+'.png'})
  await click('查看图像')
  await p.locator('.timeViewer .frameView img').waitFor()
  assert.match(await p.locator('.timeViewer').innerText(),/5 \/ 6/)
  await click('关闭')
  await cards.first().click()
  await p.getByText(/病理原件 V1/).click()
  await p.locator('.timeViewer iframe').waitFor()
  await click('关闭')
  assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await p.getByLabel('关联依据',{exact:true}).selectOption('全部图片')
  await p.waitForTimeout(450)
  await p.screenshot({path:dir+'/catalog'+width+'.png'})
 }
 await click('数据治理');await click('身份关联');await click('身份异常')
 await p.locator('.two').waitFor()
 await click('质量治理');await click('隔离数据')
 await p.getByText(/DICOM 患者冲突/).waitFor()
 await click('标准化治理');await click('资源快照')
 assert.deepEqual(errors,[])
 console.log('PASS desktop catalog, frame attribution, pathology, quality, versions')
}catch(e){console.log(errors,(await p.locator('body').innerText()).slice(-600));throw e}
finally{await b.close()}
