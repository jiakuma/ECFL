<script setup lang="ts">
import NavLink from '../../frontend/dashboard/NavLink.vue'
import Icon from '../../frontend/Symbol.vue'
import {ref,onMounted,onUnmounted,nextTick,watch,computed} from 'vue'
import {canLeave,protect} from '../../frontend/leave'
import {api,type Session} from '../../frontend/api'
import {inject,type Component} from 'vue'
const panels=inject<(Component&{panelLabel?:string})[]>('patient.detail.v1',[])
const shortcuts=inject<{value:{label:string;art:string;open:()=>void}[]}>('desktop.shortcuts',{value:[]})
const quickLinks=computed(()=>shortcuts.value)
const panelIndex=ref(0)
function showPanel(n:number){
 if(n!==panelIndex.value&&canLeave())panelIndex.value=n
}
const tabs=inject<{id:string,label:string,view:Component}[]>('patient.tabs.v1',[])
const tab=ref(tabs[0]?.id||'base'),focusEvent=ref('')
function switchTab(id:string,event=''){
 if(id!==tab.value&&!canLeave())return
 tab.value=id;focusEvent.value=event
}
type Patient={id:number;code:string;name:string;sex:string;born:string|null;diagnosis:string;version:number;updated:string;course?:{count:number;date:string;kind:string;stage:string}}
const props=defineProps<{session:Session}>()
const call=(path='',method='GET',body?:unknown)=>api('patients'+path,method,body,props.session.actor+':'+props.session.org)
const rows=ref<Patient[]>([]),selected=ref<Patient>(),total=ref(0)
const q=ref(''),sex=ref(''),order=ref('recent'),page=ref(1),loading=ref(false),error=ref('')
const modal=ref<HTMLDialogElement>(),saving=ref(false),formError=ref('')
const searchBox=ref<HTMLInputElement>()
const withCourse=computed(()=>rows.value.some(r=>!!r.course))
const withDiagnosis=computed(()=>!withCourse.value||rows.value.some(r=>r.diagnosis))
function reset(){q.value='';sex.value='';searchBox.value?.focus()}
function shortcut(e:KeyboardEvent){
 if(!selected.value&&e.key==='/'&&!document.querySelector('dialog[open]')&&!(e.target as HTMLElement)?.matches('input,select,textarea,[contenteditable]')){
   e.preventDefault();searchBox.value?.focus()
 }
}
const blank=()=>({code:'',name:'',sex:'未知',born:'',diagnosis:''})
const form=ref(blank())
let seq=0, timer:number, scroll=0, alive=true
function age(born:string|null){
  if(!born)return '—'
  const now=new Date(), b=new Date(born+'T00:00:00')
  return (now.getFullYear()-b.getFullYear()-Number(now.getMonth()<b.getMonth()||(now.getMonth()===b.getMonth()&&now.getDate()<b.getDate())))+' 岁'
}
async function load(){
  const turn=++seq
  loading.value=true;error.value=''
  try{
    const data=await call('?'+new URLSearchParams({q:q.value,sex:sex.value,order:order.value,page:String(page.value)}))
    if(turn===seq){rows.value=data.items;total.value=data.total}
  }catch(e:any){if(turn===seq)error.value=e.message}
  finally{if(turn===seq)loading.value=false}
}
watch([q,sex,order],()=>{++seq;loading.value=true;page.value=1;clearTimeout(timer);timer=window.setTimeout(load,200)})
const fromOverview=inject<{take:()=>number|undefined}>('overview.patient')
onMounted(()=>{const id=fromOverview?.take();if(id)open(id);else load();window.addEventListener('keydown',shortcut)})
onUnmounted(()=>{alive=false;++seq;clearTimeout(timer);window.removeEventListener('keydown',shortcut)})
async function open(id:number){
  scroll=window.scrollY
  const turn=++seq
  try{const data=await call('/'+id);if(turn===seq){selected.value=data;window.scrollTo(0,0)}}
  catch(e:any){if(turn===seq)error.value=e.message}
}
async function back(){
  if(!canLeave())return
  tab.value=tabs[0]?.id||'base';focusEvent.value=''
  panelIndex.value=0;selected.value=undefined
  await load();await nextTick()
  if(alive)window.scrollTo(0,scroll)
}
let initial=''
protect(()=>modal.value?.open&&initial!==JSON.stringify(form.value)?'患者资料尚未保存':'')
function edit(){
  if(!canLeave())return
  const p=selected.value
  form.value=p?{code:p.code,name:p.name,sex:p.sex,born:p.born||'',diagnosis:p.diagnosis}:blank()
  initial=JSON.stringify(form.value)
  formError.value='';modal.value?.showModal()
}
async function save(){
  if(saving.value)return
  const p=selected.value
  saving.value=true;formError.value=''
  try{
    const body={...form.value,born:form.value.born||null,version:p?.version}
    const data=await call(p?'/'+p.id:'',p?'PUT':'POST',body)
    if(!alive)return
    selected.value=data;modal.value?.close();window.scrollTo(0,0)
  }catch(e:any){formError.value=e.message}
  finally{saving.value=false}
}
</script>
<template>
<section v-if="!selected" class="roster">
<div class="row studioHeading"><img class="pageArt" src="/studio/H01.webp" alt=""><h1>患者名册</h1><small v-if="!loading&&!error" role="status">{{q||sex?'符合条件 ':''}}{{total}} 人</small><span class="grow"/><button class="primary" v-if="session.write" @click="edit">＋ 添加患者</button></div>
<nav v-if="quickLinks.length" class="quickLinks" aria-label="常用工作区">
<button v-for="m in quickLinks" :key="m.label" @click="m.open"><img alt="" :src="'/studio/'+m.art+'.webp'"><strong>{{m.label}}</strong></button>
</nav>
<div class="listBody">
<div class="row filters"><label class="search"><svg width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.7" viewBox="0 0 24 24"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg><input ref="searchBox" type="search" aria-label="搜索患者" placeholder="搜索姓名或完整院内编号" maxlength="80" v-model="q"></label>
<button v-if="q||sex" @click="reset">清除筛选</button>
<span class="grow"/><select v-model="sex" aria-label="性别筛选"><option value="">全部性别</option><option>男</option><option>女</option><option>未知</option></select>
<select v-model="order" aria-label="排序"><option value="recent">最近更新</option><option value="code">院内编号升序</option></select></div>
<p role="alert" v-if="error">{{error}} <button @click="load">重试</button></p>
<template v-else>
<table :aria-busy="loading"><thead><tr><th>患者</th><th>院内编号</th><th v-if="withDiagnosis">主要诊断</th><template v-if="withCourse"><th>最近文书</th><th>文书日期</th><th>已发布文书</th></template><th v-else>更新日期</th><th aria-label="打开患者"></th></tr></thead>
<tbody v-if="!loading"><tr v-for="p in rows" :key="p.id" @click="open(p.id)"><td><div class="personCell"><i aria-hidden="true" class="initial">{{p.name.slice(0,1)}}</i><div><button @click.stop="open(p.id)">{{p.name}}</button><small>{{p.sex}}　{{age(p.born)}}</small></div></div></td>
<td class="code">{{p.code}}</td><td v-if="withDiagnosis">{{p.diagnosis||'—'}}</td>
<template v-if="withCourse"><td><span class="docKind">{{p.course?.kind||'—'}}</span><small class="docPhase" v-if="p.course?.stage&&p.course.stage!==p.course.kind">{{p.course.stage}}</small></td><td>{{p.course?.date||'—'}}</td><td><span class="pubCount"><Icon name="file"/>{{p.course?.count??'—'}}</span></td></template>
<td v-else>{{new Date(p.updated.replace(' ','T')+'Z').toLocaleDateString('sv-SE')}}</td><td class="chev"><Icon name="next"/></td></tr></tbody></table>
<div class="empty" v-if="loading||!rows.length">{{loading?'加载中…':q||sex?'未找到符合条件的患者，请调整筛选条件。':'本机构暂无患者记录'}}</div>
<div class="row pager" v-if="!loading"><small>共 {{total}} 位患者</small><span class="grow"/><button aria-label="上一页" :disabled="page<=1" @click="page--;load()">‹</button>{{page}} / {{Math.max(1,Math.ceil(total/10))}}<button aria-label="下一页" :disabled="page*10>=total" @click="page++;load()">›</button></div>
</template></div></section>
<section v-else class="patientPage" :class="{dossier:tab==='base'}">
<div class="row patientBand"><NavLink @click="back">患者</NavLink><h1>{{selected.name}}</h1><small class="patientCode">{{selected.code}}</small><span class="grow"/><button v-if="session.write" class="primary" @click="edit">编辑资料</button></div>
<nav v-if="tabs.length" class="row patientTabs"><button v-for="t in tabs" :class="{on:tab===t.id}" @click="switchTab(t.id)"><Icon :name="t.id==='course'?'materials':'scan'"/>{{t.label}}</button><button :class="{on:tab==='base'}" @click="switchTab('base')"><Icon name="file"/>基本资料</button><span class="grow"/><small>{{selected.sex}}　{{age(selected.born)}}</small></nav>
<template v-if="tab==='base'">
<div class="facts"><h2>基本信息</h2>
<dl><dt>院内编号</dt><dd>{{selected.code}}</dd><dt>性别</dt><dd>{{selected.sex}}</dd><dt>出生日期</dt><dd>{{selected.born||'—'}}</dd><dt>年龄</dt><dd>{{age(selected.born)}}</dd><dt>主要诊断</dt><dd>{{selected.diagnosis||'—'}}</dd></dl></div>
</template>
<KeepAlive><component v-if="tab!=='base'" :is="tabs.find(t=>t.id===tab)?.view" :key="selected.id+':'+selected.version+':'+tab" :session="session" :patient="selected" :focus-event="focusEvent" :tabs="tabs.map(t=>t.id)" @navigate="switchTab"/></KeepAlive>
</section>
<section class="archive" v-if="selected&&tab==='base'&&panels.length">
<nav v-if="panels.length>1" aria-label="患者档案"><button v-for="(panel,n) in panels" :key="n" @click="showPanel(n)" :aria-pressed="n===panelIndex"><Icon :name="n===0?'materials':'checkList'"/>{{panel.panelLabel||'资料 '+(n+1)}}</button></nav>
<component :is="panels[panelIndex]" :key="selected.id+':'+selected.version+':'+panelIndex" :session="session" :patient="{id:selected.id,code:selected.code,name:selected.name,version:selected.version}"/>
</section>
<dialog v-if="session.write" ref="modal" aria-labelledby="form-title" @cancel="(saving||!canLeave())&&$event.preventDefault()">
<form @submit.prevent="save"><h1 id="form-title">{{selected?'编辑资料':'添加患者'}}</h1>
<label>姓名<input autofocus required v-model.trim="form.name" maxlength="40"></label>
<label>院内编号<input required v-model.trim="form.code" pattern="[a-zA-Z0-9_\-]+" title="字母、数字、下划线或短横线" maxlength="40"></label>
<label>性别<select v-model="form.sex"><option>未知</option><option>男</option><option>女</option></select></label>
<label>出生日期<input type="date" min="1850-01-01" :max="new Date().toLocaleDateString('sv-SE')" v-model="form.born"></label>
<label>主要诊断<input v-model.trim="form.diagnosis" maxlength="160"></label>
<p v-if="formError" role="alert">{{formError}}</p>
<div class="row"><span class="grow"/><button type="button" :disabled="saving" @click="canLeave()&&modal?.close()">取消</button><button class="primary" :disabled="saving">{{saving?'保存中…':'保存'}}</button></div>
</form></dialog></template>
<style scoped>
.patientTabs{border-bottom:1px solid var(--line);margin:22px 0 26px}.patientTabs button{padding:13px 8px;border-radius:0;border-bottom:3px solid transparent}.patientTabs .on{border-color:var(--tea);color:var(--tea);font-weight:bold}
.filters{margin:29px 0 22px}.search{display:flex;position:relative;align-items:center;width:min(360px,100%)}.search svg{position:absolute;left:13px;color:var(--muted)}.search input{width:100%;padding-left:41px}
table{width:100%;border-collapse:collapse;text-align:left;font-variant-numeric:tabular-nums;table-layout:fixed}
th,td{padding:16px;border-bottom:1px solid var(--line);overflow-wrap:anywhere}th{color:var(--muted);background:#f6f9f8;font-weight:400;font-size:14px}
.listBody,.patientPage{border:1px solid var(--line);border-radius:7px;background:white;margin-top:19px}
.patientPage{padding:20px 24px;margin-top:0}
.listBody .filters{margin:0;padding:16px 20px;flex-wrap:wrap}
.listBody .pager{padding:10px 20px}
th,td{padding:13px 20px}
th{font-size:13px;background:#f7f9f9;border-top:1px solid var(--line)}
td small{display:block;margin-top:2px;color:var(--muted)}
th:first-child{width:17%}th:nth-child(2){width:22%}th:last-child{width:46px}
td.code{font-family:Consolas,monospace}td.chev{color:var(--muted);font-size:20px}
td button{font-size:15px}
@media(max-width:1170px){th,td{padding:12px}th:nth-child(2){width:24%}}
tbody tr{cursor:pointer}tbody tr:hover{background:var(--wash)}td button{background:none;padding:0;color:var(--tea);font-weight:bold;text-align:left;overflow-wrap:anywhere}
.pager{padding:16px 0;color:var(--muted)}.pager button{font-size:21px}.empty{text-align:center;color:var(--muted);padding:74px}
h2{font-size:17px;margin:42px 0 24px;border-bottom:1px solid var(--line);padding-bottom:18px}
dl{display:grid;grid-template-columns:100px 1fr;gap:26px;margin-left:12px}dd{margin:0;overflow-wrap:anywhere}dt{color:var(--muted)}
dialog{width:min(455px,95vw);padding:32px;border:0;border-radius:10px;color:var(--ink)}dialog::backdrop{background:#10282355}
form,form label{display:grid;gap:18px}form label{gap:7px;font-size:14px;color:var(--muted)}form input,form select{width:100%;color:var(--ink)}
h1{overflow-wrap:anywhere}
@media(max-width:700px){.patientPage{padding:12px}.listBody .filters{padding:12px}.filters kbd{display:none}
th,td{padding:13px 7px;font-size:13px}th:nth-child(n+4),td:nth-child(n+4){display:none}th:first-child{width:26%}th:nth-child(2){width:42%}td.code{font-size:12px}.empty{padding:40px 12px}.listBody .pager{padding:8px 10px}.filters .grow{display:none}.search{width:100%}dialog{padding:20px}.row small{overflow-wrap:anywhere}}
</style>

