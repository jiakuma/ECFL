import {chromium} from 'playwright-core'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
const b=await chromium.launch({channel:'msedge'})
try{
 const p=await b.newPage({viewport:{width:1440,height:930},reducedMotion:'reduce'})
 const errors=[]
 p.on('pageerror',e=>{errors.push(e.message);console.log(e.message)})
 p.on('requestfailed',r=>errors.push(r.url().slice(0,120)))
 p.setDefaultTimeout(3500)
 await p.goto(pathToFileURL('../ECFL-素材库/大屏组件库/打开大屏组件库.html').href)
 await p.waitForTimeout(600)
 await p.screenshot({path:'.runtime/dashboard.png',fullPage:true})
 const click=name=>p.getByRole('button',{name,exact:true}).first().click()
 assert.equal(await p.locator('.db-panel [role=img] svg').count(),9)
 await p.evaluate(()=>Promise.all([...document.images].map(i=>i.decode())))
 const matrix=p.locator('.db-panel').filter({hasText:'资料覆盖矩阵'}).locator('svg')
 const cell=matrix.locator('path[fill="#427be8"]').first()
 await cell.click()
 await p.getByRole('dialog').getByText('已完成',{exact:true}).waitFor()
 await click('关闭')
 await click('近 14 天');await p.getByText('12/8',{exact:true}).first().waitFor()
 await p.locator('.db-metric').first().click()
 await p.getByRole('dialog').waitFor();await p.keyboard.press('Escape')
 await click('专病科研');await p.locator('.db-site button').nth(2).click()
 await p.getByText('217',{exact:true}).last().waitFor()
 await click('关闭')
 await click('运行监测');await p.locator('.db-list button').first().click();await click('关闭')
 await click('基础交互');await p.locator('.db-status button').first().click();await p.getByText('StatusTiles',{exact:true}).last().waitFor();await click('关闭');await p.locator('.db-ratios button').first().click();await p.getByText('RatioList',{exact:true}).last().waitFor();await click('关闭');await click('失败');await click('重试');await p.getByText('内容已加载').waitFor()
 await click('空数据');await p.getByText('暂无数据').waitFor()
 await click('全部组件');await click('刷新');await p.locator('.db-panel [role=img] svg').first().waitFor()
 await click('全屏');await click('退出全屏')
 await p.setViewportSize({width:1190,height:714});await p.waitForTimeout(400)
 assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
 assert.deepEqual(errors,[])
 console.log('PASS desktop components')
}finally{await b.close()}

