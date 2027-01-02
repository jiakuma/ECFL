// Mutating checks must run against a disposable database prepared for relation governance.
import {chromium} from 'playwright-core'
import assert from 'node:assert/strict'
import {screenshotDir} from './screenshots.mjs'
const base=process.env.RELATION_TEST_URL
assert.ok(base,'RELATION_TEST_URL must point to the disposable service')
const dir=screenshotDir('relations')
const b=await chromium.launch({channel:'msedge'})
try{
 const p=await b.newPage({viewport:{width:1440,height:920},reducedMotion:'reduce'})
 p.setDefaultTimeout(15000)
 const errors=[]
 p.on('pageerror',e=>errors.push(e.message))
 const click=name=>p.getByRole('button',{name,exact:true}).first().click()
 await p.goto(base)
 await p.locator('.loginRow').filter({hasText:'患者与资料'}).click()
 await click('数据治理')
 await p.locator('#governanceMenu').getByRole('button',{name:'资料关联',exact:true}).click()
 await p.locator('.relation-overview .major').waitFor()
 const confirmed=Number(await p.locator('.relation-overview .major').textContent())
 assert.ok(confirmed>0)
 assert.equal(await p.locator('.relations-page .directory tbody tr').count(),2)
 for(const width of [1190,1440,1920]){
  await p.setViewportSize({width,height:920})
  assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  const box=await p.locator('.relation-overview').boundingBox()
  const filter=await p.locator('.relation-overview .filters').boundingBox()
  assert.ok(filter.x>=box.x&&filter.x+filter.width<=box.x+box.width+1)
 }
 await p.setViewportSize({width:1440,height:920})
 await p.screenshot({path:dir+'/overview.png',timeout:30000})
 await p.locator('.directory tbody tr').first().getByRole('button',{name:'关联工作区',exact:true}).click()
 await p.locator('.editor .vue-flow__node').first().waitFor()
 assert.equal(await p.locator('.editor').count(),1)
 const patient=await p.getByLabel('工作区患者').inputValue()
 const response=await p.request.get(base+'/api/v1/relations/patients/'+encodeURIComponent(patient)+'/workspace',
  {headers:{'X-ECFL':'demo','X-Context':'chen:a'}})
 const workspace=await response.json()
 const specimen=workspace.nodes.find(n=>n.kind==='标本')
 await p.locator('[data-node="o:'+specimen.id+'"]').click({force:true})
 await click('定位原件')
 const original=p.getByRole('dialog',{name:'原件阅览'})
 await original.locator('.original-text mark').waitFor()
 assert.ok((await original.locator('.original-text mark').textContent()).includes('取材号'))
 await original.getByRole('button',{name:'关闭',exact:true}).click()
 const link=workspace.edges.find(e=>e.decision==='确认')
 const path=p.locator('.vue-flow__edge[data-id="'+link.id+'"] path').first()
 const point=await path.evaluate(el=>{
  for(let fraction=.05;fraction<1;fraction+=.05){
   const q=el.getPointAtLength(el.getTotalLength()*fraction)
   const v=new DOMPoint(q.x,q.y).matrixTransform(el.getScreenCTM())
   if(document.elementFromPoint(v.x,v.y)?.closest('.vue-flow__edge')===el.closest('.vue-flow__edge'))return {x:v.x,y:v.y}
  }
  return null
 })
 assert.ok(point,'confirmed edge has a visible interactive segment')
 await p.mouse.click(point.x,point.y)
 await click('解除关联')
 await click('保存')
 const saveDialog=p.getByRole('dialog').filter({hasText:'保存修改'})
 await p.getByLabel('核对依据').fill('前端验证，对照原件解除该文件关联')
 await click('确认保存')
 await p.getByText('已保存',{exact:true}).waitFor()
 await p.locator('.deskNav').getByRole('button',{name:'资料总览',exact:true}).click()
 await p.waitForFunction(value=>Number(document.querySelector('.relation-overview .major')?.textContent)===value,confirmed-1)
 assert.equal(Number(await p.locator('.relation-overview .major').textContent()),confirmed-1)
 await p.locator('.directory tbody tr').first().getByRole('button',{name:'关联工作区',exact:true}).click()
 await p.locator('.editor .vue-flow__node').first().waitFor()
 await p.getByRole('button',{name:'修改记录',exact:true}).click()
 await p.getByText('前端验证，对照原件解除该文件关联',{exact:true}).waitFor()
 await p.getByRole('dialog').filter({hasText:'修改记录'}).getByRole('button',{name:'关闭',exact:true}).click()
 const options=await p.getByLabel('工作区患者').locator('option').evaluateAll(nodes=>nodes.map(n=>n.value))
 await p.getByLabel('工作区患者').selectOption(options.find(number=>number!==patient))
 await p.locator('.tools .no').filter({hasText:options.find(number=>number!==patient)}).waitFor()
 assert.equal(await p.locator('dialog.original[open]').count(),0)
 await p.screenshot({path:dir+'/workspace.png',timeout:30000})
 assert.deepEqual(errors,[])
 console.log('PASS relation overview, real graph, source location, save, history, patient switch')
}finally{await b.close()}
