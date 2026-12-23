import {chromium} from 'playwright-core'
import assert from 'node:assert/strict'
import {mkdirSync} from 'node:fs'
const url=process.env.BOARD_URL||'http://127.0.0.1:8773'
const out='docs/ui/overview'
mkdirSync(out,{recursive:true})
const browser=await chromium.launch({channel:'msedge'})
const p=await browser.newPage({viewport:{width:1440,height:960},reducedMotion:'reduce'})
const errors=[]
p.on('pageerror',e=>{errors.push(e.message);console.log(e.message)})
p.on('response',r=>{if(!r.ok()&&r.url().includes('overview'))console.log(r.status(),r.url())})
p.setDefaultTimeout(7000)
const click=name=>p.getByRole('button',{name,exact:true}).first().click()
const ready=()=>p.locator('.boardMetrics').waitFor()
const shot=async name=>{
 await ready()
 await p.mouse.move(0,0);await p.waitForTimeout(850)
 await p.evaluate(()=>Promise.all([...document.images].map(i=>i.decode())))
 await p.screenshot({path:out+'/'+name+'.png',fullPage:true})
 assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name)
}
const drawer=async()=>{await p.locator('.detailHead').waitFor();return await p.locator('.detailHead>span').innerText()}
try{
 await p.goto(url);await p.locator('.loginRow').first().click()
 await shot('clinical')
 await p.setViewportSize({width:1920,height:1080});await shot('clinical-wide')
 await p.locator('.db-status button').first().click()
 assert.match(await drawer(),/292/);await click('关闭')
 await p.setViewportSize({width:1440,height:960})
 await click('6 个月');await ready()
 await p.locator('.db-metric').nth(1).click();assert.match(await drawer(),/292/)
 await click('下一页');await drawer();assert.equal(await p.locator('.detailLine').count(),20)
 await p.keyboard.press('Escape')
 await p.locator('.db-panel').filter({hasText:'患者资料覆盖'}).locator('svg path[fill="#427be8"],svg path[fill="#12b59b"]').first().click()
 await drawer();await shot('drill')
 await click('查看患者 ›');await p.locator('.patientBand').waitFor()
 await click('数据总览');await ready()
 await click('专病科研总览');await shot('research')
 await p.setViewportSize({width:1150,height:960})
 const stage=p.locator('.db-panel').filter({hasText:'临床 TNM 分期'})
 await p.waitForTimeout(500)
 const aligned=await stage.locator('[role=img] svg').evaluate(svg=>{
  const box=svg.getBoundingClientRect()
  const bounds=nodes=>{
   const rects=nodes.map(el=>el.getBoundingClientRect())
   const left=Math.min(...rects.map(r=>r.left)),right=Math.max(...rects.map(r=>r.right))
   const top=Math.min(...rects.map(r=>r.top)),bottom=Math.max(...rects.map(r=>r.bottom))
   return {left,right,top,bottom,x:(left+right)/2,y:(top+bottom)/2}
  }
  const ring=bounds([...svg.querySelectorAll('path')].filter(e=>e.getBoundingClientRect().height>60))
  const texts=[...svg.querySelectorAll('text')]
  const total=bounds(texts.filter(e=>e.getBoundingClientRect().left<ring.right))
  const legend=bounds(texts.filter(e=>e.getBoundingClientRect().left>=ring.right))
  return ring.left>box.left && ring.top>box.top && ring.bottom<box.bottom && legend.right<=box.right &&
   Math.abs(total.x-ring.x)<3 && Math.abs(total.y-ring.y)<5 && Math.abs(legend.y-ring.y)<3
 })
 assert.ok(aligned,'临床 TNM 圆环应完整显示，合计与图例应居中')
 await stage.screenshot({path:out+'/tnm.png'})
 await p.setViewportSize({width:1920,height:1080});await shot('research-wide')
 await p.locator('.assetLine').first().click();assert.match(await drawer(),/1 条/);await click('关闭')
 await p.setViewportSize({width:1440,height:960})
 await p.locator('.db-site button').nth(2).click()
 assert.match(await drawer(),/8 条/);await click('关闭')
 await p.locator('.db-ratios button').first().click()
 assert.match(await drawer(),/6 条/);await click('关闭')
 await p.getByLabel('患者性别').selectOption('女');await ready()
 assert.match(await p.locator('.db-metric').first().innerText(),/3/)
 await click('刷新');await ready();await click('全屏');await click('退出全屏')
 await p.setViewportSize({width:1190,height:714});await shot('research-small')
 await click('临床数据总览');await shot('clinical-small')
 await p.getByLabel('机构',{exact:true}).selectOption('H02');await ready()
 assert.match(await p.locator('.db-metric').first().innerText(),/5/)
 await p.getByLabel('机构',{exact:true}).selectOption('H03');await ready()
 assert.match(await p.locator('.db-metric').first().innerText(),/5/)
 await p.getByLabel('机构',{exact:true}).selectOption('IDC')
 await p.locator('.modnav').waitFor()
 assert.equal(await p.locator('.modnav button[title="数据总览"]').count(),0)
 assert.deepEqual(errors,[])
 console.log('PASS overview desktop')
}catch(e){console.log((await p.locator('body').innerText()).slice(0,320));throw e}
finally{await browser.close()}
