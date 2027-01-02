<script setup lang="ts">
import Catalog from './Catalog.vue'
import TimelineDialog from './TimelineDialog.vue'
import {ModalityMatrix} from '../../frontend/dashboard'
import {type Point,domains,headers,coverageCell,unresolved} from './events'

import {canLeave,protect} from '../../frontend/leave'
import {computed,ref,watch,nextTick,onMounted,onBeforeUnmount} from 'vue'
import {api,type Session} from '../../frontend/api'
const props=defineProps<{session:Session;work?:string;subject?:string}>()
const emit=defineEmits<{dictionary:[]}>()
const ctx=props.session.actor+':'+props.session.org
type Rule={code:string;label:string;group:string;kind:string;key:string;unit:string;enabled:boolean;required:boolean;lab:string}
type Cell={pid:number;code:string;rid:number;index:number;revision:number;value:string;unit:string;date:string;title:string;stage:string;source:string;raw:string;state:string;problem:boolean;closed:boolean;logs:{id:number;actor:string;note:string;created:string;closed:number}[]}
type Person={id:number;code:string;name:string;sex:string;events:Point[];rows:Cell[]}
type Data={revision:string;spec:Rule[];version:number;history:{version:number;changed:string;reason:string;actor:string;created:string}[];people:Person[]}
const data=ref<Data>(),busy=ref(false),error=ref(''),msg=ref(''),page=ref('患者总览'),group=ref(''),q=ref(''),pid=ref(0),state=ref(''),pageSize=ref(20),currentPage=ref(1)
const rule=ref<Rule>(),cell=ref<Cell>(),modal=ref<HTMLDialogElement>(),note=ref(''),url=ref(''),issue=ref(''),action=ref('核对')
const dict=computed(()=>Object.fromEntries((data.value?.spec||[]).map(r=>[r.code,r])))
const people=computed(()=>data.value?.people||[])
const groups=computed(()=>[...new Set(data.value?.spec.map(r=>r.group))])
const all=computed(()=>people.value.flatMap(p=>p.rows))
const current=computed(()=>data.value?.history[0].version===data.value?.version)
const writable=computed(()=>!!props.work&&props.session.write&&current.value)
const person=(id:number)=>people.value.find(p=>p.id===id)
const pending=(c:Cell)=>c.problem&&!c.closed
const find=(s:string)=>s.toLowerCase().includes(q.value.trim().toLowerCase())
const matches=(r:Rule)=>!group.value||r.group===group.value
const field=ref('')
const coverage=computed(()=>{
 const map=new Map<string,{people:Set<number>;count:number}>()
 for(const c of all.value){
  const col=map.get(c.code)||{people:new Set<number>(),count:0}
  col.people.add(c.pid);col.count++;map.set(c.code,col)
 }
 return map
})
function drill(r:Rule){go(pages[1]);field.value=r.code}
protect(()=>modal.value?.open&&(note.value.trim()||(rule.value&&JSON.stringify(rule.value)!==JSON.stringify(dict.value[rule.value.code])))?'核对意见或字典调整尚未提交':'')
const rules=computed(()=>data.value?.spec.filter(r=>matches(r)&&find(r.code+r.label+r.kind+r.key))||[])
const matching=computed(()=>all.value.filter(c=>{
 const r=dict.value[c.code],p=person(c.pid)!
 return (!field.value||field.value===c.code)&&(!pid.value||pid.value===c.pid)&&matches(r)&&find(p.name+p.code+r.label+r.code+c.value+c.title)&&
 (page.value!=='质量核对'||c.problem)
}))
const filtered=computed(()=>matching.value.filter(c=>!state.value||(state.value==='待核对'?pending(c):state.value==='已核对'?c.closed:c.state===state.value&&(page.value!==pages[2]||pending(c)))))
const records=ref<HTMLElement>()
const pageCount=computed(()=>Math.max(1,Math.ceil(filtered.value.length/pageSize.value)))
const pageRows=computed(()=>filtered.value.slice((currentPage.value-1)*pageSize.value,currentPage.value*pageSize.value))
watch([field,pid,group,q,state,page,pageSize],()=>currentPage.value=1)
watch(pageCount,n=>currentPage.value=Math.min(currentPage.value,n))
function turn(n:number){
 currentPage.value=n
 nextTick(()=>records.value?.scrollIntoView({block:'start'}))
}
const breakdown=computed(()=>{
 const stats=new Map<string,number>()
 for(const c of matching.value)if(pending(c))stats.set(c.state,(stats.get(c.state)||0)+1)
 return [...stats.entries()].sort((a,b)=>b[1]-a[1])
})
const count=(p:Person,g:string)=>p.rows.filter(c=>dict.value[c.code].group===g).length
const pages=['患者总览','字段明细','质量核对','字段字典','版本记录']
const modes=['资源目录','关联分析','质量核对','字典与版本']
const work=props.work
const rulesWork=['字段字典','版本记录','资源快照'].includes(work||'')
const mode=ref(work?(rulesWork?modes[3]:modes[2]):modes[0]),panel=ref('目录'),assetId=ref(0)
function section(t:string){
 mode.value=t;panel.value='目录'
 go(t===modes[1]?pages[0]:t===modes[2]?pages[2]:t===modes[3]?pages[3]:pages[1])
}
function detail(a:any){openEvent(a.pid,-1,a.event);assetId.value=a.id}
const overview=ref('全维覆盖')
const focus=ref<{pid:number;domain:string;event:string}>()
const selected=computed(()=>person(focus.value?.pid||0))
const matrix=computed(()=>people.value.filter(p=>find(p.name+p.code)).map(p=>({
 id:p.id,name:p.name+'　'+p.sex,code:p.code,cells:domains.map(d=>coverageCell(p.events,d))
})))
const checks=computed(()=>people.value.flatMap(p=>p.events.filter(e=>e.issues.length).map(e=>({p,e}))))
function openEvent(id:number,column=-1,event=''){
 assetId.value=0
 focus.value={pid:id,domain:domains[column]||'',event}
}
function go(to:string,id=0,g=''){
 if(to===pages[0])overview.value='全维覆盖'
 field.value='';page.value=to;pid.value=id;group.value=g;q.value='';state.value=to==='质量核对'?'待核对':'';currentPage.value=1
}
if(work&&['数据异常','字段字典','版本记录'].includes(work)){
 panel.value='旧'
 go(rulesWork?work:pages[2])
}
let seq=0,preview=0,timer=0
function clear(){++preview;if(url.value)URL.revokeObjectURL(url.value);url.value='';issue.value=''}
function close(){modal.value?.close();clear();cell.value=undefined;rule.value=undefined}
async function load(version=0){
 const token=++seq
 busy.value=true;error.value=''
 try{
  const next:Data=await api('registry?version='+version,'GET',undefined,ctx)
  if(token!==seq)return
  if(data.value?.version!==next.version||next.history[0].version!==data.value?.history[0].version)close()
  if(cell.value&&!next.people.some(p=>p.id===cell.value?.pid&&p.rows.some(c=>c.rid===cell.value?.rid&&c.revision===cell.value?.revision&&c.code===cell.value?.code)))close()
  if(selected.value&&JSON.stringify(selected.value.events.map(e=>e.revision))!==JSON.stringify(next.people.find(p=>p.id===selected.value?.id)?.events.map(e=>e.revision)))focus.value=undefined
  data.value=next
 }catch(e:any){if(token===seq){focus.value=undefined;close();data.value=undefined;error.value=e.message}}
 finally{if(token===seq)busy.value=false}
}
function refresh(){if(!busy.value&&!document.hidden)load(current.value?0:data.value?.version)}
async function start(){
 await load()
 const key=props.subject
 if(!key||!data.value)return
 await nextTick()
 if(work==='数据异常'){
  const c=all.value.find(c=>pending(c)&&['field',data.value?.version,c.rid,c.revision,c.code,c.index].join(':')===key)
  if(c)inspect(c)
  else msg.value='字段状态已变化，请重新选择'
 }else if(work==='关联异常'&&!key.startsWith('asset:')){
  const found=checks.value.find(({e})=>e.revision===key&&unresolved(e))
  if(found)openEvent(found.p.id,-1,found.e.id)
  else msg.value='关联状态已变化，请重新选择'
 }
}
onMounted(()=>{start();window.addEventListener('focus',refresh);timer=window.setInterval(refresh,30000)})
onBeforeUnmount(()=>{seq++;clear();clearInterval(timer);window.removeEventListener('focus',refresh)})
function inspect(c?:Cell,r?:Rule){
 clear();note.value='';cell.value=c;rule.value=r?{...r}:undefined;action.value='核对';modal.value?.showModal()
}
async function original(c:Cell){
 clear();const token=preview
 try{
  const res=await fetch('/api/v1/registry/original/'+[c.pid,c.rid,c.revision].join('/'),{headers:{'X-Context':ctx}})
  if(!res.ok)throw Error('原件已不可用，请刷新')
  const blob=await res.blob()
  if(token===preview)url.value=URL.createObjectURL(blob)
 }catch(e:any){if(token===preview)issue.value=e.message}
}
async function save(){
 const c=cell.value,r=rule.value,version=data.value!.version
 busy.value=true;issue.value=''
 try{
  if(r){
   await api('registry/dictionary','POST',{...r,version,reason:note.value},ctx)
   msg.value='字典已发布为 V'+(version+1)
  }else if(c&&action.value==='反馈'){
   await api('publications/'+c.pid+'/'+c.rid+'/feedback','POST',{field:c.index,version:c.revision,reason:note.value},ctx)
   msg.value='该报告已撤回，等待复核后重新发布'
  }else if(c){
   await api('registry/quality','POST',{version,pid:c.pid,rid:c.rid,revision:c.revision,code:c.code,index:c.index,previous:c.logs[0]?.id||0,note:note.value,close:!c.closed},ctx)
   msg.value='已记录核对依据，原值和质量标记保持不变'
  }
  close();if(page.value===pages[2])state.value='待核对';await load()
 }catch(e:any){issue.value=e.message}finally{busy.value=false}
}
</script>
<template>
<section class="registry">
<div v-if="!work" class="row studioHeading"><img class="pageArt" src="/studio/H02.webp" alt=""><div><small>食管癌　/　{{session.orgs[session.org]}}</small><h1>专病数据库</h1></div><span class="grow"/>
<select v-if="data" aria-label="字典版本" :value="data.version" @change="load(Number(($event.target as HTMLSelectElement).value))"><option v-for="h in data.history" :value="h.version">字段字典 V{{h.version}}{{h===data.history[0]?' · 当前':''}}</option></select>
<button class="edge" :disabled="busy" @click="load()">{{busy?'读取中…':'刷新至最新'}}</button></div>
<div v-if="work&&rulesWork" class="row sub">
<select v-if="data" aria-label="字典版本" :value="data.version" @change="load(Number(($event.target as HTMLSelectElement).value))"><option v-for="h in data.history" :value="h.version">字段字典 V{{h.version}}{{h===data.history[0]?' · 当前':''}}</option></select>
</div>
<p role="alert" v-if="error">{{error}} <button @click="load()">重试</button></p>
<p v-if="busy&&!data">读取中…</p>
<template v-if="data">
<p class="notice" v-if="msg" @click="msg=''">{{msg}}　×</p>
<p class="warn" v-if="!current">历史字典只读 · 使用当前已发布资料重新计算，不回放已撤回的内容。</p>
<nav v-if="!work"><button v-for="t in modes.slice(0,2)" :class="{selected:t===mode}" @click="section(t)">{{t}}</button></nav>
<div class="row sub" v-if="!work&&(mode!==modes[0]||panel==='旧')">
<button @click="panel='目录'" :class="{chosen:panel==='目录'}">{{mode===modes[0]?'返回目录':mode===modes[1]?'图像与病理':mode===modes[2]?'来源核对':'资源快照'}}</button>
<button v-for="t in mode===modes[1]?[pages[0]]:mode===modes[2]?[pages[2]]:mode===modes[3]?pages.slice(3):[pages[1]]" @click="panel='旧';go(t)" :class="{chosen:panel==='旧'&&page===t}">{{t===pages[2]?'字段与事件':t}}</button>
</div>
<Catalog @event="(id,event)=>openEvent(id,-1,event)" :subject="subject" :work="work" v-if="panel==='目录'" :mode="mode" :data="data" :context="ctx" :write="writable" @refresh="load()" @fields="panel='旧';go(pages[1])" @open="detail"/>
<template v-else>

<div class="row filters" v-if="page!==pages[4]">
<div v-if="page===pages[0]" class="registrySwitch"><button v-for="t in ['全维覆盖','字段分布']" @click="overview=t" :aria-pressed="overview===t">{{t}}</button></div>
<button v-if="q||pid||group||field||state!==(page===pages[2]?'待核对':'')" @click="q=field=group='';pid=0;state=page===pages[2]?'待核对':''">清除筛选</button>
<button v-if="field" @click="field=''">{{dict[field]?.label||field}} ×</button>
<input type="search" v-model="q" :placeholder="page===pages[0]?'姓名或患者编号':page===pages[3]?'字段名或代码':'患者、字段、结果或来源'">
<select aria-label="患者" v-if="page===pages[1]||page===pages[2]" v-model="pid"><option :value="0">全部患者</option><option v-for="p in people" :value="p.id">{{p.name}} · {{p.code.slice(-4)}}</option></select>
<select aria-label="字段分组" v-if="page!==pages[0]" v-model="group"><option value="">全部分组</option><option v-for="g in groups">{{g}}</option></select>
<select aria-label="状态" v-if="page===pages[1]||page===pages[2]" v-model="state"><option value="">全部状态</option><option v-for="v in ['待核对','已核对',...(page===pages[2]?breakdown.map(pair=>pair[0]):new Set(all.map(c=>c.state)))]">{{v}}</option></select>
<span class="grow"/><small v-if="page!==pages[0]">{{page===pages[3]?rules.length:filtered.length}} 条</small>
</div>
<div v-if="page===pages[2]&&breakdown.length" class="row counts">
<small>待核对分布</small><button v-for="[name,n] in breakdown" :class="{notice:state===name}" @click="state=state===name?'待核对':name">{{name}}　{{n}}</button>
</div>
<ModalityMatrix v-if="page===pages[0]&&overview==='全维覆盖'" :columns="headers" :rows="matrix" @select="openEvent"/>
<div class="scroll overview" v-else-if="page===pages[0]">
<table><thead><tr><th>患者</th><th v-for="g in groups">{{g}}</th><th>待核对</th></tr></thead>
<tbody><tr v-for="p in people.filter(p=>find(p.code+p.name))"><td><button @click="go(pages[1],p.id)">{{p.name}}　{{p.sex}}</button><small>{{p.code}}</small></td>
<td v-for="g in groups" :data-label="g"><button :disabled="!count(p,g)" @click="go(pages[1],p.id,g)">{{count(p,g)||'—'}}</button></td>
<td data-label="待核对"><button class="badge" @click="go(pages[2],p.id)">{{p.rows.filter(pending).length}}</button></td></tr></tbody></table>
<p v-if="!people.some(p=>find(p.code+p.name))">本机构暂无匹配患者</p></div>
<div v-else-if="page===pages[4]">
<article v-for="h in data.history"><div class="row"><strong>V{{h.version}}</strong><span>{{h.changed||'初始发布'}}</span><span class="grow"/><button class="edge" @click="load(h.version);go(pages[3]);emit('dictionary')">查看字典</button></div>
<p>{{h.reason}}</p><small>{{h.actor}}　{{h.created}} UTC</small></article></div>
<div v-else-if="page===pages[3]" class="scroll dictionary">
<table><thead><tr><th>字段 / 代码</th><th>分组</th><th>适用报告 · 来源</th><th>标准单位</th><th>质量要求</th><th>患者 / 记录</th><th></th></tr></thead>
<tbody><tr v-for="r in rules"><td>{{r.label}}<small>{{r.code}}</small></td><td>{{r.group}}</td><td>{{r.kind}} · {{r.key}}</td><td data-label="单位">{{r.unit||'—'}}</td><td data-label="要求">{{!r.enabled?'停用':r.required?'必填':'选填'}}</td><td><button v-if="coverage.has(r.code)" @click="drill(r)">{{coverage.get(r.code)?.people.size}} 人 / {{coverage.get(r.code)?.count}} 条</button><span v-else>—</span></td>
<td><button v-if="writable" @click="inspect(undefined,r)">调整字段</button></td></tr></tbody></table><p v-if="!rules.length">没有匹配的字段</p></div>
<template v-else>
<div class="scroll cells" ref="records"><table><thead><tr><th>患者 / 日期</th><th>字段</th><th>值</th><th>质量标记</th><th>来源 / 版本</th><th></th></tr></thead>
<tbody><tr v-for="c in pageRows"><td>{{person(c.pid)?.name}}<small>{{c.date.slice(0,10)||'日期未明'}}</small></td>
<td>{{dict[c.code].label}}<small>{{dict[c.code].group}}</small></td><td data-label="结果"><div class="value">{{c.value||'—'}} {{c.unit}}</div></td>
<td><span :class="{badge:c.problem}">{{c.state}}</span><small v-if="c.closed">已核对</small></td><td>{{c.title}}<small>{{c.stage}} · V{{c.revision}}</small></td>
<td><button @click="inspect(c)">查看依据</button></td></tr></tbody></table></div>
<p v-if="!filtered.length">没有匹配的记录</p>
<div v-else class="row recordPages">
<span>共 {{filtered.length}} 条</span><span class="grow"/>
<select aria-label="每页条数" v-model.number="pageSize" @change="turn(1)"><option v-for="n in [10,20,40,80]" :value="n">{{n}} 条 / 页</option></select>
<button :disabled="currentPage===1" @click="turn(currentPage-1)">上一页</button>
<select aria-label="跳转页码" :value="currentPage" @change="turn(Number(($event.target as HTMLSelectElement).value))"><option v-for="n in pageCount" :value="n">{{n}} / {{pageCount}}</option></select>
<button :disabled="currentPage===pageCount" @click="turn(currentPage+1)">下一页</button>
</div>
</template>

</template>
</template>
<TimelineDialog :asset-id="assetId" v-if="focus&&selected&&data" :person="selected" :context="ctx" :initial="focus.domain" :focus-id="focus.event"
 :write="writable" :fields="selected.rows" :labels="dict" @close="focus=undefined" @refresh="refresh" @inspect="i=>inspect(selected?.rows[i])"/>
<dialog ref="modal" @cancel.prevent="canLeave()&&close()" :class="{wide:url}"><div class="row"><h2>{{rule?'调整字段定义':'字段依据'}}</h2><span class="grow"/><button @click="canLeave()&&close()">关闭</button></div>
<div class="split"><div>
<template v-if="rule"><p>{{rule.group}} / {{rule.code}}　·　{{rule.kind}} / {{rule.key}}</p>
<label>字段名称 <input v-model="rule.label" maxlength="40"></label><p><label><input type="checkbox" v-model="rule.enabled"> 启用</label>　<label><input type="checkbox" v-model="rule.required"> 适用时必填</label></p>
<p>该字段当前有 {{all.filter(c=>c.code===rule?.code).length}} 条记录。停用后，当前视图不再显示该字段，来源报告保留。</p><p class="warn">发布后本机构按新字典重新核对。旧版及其处置记录保留。</p></template>
<template v-if="cell">
<p>{{person(cell.pid)?.name}}　{{person(cell.pid)?.code}}</p><h3>{{dict[cell.code]?.label}}　·　{{cell.state}}</h3>
<p class="notice">{{cell.value||'未取得字段值'}} {{cell.unit}}</p>
<p>{{cell.title}}　V{{cell.revision}}　{{cell.date}}</p>
<small>{{cell.source}}　·　{{dict[cell.code]?.key}}</small><p class="raw">{{cell.raw||'未找到匹配内容，请核对原件'}}</p>
<button class="edge" @click="original(cell)">查看原件</button>
<p v-for="log in cell.logs">{{log.closed?'已核对':'重新打开'}} · {{log.note}}<small>{{log.actor}}　{{log.created}} UTC</small></p>
<p v-if="writable&&cell.index>=0"><label><input type="checkbox" v-model="action" true-value="反馈" false-value="核对"> 反馈原字段并撤回整份报告</label></p>
</template>
<template v-if="writable&&(rule||cell?.problem||action==='反馈')">
<textarea v-model="note" maxlength="240" :placeholder="rule?'填写字段调整原因':'填写核对依据或反馈说明'"></textarea>
<button class="primary" :disabled="busy||!note.trim()" @click="save">{{rule?'发布新版本':action==='反馈'?'确认撤回并反馈':cell?.closed?'重新打开':'记录已核对'}}</button>
</template><p role="alert" v-if="issue">{{issue}}</p>
</div><iframe v-if="url" :src="url" title="报告原件"></iframe></div>
</dialog>
</section>
</template>

<style scoped>
.sub{margin-top:15px}.sub button.chosen{background:#e1eeff;color:#1957c7;font-weight:600}
.registrySwitch{display:flex;gap:3px;border-radius:10px;padding:4px;background:#e6edf9}
.registrySwitch button{background:transparent;color:#506684;padding:7px 14px;border-radius:7px}
.registrySwitch button[aria-pressed=true]{background:white;box-shadow:0 2px 6px #1c489617;color:#2259ce;font-weight:600}
.links p{text-align:center;color:#68809f;padding:24px}.links .warn{white-space:normal}

.counts{flex-wrap:wrap;margin-bottom:16px;gap:8px}.counts button{background:#f5f8f7;padding:7px 12px}.counts button.notice{background:#d8f1eb}.registry{font-size:14px}h1{margin-top:6px}.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin:24px 0}
.stats button{padding:18px 22px;background:#f1f7f6;color:#466260;text-align:left;border-radius:10px}
.stats b{display:block;font-size:29px;color:var(--tea);margin-top:9px;font-variant-numeric:tabular-nums}
.stats button:last-child,.badge{background:#fff5e7}.warn,.stats .warn,.badge{color:#955710}
nav{display:flex;gap:14px;border-bottom:1px solid var(--line);overflow:auto}
nav button{padding:13px 10px;white-space:nowrap}.selected{font-weight:bold;color:var(--tea);border-bottom:3px solid;border-radius:0}
.filters{margin:20px 0;flex-wrap:wrap}.scroll{overflow:auto}table{border-collapse:collapse;width:100%;white-space:nowrap}
th,td{text-align:left;border-bottom:1px solid var(--line);padding:13px 12px}th{color:#536968;font-weight:500;background:#f6f9f9}
td button{padding:6px 8px;color:var(--tea);font-weight:600}td:first-child button{padding-left:0}
td small,dialog small{display:block;font-size:12px;margin-top:5px}tr:hover td{background:#f8fbfa}
.badge{display:inline-block;padding:5px 10px;border-radius:6px}.value{max-width:260px;overflow:hidden;text-overflow:ellipsis}
.edge{border:1px solid #c7dbd7;color:var(--tea)}.notice{padding:14px;background:var(--wash);color:var(--tea);border-radius:6px}
article{border-bottom:1px solid var(--line);padding:20px 8px}dialog{border:0;padding:24px;border-radius:12px;width:min(540px,96vw);max-height:90vh;overflow:auto;color:inherit}
dialog::backdrop{background:#11292b75}dialog h2{margin:0;font-size:19px}.wide{width:min(1200px,96vw)}.wide .split{display:grid;grid-template-columns:minmax(320px,2fr) 3fr;gap:20px}
iframe{width:100%;height:70vh;border:0}textarea{display:block;resize:vertical;border:1px solid #cad8d5;border-radius:6px;padding:10px;width:100%;margin:15px 0;min-height:80px;font:inherit}
dialog p{line-height:1.65;overflow-wrap:anywhere}.raw{white-space:pre-wrap;max-height:160px;overflow:auto}
@media(max-width:760px){.stats{grid-template-columns:1fr 1fr;gap:8px;margin:14px 0}.stats button{padding:12px}.stats b{font-size:22px}.wide .split{display:block}nav{gap:0}.filters input{max-width:100%}dialog{padding:14px}iframe{height:55vh}}
@media(max-width:760px){
.scroll table,.scroll tbody{display:block;white-space:normal}
.scroll thead{display:none}
.scroll tr{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));padding:10px;border-bottom:1px solid var(--line);align-items:center;gap:5px 10px}
#main .registry .scroll td{border:none;padding:3px 0;overflow-wrap:anywhere;min-width:0}
.scroll td[data-label]{display:flex;align-items:center;justify-content:space-between;gap:5px}
.scroll td[data-label]::before{content:attr(data-label);font-size:12px;color:var(--muted);flex-shrink:0}
.overview td:first-child,.overview td:last-child{grid-row:1}
.overview td:last-child{grid-column:2;justify-content:end}
.overview td:not(:first-child):not(:last-child){background:#f7f9f9;padding-inline:6px!important}
.overview td button{padding:5px}
.cells td:nth-child(3),.dictionary td:nth-child(3){grid-column:span 2;background:#f7f9f9}
.cells td .value{white-space:nowrap;max-width:80%}
.cells td:last-child{grid-column:2;text-align:right}
}
.recordPages{padding:14px 4px;gap:10px;color:var(--muted);font-size:14px}.recordPages select{width:auto}.cells{scroll-margin-top:16px}
</style>
