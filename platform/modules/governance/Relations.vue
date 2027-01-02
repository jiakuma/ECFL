<script setup lang="ts">
import {computed,onMounted,onBeforeUnmount,ref,watch,inject} from 'vue'
import {api,type Session} from '../../frontend/api'
import {canLeave} from '../../frontend/leave'
import NavLink from '../../frontend/dashboard/NavLink.vue'
import RelationOverview from '../../frontend/dashboard/statistics/RelationOverview.vue'
import type {RelationOverviewData,RelationStat,Level} from '../../frontend/dashboard/statistics/types'
import RelationEditor from '../../frontend/dashboard/relations/RelationEditor.vue'
import type {State,RecordItem} from '../../frontend/dashboard/relations/graph'
import type {Original,Target} from '../../frontend/dashboard/relations/original'
import {graphAdapter,nativeId,type Workspace,type PatientRow,type Todo} from './relation_adapter'
import {originalLoader} from './relation_original'
import Glyph from './Glyph.vue'
import Mark from './Mark.vue'
const props=defineProps<{session:Session}>()
type Batch={id:number;name:string}
type Overview={data:RelationOverviewData;patients:PatientRow[];todos:Todo[];processing:number}
const batches=ref<Batch[]>([]),batch=ref(''),overview=ref<Overview>()
const mode=ref<'overview'|'workspace'>('overview'),patient=ref(''),selection=ref('')
const query=ref(''),bucket=ref(''),level=ref<Level|'all'>('all'),page=ref(1)
const busy=ref(false),error=ref(''),raw=ref<Workspace>(),version=ref(0)
const nav=inject<{open:(module:string)=>void}>('intake.navigation')
let timer:ReturnType<typeof setTimeout>|undefined
let serial=0,alive=true,source:ReturnType<typeof originalLoader>|undefined
const context=computed(()=>props.session.actor+':'+props.session.org)
const adapted=computed(()=>raw.value?.job?graphAdapter(raw.value):undefined)
const patients=computed(()=>overview.value?.patients||[])
const shown=computed(()=>patients.value.filter(row=>(row.name+' '+row.patient_no).toLowerCase().includes(query.value.trim().toLowerCase())
 &&(!bucket.value||row.groups.includes(bucket.value))
 &&(level.value==='all'||row.groups.some(key=>key.startsWith(level.value+':')))))
const maxPage=computed(()=>Math.max(1,Math.ceil(shown.value.length/10)))
const todos=computed(()=>(overview.value?.todos||[]).filter(row=>(!bucket.value||row.bucket===bucket.value)
 &&(level.value==='all'||row.bucket.startsWith(level.value+':'))))
watch([query,bucket,level],()=>page.value=1)
function reset(){clearTimeout(timer);source?.dispose();source=undefined;raw.value=undefined;version.value++}
async function loadOverview(quiet=false){
 clearTimeout(timer)
 const seq=++serial
 if(!quiet)busy.value=true;error.value=''
 try{
  const data:Overview=await api('relations/overview'+(batch.value?'?batch='+batch.value:''),'GET',undefined,context.value)
  if(alive&&seq===serial){overview.value=data;if(data.processing)timer=setTimeout(()=>loadOverview(true),2000)}
 }catch(e){if(alive&&seq===serial)error.value=(e as Error).message}
 finally{if(alive&&seq===serial)busy.value=false}
}
async function initialize(){
 reset();mode.value='overview';bucket.value='';query.value='';level.value='all'
 const seq=++serial,ctx=context.value
 busy.value=true;error.value=''
 try{
  const values:Batch[]=await api('batches','GET',undefined,ctx)
  if(!alive||seq!==serial)return
  batches.value=values
  const previous=sessionStorage.getItem('ecfl.relation.batch.'+ctx)
  batch.value=values.some(row=>String(row.id)===previous)?previous!:String(values[0]?.id||'')
  await loadOverview()
 }catch(e){if(alive&&seq===serial){error.value=(e as Error).message;busy.value=false}}
}
function changeBatch(){
 sessionStorage.setItem('ecfl.relation.batch.'+context.value,batch.value)
 bucket.value='';level.value='all';page.value=1
 loadOverview()
}
async function loadWorkspace(number:string,candidate=''){
 clearTimeout(timer)
 const seq=++serial
 reset();patient.value=number;selection.value=candidate;mode.value='workspace';busy.value=true;error.value=''
 try{
  const result:Workspace=await api('relations/patients/'+encodeURIComponent(number)+'/workspace','GET',undefined,context.value)
  if(!alive||seq!==serial)return
  raw.value=result
  if(result.job)source=originalLoader(result.job,context.value)
  else if(result.processing)timer=setTimeout(()=>loadWorkspace(number,candidate),2000)
 }catch(e){if(alive&&seq===serial)error.value=(e as Error).message}
 finally{if(alive&&seq===serial)busy.value=false}
}
function enter(row:PatientRow,candidate=''){
 if(!canLeave())return
 loadWorkspace(row.patient_no,candidate)
}
function openTodo(row:Todo){
 const person=patients.value.find(p=>p.patient_no===row.patient_no)
 if(person)enter(person,String(row.id))
}
function switchPatient(event:Event){
 const input=event.target as HTMLSelectElement
 if(!canLeave()){input.value=patient.value;return}
 loadWorkspace(input.value)
}
function back(){
 if(!canLeave())return
 serial++;reset();mode.value='overview';error.value='';loadOverview()
}
async function save(state:State,entry:RecordItem){
 if(!raw.value?.job)throw Error('请重新获取当前患者的关联结果')
 const ctx=context.value,job=raw.value.job,seq=serial
 const memberships=state.links.filter(link=>!link.system&&(link.from.startsWith('e:')||link.from.startsWith('series:')))
  .map(link=>{
   const examination=link.from.startsWith('e:')?nativeId(link.from):raw.value!.series.find(s=>'series:'+s.id===link.from)!.examination
   const material=raw.value!.nodes.find(n=>n.id===nativeId(link.to))!.material
   return {id:link.id,examination,material,confirmed:link.confirmed}
  })
 const result=await api('relations/jobs/'+job+'/workspace','POST',{
  revision:raw.value.revision,note:entry.note,layout:state.layout,memberships,
  links:state.links.filter(link=>!link.system&&link.from.startsWith('o:')&&link.to.startsWith('o:')).map(link=>({
   id:link.id,source:nativeId(link.from),target:nativeId(link.to),confirmed:link.confirmed,
   start:link.start||'right',end:link.end||'left'
  }))
 },ctx)
 if(!alive||ctx!==context.value||seq!==serial)throw Error('患者已切换')
 raw.value.revision=result.revision
 raw.value.history=[entry,...raw.value.history]
 if(memberships.length||raw.value.memberships.some(m=>m.decision==='待核对'))
  setTimeout(()=>{if(alive&&ctx===context.value)loadWorkspace(patient.value)},0)
}
async function loadOriginal(target:Target):Promise<Original>{
 if(!source)throw Error('患者资料已更新，请刷新')
 return source.load(target)
}
function filter(row:RelationStat|null){bucket.value=row?.id||''}
onMounted(initialize)
watch(()=>context.value,()=>{serial++;overview.value=undefined;initialize()})
onBeforeUnmount(()=>{alive=false;serial++;clearTimeout(timer);source?.dispose()})
</script>
<template>
<section class="relations-page" aria-label="关联治理">
 <div class="deskNav">
  <nav><button :class="{on:mode==='overview'}" @click="mode==='workspace'&&back()">资料总览</button>
  <button :class="{on:mode==='workspace'}" :disabled="!patients.length" @click="enter(patients.find(row=>row.patient_no===patient)||patients[0])">关联工作区</button></nav>
  <span v-if="overview?.processing&&mode==='overview'" class="processing">正在关联资料…</span><span class="spacer"/>
  <select v-if="mode==='overview'" v-model="batch" aria-label="关联批次" :disabled="busy" @change="changeBatch"><option value="">全部批次</option><option v-for="b in batches" :key="b.id" :value="String(b.id)">{{b.name}}</option></select>
  <select v-else :value="patient" aria-label="工作区患者" :disabled="busy" @change="switchPatient"><option v-for="row in patients" :key="row.patient_no" :value="row.patient_no">{{row.name}}　{{row.patient_no}}</option></select>
  <button :disabled="busy" aria-label="刷新" @click="mode==='overview'?loadOverview():canLeave()&&loadWorkspace(patient)"><Glyph name="refresh"/></button>
  <NavLink v-if="nav&&session.write" @click="nav.open('materials')">数据汇聚</NavLink>
 </div>
 <p v-if="error" class="message error" role="alert">{{error}} <NavLink @click="mode==='overview'?loadOverview():loadWorkspace(patient)">重试</NavLink></p>
 <p v-if="busy" class="message" role="status">正在读取关联资料…</p>
 <template v-if="mode==='overview'&&overview">
  <div class="catalog">
  <div class="overview-upper">
  <RelationOverview :key="batch" :data="overview.data" @scope="level=$event" @select="filter"/>
   <div class="intake relation-panel"><section class="box side todo">
    <div class="row"><Mark name="tasks"/><h2>待办核对</h2><span class="tag warn">{{todos.length}} 项</span></div>
    <button v-for="row in todos" :key="row.id" class="todo-row" @click="openTodo(row)">
     <span class="todo-patient">{{row.name}}<small>{{row.patient_no}}</small></span>
     <span class="todo-pair">{{row.source}}<span>—</span>{{row.target}}</span>
     <span class="todo-reason">{{row.reason}}</span>
    </button>
    <p v-if="!todos.length" class="muted">暂无待核对关系</p>
   </section></div>
  </div>
   <div class="intake relation-panel"><section class="box directory">
    <div class="row filters"><Mark name="folder"/><h2>患者资料目录</h2><NavLink v-if="bucket" @click="bucket=''">取消关系筛选</NavLink><span class="grow"/><label><Glyph name="search"/><input type="search" v-model="query" placeholder="姓名、系统编号" aria-label="关联患者搜索"></label></div>
    <table><thead><tr><th>患者</th><th>系统编号</th><th>参与资料</th><th>已确认</th><th>待核对</th><th>操作</th></tr></thead>
     <tbody><tr v-for="row in shown.slice((page-1)*10,page*10)" :key="row.patient_no"><td><b>{{row.name}}</b></td><td>{{row.patient_no}}</td><td>{{row.files}} 份</td><td>{{row.confirmed}} 条</td><td>{{row.pending}} 条</td><td><NavLink :disabled="!row.eligible" @click="enter(row)">关联工作区</NavLink></td></tr></tbody>
    </table>
    <p v-if="!shown.length" class="empty">暂无符合条件的患者资料</p>
    <div class="row" id="paging"><small>{{shown.length}} 位患者</small><span class="grow"/><button :disabled="page===1" @click="page--" aria-label="上一页">‹</button><button aria-current="page">{{page}}</button><small>/ {{maxPage}}</small><button :disabled="page>=maxPage" @click="page++" aria-label="下一页">›</button></div>
   </section></div>
  </div>
 </template>
 <template v-if="mode==='workspace'&&!busy">
  <RelationEditor v-if="adapted&&raw" :key="patient+':'+raw.job+':'+version" :data="adapted.graph" :originals="adapted.originals" :initial="adapted.initial" :history="raw.history" :initial-selection="raw.aliases[selection]||selection" :save="save" :load-original="loadOriginal" :read-only="!session.write"/>
  <section v-else-if="!error" class="panel work-empty"><h2>{{raw?.processing?'关联资料正在处理中':raw?.processing_error||'暂无可关联资料'}}</h2></section>
 </template>
</section>
</template>
<style src="./desk.css"></style>
<style scoped>
.relations-page{color:#182f49;background:#f2f6fa;min-width:0;font:14px/1.5 'Segoe UI','Microsoft YaHei',sans-serif}.deskNav{display:flex;align-items:center;gap:12px;margin:0;padding:10px 16px;border-bottom:1px solid #dde6ef;background:white}.deskNav nav{display:flex;gap:4px;background:#f1f5f9;padding:4px;border-radius:9px}.deskNav nav button{border:0;background:transparent;padding:5px 14px;font-weight:600}.deskNav nav button.on{background:white;color:#06776c;box-shadow:0 1px 4px #172e451a}.deskNav>button{border:0;background:transparent}.deskNav>button svg{width:18px;height:18px}.processing{font-size:12px;color:#647992}h2{font-size:16px;margin:0}.spacer{flex:1}
.deskNav select,.deskNav button{font:inherit;color:#415973;padding:7px 9px;border:0;border-radius:7px;background:none;cursor:pointer}.deskNav select{font-size:13px;max-width:330px;padding:7px;border:1px solid #dde6ef}.deskNav button:hover{color:#2067bf;background:#eaf3fe}.deskNav button:disabled{opacity:.38;cursor:default}
.message{padding:15px 18px;background:white;border:1px solid #e2e9f0;border-radius:8px;color:#8192a4}.error{color:#a75045}
.catalog{padding:8px}.overview-upper{display:grid;grid-template-columns:minmax(0,1fr) clamp(250px,21vw,350px);gap:8px;align-items:stretch}.overview-upper>.relation-panel{position:relative}#app #main .relations-page .relation-panel{min-height:0;background:transparent}#app #main .relations-page .directory{padding:0;margin-top:8px}.relation-panel{min-width:0}#app #main .relations-page .todo{position:absolute;inset:0;max-height:none}.panel{border:1px solid #dde6ef;border-radius:14px;background:white;min-width:0;overflow:hidden}
.todo-row{display:flex;flex-direction:column;gap:7px;width:100%;text-align:left;font:inherit;background:white;border:0;border-bottom:1px solid #eef2f6;padding:14px 18px;cursor:pointer;color:inherit}.todo-row:hover{background:#f9fbfc}.todo-patient{display:flex;align-items:center;gap:10px;font-weight:650}.todo-patient small{color:#8d9aab;font-weight:400;font-size:11px}.todo-pair{font-size:12px;color:#60758c;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.todo-pair>span{margin-inline:6px;color:#a2b1bf}.todo-reason{font-size:12px;color:#a8885f;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.work-empty{padding:50px;text-align:center;color:#647992}
:deep(.editor){margin:8px;height:calc(100dvh - 132px);min-height:560px;max-height:none}
@media(max-width:1380px){.overview-upper{grid-template-columns:minmax(0,1fr) 230px}.deskNav{gap:6px;padding-inline:8px}.deskNav nav button{padding-inline:9px}.deskNav select{max-width:170px}}
</style>
