<script setup lang="ts">
import {ref,onMounted,shallowRef,nextTick,watch,onUnmounted} from 'vue'
import {api,type Session} from './api'
import {installed,patientPanels,patientTabs,workspaces} from './installed'
import {provide,computed} from 'vue'
import {canLeave} from './leave'
import Icon from './Symbol.vue'
import AccessPlate from './AccessPlate.vue'
import './workspace.css'
import './visual.css'
import './clinical.css'
import './studio.css'
import Audit from './Audit.vue'
provide('patient.detail.v1',patientPanels)
provide('patient.tabs.v1',patientTabs)
const session=shallowRef<Session>()
const users=ref<Record<string,string>>({})
const busy=ref(true), error=ref(''), current=ref(0)
const tabs=computed(()=>[...workspaces.filter(w=>w.org===session.value?.org).map(w=>({...w,id:w.org})),...installed.filter(m=>m.id!=='overview'||session.value?.org!=='IDC').filter(m=>session.value?.actor==='yu'?['projects','cohorts','datasets','assistant'].includes(m.id):session.value?.review?m.id==='governance':true)])
async function sample(org:string){
  if(!session.value)await refresh('login?actor=chen')
  if(session.value?.orgs[org])await refresh('switch?org='+org)
}
provide('workspace.open',sample)
const roles:Record<string,string>={chen:'患者与资料',lin:'甲医院 · 只读',review:'复核与发布',admin:'操作审计',yu:'科研项目 · 需成员授权'}
const compact=ref(localStorage.getItem('ecfl.navigation')==='compact')
const jump=ref<HTMLDialogElement>(),filter=ref(''),focus=ref(0)
const research=['projects','cohorts','datasets','assistant']
const groups=computed(()=>session.value?.admin?[]:['','临床资料','科研工作','管理'].map((name,i)=>({name,entries:tabs.value.map((m,n)=>({...m,n})).filter(m=>(m.id==='overview'?0:research.includes(m.id)?2:1)===i)})).filter(g=>g.entries.length))
const matches=computed(()=>tabs.value.map((m,n)=>({...m,n})).filter(m=>m.label.includes(filter.value.trim())))
const navCodes:Record<string,number>={overview:1,patients:2,materials:3,governance:5,registry:6,projects:7,cohorts:8,datasets:9,assistant:10,admin:11,IDC:13}
const moduleArt:Record<string,string>={overview:'G09',patients:'H01',materials:'H05',governance:'G03',registry:'H02',projects:'G07',cohorts:'G09',datasets:'K04',assistant:'K03'}
const roleArt:Record<string,string>={chen:'G01',lin:'K01',review:'G03',admin:'H04',yu:'G10'}
const navImage=(id:string,on:boolean)=>'/studio/J'+String((navCodes[id]||2)+(on?16:0)).padStart(2,'0')+'.svg'
const active=computed(()=>session.value?.admin?'admin':tabs.value[current.value]?.id)
const title=computed(()=>session.value?.admin?'操作审计':tabs.value[current.value]?.label)
watch([title,session],()=>{document.title=session.value&&title.value?title.value+' · ECFL':'ECFL · 食管癌专病平台'},{immediate:true})
function toggle(){compact.value=!compact.value;localStorage.setItem('ecfl.navigation',compact.value?'compact':'full')}
function locate(){
 if(matchMedia('(max-width: 1020px)').matches)document.querySelector('.modnav [aria-current]')?.scrollIntoView({inline:'nearest',block:'nearest'})
}
const governanceOpen=ref(true)
watch([active,session],()=>{governanceOpen.value=true})
function go(n:number){
 jump.value?.close()
 if(n!==current.value&&!canLeave())return
 current.value=n
 nextTick(()=>{window.scrollTo(0,0);locate();document.querySelector<HTMLElement>('#main')?.focus({preventScroll:true})})
}
provide('desktop.shortcuts',computed(()=>{
 return tabs.value.flatMap((m,n)=>['materials','governance','registry','assistant'].includes(m.id)
   ? [{label:m.label,art:moduleArt[m.id],open:()=>go(n)}] : [])
}))
let incomingBatch:number|undefined
provide('intake.navigation',{
 open(module:string,batch?:number){
  const index=tabs.value.findIndex(t=>t.id===module)
  if(index<0)return
  go(index)
  if(current.value===index)incomingBatch=batch
 },
 take(){const id=incomingBatch;incomingBatch=undefined;return id}
})
let overviewPatient:number|undefined
provide('overview.patient',{
  open(id:number){
    const n=tabs.value.findIndex(t=>t.id==='patients')
    if(n<0)return
    overviewPatient=id
    go(n)
  },
  take(){const id=overviewPatient;overviewPatient=undefined;return id}
})
let destination:{module:string;project:number;cohort:number}|undefined
provide('research.links',{
 has:(module:string)=>tabs.value.some(t=>t.id===module),
 open(module:string,project:number,cohort=0){
  const n=tabs.value.findIndex(t=>t.id===module)
  if(n<0||n===current.value)return
  go(n)
  if(current.value===n)destination={module,project,cohort}
 },
 take(){
  const next=destination;destination=undefined
  return next?.module===active.value?next:undefined
 }
})
function openJump(){
 if(!session.value||session.value.admin||document.querySelector('dialog[open],.viewer,.wsi,.lab'))return
 filter.value='';focus.value=0;jump.value?.showModal()
}
function key(e:KeyboardEvent){
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'&&session.value&&!session.value.admin){e.preventDefault();openJump()}
}
function expired(){session.value=undefined;error.value='会话已结束，请重新选择身份'}
let turn=0
async function refresh(action=''){
  if(session.value&&action&&!canLeave()){
    const org=document.querySelector<HTMLSelectElement>('select[aria-label="机构"]')
    if(org)org.value=session.value.org
    return
  }
  destination=undefined;overviewPatient=undefined;incomingBatch=undefined
  const t=++turn
  busy.value=true;current.value=0;error.value='';session.value=undefined
  try{
    if(action)await api(action,'POST')
    users.value=await api('identities')
    if(action!=='logout'){
      const next=await api('session')
      if(t===turn)session.value=next
    }
  }catch(e:any){if(t===turn&&e.message!=='请重新登录')error.value=e.message}
  finally{if(t===turn)busy.value=false}
}
onMounted(()=>{refresh();window.addEventListener('expired',expired);window.addEventListener('keydown',key)})
onUnmounted(()=>{window.removeEventListener('expired',expired);window.removeEventListener('keydown',key)})
</script>
<template>
<p v-if="busy" class="startup" role="status"><img src="/studio/L04.webp" alt="">正在打开工作区…</p>
<div v-else-if="!session" class="access">
<div class="accessArt">
<div class="wordmark"><img class="brandIcon" alt="" src="/studio/D01.svg">ECFL</div>
<div class="constellation" aria-hidden="true">
<div class="orbit"></div><div class="orbit inner"></div>
<img class="core" src="/studio/I04.webp" alt="">
<img v-for="art in ['G10','G03','G08']" :key="art" :class="art" :src="'/studio/'+art+'.webp'" alt="">
</div>
<AccessPlate/>
</div>
<section class="account">
<div class="wordmark"><img class="brandIcon" alt="" src="/studio/D01.svg">ECFL</div>
<h1>食管癌专病平台</h1><p class="accessNote"><span class="env">仿真环境</span>选择身份进入工作区</p>
<p v-if="error" role="alert">{{error}}</p>
<button v-for="(name,key) in users" :key="key" class="loginRow" @click="refresh('login?actor='+key)"><img class="roleArt" :src="'/studio/'+(roleArt[key]||'H01')+'.webp'" alt=""><span class="seal">{{name.slice(0,1)}}</span><strong>{{name}}</strong><small>{{roles[key]}}</small><Icon name="next"/></button>
<button v-for="w in workspaces" class="loginRow isolated" @click="sample(w.org)"><img class="roleArt" src="/studio/G08.webp" alt=""><Icon name="IDC"/><strong>{{w.label}}</strong><small>独立样本</small><Icon name="arrow"/></button>
<button v-if="error" @click="refresh()">重试</button>
</section></div>
<div v-else class="desk" :class="{compact}" :data-page="active">
<a class="skip" href="#main">跳至正文</a>
<aside class="modnav">
<div class="wordmark"><img class="brandIcon" alt="" src="/studio/D01.svg"><span>ECFL</span></div>
<div class="railScroll">
<nav aria-label="工作区">
<template v-for="g in groups" :key="g.name">
<div v-if="g.name" class="navGroup">{{g.name}}</div>
<template v-for="m in g.entries" :key="m.id">
<button :title="m.label" :aria-expanded="m.id==='governance'?m.n===current&&governanceOpen:undefined" :aria-controls="m.id==='governance'?'governanceMenu':undefined" :aria-label="m.label" :aria-current="m.n===current?'page':undefined" @click="m.id==='governance'&&m.n===current?governanceOpen=!governanceOpen:go(m.n)"><img class="navSymbol" alt="" :src="navImage(m.id,m.n===current)"><Icon :name="m.id"/><span>{{m.label}}</span><span v-if="m.id==='governance'" class="govArrow" aria-hidden="true"></span></button>
<div v-if="m.id==='governance'" v-show="m.n===current&&governanceOpen" id="governanceMenu" role="group" aria-label="数据治理流程"></div>
</template>
</template>
<button v-if="session.admin" aria-current="page" title="操作审计"><img class="navSymbol" alt="" :src="navImage('admin',true)"><Icon name="admin"/><span>操作审计</span></button>
</nav>
<footer class="railFooter" aria-label="平台与账号">
<div class="railProduct" title="食管癌专病平台 · 仿真环境"><strong>食管癌专病平台</strong><span class="env">仿真环境</span></div>
<div class="railActions">
<button v-if="!session.admin" class="findMod" @click="openJump" title="切换模块" aria-label="切换模块"><Icon name="search"/><span>切换模块</span></button>
<button class="fold" @click="toggle" :title="compact?'展开导航':'收起导航'" :aria-label="compact?'展开导航':'收起导航'"><Icon name="panel"/></button>
</div>
<label class="org" :title="session.orgs[session.org]"><Icon name="building"/><span>{{session.orgs[session.org]}}</span><select aria-label="机构" :value="session.org" @change="refresh('switch?org='+($event.target as HTMLSelectElement).value)">
<option v-for="(label,id) in session.orgs" :value="id">{{label}}</option></select></label>
<div class="railUser">
<div class="identity" :title="session.name" :aria-label="session.name"><i aria-hidden="true">{{session.name.slice(0,1)}}</i><span>{{session.name}}</span></div>
<button class="leave" @click="refresh('logout')" aria-label="退出" title="退出"><Icon name="exit"/></button>
</div>
</footer>
</div>
</aside>
<div class="deskBody">
<main id="main" tabindex="-1">
<Audit v-if="session.admin" :session="session" :key="session.org"/>
<component v-else-if="tabs[current]" :is="tabs[current].view" :key="session.actor+session.org+active" :session="session"/>
<h1 v-else>暂无已启用模块</h1>
</main></div>
<dialog ref="jump" class="jump" aria-label="切换模块" @click.self="jump?.close()">
<section><input type="search" autofocus aria-label="查找模块" placeholder="输入模块名称" v-model="filter" @input="focus=0" @keydown.down.prevent="focus=Math.min(focus+1,matches.length-1)" @keydown.up.prevent="focus=Math.max(focus-1,0)" @keydown.enter.prevent="matches[focus]&&go(matches[focus].n)">
<button v-for="(m,i) in matches" :class="{hot:i===focus}" @click="go(m.n)"><img class="appTile" :src="'/studio/'+(moduleArt[m.id]||'H02')+'.webp'" alt="">{{m.label}}<span class="grow"/><Icon v-if="current===m.n" name="check"/></button>
<p v-if="!matches.length">未找到可用模块</p><small>↑ ↓ 选择　Enter 打开　Esc 关闭</small></section>
</dialog>
</div></template>

<style>
#app .modnav .govArrow{flex:none;margin-left:auto;width:7px;height:7px;border:solid currentColor;border-width:0 1.5px 1.5px 0;transform:rotate(-45deg);margin-right:3px}
#app .modnav{scrollbar-width:thin}
#app .modnav nav>button{position:relative}
#app .modnav nav>button .govArrow{position:absolute;right:10px}
#app .compact .modnav nav>button .govArrow{display:none}
@media(min-width:1021px) and (max-width:1320px){
 #app .modnav nav>button{padding-inline:9px;gap:8px;font-size:14px}
 #app .modnav nav>button .govArrow{right:6px}
}
#app .modnav [aria-expanded=true] .govArrow{transform:rotate(45deg)}
#app .modnav #governanceMenu{margin:3px 10px 7px 18px}
#app .modnav #governanceMenu button{font-size:14px;padding:8px 12px;margin:2px 0;width:100%;border-radius:7px;line-height:20px}
#app .modnav #governanceMenu button[aria-current]{background:#e6f6f1;color:#076f65}
#app .modnav #governanceMenu b{display:none}
#app .compact .modnav #governanceMenu{margin:3px 8px 6px;padding:0;border:none}
#app .compact .modnav #governanceMenu button{padding:7px 0}
#app .compact .modnav #governanceMenu b{display:block;font-size:12px;font-weight:inherit}
@media(max-width:1020px){#app .modnav #governanceMenu{display:flex;margin:0;padding:0}}

#app .deskBody{--bar:0px}
#app .modnav .railFooter{flex:none;padding:10px 12px 12px;border-top:1px solid #dfe7f1;background:#f7faff;color:#344d6b;font-size:14px;display:grid;gap:5px}
#app .railFooter :is(.railProduct,.railActions,.org,.railUser){display:flex;align-items:center;gap:5px;min-width:0}
#app .railFooter .railProduct{justify-content:space-between;flex-wrap:wrap;color:#193657;font-size:13px;padding:2px 1px 6px}
#app .railFooter .env{padding:2px 5px;font-size:11px}
#app .modnav .railFooter button{margin:0;border:0;border-radius:7px;padding:7px;width:auto;gap:8px;font-size:14px;justify-content:center;background:transparent}
#app .modnav .railFooter button:hover,#app .railFooter .org:hover{background:#e6eefc;color:#235fc2}
#app .modnav .railFooter :focus-visible,#app .railFooter .org:focus-within{outline:2px solid #3474dc;outline-offset:-2px}
#app .modnav .railFooter svg{width:18px;height:18px;color:inherit;flex:none}
#app .modnav .railFooter .findMod{flex:1;justify-content:flex-start}
#app .railFooter .fold,#app .railFooter .leave{margin-left:auto}
#app .railFooter .org{position:relative;border:0;border-radius:7px;padding:7px 5px 7px 7px}
#app .railFooter .org span{flex:1;line-height:1.45;text-wrap:balance;overflow-wrap:anywhere}
#app .railFooter .org::after{content:"";flex:none;width:6px;height:6px;border:solid currentColor;border-width:0 1.5px 1.5px 0;transform:rotate(45deg);margin:0 3px 3px}
#app .railFooter .org select{position:absolute;inset:0;opacity:0;width:100%;height:100%;cursor:pointer}
#app .compact .railFooter .org::after{display:none}
#app .railFooter .railUser{justify-content:space-between;padding-top:5px;border-top:1px solid #e2eaf3}
#app .railFooter .identity{gap:7px;min-width:0}
#app .railFooter .identity span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#app .railFooter .identity i{flex:none}
@media(min-width:1021px){
 #app .modnav{overflow:hidden}
 #app .modnav .wordmark{flex:none}
 #app .modnav .railScroll{flex:1;min-height:0;overflow-y:auto;scrollbar-width:thin;scrollbar-color:#c5d3e4 transparent;overscroll-behavior:contain;scroll-snap-type:y mandatory}
 #app .railScroll>nav{display:flow-root;box-sizing:border-box;min-height:100%;padding-bottom:8px;scroll-snap-align:start}
 #app .railScroll>.railFooter{scroll-snap-align:end}
 #app .compact .railFooter{padding:8px;justify-items:center}
 #app .compact .railProduct strong{display:none}
 #app .compact .railProduct .env{display:block;font-size:10px;padding:2px 3px}
 #app .compact .railFooter :is(.railActions,.railUser){flex-direction:column;gap:3px}
 #app .compact .railFooter .org{width:34px;height:34px;justify-content:center;padding:0}
}
@media(min-width:1021px) and (max-width:1200px){
 #app .modnav .railFooter{padding:8px 6px}
 #app .railFooter .railProduct{justify-content:center;gap:3px}
 #app .railFooter .org{font-size:13px;padding-inline:1px;gap:3px}
 #app .modnav .railFooter .org svg{width:16px}
 #app .railFooter .org::after{margin-inline:1px}
 #app .modnav .railFooter button,#app .railFooter .org select{font-size:13px}
 #app .modnav .railFooter button{gap:5px;padding:6px}
}
@media(max-width:1020px){
 #app .desk{padding-top:0}
 #app .modnav .railFooter{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;padding:6px 12px}
 #app .railFooter .org{max-width:195px}
 #app .railFooter .railUser{padding:0;border:0}
 #app .railFooter .org svg,#app .railFooter .leave svg,#app .railFooter .findMod svg{display:block}
}
</style>
