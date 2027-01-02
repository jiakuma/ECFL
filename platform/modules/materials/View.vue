<script setup lang="ts">
import NavLink from '../../frontend/dashboard/NavLink.vue'
import Icon from '../../frontend/Symbol.vue'
import {protect} from '../../frontend/leave'
import Batch from './Batch.vue'
import Aggregation from './Aggregation.vue'
import {inject,ref,nextTick,watch,onMounted,onUnmounted,computed} from 'vue'
import {api,type Session} from '../../frontend/api'
type Identity={id:number;code:string;name:string;version:number}
type Item={id:number;filename:string;size:number;status:string;created:string;patient:Identity|null}
defineOptions({panelLabel:'已提交资料'})
const props=defineProps<{session:Session;patient?:Identity}>()
const nav=inject<{open:(module:string,id?:number)=>void}>('intake.navigation')
const ctx=props.session.actor+':'+props.session.org
const items=ref<Item[]>([]),pending=ref<Item[]>([]),linked=ref(true)
const error=ref(''),message=ref(''),busy=ref(false),uploading=ref(false)
const picker=ref<HTMLInputElement>(),viewer=ref<HTMLDialogElement>(),choose=ref<HTMLDialogElement>()
const doc=ref<Item>(),source=ref(''),binding=ref(false),previewError=ref('')
const tags=ref<Record<string,unknown>>({})
const filter=ref(''),query=ref('')
const kind=ref(''),page=ref(1),size=ref(10)
const toolbar=ref<HTMLElement>()
const extension=(r:Item)=>r.filename.includes('.')?r.filename.split('.').pop()!.toUpperCase():'其他'
const types=computed(()=>[...new Set(items.value.map(extension))].sort())
const shown=computed(()=>items.value.filter(r=>(!kind.value||extension(r)===kind.value)&&(!filter.value||r.status===filter.value)&&[r.filename,r.patient?.name,r.patient?.code].some(v=>v?.toLowerCase().includes(query.value.trim().toLowerCase()))))
type Group={key:string;prefix:string;row:Item;files:Item[]}
const expanded=ref(new Set<string>())
const groups=computed(()=>{
 const map=new Map<string,Group>()
 for(const row of shown.value){
  const prefix=row.patient?row.filename.match(/^(.+)[-_]\d+\.dcm$/i)?.[1]:''
  const key=prefix?JSON.stringify([row.patient?.id,row.status,row.created.slice(0,10),prefix]):String(row.id)
  if(!map.has(key))map.set(key,{key,prefix:prefix||'',row,files:[]})
  map.get(key)!.files.push(row)
 }
 return [...map.values()]
})
const pages=computed(()=>Math.max(1,Math.ceil(groups.value.length/size.value)))
function turnPage(n:number){
 page.value=n
 expanded.value.clear()
 nextTick(()=>toolbar.value?.scrollIntoView({block:'nearest'}))
}
const formats=computed(()=>types.value.map(type=>({type,count:items.value.filter(i=>extension(i)===type).length})))
function toggle(key:string){
 if(expanded.value.has(key))expanded.value.delete(key)
 else expanded.value.add(key)
}
watch([kind,filter,query,items],()=>{page.value=1;expanded.value.clear()})
const target=props.patient?'?patient_id='+props.patient.id:''
const controller=new AbortController()
let alive=true
async function load(){
  busy.value=true;error.value=''
  try{
    const data=await api('imports'+target,'GET',undefined,ctx)
    items.value=data.items;linked.value=data.can_verify
    if(props.patient&&props.session.write)pending.value=(await api('imports?unbound=true','GET',undefined,ctx)).items
  }catch(e:any){error.value=e.message}
  finally{busy.value=false}
}
async function binary(path:string,file?:File){
  const headers:Record<string,string>={'X-Context':ctx,'X-ECFL':'demo'}
  if(file){headers['X-Filename']=encodeURIComponent(file.name);headers['Content-Type']='application/pdf'}
  const res=await fetch('/api/v1/'+path,{method:file?'POST':'GET',headers,body:file,signal:controller.signal})
  if(res.status===401)window.dispatchEvent(new Event('expired'))
  if(!res.ok){
    const data=await res.json().catch(()=>null)
    throw Error(typeof data?.detail==='string'?data.detail:'请求失败，请重试')
  }
  return res
}
type Task={file:File;state:string;failure:string}
const tasks=ref<Task[]>([])
const failed=computed(()=>tasks.value.filter(t=>t.failure))
const finished=computed(()=>tasks.value.filter(t=>!['等待','上传中'].includes(t.state)).length)
protect(()=>uploading.value?'上传仍在进行，离开将停止后续文件，已提交的文件会保留':'')
function upload(){
  if(!picker.value?.files?.length||uploading.value)return
  tasks.value=Array.from(picker.value.files,file=>({file,state:'等待',failure:''}))
  picker.value.value=''
  send(tasks.value)
}
async function send(list:Task[]){
  if(uploading.value)return
  uploading.value=true;error.value='';message.value=''
  for(const t of list){t.state='等待';t.failure=''}
  const path='imports'+target+(props.patient?'&version='+props.patient.version:'')
  try{
    for(const task of list){
      if(!alive)break
      task.state='上传中'
      try{
        const file=task.file
        if(!/\.pdf$/i.test(file.name)||!file.size)throw Error('请选择非空 PDF 文件')
        if(file.size>20*1024*1024)throw Error('文件不能超过 20 MB')
        const data=await (await binary(path,file)).json()
        task.state=data.duplicate?'已存在相同文件，未重复添加':props.patient?'已提交':'待关联'
      }catch(e:any){task.failure=e.message;task.state='失败'}
    }
    if(alive)await load()
  }finally{uploading.value=false}
}
function release(){
  tags.value={}
  if(source.value)URL.revokeObjectURL(source.value)
  source.value='';doc.value=undefined;previewError.value=''
}
async function open(item:Item,bind=false){
  release()
  doc.value=item;binding.value=bind
  viewer.value?.showModal()
  try{
    if(/\.dcm$/i.test(item.filename)){
      const result=await api('imports/'+item.id,'GET',undefined,ctx)
      if(doc.value?.id===item.id)tags.value=result.dicom
    }
    const blob=await (await binary('files/'+item.id+'/content')).blob()
    if(alive&&doc.value?.id===item.id)source.value=URL.createObjectURL(blob)
  }catch(e:any){if(doc.value?.id===item.id)previewError.value=e.message}
}
async function confirmBind(){
  if(!doc.value||!props.patient)return
  busy.value=true
  try{
    await api('imports/'+doc.value.id+'/bind','POST',{patient_id:props.patient.id,version:props.patient.version},ctx)
    message.value="已关联至 "+props.patient.name+" · "+props.patient.code;viewer.value?.close();choose.value?.close()
    if(alive)await load()
  }catch(e:any){previewError.value=e.message}
  finally{busy.value=false}
}
onMounted(()=>{if(props.patient)load()})
onUnmounted(()=>{alive=false;controller.abort();release()})
</script>
<template>
<Aggregation v-if="!patient" :session="session"/>
<section v-else class="fileCenter" :class="{embedded:patient}">
<div class="row" :class="{studioHeading:!patient}"><img v-if="!patient" class="pageArt" src="/studio/H05.webp" alt=""><component :is="patient?'h2':'h1'">{{patient?'已提交资料':'数据汇聚'}}</component><span class="grow"/>
<template v-if="session.write">
<NavLink v-if="!patient&&nav" @click="nav.open('governance')">数据解析</NavLink>
<Batch v-if="!patient" :ctx="ctx" @refresh="load"/>
<button v-if="patient&&pending.length" @click="choose?.showModal()">关联已有资料（{{pending.length}}）</button>
<input ref="picker" type="file" :multiple="!!patient" accept=".pdf,application/pdf" hidden @change="upload">
<button :class="{primary:!patient}" :disabled="uploading||busy" @click="picker?.click()">{{uploading?'正在上传…':'＋ 上传 PDF'}}</button>
</template></div>
<div class="fileDesk"><aside class="formats"><strong>文件分类</strong>
<button @click="kind=''" :aria-pressed="!kind"><Icon name="materials"/>全部文件<span>{{items.length}}</span></button>
<button v-for="f in formats" :data-format="f.type" @click="kind=f.type" :aria-pressed="kind===f.type"><Icon :name="f.type==='DCM'?'scan':'file'"/>{{f.type==='DCM'?'DICOM':f.type}}<span>{{f.count}}</span></button>
</aside><div class="fileList">
<div class="row toolbar" ref="toolbar"><input v-model="query" type="search" placeholder="文件名、姓名或院内编号" aria-label="搜索资料">
<button v-if="query||filter||kind" @click="query=kind=filter=''">清除筛选</button><span class="grow"/><select aria-label="文件类型" v-model="kind"><option value="">全部格式</option><option v-for="type in types">{{type}}</option></select><select aria-label="资料状态" v-model="filter"><option value="">全部状态</option><option v-for="k in [...new Set(items.map(r=>r.status))]">{{k}}</option></select></div>
<section class="queue" v-if="tasks.length"><div class="row"><strong role="status">已处理 {{finished}} / {{tasks.length}}</strong><span v-if="failed.length">失败 {{failed.length}}</span><span class="grow"/>
<button v-if="failed.length" :disabled="uploading" @click="send(failed)">重试失败项</button><button :disabled="uploading" @click="tasks=[]">收起记录</button></div>
<div class="log"><div class="row" v-for="t in tasks"><span class="grow">{{t.file.name}}</span><small :class="{bad:t.failure}">{{t.failure||t.state}}</small></div></div></section>
<p v-if="!linked"><small>患者模块未启用，仅显示待关联资料</small></p>
<p role="alert" v-if="error">{{error}} <button @click="load">刷新</button></p>
<p v-if="message" role="status">{{message}}</p>
<div class="line head"><span>文件名称</span><span v-if="!patient">患者</span><span class="stamp">提交日期</span><span>状态</span><span></span></div>
<template v-for="{row:item,files,key,prefix} in groups.slice((page-1)*size,page*size)" :key="key">
<div class="line" :class="{groupRow:files.length>1}">
<button v-if="files.length>1" class="file bundle" :aria-expanded="expanded.has(key)" @click="toggle(key)"><Icon name="layers"/><span>{{prefix}}<small>DICOM　·　{{files.length}} 份文件</small></span></button>
<button v-else class="file" :data-format="extension(item)" @click="open(item)"><Icon :name="extension(item)==='DCM'?'scan':'file'"/><span>{{item.filename}}</span></button>
<span v-if="!patient">{{item.patient?.name||'—'}} <small>{{item.patient?.code}}</small></span>
<span class="stamp">{{new Date(item.created.replace(' ','T')+'Z').toLocaleDateString('sv-SE')}}</span>
<span class="fileState" :data-state="item.status">{{item.status}}</span><button v-if="files.length>1" @click="toggle(key)">{{expanded.has(key)?'收起':'展开'}}</button><button v-else @click="open(item)">原文</button></div>
<div class="sheetFiles" v-if="files.length>1&&expanded.has(key)">
<button class="file" v-for="file in files" :key="file.id" @click="open(file)"><Icon name="scan"/><span>{{file.filename}}</span><small>{{Math.ceil(file.size/1024)}} KB　›</small></button>
</div></template>
<p class="empty" v-if="!shown.length&&!error">{{busy?'加载中…':'暂无记录'}}</p>
<div v-if="groups.length" class="row filePages">
<select aria-label="资料每页条数" v-model.number="size" @change="turnPage(1)"><option v-for="n in [10,20,30]" :value="n">{{n}} 条 / 页</option></select>
<button :disabled="page<=1" @click="turnPage(page-1)">上一页</button>
<select aria-label="资料页码" :value="page" @change="turnPage(Number(($event.target as HTMLSelectElement).value))"><option v-for="n in pages" :value="n">{{n}} / {{pages}}</option></select>
<button :disabled="page>=pages" @click="turnPage(page+1)">下一页</button>
</div>
</div></div>
<dialog ref="choose" aria-label="待关联资料"><div class="row"><b>待关联资料</b><span class="grow"/><button @click="choose?.close()">关闭</button></div>
<button class="pick" v-for="item in pending" :key="item.id" @click="choose?.close();open(item,true)">{{item.filename}}</button></dialog>
<dialog class="reader" ref="viewer" @close="release" aria-label="PDF 原文">
<div class="row"><b>{{doc?.filename}}</b><small v-if="doc?.patient">{{doc.patient.name}}　{{doc.patient.code}}</small><span class="grow"/>
<a v-if="source" :href="source" :download="doc?.filename">下载原文</a>
<button @click="viewer?.close()">关闭</button></div>
<p role="alert" v-if="previewError">{{previewError}}</p>
<div v-if="Object.keys(tags).length" style="overflow:auto;overflow-wrap:anywhere"><p v-for="(value,k) in tags" :key="k"><small>{{k}}　</small>{{value}}</p></div>
<div v-if="source&&/\.(png|jpe?g)$/i.test(doc?.filename||'')" style="overflow:auto"><img :src="source" style="width:100%" alt="报告原图"></div>
<p v-else-if="source&&/\.(dcm|docx|xlsx)$/i.test(doc?.filename||'')">原件可下载查看</p>
<iframe v-else-if="source" title="PDF 原文" :src="source"></iframe>
<p v-else-if="!previewError">加载中…</p>
<div v-if="binding&&patient" class="row"><b>{{patient.name}}　{{patient.code}}</b><span class="grow"/><button class="primary" :disabled="busy||!source||!!previewError" @click="confirmBind">确认关联</button></div>
</dialog></section></template>
<style scoped>
.fileDesk{display:grid;grid-template-columns:198px minmax(0,1fr);gap:22px;margin-top:20px}
.formats{border-right:1px solid var(--line);padding-right:15px}
.formats strong{display:block;padding:10px 12px;color:var(--muted);font-size:13px}
.formats button{display:flex;align-items:center;width:100%;gap:10px;color:var(--ink);padding-block:12px}
.formats button[aria-pressed=true]{background:#e6f4f0;color:var(--tea);font-weight:600}
.formats span{margin-left:auto;font-size:13px}
.fileCenter .toolbar{margin:0 0 14px;gap:10px;flex-wrap:wrap}
.fileCenter .filePages{justify-content:flex-end;gap:10px;margin-top:14px}

@media(min-width:1141px){
 .fileCenter:not(.embedded) .fileDesk{display:block}
 #main .fileCenter:not(.embedded) .formats{display:flex;flex-wrap:wrap;gap:8px;padding:0;border:0;background:none;margin-bottom:16px}
 .fileCenter:not(.embedded) .formats strong,.fileCenter:not(.embedded) select[aria-label="文件类型"]{display:none}
 #main .fileCenter:not(.embedded) .formats button{width:auto;padding:9px 16px;border-radius:9px;background:#f6f8fc}
 #main .fileCenter:not(.embedded) .formats button[aria-pressed=true]{color:#2355c5;background:#e6efff;box-shadow:inset 0 0 0 1px #c9dbff}
 .formats span{font-variant-numeric:tabular-nums}
}
.fileCenter .line{grid-template-columns:minmax(180px,1.7fr) minmax(145px,1fr) 106px 76px 60px;padding:7px 12px;gap:10px}
.fileCenter.embedded .line{grid-template-columns:minmax(160px,1fr) 120px 85px 64px}
.line>span small,.bundle small{display:block;margin-top:3px}
.fileCenter .line.head{padding-block:11px}
.fileCenter .line:not(.head):hover{background:#f6fafb}
.fileCenter .line button{background:transparent}
.fileCenter .bundle{font-weight:600}.bundle small{font-weight:400}
.sheetFiles{padding:6px 20px;max-height:265px;overflow:auto;background:#f4f8fa}
.sheetFiles .file{display:flex;align-items:center;gap:10px;width:100%;font:13px Consolas,monospace;background:transparent;padding:9px}
.sheetFiles span{flex:1;overflow-wrap:anywhere}.sheetFiles small{white-space:nowrap}
.sheetFiles button:hover{background:white}
@media(max-width:1140px){.fileDesk{display:block}.formats{display:none}}
@media(max-width:840px){.fileCenter .line,.fileCenter.embedded .line{grid-template-columns:minmax(0,1fr) 64px 55px;gap:5px;padding:6px}.stamp{display:none}.fileCenter:not(.embedded) .line>span:nth-child(2){grid-column:1;grid-row:2}.fileCenter:not(.embedded) .line.head>span:nth-child(2){display:none}}

.queue{background:var(--wash);padding:12px 18px;border-radius:8px;margin-block:14px}.log{max-height:175px;overflow:auto}.log .row{padding:8px 0;border-top:1px solid var(--line);overflow-wrap:anywhere}.bad{color:#a33b23}
.embedded{border-top:1px solid var(--line);margin-top:36px;padding-top:20px}
h2{font-size:17px}.toolbar{margin:26px 0}.toolbar input{width:min(360px,100%)}
.line{display:grid;grid-template-columns:2fr 1.4fr 140px 76px 64px;align-items:center;gap:14px;border-bottom:1px solid var(--line);padding:10px 14px;overflow-wrap:anywhere}
.embedded .line{grid-template-columns:2fr 140px 76px 64px}
.head{color:var(--muted);background:#f6f9f8;margin-top:12px;font-size:14px;padding-block:15px}
.file,.pick{text-align:left;padding:10px 0;overflow-wrap:anywhere}.pick{display:block;width:100%;border-bottom:1px solid var(--line)}
button,a{color:var(--tea)}button.primary{color:white}.empty{text-align:center;padding:38px;color:var(--muted)}
dialog{width:min(500px,96vw);border:none;padding:20px;border-radius:10px;color:var(--ink)}dialog::backdrop{background:#14242a88}
.reader[open]{width:min(1100px,96vw);height:92vh;display:flex;flex-direction:column;gap:12px}
iframe{border:none;width:100%;flex:1}b{overflow-wrap:anywhere}
@media(max-width:700px){.stamp{display:none}.line,.embedded .line{grid-template-columns:1fr 60px 55px;gap:5px;padding:8px 2px;font-size:14px}
.line:not(.embedded .line)>span:nth-child(2){grid-column:1;grid-row:2}.line.head:not(.embedded .line)>span:nth-child(2){display:none}.toolbar .grow{display:none}}
</style>
