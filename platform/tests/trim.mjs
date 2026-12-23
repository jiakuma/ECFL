import {chromium} from 'playwright-core'
import assert from 'node:assert/strict'
import {mkdirSync} from 'node:fs'
const dir='docs/ui/trim'
mkdirSync(dir,{recursive:true})
const b=await chromium.launch({channel:'msedge'})
const p=await b.newPage({reducedMotion:'reduce'})
const errors=[]
p.on('pageerror',e=>errors.push(e.message))
p.setDefaultTimeout(8000)
const go=async(name,selector)=>{
 await p.locator('.modnav button[title="'+name+'"]').click()
 await p.locator(selector).first().waitFor()
 if(await p.locator('.research').count())await p.locator('.research fieldset:not(:disabled)').waitFor()
 await p.evaluate(()=>window.scrollTo(0,0))
}
const shot=async name=>{
 for(const width of [1190,1600]){
  await p.setViewportSize({width,height:900})
  await p.waitForTimeout(180)
  await p.screenshot({path:dir+'/'+name+width+'.png',fullPage:true})
  assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name)
 }
}
try{
 await p.goto(process.env.BOARD_URL||'http://127.0.0.1:8773')
 await p.locator('.loginRow').first().click()
 await go('资料','.fileList .line:not(.head)')
 await shot('files')
 const rows=p.locator('.fileList .line:not(.head)')
 assert.equal(await rows.count(),10)
 const start=await rows.first().innerText()
 await p.locator('.filePages button').last().click()
 assert.notEqual(await rows.first().innerText(),start)
 await p.getByLabel('资料每页条数').selectOption('20')
 assert.equal(await rows.count(),20)
 await p.locator('.formats [data-format="DCM"]').click()
 await p.getByText('展开',{exact:true}).first().click()
 await p.locator('.sheetFiles').first().waitFor()
 await p.locator('.formats [data-format="PDF"]').click()
 assert.equal(await p.getByLabel('资料页码').inputValue(),'1')
 await go('科研项目','.projectSections')
 await shot('projects')
 await go('队列','.results')
 await shot('cohorts')
 assert.equal(await p.locator('.workEmpty').count(),0)
 await go('科研助手','.library .prompt')
 await shot('assistant')
 await p.locator('.library .prompt').first().click()
 await p.getByText('查询结果',{exact:true}).waitFor()
 await shot('answer')
 assert.deepEqual(errors,[])
 console.log('PASS trim')
}finally{await b.close()}
