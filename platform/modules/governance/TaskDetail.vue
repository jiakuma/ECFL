<script setup lang="ts">
import NavLink from '../../frontend/dashboard/NavLink.vue'
import {computed,onMounted,onBeforeUnmount,ref,watch} from 'vue'
import {api,type Session} from '../../frontend/api'
import {DetailDrawer} from '../../frontend/dashboard'

type FileRow={mid:number;title:string;kind:string;system:string;day:string;at:string;index?:string;row?:number;path:string
 patient?:string;code?:string;state:string;version:number|null;review:number|null;preview?:string;parsed:boolean
 method?:string;flags?:string[];fields:{label:string;raw:string;unit:string;source:string}[]}
type Issue={subject:string;category:string;reason:string;title:string}
type Change={mid:number;label:string;raw:string;rawUnit:string;before:string;value:string;unit:string;changed:boolean;state:string;method:string;source:string}
type Summary={files:number;published:number;parsed:number;changed:number;paired:number;problems:number;dictionary:number|null}
type Detail={task:{name:string;created?:string;patients:number;items:FileRow[];issues:Issue[];history:{at:string;states:Record<string,number>;problems:number}[]}
 summary:Summary;versions:(Summary&{version:number;at:string})[];changes:Change[]
 logs:{mid:number;action:string;actor:string;created:string;note:string}[]
 links:{mid:number;paired:boolean;sites:string[];samples:string[];labels:string[];reason:string}[]}
const props=defineProps<{id:number;session:Session;initial:string;stage?:number}>()
const emit=defineEmits<{back:[];handle:[target:string,key:string,item:FileRow|undefined,stage:number]}>()
const context=props.session.actor+':'+props.session.org
const data=ref<Detail>(),error=ref(''),busy=ref(false)
const stage=ref(props.stage??(props.initial==='存在问题'?1:0))
const task=computed(()=>data.value?.task)
const files=computed(()=>task.value?.items||[])
const byId=computed(()=>Object.fromEntries(files.value.map(f=>[f.mid,f])))
const kinds=computed(()=>[...new Set(files.value.map(f=>f.kind))])
const search=ref(''),kind=ref(''),filter=ref(props.initial==='存在问题'?'':props.initial),page=ref(1)
const modes=[['来源资料'],['当前问题','解析明细','操作记录','汇总记录'],['字段对比',...props.session.review?[]:['影像关联'],'发布情况',...props.session.write&&!props.session.review?['核验版本']:[]]]
const mode=ref(modes[stage.value][0])
const selected=ref<FileRow>(),url=ref(''),format=ref(''),previewError=ref('')
const hits=(...args:unknown[])=>args.join(' ').toLowerCase().includes(search.value.trim().toLowerCase())
const sourceMatch=(f:FileRow,...args:unknown[])=> (!kind.value||kind.value===f.kind)&&hits(f.title,f.code,f.patient,f.kind,f.system,...args)
const rows=computed(()=>{
 const d=data.value
 if(!d)return []
 switch(mode.value){
  case '当前问题':return d.task.issues.filter(i=>(!filter.value||i.category===filter.value)&&hits(i.title,i.reason,i.category))
  case '操作记录':return d.logs.filter(l=>sourceMatch(byId.value[l.mid],l.action,l.actor,l.note))
  case '汇总记录':return d.task.history
  case '核验版本':return d.versions
  case '影像关联':return d.links.filter(l=>sourceMatch(byId.value[l.mid],l.sites,l.samples,l.labels,l.reason))
  case '字段对比':return d.changes.filter(c=>sourceMatch(byId.value[c.mid],c.label,c.raw,c.value,c.source)&&
    (!filter.value||(filter.value==='仅有变化'?c.changed:filter.value===c.method)))
  default:return files.value.filter(f=>sourceMatch(f,f.method,f.flags)&&(!filter.value||f.state===filter.value))
 }
})
const options=computed(()=>{
 if(mode.value==='当前问题')return [...new Set(task.value?.issues.map(i=>i.category))]
 if(mode.value==='字段对比')return ['仅有变化',...new Set(data.value?.changes.map(i=>i.method))]
 if(['来源资料','解析明细','发布情况'].includes(mode.value))return [...new Set(files.value.map(f=>f.state))]
 return []
})
const pages=computed(()=>Math.max(1,Math.ceil(rows.value.length/12)))
const shown=computed(()=>rows.value.slice((page.value-1)*12,page.value*12) as any[])
watch([kind,filter,search],()=>page.value=1)
function go(n:number,m=modes[n][0]){
 stage.value=n;mode.value=m;filter.value=m==='字段对比'&&data.value?.summary.changed?'仅有变化':'';kind.value='';search.value='';page.value=1
}
async function load(save=false){
 busy.value=true;error.value=''
 try{
  data.value=await api('reviews/workbench/'+props.id+(save?'/recheck':''),save?'POST':'GET',undefined,context)
  if(save)go(2,'核验版本')
  else if(!files.value.length)go(1)
  else if(mode.value==='字段对比'&&data.value?.summary.changed)filter.value='仅有变化'
 }catch(e){error.value=(e as Error).message;data.value=undefined}
 finally{busy.value=false}
}
function issue(i:Issue){
 const row=files.value.find(f=>f.review&&'review:'+f.review+':'+f.version===i.subject)
 emit('handle',i.category,i.subject,row,stage.value)
}
let abort:AbortController|undefined
function close(){
 abort?.abort();if(url.value)URL.revokeObjectURL(url.value)
 url.value='';selected.value=undefined;previewError.value=''
}
async function preview(f:FileRow){
 close();selected.value=f
 if(!f.preview)return
 const controller=abort=new AbortController()
 try{
  const r=await fetch('/api/v1/'+f.preview,{headers:{'X-Context':context},signal:controller.signal,cache:'no-store'})
  if(!r.ok)throw Error('原件不可用，请刷新任务')
  const blob=await r.blob()
  if(controller.signal.aborted)return
  if(!['image/png','image/jpeg','application/pdf','text/plain'].includes(blob.type.split(';')[0]))throw Error('此格式暂不支持预览')
  format.value=blob.type;url.value=URL.createObjectURL(blob)
 }catch(e){if(!controller.signal.aborted)previewError.value=(e as Error).message}
}
onMounted(()=>load())
onBeforeUnmount(close)
</script>
<template>
<div class="taskBody">
 <header class="row">
 <NavLink @click="emit('back')">返回列表</NavLink>
 <h2>{{task?.name}}</h2><small>GOV-{{id}}</small><span class="grow"/>
 <small v-if="task?.created">导入 {{task.created}} UTC</small>
 <button :disabled="busy" @click="load()">刷新</button>
 <button v-if="session.write&&!session.review&&files.length" class="primary" :disabled="busy" @click="load(true)">重新核验并保存版本</button>
 </header>
 <p v-if="error" role="alert">{{error}}</p>
 <p v-if="busy" role="status">正在核验批次资料…</p>
 <template v-else-if="data&&task">
 <nav class="steps">
 <button v-for="(title,n) in ['原始数据','治理过程','治理结果']" :aria-label="title" :aria-pressed="stage===n" @click="go(n)">
 <b>0{{n+1}}</b><span>{{title}}<small>{{[task.patients+' 位患者 · '+files.length+' 份资料',data.summary.parsed+' 份已解析 · '+task.issues.length+' 项问题',data.summary.published+' 份已发布 · '+data.summary.changed+' 项字段差异'][n]}}</small></span></button>
 </nav>
 <div class="surface">
 <div class="row tools">
 <template v-if="stage"><button v-for="m in modes[stage]" :aria-pressed="mode===m" @click="go(stage,m)">{{m}}</button></template>
 <h3 v-else>来源资料</h3>
 <span class="grow"/>
 <small v-if="data.summary.dictionary&&stage">字段字典 V{{data.summary.dictionary}}</small>
 <small v-if="stage===0">{{kinds.length}} 类资料</small>
 </div>
 <div class="row tools">
 <template v-if="!['核验版本','汇总记录'].includes(mode)">
 <input type="search" v-model="search" :placeholder="mode==='当前问题'?'搜索资料或原因':'搜索患者、文件或内容'">
 <select v-if="mode!=='当前问题'" v-model="kind" aria-label="资料类型"><option value="">全部类型</option><option v-for="k in kinds">{{k}}</option></select>
 <select v-if="options.length" v-model="filter" aria-label="明细筛选"><option value="">全部记录</option><option v-for="opt in options">{{opt}}</option></select>
 </template>
 <span class="grow"/><small>{{rows.length}} 条</small>
 <template v-if="pages>1"><button @click="page--" :disabled="page===1">上一页</button>{{page}} / {{pages}}<button @click="page++" :disabled="page===pages">下一页</button></template>
 </div>
 <table v-if="shown.length">
 <template v-if="mode==='当前问题'">
 <thead><tr><th>资料 / 患者</th><th>问题</th><th>前往处理</th></tr></thead>
 <tbody><tr v-for="i in shown"><td>{{i.title}}</td><td>{{i.reason}}</td><td><NavLink @click="issue(i)">{{i.category}}</NavLink></td></tr></tbody>
 </template>
 <template v-else-if="mode==='操作记录'">
 <thead><tr><th>操作时间 UTC</th><th>资料</th><th>操作</th><th>操作人</th><th>依据</th></tr></thead>
 <tbody><tr v-for="l in shown"><td>{{l.created}}</td><td><button @click="preview(byId[l.mid])">{{byId[l.mid].title}}</button></td><td>{{l.action}}</td><td>{{l.actor}}</td><td>{{l.note||'—'}}</td></tr></tbody>
 </template>
 <template v-else-if="mode==='汇总记录'">
 <thead><tr><th>汇总时间 UTC</th><th>资料状态</th><th>问题数</th></tr></thead>
 <tbody><tr v-for="h in shown"><td>{{h.at}}</td><td>{{Object.entries(h.states).map(([s,n])=>s+' '+n).join(' · ')}}</td><td>{{h.problems}}</td></tr></tbody>
 </template>
 <template v-else-if="mode==='核验版本'">
 <thead><tr><th>版本</th><th>核验时间 UTC</th><th>字典</th><th>资料</th><th>已解析</th><th>已发布</th><th>字段差异</th><th>配对影像</th><th>问题数</th></tr></thead>
 <tbody><tr v-for="v in shown"><td>V{{v.version}}</td><td>{{v.at}}</td><td>{{v.dictionary?'V'+v.dictionary:'—'}}</td><td>{{v.files}}</td><td>{{v.parsed}}</td><td>{{v.published}}</td><td>{{v.changed}}</td><td>{{v.paired}}</td><td>{{v.problems}}</td></tr></tbody>
 </template>
 <template v-else-if="mode==='字段对比'">
 <thead><tr><th>患者 / 资料</th><th>数据项</th><th>来源值</th><th>处理方式</th><th>当前值</th><th>状态</th><th>依据</th></tr></thead>
 <tbody><tr v-for="c in shown"><td>{{byId[c.mid].patient}}<small>{{byId[c.mid].kind}}</small></td><td>{{c.label}}</td>
 <td><span class="clip">{{c.raw||'—'}} {{c.rawUnit}}</span></td><td>{{c.method}}<small v-if="c.method==='复核修订'">初提 {{c.before}}</small></td>
 <td :class="{changed:c.changed}"><span class="clip">{{c.value||'—'}} {{c.unit}}</span></td><td>{{c.state}}</td><td><button @click="preview(byId[c.mid])">查看原件</button><small>{{c.source}}</small></td></tr></tbody>
 </template>
 <template v-else-if="mode==='影像关联'">
 <thead><tr><th>患者</th><th>影像</th><th>报告配对</th><th>病灶</th><th>标本</th><th>病理 / 证据缺口</th></tr></thead>
 <tbody><tr v-for="l in shown"><td>{{byId[l.mid].patient}}</td><td><button @click="preview(byId[l.mid])">{{byId[l.mid].title}}</button></td><td>{{l.paired?'已配对':'未配对'}}</td><td>{{l.sites.join('、')||'—'}}</td><td>{{l.samples.join('、')||'—'}}</td><td>{{l.labels.join('、')||l.reason||'—'}}</td></tr></tbody>
 </template>
 <template v-else>
 <thead><tr><th>患者</th><th>原始文件</th><th>资料类型</th><th>{{stage===1?'解析方式':'来源'}}</th><th>{{stage===1?'解析疑点':stage===2?'发布版本':'资料日期'}}</th><th>状态</th><th>操作</th></tr></thead>
 <tbody><tr v-for="f in shown"><td>{{f.patient||'—'}}<small>{{f.code}}</small></td><td>{{f.title}}</td><td>{{f.kind}}</td><td>{{stage===1?f.method||'—':f.system}}</td>
 <td>{{stage===1?f.flags?.join('、')||'—':stage===2?(f.state==='已发布'?'V'+f.version:'—'):f.day||'—'}}</td>
 <td>{{f.state}}</td><td><button v-if="f.preview&&!(session.review&&f.title.toLowerCase().endsWith('.dcm'))" @click="preview(f)">查看原件</button><button v-if="f.review" @click="emit('handle','资料复核','',f,stage)">查看复核</button><small v-if="!f.preview">暂不可阅</small></td></tr></tbody>
 </template>
 </table>
 <p v-else class="empty">{{mode==='核验版本'?'尚未保存核验版本':mode==='当前问题'&&!search&&!filter?'暂无待处理问题':'暂无符合条件的记录'}}</p>
 </div>
 </template>
 <DetailDrawer :open="!!selected" title="原始资料" @close="close">
 <div v-if="selected" class="preview">
 <h3>{{selected.patient}}　{{selected.kind}}</h3><p>{{selected.path}}</p>
 <p v-if="selected.index">{{selected.index}}　行 {{selected.row}}</p>
 <p v-if="previewError" role="alert">{{previewError}}</p>
 <template v-else-if="url"><img v-if="format.startsWith('image/')" :src="url" alt="原始影像"><iframe v-else :src="url" title="原件预览"/></template>
 <p v-else>正在读取原件…</p>
 <h3>来源字段</h3>
 <table><tbody><tr v-for="f in selected.fields"><td>{{f.label}}</td><td>{{f.raw}} {{f.unit}}</td><td>{{f.source}}</td></tr></tbody></table>
 </div>
 </DetailDrawer>
</div>
</template>
<style scoped>
.taskBody{color:#1a3854;overflow-wrap:anywhere}
h2,h3{margin:0;font-size:17px}
.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:18px 0}
.steps button,.surface{border:1px solid #dce6eb;border-radius:12px;background:white}
.steps button{display:flex;align-items:center;justify-content:flex-start;text-align:left;gap:16px;padding:16px;height:auto;color:#25415e;font-size:16px;font-weight:600}
.steps b{font-size:22px;color:#648199}
.steps button[aria-pressed=true]{border-color:#147874;background:#edf9f7;color:#096c67}
.steps button[aria-pressed=true] b{color:inherit}
small{font-size:12px;color:#617992;font-weight:400}
td small,.steps small{display:block;margin-top:5px}
.surface,.preview{padding:18px}
.tools{margin-bottom:12px;flex-wrap:wrap}
.tools button[aria-pressed=true]{background:#126f70;color:white}
table{width:100%;border-collapse:collapse;font-size:14px}
td,th{text-align:left;padding:11px 9px;border-bottom:1px solid #e5edf1;max-width:260px;white-space:normal}
th{background:#f3f7fa;color:#506780}
td button{color:#086d72;padding:3px 0;white-space:normal;height:auto;text-align:left}
.changed{color:#076a60;background:#eff9f6;font-weight:600}
.clip{display:block;max-height:82px;overflow:auto}
.empty{text-align:center;padding:36px;color:#5b7387}
.preview iframe,.preview img{width:100%;border:0;max-height:56vh;object-fit:contain}
.preview iframe{height:54vh}
</style>
