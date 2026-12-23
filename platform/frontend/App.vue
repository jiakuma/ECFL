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
const tabs=computed(()=>[...workspaces.filter(w=>w.org===session.value?.org).map(w=>({...w,id:w.org})),...installed.filter(m=>m.id!=='overview'||session.value?.org!=='IDC').filter(m=>session.value?.actor==='yu'?['projects','cohorts','datasets','assistant'].includes(m.id):session.value?.review?m.id==='governance':m.id!=='governance')])
async function sample(org:string){
  if(!session.value)await refresh('login?actor=chen')
  if(session.value?.orgs[org])await refresh('switch?org='+org)
}
provide('workspace.open',sample)
const roles:Record<string,string>={chen:'患者与资料',lin:'甲医院 · 只读',review:'复核与发布',admin:'操作审计',yu:'科研项目 · 需成员授权'}
const compact=ref(localStorage.getItem('ecfl.navigation')==='compact')
const jump=ref<HTMLDialogElement>(),filter=ref(''),focus=ref(0)
const research=['projects','cohorts','datasets','assistant']
const groups=computed(()=>session.value?.admin?[]:['','临床资料','科研工作','管理'].map((name,i)=>({name,entries:tabs.value.map((m,n)=>({...m,n})).filter(m=>(m.id==='overview'?0:research.includes(m.id)?2:m.id==='governance'?3:1)===i)})).filter(g=>g.entries.length))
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
function go(n:number){
 jump.value?.close()
 if(n!==current.value&&!canLeave())return
 current.value=n
 nextTick(()=>{window.scrollTo(0,0);locate();document.querySelector<HTMLElement>('#main')?.focus({preventScroll:true})})
}
provide('desktop.shortcuts',computed(()=>{
 return tabs.value.flatMap((m,n)=>['materials','registry','assistant'].includes(m.id)
   ? [{label:m.label,art:moduleArt[m.id],open:()=>go(n)}] : [])
}))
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
  destination=undefined;overviewPatient=undefined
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
<nav aria-label="工作区">
<template v-for="g in groups" :key="g.name">
<div v-if="g.name" class="navGroup">{{g.name}}</div>
<button v-for="m in g.entries" :key="m.id" :title="m.label" :aria-label="m.label" :aria-current="m.n===current?'page':undefined" @click="go(m.n)"><img class="navSymbol" alt="" :src="navImage(m.id,m.n===current)"><Icon :name="m.id"/><span>{{m.label}}</span></button>
</template>
<button v-if="session.admin" aria-current="page" title="操作审计"><img class="navSymbol" alt="" :src="navImage('admin',true)"><Icon name="admin"/><span>操作审计</span></button>
</nav>
<svg class="navArt" viewBox="0 0 200 160" fill="none" aria-hidden="true"><path v-for="i in 26" :d="'M-5 '+(104+i*2)+' C55 '+(96-i*3)+' 132 '+(18+i*6)+' 205 '+(5+i*1.9)" stroke="currentColor" stroke-width=".8"/></svg>
<button class="fold" @click="toggle" :aria-label="compact?'展开导航':'收起导航'"><Icon name="panel"/><span>收起导航</span></button>
</aside>
<div class="deskBody">
<div class="topbar">
<b class="mobileMark"><img class="brandIcon" alt="" src="/studio/D01.svg"></b>
<strong class="product">食管癌专病平台</strong><span class="env">仿真环境</span>
<span class="grow"/>
<button v-if="!session.admin" class="findMod" @click="openJump" title="切换模块" aria-label="切换模块"><Icon name="search"/><span>切换模块</span></button>
<label class="org"><Icon name="building"/><select aria-label="机构" :value="session.org" @change="refresh('switch?org='+($event.target as HTMLSelectElement).value)">
<option v-for="(label,id) in session.orgs" :value="id">{{label}}</option></select></label>
<span class="identity"><i aria-hidden="true">{{session.name.slice(0,1)}}</i>{{session.name}}</span><button class="leave" @click="refresh('logout')" aria-label="退出" title="退出"><Icon name="exit"/></button>
</div>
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
