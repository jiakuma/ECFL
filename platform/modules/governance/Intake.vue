<script setup lang="ts">
import NavLink from '../../frontend/dashboard/NavLink.vue'
import RoseChart from '../../frontend/dashboard/RoseChart.vue'
import {nextTick,computed,inject,onMounted,onBeforeUnmount,ref,watch} from 'vue'
import {api,type Session} from '../../frontend/api'
import IdentityFlow from '../../frontend/dashboard/IdentityFlow.vue'
import {identityCategories} from '../../frontend/dashboard/identityFlow'
import Mark from './Mark.vue'
import {status,person,format,order,tone} from './intake'
import Glyph from './Glyph.vue'
import IdentityCheck from './IdentityCheck.vue'
import ParsedDocument from './ParsedDocument.vue'
import {canLeave} from '../../frontend/leave'
import Evidence from './Evidence.vue'
import type {Material} from './intake'
type Batch={id:number;name:string;source:string;created:string;actor:string;total:number;pending:number;errors:number;skipped:number;parent?:number}
const props=defineProps<{session:Session}>()
defineEmits<{review:[id:number];tasks:[]}>()
const stage=defineModel<number>('stage',{required:true})
const nav=inject<{open:(module:string)=>void;take:()=>number|undefined}>('intake.navigation')
const ctx=props.session.actor+':'+props.session.org
const storage='ecfl.batch.'+ctx
const bid=ref(nav?.take()??Number(sessionStorage.getItem(storage)??-1))
const batches=ref<Batch[]>([]),types=ref<Record<string,string>>({}),items=ref<Material[]>([])
const batch=computed(()=>batches.value.find(x=>x.id===bid.value))
const summary=ref<{new:number;existing:number;unrecorded:number}>()
const issues=ref<{path:string;issue:string;state:string}[]>([])
const busy=ref(false),error=ref(''),q=ref(''),kind=ref(''),filter=ref(''),page=ref(1)
const reader=ref<HTMLDialogElement>(),evidence=ref<InstanceType<typeof Evidence>>()
watch(reader,el=>{if(el&&!el.open)el.showModal()},{flush:'post'})
const selected=ref<Material>(),patient=ref(0),parsedFile=ref<Material>()
const fileSize=(n:number|undefined)=>n==null?'—':n<1024?n+' B':n<1024*1024?(n/1024).toFixed(1)+' KB':(n/1024/1024).toFixed(1)+' MB'
const parseStates=['未解析','解析中','已解析','解析失败']
const parseStatus=(x:Material)=>x.document_available||x.method?'已解析':['排队中','解析中'].includes(x.state)?'解析中':x.state==='解析失败'?'解析失败':'未解析'
function inspectDocument(x:Material){if(!x.held||props.session.review)parsedFile.value=x}
const label=(k:string)=>types.value[k]||k||'待分类'
const running=computed(()=>items.value.filter(x=>['排队中','解析中'].includes(x.state)).length)
const waiting=computed(()=>items.value.filter(x=>['待解析','解析失败'].includes(x.state)&&!x.held).length)
const active=computed(()=>items.value.filter(x=>x.disposition!=='已排除'))
const units=computed(()=>{
 const seen=new Set<string>()
 return active.value.filter(x=>{
  if(!x.series)return true
  const key=[x.patient_id,x.identity.codes,x.series].join('/')
  if(seen.has(key))return false
  seen.add(key);return true
 })
})

const initialId=ref(0),initialPatient=ref(0)
const size=ref(innerHeight<915?5:8),checking=ref(false),initial=ref('')
function check(mode='',pid=0){
 reset(1)
 initialPatient.value=pid
 initialId.value=pid?linked.value.find(x=>x.patient_id===pid)?.id||0:0
 initial.value=mode
 checking.value=true
}
const legend=computed(()=>{
 const counts=new Map<string,number>()
 for(const x of units.value)counts.set(x.kind,(counts.get(x.kind)||0)+1)
 return [...new Set([...order,...counts.keys()])].map(k=>({k,name:label(k),count:counts.get(k)||0}))
})
const roseData=computed(()=>legend.value.map((r,i)=>({id:r.name,name:r.name,value:r.count,color:tone(r.k),
 group:i<4||i===9||i===10?'检查、检验与影像':'病历与记录'})))
const pending=(x:Material)=>['待复核','分类待确认','归属隔离','解析失败','已退回'].includes(status(x))
const pendingRows=computed(()=>items.value.filter(pending))
const reasons=computed(()=>{
 const entries=new Map<string,number>()
 for(const x of pendingRows.value){
  const key=status(x)==='待复核'?x.flags[0]||'待复核':status(x)
  entries.set(key,(entries.get(key)||0)+1)
 }
 return [...entries]
})
const ready=(x:Material)=>x.method&&!x.held&&!x.disposition&&!x.flags.includes('分类待确认')
const identity=computed(()=>items.value.filter(ready))
const linked=computed(()=>identity.value.filter(x=>x.patient_id))
const category=(x:Material)=>['内镜关键帧','CT 切片'].includes(x.kind)?2:order.slice(0,4).includes(x.kind)?0:1
const people=computed(()=>{
 const map=new Map<number,{id:number;name:string;number:string;counts:number[];date:string;total:number}>()
 for(const x of linked.value){
  const row=map.get(x.patient_id)||{id:x.patient_id,name:x.name,number:x.patient_no||'',counts:[0,0,0],date:'',total:0}
  row.counts[category(x)]++;row.total++
  if(x.day>row.date)row.date=x.day
  map.set(x.patient_id,row)
 }
 return [...map.values()]
})
const flow=computed(()=>identityCategories.names.map((name,i)=>({name,count:linked.value.filter(x=>category(x)===i).length,color:identityCategories.colors[i]})))
const roster=computed(()=>stage.value===1&&!patient.value&&!filter.value&&!checking.value)
const matches=(...s:string[])=>s.join(' ').toLowerCase().includes(q.value.trim().toLowerCase())
const patients=computed(()=>people.value.filter(p=>matches(p.name,p.number)))

const dateLocal=(value:string)=>value?new Date(value.replace(' ','T')+'Z').toLocaleString('zh-CN',{hour12:false}):''
const shown=computed(()=>(stage.value?identity.value:items.value).filter(x=>
 (!patient.value||x.patient_id===patient.value)&&(!kind.value||label(x.kind)===kind.value)&&
 (!filter.value||(!stage.value&&parseStates.includes(filter.value)?parseStatus(x)===filter.value:filter.value==='全部待复核'?pending(x):filter.value==='已关联'?x.patient_id:filter.value==='解析中'?['解析中','排队中'].includes(x.state):
 filter.value==='待关联'?ready(x)&&!x.patient_id:status(x)===filter.value||(!x.disposition&&x.flags.includes(filter.value))))&&
 matches(x.filename,x.title,...(stage.value?[x.name,x.patient_no||'',...(x.identity.names||[])]:[]))))
const total=computed(()=>roster.value?patients.value.length:shown.value.length)
const max=computed(()=>Math.max(1,Math.ceil(total.value/size.value)))
const numbers=computed(()=>Array.from({length:max.value},(_,i)=>i+1).filter(i=>i===1||i===max.value||Math.abs(i-page.value)<=2||page.value===1&&i<=4))
function slice<T>(list:T[]){return list.slice((page.value-1)*size.value,page.value*size.value)}
watch([kind,filter,q,patient,size],()=>page.value=1)
watch(max,v=>page.value=Math.min(v,page.value))
function reset(n=0,mode=''){
 stage.value=n;kind.value=q.value='';filter.value=mode;page.value=1;patient.value=0;checking.value=false;selected.value=undefined;parsedFile.value=undefined
}
let scroll=0
function open(x:Material){
 if(!x.method||x.held&&!props.session.review)return
 if(!selected.value)scroll=window.scrollY
 selected.value=x
 nextTick(()=>{
  window.scrollTo(0,0)
  const list=document.getElementById('rows'),row=list?.querySelector<HTMLElement>('.selected')
  if(list&&row)list.scrollTop+=row.getBoundingClientRect().top-list.getBoundingClientRect().top-60
 })
}
const queue=computed(()=>shown.value.filter(x=>x.method&&(!x.held||props.session.review)))
const next=computed(()=>queue.value[queue.value.findIndex(x=>x.id===selected.value?.id)+1])
function selectKind(name:string){kind.value=kind.value===name?'':name}
function exit(){
 reader.value?.close()
 selected.value=undefined
 nextTick(()=>window.scrollTo(0,scroll))
}
function changed(){
 if(!checking.value&&stage.value&&filter.value==='待关联'&&queue.value.length<=1)reset(1)
 else exit()
 reload()
}
let timer:number,alive=true
async function load(init=false,parse=false){
 if(busy.value)return
 clearTimeout(timer);busy.value=true;error.value=''
 try{
  const call=(path='',method='GET')=>api('reviews/intake'+path,method,undefined,ctx)
  if(init){
   const data=await call()
   batches.value=data.batches;types.value=data.types
   if(!batch.value)bid.value=batches.value[0]?.id??-1
  }
  if(!batch.value)return
  sessionStorage.setItem(storage,String(bid.value))
  if(parse)await call('/'+bid.value+'/parse','POST')
  const data=await call('/'+bid.value)
  items.value=data.items;issues.value=data.issues;summary.value=data.patient_summary
  if(alive&&running.value)timer=window.setTimeout(()=>load(),1200)
 }catch(e){error.value=(e as Error).message}
 finally{busy.value=false}
}
function reload(){if(!alive)return;if(busy.value){timer=window.setTimeout(reload,250);return}load()}
function identify(){
 initialPatient.value=0
 initialId.value=selected.value?.id||0
 exit()
 checking.value=true;initial.value='待处理';stage.value=1;filter.value='';kind.value=q.value='';patient.value=0
}
defineExpose({reset})
function change(){
 if(checking.value&&!canLeave()){bid.value=Number(sessionStorage.getItem(storage));return}
 if(checking.value)check()
 else reset(stage.value)
 items.value=[];issues.value=[];summary.value=undefined;load()}
onMounted(()=>load(true))
onBeforeUnmount(()=>{alive=false;clearTimeout(timer)})
</script>
<template>
<div class="intake">
<ParsedDocument v-if="parsedFile" :key="parsedFile.id" :row="parsedFile" :session="session" @close="parsedFile=undefined" @generated="reload"/>
<div class="row deskNav">
<h1 v-if="stage">身份关联工作台</h1>
<nav v-if="!stage">
<button :class="{on:!selected&&!filter}" @click="reset()">资料总览</button>
</nav>
<nav v-else>

<button :class="{on:!checking}" @click="(!checking||canLeave())&&reset(1)">患者目录</button>
<button :class="{on:checking}" @click="!checking&&check()">身份核对</button>
</nav>
<span class="grow"/>
<select v-model="bid" aria-label="当前批次" :disabled="busy" :title="batch?.name" @change="change">
<option v-for="b in batches" :key="b.id" :value="b.id">#{{b.id}}　{{b.name}}　{{dateLocal(b.created).split(' ')[0]}}</option></select>
<button :disabled="busy" aria-label="刷新" @click="load(true)"><Glyph name="refresh"/></button>
<NavLink v-if="session.write&&nav" @click="nav.open('materials')">数据汇聚</NavLink>
<button v-if="!stage&&(session.write||session.review)&&waiting" class="start" :disabled="busy" @click="reset();load(false,true)">启动解析 · {{waiting}}</button>
</div>
<p v-if="error" role="alert">{{error}}　<button @click="load(true)">重试</button></p>
<p v-else-if="!batch" class="empty">{{busy?'正在读取批次…':'暂无可用批次'}}</p>
<template v-else>
<dialog v-if="selected" ref="reader" class="browse" aria-label="原件阅览" @cancel.prevent="evidence?.escape()">
<aside class="queue">
<NavLink @click="exit">返回目录</NavLink>
<div class="row"><h2>资料列表</h2><span class="grow"/><small>{{queue.length}} 项</small></div>
<div class="row"><select v-model="kind" aria-label="资料类型"><option value="">全部分类</option><option v-for="r in legend">{{r.name}}</option></select>
<select v-model="filter" aria-label="处理状态"><option value="">全部状态</option><option v-for="k in new Set(['全部待复核',...items.map(status),...items.flatMap(x=>x.flags)])">{{k}}</option></select></div>
<label><Glyph name="search"/><input type="search" v-model="q" :placeholder="stage?'姓名、系统编号、文件名':'文件名'"></label>
<div id="rows"><button v-for="x in queue" :key="x.id" :class="{selected:x.id===selected.id}" @click="open(x)">
<Glyph :style="{color:tone(x.kind)}" name="file"/><span><b>{{x.title||x.filename}}</b><small>{{person(x)}}　{{x.day}}</small></span><span v-if="x.id===selected.id">›</span><i v-else-if="pending(x)"/></button>
<p v-if="!queue.length" class="muted">暂无符合条件的资料</p></div>
</aside>
<Evidence ref="evidence" :key="stage+'-'+selected.id" :row="selected" :types="types" :session="session" :identity="stage===1" :next="!!next" @close="exit" @changed="changed" @identify="identify" @advance="next&&open(next)" @review="$emit('review',selected.review)"/>
</dialog>
<IdentityCheck v-if="checking" :key="bid" :session="session" :rows="identity" :items="items" :types="types" :initial="initial" :initial-id="initialId" :initial-patient="initialPatient" :busy="busy" @open="open" @refresh="reload"/>
<div v-else-if="!selected" class="wrap catalog">
<details class="batch" v-if="batch.source||issues.length||batch.parent||running||waiting" :open="!!issues.length">
<summary>{{batch.source||'本地导入'}}　已导入 {{items.length}} 个文件　{{running?'解析中 '+running:''}} {{issues.length?'待上传、异常或重复 '+issues.length:''}}</summary>
<div>{{batch.actor}}　{{dateLocal(batch.created)}}　{{batch.parent?'补充自 #'+batch.parent:''}}</div><p v-for="i in issues">{{i.path}}　{{i.issue||i.state}}</p>
</details>
<div class="layout">
<section v-if="!stage" class="box graph">
<div class="row"><Mark name="graph"/><h2>资料分类</h2></div>
<RoseChart :data="roseData" :selected="kind" @update:selected="value=>selectKind(value||kind)"/></section>
<IdentityFlow v-else :key="bid" :counts="flow.map(x=>x.count)" :patients="people.length" :received="identity.length"
 :patient-summary="summary"/>
<section class="box side">
<div class="row"><Mark name="tasks"/><h2>{{stage?'归属核对':'待复核'}}</h2><span class="tag warn">{{stage?identity.length-linked.length:pendingRows.length}} 项</span></div>
<template v-if="stage"><button v-for="(v,k) in {'待关联':identity.length-linked.length,'已关联':linked.length}" @click="check(k==='待关联'?'待处理':k)"><Glyph name="check"/>{{k}}<span class="grow"/>{{v}} 项</button></template>
<template v-else><button v-for="([name,count],i) in reasons" @click="reset(0,name)"><Glyph :name="['file','check','scan','alert'][i%4]"/>{{name}}<span class="grow"/>{{count}} 项</button>
<p v-if="!reasons.length" class="muted">暂无待复核资料</p></template>
</section></div>
<section class="box directory" :class="{fileDirectory:!stage&&!roster}">
<div class="row filters">
<Mark name="folder"/><h2>{{roster?'患者目录':patient?'患者资料':stage?'归属核对':'资料目录'}}</h2>
<button v-if="filter||patient||kind" class="link" @click="reset(stage)">{{stage?'返回患者目录':'清除筛选'}}</button><span class="grow"/>
<template v-if="!roster">
<select v-model="kind" aria-label="资料类型"><option value="">全部分类</option><option v-for="r in legend">{{r.name}}</option></select>
<select v-model="filter" aria-label="处理状态"><option value="">全部状态</option><option v-if="!stage&&filter&&!parseStates.includes(filter)" :value="filter">{{filter}}</option><option v-for="k in stage?new Set(['全部待复核','待关联','已关联','解析中',...items.map(status),...items.flatMap(x=>x.flags)]):parseStates">{{k}}</option></select></template>
<label><Glyph name="search"/><input v-model="q" type="search" aria-label="搜索目录" :placeholder="roster?'姓名、系统编号':stage?'姓名、系统编号、文件名':'文件名称'"></label></div>

<table v-if="roster"><thead><tr><th>患者</th><th>医院</th><th>系统编号</th><th>资料分布</th><th>资料数</th><th>最近资料日期</th><th>操作</th></tr></thead>
<tbody><tr v-for="p in slice(patients)" data-doc @click="check('',p.id)"><td><b>{{p.name}}</b></td><td>{{session.orgs[session.org]}}</td><td>{{p.number||'—'}}</td>
<td><div class="stripes"><span v-for="(n,i) in p.counts" :title="flow[i].name+' '+n" :style="{background:flow[i].color,flex:n}"/></div></td><td>{{p.total}}</td><td>{{p.date||'—'}}</td><td><NavLink @click.stop="check('',p.id)">身份核对</NavLink></td></tr></tbody></table>
<table v-else-if="!stage" class="fileTable"><colgroup><col style="width:31%"><col style="width:13%"><col style="width:7%"><col style="width:8%"><col style="width:19%"><col style="width:8%"><col style="width:14%"></colgroup>
<thead><tr><th>文件名称</th><th>分类</th><th>格式</th><th>大小</th><th>导入时间</th><th>解析状态</th><th>操作</th></tr></thead>
<tbody><tr v-for="x in slice(shown)" :key="x.id" :data-doc="x.method||undefined" @click="open(x)">
<td><button :title="x.filename" :disabled="!x.method" @click.stop="open(x)"><Glyph name="file" :style="{color:tone(x.kind)}"/><span>{{x.filename}}</span></button></td>
<td><i :style="{background:tone(x.kind)}"/>{{label(x.kind)}}</td><td>{{format(x)}}</td><td>{{fileSize(x.size)}}</td>
<td>{{dateLocal(x.created||'')||'—'}}</td>
<td><span class="tag" :class="x.document_available||x.method?'ok':x.state==='解析失败'?'hold':''">{{parseStatus(x)}}</span></td>
<td><div class="fileActions"><NavLink :disabled="!!x.held&&!session.review" @click.stop="inspectDocument(x)">查看解析结果</NavLink><NavLink :disabled="!x.method||!!x.held&&!session.review" @click.stop="open(x)">查看原件</NavLink></div></td></tr></tbody></table>
<table v-else><thead><tr><th>资料名称</th><th>分类</th><th>姓名</th><th>日期</th><th>格式</th><th>状态</th><th>操作</th></tr></thead>
<tbody><tr v-for="x in slice(shown)" :key="x.id" :data-doc="x.method||undefined" @click="open(x)">
<td><button :title="x.filename" :disabled="!x.method"><Glyph name="file" :style="{color:tone(x.kind)}"/><span>{{x.title||x.filename}}</span></button></td>
<td><i :style="{background:tone(x.kind)}"/>{{label(x.kind)}}</td><td :title="x.patient_no||''">{{person(x)}}</td><td>{{x.day||'—'}}</td><td>{{format(x)}}</td>
<td><span class="tag" :class="pending(x)||x.state==='待关联'?'warn':x.disposition?'hold':'ok'" :title="x.flags.join('、')">{{status(x)}}</span></td>
<td><NavLink v-if="x.method&&(!x.held||session.review)">{{stage&&!x.patient_id&&session.write?'核对归属':pending(x)?'复核':'查看原件'}}</NavLink><small v-else>{{x.note||x.held||'—'}}</small></td></tr></tbody></table>
<p v-if="!total" class="empty">{{busy?'加载中…':'暂无符合条件的记录'}}</p>
<div class="row" id="paging"><select v-model="size" aria-label="每页条数"><option v-for="n in [5,8,10,20,50]" :value="n">{{n}} 条 / 页</option></select><small>{{total}} {{roster?'人':'个文件'}}</small><span class="grow"/>
<button :disabled="page===1" @click="page--" aria-label="上一页">‹</button>
<template v-for="(n,i) in numbers"><span v-if="i&&n-numbers[i-1]>1">…</span><button :aria-current="page===n?'page':undefined" @click="page=n">{{n}}</button></template>
<button :disabled="page===max" @click="page++" aria-label="下一页">›</button></div>
</section></div>
</template></div>
</template>
<style src="./desk.css"></style>
