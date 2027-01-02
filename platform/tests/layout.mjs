import {screenshotDir} from './screenshots.mjs'
const dir=screenshotDir('studio')
import {chromium} from 'playwright-core'
import assert from 'node:assert/strict'
const browser=await chromium.launch({channel:'msedge'})
const p=await browser.newPage({viewport:{width:1190,height:760},reducedMotion:'reduce'})
p.setDefaultTimeout(6000)
const errors=[]
p.on('pageerror',e=>errors.push(e.message))
const click=name=>p.getByRole('button',{name,exact:true}).first().click()
const go=name=>p.locator('.modnav button[title="'+name+'"]').click()
const ready=()=>p.locator('.research fieldset:not(:disabled)').waitFor()
try{
 await p.goto(process.env.BOARD_URL||'http://127.0.0.1:8773')
 await p.locator('.loginRow').first().click()
 await p.locator('.railFooter').waitFor()
 for(const width of [1190,1440,1920]){
  await p.setViewportSize({width,height:760})
  assert.ok(await p.evaluate(()=>{
   const footer=document.querySelector('.modnav .railFooter')
   const rail=footer.closest('.railScroll')
   rail.scrollTop=0
   const hidden=footer.getBoundingClientRect().top>=innerHeight-1
   rail.scrollTop=rail.scrollHeight
   const bottom=Math.abs(footer.getBoundingClientRect().bottom-innerHeight)<1
   rail.scrollTop=0
   return !document.querySelector('.topbar')&&hidden&&bottom&&
    footer.clientWidth===footer.scrollWidth&&['.railProduct','.env','.findMod','.org select','.identity','.leave'].every(s=>footer.querySelector(s))
  }))
 }
 await p.setViewportSize({width:1190,height:760})
 await click('收起导航')
 await click('切换模块')
 await p.getByLabel('查找模块').waitFor()
 await p.keyboard.press('Escape')
 await click('展开导航')
 await go('患者')
 await p.locator('tbody tr button').first().click()
 await p.locator('.locker .door').first().waitFor()
 assert.equal(await p.locator('.patientTabs .on').innerText(),'档案柜')
 assert.ok(await p.evaluate(()=>document.querySelector('.locker').getBoundingClientRect().bottom<=innerHeight))
 await p.screenshot({path:dir+'/cabinet.png'})
 await go('专病库')
 await click('字段明细')
 const rows=p.locator('.cells tbody tr')
 await rows.first().waitFor()
 assert.equal(await rows.count(),20)
 const first=await rows.first().innerText()
 await click('下一页')
 assert.notEqual(await rows.first().innerText(),first)
 await p.getByLabel('每页条数').selectOption('10')
 assert.equal(await rows.count(),10)
 assert.equal(await rows.first().innerText(),first)
 await p.getByLabel('跳转页码').selectOption({index:2})
 assert.equal(await p.getByLabel('跳转页码').inputValue(),'3')
 await p.getByLabel('状态',{exact:true}).selectOption({index:1})
 assert.ok(!await rows.count() || await p.getByLabel('跳转页码').inputValue()==='1')
 for(const [name,kind] of [['科研项目','项目'],['队列','队列'],['数据集','数据集']]){
  await go(name)
  await p.locator('.workTabs').waitFor()
  await ready()
  await p.locator('.workTabs button').first().click()
  const search=p.getByLabel('搜索'+kind)
  await search.fill('无此名称')
  assert.equal(await p.locator('button.workRow').count(),0)
  await search.clear()
  await p.locator('button.workRow').last().click()
  await ready()
  assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  if(name==='科研项目'){
   await click('项目成员');await p.getByText('负责人',{exact:true}).waitFor()
   await click('研究方案');await click('修订方案');await click('取消')
   await click('研究观察')
  }else{
   await click(name==='队列'?'预览入组':'预览样本')
   await p.locator('.results').waitFor()
  }
 }
 assert.deepEqual(errors,[])
 console.log('PASS layout')
}finally{await browser.close()}
