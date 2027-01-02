<script setup lang="ts">
import NavLink from '../../frontend/dashboard/NavLink.vue'
import Glyph from './Glyph.vue'
import {status} from './intake'
import workerURL from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import {computed,ref,onMounted,onBeforeUnmount,watch,nextTick,shallowRef} from 'vue'
import {api,type Session} from '../../frontend/api'
import type {Material} from './intake'
const props=defineProps<{row:Material;types:Record<string,string>;session:Session;identity:boolean;next:boolean}>()
const emit=defineEmits<{close:[];changed:[];identify:[];advance:[];review:[]}>()
type Person={id:number;patient_no:string;name:string;version:number}
type Detail={text:string;fields:{key:string;value:string;source:string;unit:string}[];version:number;log:{created:string;action:string;actor:string;note:string}[]}
const row=props.row,ctx=props.session.actor+':'+props.session.org,path='reviews/intake/item/'+row.id
const data=ref<Detail>(),tab=ref('识别文本'),note=ref(''),kind=ref(row.kind||'')
const error=ref(''),busy=ref(false),url=ref(''),mime=ref(''),people=ref<Person[]>([]),looked=ref(false)
const query=ref(row.patient_no||row.identity.names?.[0]||'')
const newName=ref(row.identity.names?.[0]||''),newSex=ref(row.identity.sexes?.[0]||''),newBorn=ref(row.identity.births?.[0]||'')
async function register(){
 const name=newName.value.trim(),sex=newSex.value,born=newBorn.value
 if(!name||!sex||!born||!confirm('在本系统新建患者 '+name+'？'))return
 const patient:Person=await api('patients','POST',{name,sex,born,code:row.identity.codes?.length===1?row.identity.codes[0]:''},ctx)
 const current=await api('reviews/identity/'+row.id,'GET',undefined,ctx)
 if(current.patient_id===patient.id){emit('changed');return}
 if(current.patient_id)throw Error('资料归属已更新，请重新核对')
 query.value=patient.patient_no;people.value=[patient]
 data.value=await api(path+'/detail','GET',undefined,ctx)
}

const allowed=computed(()=>(props.session.write||props.session.review)&&!row.locked&&!row.held&&['待复核','待关联'].includes(row.state))
const classification=computed(()=>row.disposition||row.held||(!row.kind||row.flags.includes('分类待确认')?'待复核':'已分类'))
const reasonDialog=ref<HTMLDialogElement>(),action=ref('')
function ask(value:string){
 action.value=value;note.value=''
 reasonDialog.value?.showModal()
}
let alive=true
async function run(fn:()=>Promise<void>){
 error.value='';busy.value=true
 try{await fn()}catch(e){error.value=(e as Error).message}finally{busy.value=false}
}
async function search(){
 people.value=[];looked.value=false
 const result=await api('patients?q='+encodeURIComponent(query.value.trim()),'GET',undefined,ctx)
 const term=query.value.trim().toLowerCase()
 people.value=result.items.filter((p:Person)=>p.name.toLowerCase().includes(term)||p.patient_no?.toLowerCase()===term);looked.value=true
}
async function load(){
 const result=await api(path+'/detail','GET',undefined,ctx)
 if(result.version!==row.version)throw Error('资料已更新，请关闭后刷新')
 data.value=result
 const response=await fetch('/api/v1/'+path+'/original?preview=true',{headers:{'X-Context':ctx}})
 if(!response.ok)throw Error('原件加载失败')
 const blob=await response.blob()
 if(!alive)return
 if(url.value)URL.revokeObjectURL(url.value)
 url.value=URL.createObjectURL(blob);mime.value=blob.type
 if(blob.type==='application/pdf'){
  const pdfjs=await import('pdfjs-dist')
  if(!alive)return
  pdfjs.GlobalWorkerOptions.workerSrc=workerURL
  task=pdfjs.getDocument({url:url.value,isEvalSupported:false})
  pdf.value=await task.promise
 }
 if(!alive)return
 if(blob.type==='application/pdf'||blob.type.startsWith('image/'))tab.value='原件'
 if(props.identity&&!row.patient_id&&query.value&&props.session.write)await search()
}
async function decide(action:string,p?:Person){
 if(p&&!confirm('将 '+row.filename+' 关联到 '+p.name+'（'+p.patient_no+'）？'))return
 await api(path+'/decision','POST',{action,version:data.value?.version??row.version,kind:kind.value,note:note.value,patient:p?.id,revision:p?.version},ctx)
 emit('changed')
}

const viewport=ref<HTMLElement>(),canvas=ref<HTMLCanvasElement>(),wide=ref(false)
const zoom=ref(100),page=ref(1),pdf=shallowRef<import('pdfjs-dist').PDFDocumentProxy>()
let task:import('pdfjs-dist').PDFDocumentLoadingTask|undefined
let paint:import('pdfjs-dist').RenderTask|undefined
let generation=0
async function draw(){
 const seq=++generation
 paint?.cancel()
 if(!pdf.value||tab.value!=='原件'||!canvas.value||!viewport.value)return
 try{
  const sheet=await pdf.value.getPage(page.value)
  if(!alive||seq!==generation||!canvas.value||!viewport.value)return
  const width=Math.max(200,viewport.value.clientWidth-36)*zoom.value/100
  const view=sheet.getViewport({scale:Math.min(width*1.6,3200)/sheet.getViewport({scale:1}).width})
  const el=canvas.value
  el.width=view.width;el.height=view.height;el.style.width=width+'px'
  paint=sheet.render({canvas:el,canvasContext:el.getContext('2d')!,viewport:view})
  await paint.promise
 }catch(e){if(alive&&seq===generation)error.value='无法渲染此页，可下载原件核对'}
}
const observer=new ResizeObserver(()=>draw())
watch([page,tab,zoom,pdf,canvas],()=>nextTick(draw))
watch([page,tab],()=>viewport.value?.scrollTo(0,0))
function escape(){
 if(busy.value)return
 if(wide.value)wide.value=false
 else emit('close')
}
defineExpose({escape})
onMounted(()=>{
 if(viewport.value)observer.observe(viewport.value)
 run(load)
})
onBeforeUnmount(()=>{
 alive=false;generation++;observer.disconnect();paint?.cancel();task?.destroy()
 if(url.value)URL.revokeObjectURL(url.value)
})
</script>
<template>
<section id="reader" :class="{wide}">
<div class="row tools"><button aria-label="上一页" :disabled="page<=1" @click="page--">‹</button>
<span>{{page}} / {{pdf?.numPages||1}} 页</span><button aria-label="下一页" :disabled="page>=(pdf?.numPages||1)" @click="page++">›</button>
<button v-if="url" @click="tab=tab==='原件'?'识别文本':'原件'">{{tab==='原件'?'识别文本':'原件'}}</button>
<span class="grow"/><button aria-label="缩小" :disabled="zoom<=50" @click="zoom-=25"><Glyph name="minus"/></button>
<button @click="zoom=100">{{zoom}}%</button><button aria-label="放大" :disabled="zoom>=300" @click="zoom+=25"><Glyph name="plus"/></button>
<button aria-label="切换全屏阅读" @click="wide=!wide"><Glyph name="expand"/></button></div>
<div id="viewport" ref="viewport" :class="{imaging:tab==='原件'&&mime.startsWith('image/')}">
<p v-if="busy&&!data">加载中…</p>
<pre v-else-if="tab==='识别文本'" :style="{fontSize:zoom*.15+'px'}">{{data?.text||'无可读文字'}}</pre>
<canvas v-else-if="pdf" ref="canvas" aria-label="报告原件"/>
<img v-else-if="url&&mime.startsWith('image/')" :src="url" alt="影像原件" :style="{width:zoom+'%'}">
<a v-else-if="url" :href="url" :download="row.filename">下载原件</a>
</div></section>
<aside id="info">
<div class="row"><h2>{{identity?'归属核对':'资料分类'}}</h2><span class="grow"/><span class="tag" :class="(identity?row.disposition||row.flags.length:classification!=='已分类')?'warn':'ok'">{{identity?status(row):classification}}</span></div>
<p v-if="error" role="alert">{{error}} <button @click="run(load)">重试读取</button></p>
<p v-if="busy" role="status">处理中…</p>
<p v-if="row.flags.length&&(identity||allowed)" class="reason">{{row.flags.join(' · ')}}</p>
<p v-if="identity||row.disposition">{{types[row.kind]||row.kind||'待分类'}}</p>
<p v-if="identity">原件与索引　{{row.identity.names?.join('、')||'—'}}　{{row.identity.sexes?.join('、')}}　{{row.identity.births?.join('、')}}</p>
<fieldset v-if="allowed||(!identity&&!row.disposition)" :disabled="!allowed||busy||!url||identity&&!session.write" :title="allowed?'':status(row)+' · 分类只读'">
<template v-if="row.disposition"><textarea v-model="note" placeholder="恢复依据"/><button :disabled="!note.trim()" @click="run(()=>decide('恢复'))">恢复复核</button></template>
<template v-else-if="identity&&!row.patient_id&&session.write">
<form class="row" @submit.prevent="run(search)"><input v-model="query" @input="people=[];looked=false" placeholder="姓名或系统编号"><button :disabled="!query.trim()">查询患者</button></form>
<div v-if="looked&&!people.length"><p>未找到患者</p>
<form class="row" @submit.prevent="run(register)">
<input v-model="newName" required maxlength="40" placeholder="患者姓名">
<select v-model="newSex" required aria-label="性别"><option value="">性别</option><option>男</option><option>女</option></select>
<input v-model="newBorn" type="date" required aria-label="出生日期">
<button>新建患者</button></form></div>
<div class="person" v-for="p in people">{{p.name}}　{{p.patient_no}}<button class="primary" @click="run(()=>decide('确认归属',p))">确认归属</button></div>
</template>
<template v-else-if="!identity">
<select v-model="kind" aria-label="调整资料分类"><option value="">选择分类</option><option v-if="row.kind&&!types[row.kind]" :value="row.kind" disabled>{{row.kind}}</option><option v-for="(label,k) in types" :value="k">{{label}}</option></select>
<button class="primary" :disabled="!types[kind]" @click="run(()=>decide('确认分类'))"><Glyph v-if="!allowed" name="lock"/>{{kind===row.kind?'确认分类':'保存分类'}}</button>
<div class="row secondary"><button v-for="act in ['隔离','排除']" @click="ask(act)"><Glyph :name="act==='隔离'?'shield':'exclude'"/>{{act}}</button></div>
</template>
</fieldset>
<dialog ref="reasonDialog" class="reasonDialog" :aria-label="action+'资料'" @cancel.stop>
<form @submit.prevent="reasonDialog?.close();run(()=>decide(action))">
<h2>{{action}}资料</h2><p>{{row.title||row.filename}}</p>
<textarea autofocus required v-model="note" rows="4" placeholder="填写处理依据" maxlength="500"/>
<div class="row"><button type="button" @click="reasonDialog?.close()">取消</button><button class="primary" :disabled="!note.trim()||busy">确认{{action}}</button></div>
</form></dialog>
<button v-if="session.review&&row.patient_id&&!row.disposition&&!row.flags.includes('分类待确认')" class="primary" @click="emit('review')">资料复核</button>
<details class="basic" :open="identity"><summary><Glyph name="scan"/>基础信息<Glyph name="down"/></summary>
<small>资料状态</small><p>{{status(row)}}</p>
<p v-if="row.flags.length&&!identity&&!allowed" class="reason">{{row.flags.join(' · ')}}</p><small>原始文件</small><p>{{row.filename}}</p><small>关联患者</small><p>{{row.name||'未关联'}}　{{row.patient_no||'—'}}</p>
<small>解析方式</small><p>{{row.method}}</p><a v-if="url" :href="url" :download="mime==='image/png'&&row.filename.toLowerCase().endsWith('.dcm')?row.filename+'.png':row.filename">下载当前预览</a>
<details><summary>字段明细　{{data?.fields.length}}</summary><div v-for="f in data?.fields"><small>{{f.key}}　{{f.source}}</small><p>{{f.value}} {{f.unit}}</p></div></details>
<details><summary>处理记录</summary><p v-for="e in data?.log">{{e.created}} UTC　{{e.actor}}　{{e.action}}　{{e.note}}</p><p v-if="!data?.log.length">暂无人工处理记录</p></details>
</details>
<NavLink v-if="!identity&&allowed&&!row.disposition&&!row.patient_id&&!row.flags.includes('分类待确认')" @click="emit('identify')">进入身份关联</NavLink>
<span class="grow"/><button :disabled="!next||busy" @click="emit('advance')"><Glyph name="right"/>下一项</button>
</aside>
</template>
