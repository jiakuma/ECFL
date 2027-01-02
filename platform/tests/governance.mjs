import {chromium} from 'playwright-core'
import assert from 'node:assert/strict'
const browser=await chromium.launch({channel:'msedge'})
const errors=[]
try{
 for(const role of ['患者与资料','复核与发布','甲医院 · 只读']){
  const p=await browser.newPage({viewport:{width:1190,height:760}})
  p.setDefaultTimeout(12000)
  p.on('pageerror',e=>errors.push(e.message))
  const click=name=>p.getByRole('button',{name,exact:true}).first().click()
  await p.goto(process.env.BOARD_URL||'http://127.0.0.1:8773')
  await p.locator('.loginRow').filter({hasText:role}).click()
  if(role!=='复核与发布')await click('数据治理')
  await p.locator('.intake').waitFor()
  await p.locator('#governanceMenu button').first().waitFor()
  assert.equal(await p.locator('.govTabs').count(),0)
  assert.deepEqual(await p.locator('#governanceMenu button').evaluateAll(els=>els.map(e=>e.title)),role==='复核与发布'?['数据解析','身份关联','复核发布']:['数据解析','身份关联','资料关联','标准化治理','质量治理'])
  if(role!=='甲医院 · 只读')await p.locator('.intake tbody tr').first().waitFor()
  console.log(role,await p.getByLabel('当前批次').inputValue())
  if(role==='患者与资料'){
   for(const width of [1190,1440,1920]){
    await p.setViewportSize({width,height:800})
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
    assert.ok(await p.evaluate(()=>{
     const nav=document.querySelector('.modnav')
     const labels=[...nav.querySelectorAll('nav>button>span:first-of-type')].map(el=>el.getBoundingClientRect().left)
     return Math.max(...labels)-Math.min(...labels)<1&&Math.abs(nav.getBoundingClientRect().right-document.querySelector('.intake').getBoundingClientRect().left)<1&&!document.querySelector('.deskNav h1')
    }))
    if(process.env.SNAP_DIR)await p.screenshot({path:process.env.SNAP_DIR+'/gov'+width+'.png'})
   }
  }
  if(role==='甲医院 · 只读'){
   await click('标准化治理')
   await p.locator('.registry table tbody tr').first().waitFor()
   assert.equal(await p.getByRole('button',{name:'调整字段'}).count(),0)
  }else{
   if(role==='患者与资料'){
    await p.getByLabel('资料类型').selectOption('内镜报告')
    await p.locator('.directory tbody tr').first().click()
    await p.locator('#viewport canvas').waitFor()
    assert.ok(await p.locator('dialog.browse[open]').evaluate(el=>{
     const r=el.getBoundingClientRect()
     return !r.x&&!r.y&&r.width===innerWidth&&r.height===innerHeight
    }))
    await click('切换全屏阅读')
    await p.keyboard.press('Escape')
    await p.locator('.browse .queue').waitFor()
    await click('放大')
    await p.getByRole('button',{name:'125%'}).waitFor()
    await p.keyboard.press('Escape')
    await click('身份关联')
    await p.locator('.stripes').first().waitFor()
    await p.locator('.directory tbody tr').first().click()
    await p.getByText('患者资料',{exact:true}).first().waitFor()
    await click('数据解析')
    const type=p.locator('.intake select[aria-label="资料类型"]')
    await type.selectOption('CT 影像')
    await p.locator('.directory tbody tr').first().click()
    await p.locator('.intake #viewport img').waitFor()
    await p.keyboard.press('Escape')
   }
   await click('批次记录')
   await p.locator('.gov .box tbody tr').filter({has:p.locator('td:nth-child(3)').filter({hasText:/[1-9]/})}).first().getByRole('button',{name:'查看详情'}).click()
   await p.locator('.taskBody tbody tr').first().waitFor()
   if(role==='复核与发布'){
    assert.equal(await p.getByRole('button',{name:'标准化治理'}).count(),0)
    await click('查看复核')
    await p.getByText('原件',{exact:true}).first().waitFor()
   }else{
    const snap=async name=>{
     if(process.env.SNAP_DIR)await p.screenshot({path:process.env.SNAP_DIR+'/task-'+name+'.png'})
     assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
    }
    await p.setViewportSize({width:1190,height:760})
    await snap('raw')
    await p.getByLabel('资料类型',{exact:true}).selectOption('CT 切片')
    await click('查看原件')
    await p.locator('.preview img').waitFor()
    await p.keyboard.press('Escape')
    await click('治理结果')
    if(await p.getByLabel('明细筛选').inputValue()==='仅有变化'){
     assert.ok(await p.locator('td.changed').count())
    }
    await p.getByLabel('明细筛选').selectOption('')
    if(process.env.TEST_RECHECK==='1'){
     for(let i=0;i<2;i++){
      await click('重新核验并保存版本')
      await p.getByText('V'+(i+1),{exact:true}).first().waitFor()
      await p.waitForFunction(n=>document.querySelectorAll('.taskBody tbody tr').length===n,i+1)
     }
     await click('字段对比')
    }
    await p.getByLabel('明细筛选').selectOption('仅有变化')
    await snap('diff')
    await click('影像关联')
    await p.locator('.taskBody tbody tr').first().waitFor()
    await click('治理过程')
    await snap('process')
    await click('操作记录')
    await p.locator('.taskBody tbody tr').first().waitFor()
    await click('当前问题')
    await click('数据异常 ›')
    await p.getByText('字段依据',{exact:true}).waitFor()
    await p.keyboard.press('Escape')
    await click('返回任务')
    await p.locator('.taskBody tbody tr').first().waitFor()
    await click('质量治理')
    assert.deepEqual(await p.locator('.govOptions button').allTextContents(),['数据异常','隔离数据'])
    await click('身份关联');await click('身份异常')
    await p.locator('.two').waitFor()
    await click('资料关联')
    await p.locator('.links').waitFor()
    await click('查看依据')
    await p.locator('.proof').waitFor()
    await p.keyboard.press('Escape')
    await p.getByLabel('关联范围').selectOption('全部内镜图片')
    await p.locator('.links tbody tr').first().waitFor()
    await click('质量治理');await click('隔离数据')
    await p.getByPlaceholder('搜索来源、文件或原因').waitFor()
   }
  }
  await p.close()
 }
 assert.deepEqual(errors,[])
 console.log('PASS governance roles and navigation')
}finally{await browser.close()}
