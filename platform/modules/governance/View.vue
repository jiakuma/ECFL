<script setup lang="ts">
import NavLink from '../../frontend/dashboard/NavLink.vue'
import {computed,ref} from 'vue'
import Intake from './Intake.vue'
import Relations from './Relations.vue'
import TaskDetail from './TaskDetail.vue'
import {api,type Session} from '../../frontend/api'
import {canLeave} from '../../frontend/leave'
import Review from './Review.vue'
import Registry from '../registry/View.vue'

type Item={title:string;kind:string;state:string;version:number|null;review:number|null}
type Counts=Record<string,number>
type Task={id:number;patients:number;source:string;name:string;created?:string;items:Item[];states:Counts
 issues:{subject:string;category:string;title:string;reason:string}[]
 history:{at:string;states:Counts;problems:number}[]}
const props=defineProps<{session:Session}>()
const reviewer=props.session.review
const stages=reviewer?['数据解析','身份关联','复核发布']:['数据解析','身份关联','资料关联','标准化治理','质量治理']
const intake=ref<InstanceType<typeof Intake>>(),stage=ref(0)
const current=computed(()=>{
 if(page.value===4)return '资料关联'
 if(page.value===0)return stages[stage.value]
 if(page.value===1)return '数据解析'
 if(reviewer)return '复核发布'
 if(page.value===3)return '标准化治理'
 return work.value==='身份异常'?'身份关联':work.value==='关联异常'?'资料关联':'质量治理'
})
function navigate(name:string){
 if(name==='资料关联'){
  if(!canLeave())return
  selected.value=undefined;returning.value=undefined;page.value=4
  window.scrollTo(0,0)
  return
 }
 const index=stages.indexOf(name)
 if(index<2){
  if(!canLeave())return
  returning.value=undefined
  selected.value=undefined
  stage.value=index
  page.value=0
  intake.value?.reset(index)
 }else if(name==='标准化治理')openTab(3)
 else openTab(2,reviewer?'资料复核':name==='资料关联'?'关联异常':'数据异常')
 window.scrollTo(0,0)
}
const rules=['字段字典','版本记录','资源快照']
const checks=reviewer?['资料复核']:['数据异常','隔离数据']
const tasks=ref<Task[]>([]),busy=ref(false),error=ref('')
const page=ref(0),work=ref(''),focus=ref<Item>(),epoch=ref(0)
const subject=ref('')
const selected=ref<Task>(),query=ref(''),state=ref('')
const issues=computed(()=>tasks.value.flatMap(t=>t.issues))
const imports=computed(()=>issues.value.filter(i=>i.category==='导入异常'))
const choices=computed(()=>page.value===3?rules:reviewer&&imports.value.length?[...checks,'导入异常']:
 ['身份异常','关联异常'].includes(work.value)?[]:checks)
const counts=computed(()=>{
 const result:Counts={}
 for(const t of tasks.value)for(const [k,v] of Object.entries(t.states))result[k]=(result[k]||0)+v
 return result
})
const isolated=computed(()=>tasks.value.flatMap(t=>t.issues.filter(i=>i.category==='隔离数据'
 &&(t.name+i.title+i.reason).toLowerCase().includes(query.value.trim().toLowerCase())).map(i=>({...i,batch:t.name})))
 .sort((a,b)=>Number(b.subject===subject.value)-Number(a.subject===subject.value)))
const shown=computed(()=>tasks.value.filter(t=>t.name.toLowerCase().includes(query.value.trim().toLowerCase())&&
 (!state.value||(state.value==='存在问题'?t.issues.length:t.states[state.value]))))
async function refresh(){
 busy.value=true
 error.value=''
 try{
  tasks.value=(await api('reviews/workbench','GET',undefined,props.session.actor+':'+props.session.org)).tasks
 }catch(e){error.value=(e as Error).message}
 finally{busy.value=false}
}
function openTab(n:number,target='',item?:Item,key=''){
 if(!canLeave())return
 if(n!==2)returning.value=undefined
 selected.value=undefined
 focus.value=item
 subject.value=key
 query.value=''
 state.value=n===1?target:''
 page.value=n
 epoch.value++
 work.value=target||(n===3?rules[0]:reviewer?checks[0]:'数据异常')
 if((n===1||n===2&&reviewer||work.value==='隔离数据')&&!busy.value)refresh()
}
const previous=ref(0)
const returning=ref<{id:number;stage:number}>()
function inspect(t:Task){
 previous.value=page.value
 page.value=1
 selected.value=t
 returning.value=undefined
}
function back(){
 selected.value=undefined
 returning.value=undefined
 page.value=previous.value
 refresh()
}
function handle(target:string,key:string,item:Item|undefined,stage:number){
 if(!selected.value)return
 const id=selected.value.id
 openTab(2,target,item,key)
 returning.value={id,stage}
}
function resume(){
 if(!returning.value||!canLeave())return
 selected.value=tasks.value.find(t=>t.id===returning.value?.id)
 page.value=1
}
function status(t:Task){
 if(t.states['待复核'])return '待复核'
 if(t.issues.length)return '存在异常'
 if(t.items.length===t.states['已发布'])return '已发布'
 return Object.keys(t.states).find(k=>k!=='已发布')||'待处理'
}

</script>
<template>
<Teleport defer to="#governanceMenu">
 <button v-for="name in stages" :key="name" :title="name" :aria-label="name" :aria-current="current===name?'step':undefined" @click="navigate(name)">
 <span>{{name}}</span><b aria-hidden="true">{{name==='标准化治理'?'标准':name==='资料关联'?'关联':name==='数据解析'?'解析':name.slice(0,2)}}</b>
 </button>
</Teleport>
<section class="gov" :class="{processing:page===0||page===4}">
 <header v-if="page!==0&&page!==4" class="row studioHeading"><img class="pageArt" src="/studio/G03.webp" alt="">
 <div><small>{{session.orgs[session.org]}}</small><h1>{{page===1?'批次记录':current}}</h1></div><span class="grow"/>
 <NavLink v-if="page===1&&!selected" @click="navigate('数据解析')">返回数据解析</NavLink>
 <NavLink v-if="work==='身份异常'&&page===2" @click="navigate('身份关联')">返回患者目录</NavLink>
 <button v-if="page===1&&!selected" :disabled="busy" @click="refresh">刷新</button></header>
 <Intake v-if="page===0" ref="intake" v-model:stage="stage" :session="session" @tasks="openTab(1)" @review="id=>openTab(2,'资料复核',{review:id} as Item)"/>
 <Relations v-else-if="page===4" :session="session"/>
 <TaskDetail v-else-if="selected" :key="selected.id" :id="selected.id" :session="session" :stage="returning?.stage" :initial="state" @back="back" @handle="handle"/>
 <template v-else-if="page===1">
 <p v-if="busy" role="status">正在汇总治理任务…</p>
 <p v-else-if="error" role="alert">{{error}}　<button @click="refresh">重试</button></p>
 <template v-else>
 <section class="box">
 <div class="row"><h2>批次任务</h2><span class="grow"/>
 <input v-model="query" placeholder="搜索批次" aria-label="搜索批次">
 <select v-model="state" aria-label="任务筛选"><option value="">全部任务</option><option v-for="s in new Set([...Object.keys(counts),'已发布','待复核','存在问题'])">{{s}}</option></select>
</div>
 <table v-if="shown.length"><thead><tr><th>任务 / 来源</th><th>患者</th><th>资料</th><th>已发布</th><th>待复核</th><th>问题</th><th>状态</th><th>操作</th></tr></thead>
 <tbody><tr v-for="t in shown" :key="t.source">
 <td>{{t.name}}<br><small>GOV-{{t.id}}　{{t.created?.slice(0,10)}}</small></td><td>{{t.patients}}</td><td>{{t.items.length}}</td><td>{{t.states['已发布']||0}}</td><td>{{t.states['待复核']||0}}</td><td>{{t.issues.length}}</td><td>{{status(t)}}</td>
 <td><NavLink @click="inspect(t)">查看详情</NavLink></td></tr></tbody></table>
 <p v-else>暂无符合条件的任务</p>
 </section>
 </template></template>
 <template v-else>
 <NavLink v-if="returning&&page===2" @click="resume">返回任务</NavLink>
 <div v-if="choices.length" class="row govOptions"><button v-for="c in choices" :aria-pressed="work===c" @click="openTab(page,c)">{{c}}</button></div>
 <section v-if="work==='导入异常'" class="box"><p v-for="i in imports">{{i.title}}　{{i.reason}}</p></section>
 <section v-else-if="work==='隔离数据'" class="box">
 <p v-if="busy" role="status">正在读取隔离数据…</p>
 <p v-else-if="error" role="alert">{{error}} <button @click="refresh">重试</button></p>
 <template v-else>
 <div class="row"><input type="search" v-model="query" placeholder="搜索来源、文件或原因"><span class="grow"/>{{isolated.length}} 条</div>
 <table v-if="isolated.length"><thead><tr><th>任务 / 来源</th><th>患者</th><th>资料</th><th>隔离原因</th><th>状态</th></tr></thead>
 <tbody><tr v-for="i in isolated" :class="{focused:subject===i.subject}"><td>{{i.batch}}</td><td>{{i.title}}</td><td>{{i.reason}}</td><td>未发布</td></tr></tbody></table>
 <p v-else>暂无符合条件的隔离数据</p>
 </template></section>
 <Review v-else-if="reviewer" :key="epoch" :session="session" :initial-id="focus?.review??undefined" :initial-state="focus?.state"/>
 <Registry v-else :key="epoch" :session="session" :work="work" :subject="subject" @dictionary="openTab(3,'字段字典')"/>
 </template>
</section>
</template>
<style scoped>
:global(#app .desk[data-page="governance"] #main:has(> .gov.processing)){padding:0;max-width:none;margin:0}
.govOptions{display:flex;gap:10px;margin-bottom:16px;flex-wrap:wrap}
.govOptions button[aria-pressed=true]{background:#116d70;color:white;border-color:#116d70}
.box{height:auto;background:white;border:1px solid #dce6ea;padding:16px 20px;text-align:left;border-radius:14px}
.box h2{font-size:17px;margin:0}
.box table{width:100%;margin-top:12px;border-collapse:collapse}
.box td,.box th{padding:10px;border-bottom:1px solid #e5edf1}
.focused{background:#e8f6f5}
.box td{overflow-wrap:anywhere}
.box th{background:#f4f8fa;color:#526878}
</style>
