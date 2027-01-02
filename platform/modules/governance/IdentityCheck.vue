<script setup lang="ts">
import NavLink from '../../frontend/dashboard/NavLink.vue'
import {computed,ref,watch,onBeforeUnmount} from 'vue'
import {api,type Session} from '../../frontend/api'
import {protect,canLeave} from '../../frontend/leave'
import Mark from './Mark.vue'
import Glyph from './Glyph.vue'
import SelectionRow from '../../frontend/dashboard/SelectionRow.vue'
import patientArt from '../../public/studio/H01.webp'
import searchArt from '../../public/studio/H03.webp'
import reportArt from '../../public/studio/G03.webp'
import emptyArt from '../../../ECFL-素材库/插画/E-场景插画/E03-病历检索.svg'
import {person,type Material} from './intake'

type Patient={id:number;name:string;sex:string;born:string;code:string;patient_no?:string;version:number}
type Detail={candidates:Patient[];related:{id:number;file_no:string;filename:string}[];history:{previous:number;target:number;action:string}[]}
const props=defineProps<{session:Session;rows:Material[];items:Material[];types:Record<string,string>;initial:string;initialId:number;initialPatient?:number;busy:boolean}>()
const emit=defineEmits<{open:[row:Material];refresh:[]}>()
const ctx=props.session.actor+':'+props.session.org
const states=['冲突','待核实','待关联','暂缓','已关联']
const labels=['身份冲突','待核实','待关联','暂缓','已关联']
const state=(r:Material)=>r.held?'冲突':r.match_status||(r.flags.some(v=>/冲突|姓名与患者不符|编号变更/.test(v))?'冲突':r.patient_id?'已关联':'待关联')
const title=(r:Material)=>props.types[r.kind]||r.kind||'未分类'
const reason=(r:Material)=>r.held?'归属隔离':r.match_reason||r.flags.find(v=>/冲突|姓名与患者不符|编号变更/.test(v))||(r.patient_id?'已有患者归属':'缺少完整身份信息')
const all=computed(()=>[...props.rows,...props.items.filter(x=>x.held)].sort((a,b)=>states.indexOf(state(a))-states.indexOf(state(b))))
const patientFilter=ref(props.initialPatient||0)
const scope=ref(props.initial),query=ref(''),kind=ref(''),focus=ref(props.initialId)
const list=computed(()=>all.value.filter(r=>(!patientFilter.value||r.patient_id===patientFilter.value)&&(!scope.value||(scope.value==='待处理'?!r.patient_id||state(r)==='冲突':state(r)===scope.value))&&
 (!kind.value||kind.value===r.kind)&&[r.filename,r.name,r.patient_no,...(r.identity.names||[])].join(' ').toLowerCase().includes(query.value.trim().toLowerCase())))
const row=computed(()=>list.value.find(r=>r.id===focus.value)||list.value[0])
const source=ref<Material['identity']>({})
const detail=ref<Detail>(),options=ref<Patient[]>([]),target=ref<number>(),search=ref(''),note=ref(''),error=ref(''),saving=ref(false)
const candidate=computed(()=>options.value.find(p=>p.id===target.value))
const extra=ref(false),name=ref(''),sex=ref(''),born=ref('')
const historySearch=ref(''),limit=ref(5)
const searchDialog=ref<HTMLDialogElement>(),pauseDialog=ref<HTMLDialogElement>()
const pauseReason=ref('等待补充身份信息'),loading=ref(false),found=ref(false)
const history=computed(()=>props.items.flatMap(r=>(r.history||[]).map(e=>({...e,r}))).filter(e=>[e.actor,e.action,e.note,e.r.filename,person(e.r),e.r.file_no].join(' ').toLowerCase().includes(historySearch.value.trim().toLowerCase())).sort((a,b)=>b.created.localeCompare(a.created)))
const dateLocal=(v:string)=>new Date(v.replace(' ','T')+'Z').toLocaleString('zh-CN',{hour12:false})
const writable=computed(()=>props.session.write&&row.value&&!row.value.held&&!row.value.locked&&['待关联','待复核'].includes(row.value.state))
const dirty=()=>note.value.trim()||extra.value?'归属核对意见尚未提交':''
protect(dirty)
let epoch=0
async function lookup(){
 const step=++epoch
 error.value='';loading.value=true;found.value=false
 try{
  const data=await api('patients?q='+encodeURIComponent(search.value.trim()),'GET',undefined,ctx)
  if(step!==epoch)return
  const term=search.value.trim().toLowerCase()
  options.value=data.items.filter((p:Patient)=>p.name.toLowerCase().includes(term)||p.patient_no?.toLowerCase()===term);found.value=true
  target.value=options.value.length===1?options.value[0].id:undefined
  if(!options.value.length)error.value='未找到患者'
 }catch(e){if(step===epoch)error.value=(e as Error).message}
 finally{if(step===epoch)loading.value=false}
}
watch(row,async r=>{
 const step=++epoch
 loading.value=true;found.value=false
 options.value=[];detail.value=undefined;target.value=undefined;error.value='';note.value='';extra.value=false
 name.value=sex.value=born.value=search.value=''
 source.value=r?.identity||{}
 if(!r||r.held){loading.value=false;return}
 search.value=r.patient_no||r.identity.names?.[0]||''
 try{
  if(r.file_no){
   const d:Detail=await api('reviews/identity/'+r.id,'GET',undefined,ctx)
   if(step!==epoch)return
   detail.value=d
   options.value=d.candidates;found.value=true
  }
  // Older published records have no structured identity. Only show explicitly labelled source values.
  if(r.patient_id&&!Object.keys(r.identity).length){
   const {text}=await api('reviews/intake/item/'+r.id+'/detail','GET',undefined,ctx)
   if(step!==epoch)return
   const raw=String(text||'').normalize('NFKC')
   const values=(re:RegExp)=>[...new Set(Array.from(raw.matchAll(re),m=>m[1]))]
   source.value={names:values(/姓\s*名[ \t]*:[ \t]*([一-鿿·]{2,12}?)(?=\s|性别|$)/gm),
    sexes:values(/性别[ \t]*:[ \t]*([男女])/g),births:values(/出生日期[ \t]*:[ \t]*(\d{4}-\d{2}-\d{2})/g),
    codes:values(/(?:院内编号|患者编号|患者ID)[ \t]*:[ \t]*([A-Za-z0-9_-]+)/gi)}
  }
  if(r.patient_id){
   options.value=[{id:r.patient_id,name:r.name,code:r.code,sex:r.sex||'',born:r.born||'',patient_no:r.patient_no,version:0}]
   if(!props.session.review&&!r.sex){
    const current=await api('patients/'+r.patient_id,'GET',undefined,ctx)
    if(step===epoch)options.value=[current]
   }
  }else if(!options.value.length&&props.session.write&&search.value){await lookup();return}
  if(step!==epoch)return
  if(options.value.length===1)target.value=options.value[0].id
 }catch(e){if(step===epoch)error.value=(e as Error).message}
 finally{if(step===epoch)loading.value=false}
},{immediate:true})
onBeforeUnmount(()=>{epoch++})

const normal=(v:string|undefined)=>String(v||'').normalize('NFKC').replace(/\s/g,'').toUpperCase()
function compare(p?:Patient){
 const e=source.value,s=row.value?.supplement||{}
 return [['姓名',e.names?.join('、')||s.name,p?.name],['性别',e.sexes?.join('、')||s.sex,p?.sex],
 ['出生日期',e.births?.join('、')||s.born,p?.born]]
 .map(([label,a,b])=>({label,a,b,result:!a||!b||b==='未知'?'—':normal(a)===normal(b)?'一致':'不符'}))
}
const fields=computed(()=>compare(candidate.value))
const cards=computed(()=>{
 const entries=options.value.map(p=>{
  const rows=compare(p).slice(0,3),hits=rows.filter(f=>f.result==='一致'),risks=rows.filter(f=>f.result==='不符')
  const priority=rows.every(f=>f.result==='一致')?2:
    rows[0].result==='一致'&&rows[2].result==='一致'?1:0
  return {p,hits,risks,priority,rank:'',tone:''}
 }).sort((a,b)=>Number(!!a.risks.length)-Number(!!b.risks.length)||b.priority-a.priority||b.hits.length-a.hits.length)
 for(const e of entries){
  const tied=entries.some(x=>x.p.id!==e.p.id&&!x.risks.length&&x.priority===e.priority&&x.hits.length===e.hits.length)
  e.rank=row.value?.patient_id===e.p.id?'当前患者':e.risks.length?'存在冲突':!e.hits.length?'无匹配依据':
    tied?'待核实':e.priority>=2?'优先推荐':'可能匹配'
  e.tone=e.risks.length?'risk':e.rank==='优先推荐'||e.rank==='当前患者'?'good':e.rank==='待核实'?'pending':'neutral'
 }
 return entries
})
const complete=computed(()=>fields.value.slice(0,3).every(f=>!!f.a))
const canConfirm=computed(()=>{
 const eligible=cards.value.filter(c=>!c.risks.length&&c.hits.length>=2)
 return !!candidate.value&&!fields.value.some(f=>f.result==='不符')&&
  (complete.value||eligible.length===1&&eligible[0].p.id===candidate.value.id)
})
const canCreate=computed(()=>found.value&&!loading.value&&writable.value&&!row.value?.patient_id&&complete.value&&
 !options.value.length&&state(row.value!)!=='冲突'&&state(row.value!)!=='暂缓')
const basis=computed(()=>fields.value.some(f=>f.result==='不符')?
 fields.value.filter(f=>f.result==='不符').map(f=>f.label).join('、')+'不一致':
 candidate.value?(canConfirm.value?fields.value.filter(f=>f.result==='一致').map(f=>f.label+'一致').join(' · '):
 '请补齐身份信息并核对原件'):options.value.length?'请选择候选患者':'暂无可核实的患者归属')
function pick(p:Patient){
 if(saving.value||loading.value)return
 target.value=p.id
 searchDialog.value?.close()
}
async function createPatient(){
 if(!canCreate.value||!row.value)return
 const values=fields.value
 if(!confirm('为 '+values[0].a+' 新建患者档案并关联 '+row.value.filename+'？'))return
 saving.value=true;error.value=''
 try{
  const patient:Patient=await api('patients','POST',{name:values[0].a,sex:values[1].a,born:values[2].a,code:row.value.identity.codes?.length===1?row.value.identity.codes[0]:''},ctx)
  options.value=[patient];target.value=patient.id
  const current=await api('reviews/identity/'+row.value.id,'GET',undefined,ctx)
  if(current.patient_id&&current.patient_id!==patient.id)throw Error('资料归属已变化，请刷新后核对')
  if(!current.patient_id)await api('reviews/identity/decision','POST',{action:'确认归属',items:[{material:row.value.id,version:current.version}],
   patient:patient.id,revision:patient.version,note:'人工核实后新建患者档案'},ctx)
  note.value='';emit('refresh')
 }catch(e){error.value=(e as Error).message}
 finally{saving.value=false}
}
function choose(r:Material){
 if(!saving.value&&(!dirty()||canLeave()))focus.value=r.id
}
function filter(v:string){
 if(saving.value||dirty()&&!canLeave())return
 scope.value=v;focus.value=0
}
async function act(action:string){
 const r=row.value,p=candidate.value
 if(!r||saving.value||loading.value||!writable.value)return
 const assigning=action==='确认归属'
 if(assigning&&(!p||!canConfirm.value))return
 if(action==='暂缓'&&!note.value.trim())note.value=pauseReason.value
 if(!note.value.trim()&&action==='恢复')note.value='补充资料后恢复核对'
 if(!confirm(action+' · '+r.filename+(assigning?' → '+p?.name+'（'+p?.patient_no+'）':'')+'？'))return
 saving.value=true;error.value=''
 try{
  let patient=assigning?p:undefined
  const body={action,patient:patient?.id,revision:patient?.version,note:note.value.trim()||'人工核对原件'}
  if(r.file_no)await api('reviews/identity/decision','POST',{...body,items:[{material:r.id,version:r.version}],name:name.value,sex:sex.value,born:born.value||null},ctx)
  else await api('reviews/intake/item/'+r.id+'/decision','POST',{...body,version:r.version},ctx)
  note.value='';extra.value=false;pauseDialog.value?.close()
  if(['确认归属','暂缓'].includes(action))focus.value=list.value.find(x=>x.id!==r.id&&state(x)!=='已关联')?.id||r.id
  emit('refresh')
 }catch(e){error.value=(e as Error).message}
 finally{saving.value=false}
}
</script>
<template>
<div class="idCheck">
<div class="panes">
<section class="box inbox">
<div class="row inboxHeading"><img :src="searchArt" class="headingArt" alt=""><h2>核对资料</h2><span class="grow"/><button class="link" @click="filter('');patientFilter=0;query=kind=''">重置</button></div>
<div v-if="patientFilter" class="row patientScope"><span>{{all.find(r=>r.patient_id===patientFilter)?.name||'当前患者'}}</span><span class="grow"/><button class="link" @click="!dirty()||canLeave()?patientFilter=0:undefined">全部资料</button></div>
<label class="findInput row"><Glyph name="search"/><input v-model="query" type="search" placeholder="姓名、编号、文件名" aria-label="搜索核对资料"></label>
<div class="row"><select v-model="scope" aria-label="核对状态"><option value="">全部状态</option><option>待处理</option><option v-for="(s,i) in states" :value="s">{{labels[i]}}</option></select>
<select v-model="kind" aria-label="核对类型"><option value="">全部类型</option><option v-for="k in new Set(all.map(r=>r.kind))" :value="k">{{types[k]||k}}</option></select></div>
<div class="choices">
<SelectionRow v-for="r in list" :key="r.id" :title="person(r)==='—'?'未知患者':person(r)" :selected="row?.id===r.id" @select="choose(r)">
<template #status><span class="itemStatus">{{labels[states.indexOf(state(r))]}}</span></template>
<template #meta><span :title="r.filename">{{title(r)}}</span><time>{{r.day||'—'}}</time></template>
<template #details><span class="itemReason" :title="reason(r)">{{reason(r)}}</span></template>
</SelectionRow>
<div v-if="!list.length" class="emptyIllustration"><img :src="emptyArt" alt=""><p>{{busy?'读取中…':'暂无符合条件的资料'}}</p></div>
</div></section>
<section class="box compareBox">
<header class="row"><img :src="patientArt" class="identityArt" alt=""><h2>身份核对</h2><span class="grow"/><span v-if="row" :class="'tag s'+states.indexOf(state(row))">{{labels[states.indexOf(state(row))]}}</span></header>
<template v-if="row">
<div class="fileCard row"><span class="paper"><img :src="reportArt" alt=""></span><div class="grow"><b>{{title(row)}}</b><small :title="row.filename">{{row.file_no||row.filename}}</small></div><div class="fileDate">{{row.day||'—'}}<NavLink v-if="row.method&&(!row.held||session.review)" @click="emit('open',row)">查看原件</NavLink></div></div>
<section class="candidateBlock">
<div class="row sectionHeading"><span class="sectionDot"/><h3>{{row.patient_id?'关联患者':'候选患者'}}</h3><small>{{options.length}} 人</small><span class="grow"/><button v-if="writable&&!row.patient_id&&state(row)!=='暂缓'" class="link" @click="searchDialog?.showModal()"><Glyph name="search"/>查找患者</button></div>
<div class="candidateCards">
<SelectionRow v-for="c in cards" :key="c.p.id" class="patientCard" variant="profile" :title="c.p.name" :selected="target===c.p.id" :disabled="saving||loading" @select="pick(c.p)">
<template #status><span class="recommendation" :class="c.tone">{{c.rank}}</span></template>
<template #meta><div class="identityMeta"><span><small>出生日期</small><b>{{c.p.born||'未登记'}}</b></span><span><small>性别</small><b>{{c.p.sex||'—'}}</b></span><span><small>系统编号</small><b>{{c.p.patient_no||'—'}}</b></span></div></template>
<template #details><div class="matchEvidence"><span v-for="f in c.hits"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="m4 10 4 4 8-9" fill="none" stroke="currentColor" stroke-width="2"/></svg>{{f.label}}一致</span>
<span v-for="f in c.risks" class="risk"><Glyph name="alert"/>{{f.label}}不一致</span>
<small v-if="!c.hits.length&&!c.risks.length">暂无一致信息</small></div></template>
</SelectionRow>
</div>
<div v-if="!cards.length" class="candidateEmpty"><img :src="emptyArt" alt=""><p>{{loading?'正在查找患者…':'暂无候选患者'}}</p></div>
</section>
<section class="identityBlock">
<div class="row sectionHeading"><span class="sectionDot"/><h3>身份比对</h3><span class="grow"/><small v-if="candidate?.patient_no">{{candidate.patient_no}}</small></div>
<div class="matrix">
<div class="line head"><span>核对项</span><b>来源资料</b><span></span><b>{{row.patient_id===target?'当前患者':'候选患者'}}</b></div>
<div class="line" v-for="f in fields" :class="{bad:f.result==='不符'}">
<span>{{f.label}}</span><strong>{{f.a||'—'}}</strong>
<svg v-if="f.result==='一致'" class="same" viewBox="0 0 20 20" aria-label="一致"><circle cx="10" cy="10" r="8" fill="none" stroke="currentColor"/><path d="m6 10 3 3 5-6" fill="none" stroke="currentColor" stroke-width="1.4"/></svg>
<Glyph v-else-if="f.result==='不符'" name="alert" aria-label="不符"/><span v-else class="missing">—</span>
<strong>{{f.b||'—'}}</strong></div>
</div></section>
<div class="basis" :class="{bad:fields.some(f=>f.result==='不符'),good:canConfirm}"><Glyph :name="fields.some(f=>f.result==='不符')?'alert':canConfirm?'check':'file'"/><div><b>{{row.held?'归属隔离':basis}}</b><small v-if="candidate?.patient_no">{{candidate.patient_no}}</small></div></div>
<form v-if="extra&&writable" class="supplement" @submit.prevent="act('补充信息')">
<div class="row"><h3>补充身份信息</h3><span class="grow"/><button type="button" class="link" @click="extra=false">取消补充</button></div>
<label>姓名<input v-model="name" required maxlength="40" placeholder="姓名"></label>
<label>性别<select v-model="sex" aria-label="性别" required><option value="">请选择</option><option>男</option><option>女</option></select></label>
<label>出生日期<input v-model="born" type="date" aria-label="出生日期" required></label>
<button class="start" :disabled="saving||loading||busy">保存并匹配</button>
</form>
<p v-if="error" role="alert">{{error}}</p>
<footer v-if="writable&&!row.patient_id" class="row actions">
<button v-if="!row.patient_id&&row.file_no&&state(row)!=='暂缓'&&!extra" class="link" :disabled="saving||loading" @click="extra=true;name=fields[0].a||'';sex=fields[1].a||'';born=fields[2].a||''">补充信息</button><span class="grow"/>
<template v-if="!extra">
<button v-if="state(row)==='暂缓'" class="start" :disabled="saving||busy||loading" @click="act('恢复')">恢复核对</button>
<template v-else-if="!row.patient_id">
<button v-if="row.file_no" :disabled="saving||loading" @click="pauseDialog?.showModal()">暂缓</button>
<button v-if="canCreate" class="start" :disabled="saving||busy" @click="createPatient">建档并关联</button>
<button v-else class="start" :disabled="saving||busy||loading||!canConfirm" @click="act('确认归属')">确认归属</button>
</template></template>
</footer>
<footer v-else class="row readonly"><Glyph :name="row.locked?'lock':'check'"/>{{row.patient_id?'已关联':row.held?'归属隔离':'仅查看'}}<span class="grow"/><small v-if="row.locked">复核记录已锁定</small></footer>
</template><p v-else class="empty">暂无核对资料</p>
</section></div>
<details class="box logs">
<summary><Mark name="tasks"/><h2>处理记录</h2><span class="grow"/><Glyph name="down"/></summary>
<div class="row logSearch"><input type="search" v-model="historySearch" placeholder="姓名、文件名、操作或处理人" aria-label="搜索处理记录"></div>
<table><thead><tr><th>时间</th><th>资料名称</th><th>处理人</th><th>操作</th><th>处理依据</th></tr></thead>
<tbody><tr v-for="e in history.slice(0,limit)"><td>{{dateLocal(e.created)}}</td><td>{{e.r.filename}}</td><td>{{e.actor}}</td><td>{{e.action}}</td><td>{{e.note}}</td></tr></tbody></table>
<button v-if="limit<history.length" class="link" @click="limit+=30">查看更多</button>
<p v-if="!history.length" class="muted">暂无处理记录</p>
</details>
<dialog ref="searchDialog" class="identityDialog" aria-label="查找患者">
<header class="row"><h2>查找患者</h2><span class="grow"/><button class="link" @click="searchDialog?.close()">关闭</button></header>
<form class="row" @submit.prevent="lookup"><input v-model="search" type="search" placeholder="姓名、系统编号" aria-label="搜索患者"><button class="start" :disabled="loading">查找</button></form>
<div class="searchResults"><SelectionRow v-for="c in cards" :key="c.p.id" class="patientCard" variant="profile" :title="c.p.name" :selected="target===c.p.id" @select="pick(c.p)">
<template #status><span class="recommendation" :class="c.tone">{{c.rank}}</span></template>
<template #meta><div class="identityMeta"><span><small>出生日期</small><b>{{c.p.born||'—'}}</b></span><span><small>性别</small><b>{{c.p.sex||'—'}}</b></span><span><small>系统编号</small><b>{{c.p.patient_no||'—'}}</b></span></div></template>
<template #details><div class="matchEvidence"><span v-for="f in c.hits">{{f.label}}一致</span><span v-for="f in c.risks" class="risk">{{f.label}}不一致</span><small v-if="!c.hits.length&&!c.risks.length">暂无一致信息</small></div></template>
</SelectionRow>
<p v-if="!options.length" class="muted">{{loading?'查找中…':'未找到患者'}}</p></div>
</dialog>
<dialog ref="pauseDialog" class="identityDialog" aria-label="暂缓核对">
<form @submit.prevent="act('暂缓')"><header class="row"><h2>暂缓核对</h2><span class="grow"/><button type="button" class="link" @click="pauseDialog?.close()">关闭</button></header>
<div class="pauseFields"><label>暂缓原因<select v-model="pauseReason"><option>等待补充身份信息</option><option>等待关联报告</option><option>等待核实原件</option></select></label>
<label>处理依据（选填）<textarea v-model="note" maxlength="500" rows="3"/></label></div>
<footer class="row"><span class="grow"/><button type="button" @click="pauseDialog?.close()">取消</button><button class="start" :disabled="saving">确认暂缓</button></footer></form>
</dialog>
</div>
</template>
<style>
#app #main .intake .idCheck{
 padding:8px;display:grid;gap:8px;
 .box{padding:16px;border-radius:14px}
 .panes{display:grid;gap:12px;grid-template-columns:clamp(250px,25%,300px) minmax(0,1fr);max-width:1000px;width:100%;margin:auto;align-items:stretch}
 .inbox{display:flex;flex-direction:column;gap:10px}
 .patientScope{color:var(--teal);background:#eef8f5;border-radius:7px;padding:5px 10px;font-size:13px}
 .compareBox{padding:0;overflow:hidden;width:100%;max-width:none;background:white}
 .s0{--c:#b4464c;--p:#fff0ed}.s1{--c:#b46612;--p:#fff3df}.s2{--c:#4066bf;--p:#edf3ff}.s3{--c:#687a92;--p:#eef2f7}.s4{--c:#008477;--p:#e3f7f3}
 .choices .tag,header>.tag{background:var(--p);color:var(--c)}
 :is(input,select,textarea){padding:8px 10px;background:white;border:1px solid var(--line);border-radius:8px;width:100%;font-size:13px}
 .choices{flex:1;min-height:400px;overflow:auto;height:0;flex-basis:0;contain:size}
 .compareBox>header{padding:16px 20px;border-bottom:1px solid var(--line)}
 .compareBox>header h2{font-size:18px}
 .compareBox>header .tag{border-radius:20px;padding:4px 10px}
 .fileCard{margin:16px 20px 0;padding:12px 14px;background:#f4f8fc;border-radius:10px;gap:12px}
 .paper{display:grid;place-items:center;border:1px solid #b7cfff;border-radius:5px;background:#eaf2ff;color:#4b74cc;width:31px;height:37px;flex:none}
 .fileCard b{display:block;font-size:14px}
 .fileCard small{display:block;max-width:320px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
 .fileDate{text-align:right;font-size:13px;color:#496882;flex:none}
 .fileDate button{display:block;margin-left:auto;padding:3px 0;font-size:12px}
 .candidateBlock,.identityBlock{padding:16px 20px 0}
 .candidateBlock>.row,.identityBlock>.row{margin-bottom:10px}
 .candidateBlock .muted{margin:0}
 .candidateCards{display:grid;grid-template-columns:1fr;grid-auto-rows:max-content;gap:8px;max-height:290px;overflow:auto}
 .risk{color:#b6433c}
 .matrix{border:1px solid var(--line);border-radius:10px;overflow:hidden}
 .line{display:grid;grid-template-columns:22% 34% 10% 34%;align-items:center;padding:9px 13px;min-height:40px;overflow-wrap:anywhere}
 .line+.line{border-top:1px solid #ecf0f5}
 .line span:first-child{color:var(--dim);font-size:13px}
 .line.top,.line.head{font-size:13px;background:#f5f8fc;font-weight:600;color:#506881}
 .line strong{font-weight:500}
 .line>:last-child{padding-left:7px}
 .line .missing,.line svg{justify-self:center}
 .line .missing{color:#a5b6c7}
 .line svg{width:18px;height:18px;color:#b6433c}
 .line .same{color:#079982}
 .line.bad{color:#b6433c;background:#fff1ee}
 .basis{margin:12px 20px 16px;border-radius:9px;padding:10px 12px;font-size:13px;display:flex;gap:8px;color:#456691;background:#f1f6fc;align-items:start}
 .basis svg{flex:none;margin-top:1px}.basis small{display:block;margin-top:4px}
 .basis.good{color:#00796d;background:#eaf8f4}.basis.bad{color:#b6433c;background:#fff1ee}
 .actions,.readonly{padding:15px 20px;border-top:1px solid var(--line);gap:10px;flex-wrap:wrap}
 .actions button{font-weight:600;min-height:39px;border:1px solid var(--line);border-radius:8px;padding:8px 14px}
 .actions .link{border:none;padding-left:0}
 .actions .start{border-color:var(--teal);color:white;background:var(--teal);min-width:114px}
 .readonly{color:var(--teal)}
 .compareBox p[role=alert]{margin:0 20px 15px;color:#b6433c}
 .supplement{display:grid;grid-template-columns:1fr 100px 1fr;gap:9px;margin:0 20px 16px;padding:14px;background:#f5f8fc;border:1px solid var(--line);border-radius:10px}
 .supplement>.row{grid-column:1/-1}
 label{font-size:13px;color:var(--dim);display:block}
 label :is(input,select,textarea){display:block;margin-top:5px}
 .supplement>button{grid-column:3}
 .logs{width:100%;max-width:1000px;margin:auto}
 .logs summary{display:flex;align-items:center;gap:10px}
 .logs .logSearch{margin-top:12px}
 .logs input{margin-left:auto;max-width:300px}
 .logs table{width:100%;margin-top:10px;table-layout:fixed;border-collapse:collapse;font-size:13px}
 .logs td,.logs th{text-align:left;padding:9px;border-bottom:1px solid var(--line);overflow-wrap:anywhere}
 .logs th{background:#f5f8fc;color:var(--dim);font-weight:500}
 .logs th:nth-child(2){width:30%}.logs th:nth-child(3),.logs th:nth-child(4){width:12%}
 .identityDialog{width:min(450px,calc(100vw - 32px));padding:0;color:var(--ink);border:1px solid var(--line);border-radius:14px;background:white}
 .identityDialog::backdrop{background:#15364f42;backdrop-filter:blur(2px)}
 .identityDialog header,.identityDialog footer{padding:15px 18px;border-bottom:1px solid var(--line)}
 .identityDialog>form.row{padding:15px 18px}
 .identityDialog .searchResults{padding:0 18px 18px;display:grid;grid-auto-rows:max-content;gap:9px;max-height:400px;overflow:auto}
 .identityDialog button{border-radius:8px}
 .pauseFields{padding:16px 18px;display:grid;gap:12px}
 .identityDialog footer{border-top:1px solid var(--line);border-bottom:0}

 .panes{gap:12px}
 .inbox{background:linear-gradient(180deg,#f7fbfc 0,#fff 180px);border-color:#dbe7ec}
 .inboxHeading{padding-bottom:3px;gap:10px}
 .headingArt{width:40px;height:40px;object-fit:contain}
 .inboxHeading h2{font-size:17px}
 .findInput{display:flex;align-items:center;background:white;border:1px solid #dce7ed;border-radius:9px;padding:0 10px;color:#8295ab;gap:6px}
 .findInput input{border:none;background:none;padding:9px 0;box-shadow:none;flex:1}
 .findInput input:focus-visible{outline:none}
 .findInput:focus-within{border-color:#58afa5;box-shadow:0 0 0 3px #e7f4f1}
 .choices{padding:2px}
 .emptyIllustration{display:grid;justify-items:center;padding:35px 12px;color:var(--dim);font-size:13px}
 .emptyIllustration img{width:130px;max-width:80%;margin-bottom:10px;opacity:.8}
 .compareBox{border-color:#d5e7e5;box-shadow:0 4px 18px #34577808}
 .compareBox>header{background:radial-gradient(ellipse at 88% 0%,#e6f3fa 0,transparent 57%),linear-gradient(110deg,#f1faf7,#f9fcff);padding:17px 20px;gap:12px;border-bottom-color:#dcece8}
 .identityArt{width:48px;height:48px;object-fit:contain;filter:drop-shadow(0 3px 3px #24666b13)}
 .compareBox>header h2{font-size:21px;letter-spacing:.03em}
 .compareBox>header .tag{font-size:12px;border:1px solid #d7eee8;padding:5px 11px;background:#fff}
 .fileCard{background:linear-gradient(105deg,#f3f7fc,#fbfcfe);border:1px solid #e5ecf4;padding:12px 14px;gap:12px}
 .paper{width:48px;height:50px;background:none;border:none}
 .paper img{width:49px;height:49px;object-fit:contain}
 .fileCard small{margin-top:4px;color:#8395aa;font-size:12px}
 .fileDate{font-size:12px}
 .fileDate button{margin-top:5px;background:white;border:1px solid #d3e8e3;border-radius:6px;padding:4px 8px;color:#077e71}
 .sectionHeading{gap:8px}
 .sectionDot{width:5px;height:14px;border-radius:4px;background:#30998c;display:inline-block;flex:none}
 .sectionHeading h3{font-size:15px;color:#28475e}
 .candidateBlock>.row small{color:#92a3b6}
 .candidateEmpty{display:flex;gap:14px;align-items:center;background:#f8fbfc;border:1px dashed #d7e4e9;border-radius:10px;padding:8px 18px;color:#7890a5;font-size:13px}
 .candidateEmpty img{width:75px;height:58px;object-fit:contain;opacity:.75}
 .matrix{border-color:#dbe6ec;box-shadow:0 2px 5px #33587905}
 .line.head{background:linear-gradient(90deg,#edf6f6,#f5f8fc);color:#4b7081}
 .line:not(.head){min-height:43px}
 .line:not(.head):nth-child(odd){background:#fbfdfe}
 .line.bad,.line.bad:nth-child(odd){background:#fff0ed;color:#b6433c}
 .line strong{font-size:14px}
 .line>span:first-child{font-size:13px}
 .basis{border:1px solid #e3ebf6;border-radius:10px;gap:10px}
 .basis.good{background:linear-gradient(110deg,#e9f8f0,#f2faf8);border-color:#d4eade}
 .basis.bad{border-color:#f2d8d2}
 .basis b{font-weight:600}
 .basis small{color:#8198a0;font-size:12px}
 .readonly{background:#fbfdfd;color:#168573;border-top-color:#e2eeea}
 .actions{background:#fbfdfd}
 .actions .start{background:linear-gradient(105deg,#087d72,#14958c);border-color:#087d72;box-shadow:0 3px 6px #13786a18}
 .logs{border-color:#e0e8ef;box-shadow:0 2px 9px #24486304}
 .logs summary{gap:11px}
 .logs summary h2{font-size:16px}
 .logs summary .emblem{width:30px;height:30px}
 .choices{display:block;padding:1px 2px 3px}
 .choices>.db-selection-row+.db-selection-row{margin-top:8px}
 .choices .db-selection-row{margin-bottom:8px}
 .itemStatus{color:#7b8c9c;font-size:11px}
 .itemReason{font-size:12px;color:#8494a4}
 .recommendation{font-size:12px;font-weight:500;color:#60788b}
 .recommendation.risk{color:#ae5149}
 .identityMeta{display:grid;grid-template-columns:1fr 70px minmax(0,1.3fr);gap:14px;width:100%;font-variant-numeric:tabular-nums}
 .identityMeta>span{display:grid;gap:4px;min-width:0}
 .identityMeta small{font-size:11px;color:#8b99a7}
 .identityMeta b{font-size:13px;color:#485f74;font-weight:500;overflow-wrap:anywhere}
 .matchEvidence{display:flex;align-items:center;flex-wrap:wrap;gap:6px 14px;color:#697f91;font-size:12px}
 .matchEvidence>span{display:inline-flex;align-items:center;gap:4px}
 .matchEvidence svg{width:14px;height:14px}
 .matchEvidence .risk{color:#ae5149}
 @media(max-width:1200px){.panes{grid-template-columns:260px minmax(0,1fr)}.candidateCards{grid-template-columns:1fr}.compareBox{max-width:none}.compareBox>header,.actions,.readonly{padding-inline:16px}.fileCard,.basis{margin-inline:16px}.candidateBlock,.identityBlock{padding-inline:16px}}
}
</style>
