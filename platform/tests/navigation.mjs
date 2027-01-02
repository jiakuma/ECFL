import {chromium} from 'playwright-core'
import {pathToFileURL} from 'node:url'
import {resolve} from 'node:path'
import assert from 'node:assert/strict'
const browser=await chromium.launch({channel:'msedge'})
try{
 const p=await browser.newPage({viewport:{width:1440,height:930}})
 const errors=[];p.on('pageerror',e=>errors.push(e.message))
 await p.goto(pathToFileURL(resolve('../ECFL-素材库/大屏组件库/跳转组件.html')).href)
 await p.getByRole('button',{name:'查看治理进展',exact:true}).click()
 await p.getByRole('heading',{name:'数据解析',exact:true}).waitFor()
 await p.getByRole('button',{name:'返回数据汇聚',exact:true}).click()
 await p.getByRole('heading',{name:'数据汇聚',exact:true}).waitFor()
 assert.equal(await p.getByRole('button',{name:'查看患者档案'}).isDisabled(),true)
 await p.getByRole('link',{name:'查看组件用法'}).click()
 assert.ok(p.url().endsWith('#example'))
 for(const label of await p.locator('.ecfl-nav-link').allTextContents())assert.doesNotMatch(label,/[→←↗↖↘↙‹›]/)
 const link=p.getByRole('button',{name:'身份核对',exact:true});await link.focus()
 assert.equal(await link.evaluate(e=>e===document.activeElement),true)
 if(process.env.NAVIGATION_TEST_URL){
  await p.goto(process.env.NAVIGATION_TEST_URL);await p.locator('.loginRow').first().click()
  await p.getByRole('button',{name:'数据汇聚',exact:true}).first().click()
  await p.locator('.batchList tbody tr').first().waitFor()
  const data=await p.evaluate(async()=>{const s=await (await fetch('/api/v1/session')).json();return (await fetch('/api/v1/reviews/intake',{headers:{'X-Context':s.actor+':'+s.org}})).json()})
  const first=data.batches[0]
  assert.ok(['已完成','未完成'].includes(first.governance_status))
  assert.equal(await p.locator('.batchState').first().innerText(),first.governance_status)
  assert.equal(await p.locator('.metric strong').first().innerText(),String(data.batches.filter(b=>b.completed).length))
  assert.deepEqual(await p.getByLabel('批次治理状态').locator('option').allTextContents(),['全部状态','已完成','未完成'])
  await p.getByLabel('批次治理状态').selectOption({label:'已完成'})
  assert.equal(await p.locator('.batchList tbody tr').count(),data.batches.filter(b=>b.completed).length)
  await p.getByLabel('批次治理状态').selectOption('')
  for(const width of [1190,1440,1920]){await p.setViewportSize({width,height:930});assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth),width)}
  await p.locator('.batchList tbody tr').first().getByRole('button',{name:'查看治理进展',exact:true}).click()
  await p.getByLabel('当前批次').locator('option[value="'+first.id+'"]').waitFor({state:'attached'})
  assert.equal(await p.getByLabel('当前批次').inputValue(),String(first.id))
  assert.equal(await p.locator('.deskNav nav button').allTextContents().then(x=>x.join('|')),'资料总览')
  for(const label of await p.locator('.ecfl-nav-link').allTextContents())assert.doesNotMatch(label,/[→←↗↖↘↙‹›]/)
  await p.getByRole('button',{name:'数据汇聚',exact:true}).last().click()
  await p.locator('.batchList tbody tr').first().waitFor()
 }
 assert.deepEqual(errors,[])
 console.log('PASS reusable navigation, disabled link, keyboard focus, batch status and parsing tabs')
}finally{await browser.close()}
