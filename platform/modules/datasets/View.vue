<script setup lang="ts">
import NavLink from '../../frontend/dashboard/NavLink.vue'
import ResearchWorkspace from '../../frontend/ResearchWorkspace.vue'
import ProjectAccess from '../../frontend/ProjectAccess.vue'
import {ref,watch,computed} from 'vue'
import type {Session} from '../../frontend/api'
import {useProjects,describe,type Version,type Result} from '../../frontend/research'
const props=defineProps<{session:Session}>()
type Design={name:string;cohort:number;features:string[];label:string;lookback:number;horizon:number;modality:string}
type Report={total:number;rows:Result[];design:Design;dictionary:number;preview?:string;files?:string[];checksum?:string;epoch?:number}
const defaults=():Design=>({name:'血象随访教学样本',cohort:0,features:['lab_WBC','lab_PLT'],label:'lab_HGB',lookback:30,horizon:365,modality:'无'})
const design=ref(defaults()),versions=ref<Version[]>([]),cohorts=ref<Version[]>([]),key=ref(0),result=ref<Report>(),labs=ref<Record<string,{label:string;unit:string}>>({})
const {links,incoming,ctx,items,id,active,busy,error,message,run,call,refresh}=useProjects(props.session,init,reset)
function reset(){design.value=defaults();labs.value={};versions.value=[];cohorts.value=[];key.value=0;result.value=undefined}
watch(design,()=>{result.value=undefined;key.value=0},{deep:true,flush:'sync'})
async function init(){
 versions.value=await call('datasets')
 if(!incoming.value&&versions.value.length){
  key.value=versions.value[0].id
  try{await detail()}catch(e:any){key.value=0;error.value=e.message}
 }
 const r=await fetch('/api/v1/health')
 if((await r.json()).modules.includes('cohorts')){
  cohorts.value=await call('cohorts')
  if(incoming.value){
   if(!cohorts.value.some(v=>v.id===incoming.value))throw Error('所选队列版本不可用，请重新选择')
   design.value.cohort=incoming.value
   message.value='已选定冻结队列 #'+incoming.value+'，请核对特征和标签后预览'
  }
  if(!design.value.cohort&&cohorts.value.length)design.value.cohort=cohorts.value[0].id
  if(design.value.cohort)await options()
 }
}
async function options(){labs.value={};labs.value=(await call('cohorts/'+design.value.cohort)).labs}
async function detail(){
 result.value=undefined
 const selected=key.value,d=await call('datasets/'+selected)
 design.value=structuredClone(d.design);key.value=selected;result.value=d
 if(cohorts.value.length)await options()
}
async function preview(){key.value=0;result.value=undefined;result.value=await call('datasets/preview',design.value)}
async function build(){
 const d=await call('datasets',{design:design.value,preview:result.value?.preview})
 await refresh();message.value='数据集 V'+d.version+' 已生成'
}
async function download(){
 const res=await fetch('/api/v1/research/'+id.value+'/datasets/'+key.value+'/download?epoch='+result.value?.epoch,{headers:{'X-Context':ctx}})
 if(!res.ok)throw Error((await res.json()).detail||'下载失败')
 const bytes=await res.arrayBuffer()
 const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),v=>v.toString(16).padStart(2,'0')).join('')
 if(hash!==result.value?.checksum)throw Error('文件摘要不一致')
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([bytes],{type:'application/zip'}));a.download='dataset-'+key.value+'.zip';a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),5000);message.value='已核验 SHA-256 并开始下载'
}
const term=ref(''),subset=ref('')
watch(result,()=>subset.value='')
watch(()=>design.value.cohort,()=>term.value='')
const available=computed(()=>Object.entries(labs.value).filter(([code,f])=>(f.label+code+f.unit).toLowerCase().includes(term.value.trim().toLowerCase())))
const labels:Record<string,string>={train:'训练',validation:'验证',test:'测试'}
const counts=computed(()=>Object.keys(labels).map(k=>({key:k,label:labels[k],n:result.value?.rows.filter(r=>r.split===k).length})))
const entries=computed(()=>versions.value.map(v=>({...v,summary:v.total+' 人'})))
function openVersion(next:number){
 key.value=next
 run(detail)
}
</script>
<template>
<section class="research"><fieldset :disabled="busy">
<div class="row hero studioHeading"><img class="pageArt" src="/studio/K04.webp" alt=""><div><h1>科研数据集</h1></div><span class="grow"/>
<select aria-label="当前项目" v-if="active" :value="id" @change="run(()=>refresh(Number(($event.target as HTMLSelectElement).value)))"><option v-for="p in items" :value="p.id">{{p.plans[0].name}}</option></select><button @click="run(()=>refresh())">刷新</button></div>
<p v-if="error" role="alert">{{error}}</p><p v-if="message" class="info">{{message}}</p><ProjectAccess v-if="!active&&!busy&&!error" :owner="session.actor==='chen'"/>
<ResearchWorkspace v-if="active" kind="数据集" section="配置与预览" :entries="entries" :selected="key" @open="openVersion">
<div class="grid workDetail"><article><h2>样本配置</h2>
<p v-if="!cohorts.length">未发现可用队列。已生成的数据集可在权限有效时查阅。</p>
<template v-else>
<label>冻结队列</label><select v-model="design.cohort" aria-label="冻结队列" @change="run(options)"><option v-for="v in cohorts" :value="v.id">#{{v.id}}　{{describe(v)}}</option></select>
<label>数据集名称</label><input v-model="design.name" maxlength="60">
<label>预测前特征 · 已选 {{design.features.length}}</label>
<div class="row" style="margin-bottom:10px"><button v-for="code in design.features" :aria-label="'移除 '+code" @click="design.features=design.features.filter(x=>x!==code)">{{labs[code]?.label||code}} ×</button></div>
<input type="search" v-model="term" aria-label="查找特征" placeholder="检验名称、代码或单位">
<div class="features"><small v-if="!available.length">没有匹配的特征</small><label v-for="[code,f] in available" :key="code"><input type="checkbox" :value="code" v-model="design.features"> {{f.label}}</label></div>
<label>预测后标签 · 窗内首次定量值</label><select v-model="design.label" aria-label="标签"><option v-for="(f,code) in labs" :value="code">{{f.label}}　{{f.unit}}</option></select>
<div class="pair"><div><label>回看天数</label><input v-model.number="design.lookback" type="number" min="1" max="3650"></div><div><label>随访天数</label><input aria-label="随访天数" v-model.number="design.horizon" type="number" min="1" max="3650"></div></div>
<label>预测前影像要求 · 仅检查可用性</label><select v-model="design.modality"><option>无</option><option>内镜关键帧</option><option>CT 切片</option></select>
<div class="row buttons"><button class="primary" @click="run(preview)">预览样本</button><button :disabled="!result?.preview||!result.total" @click="run(build)">生成版本</button></div>
</template></article>
<div class="resultArea">
<article class="versionBar"><h2>版本与交付</h2>
<select v-model="key" aria-label="数据集版本" @change="run(detail)"><option :value="0" disabled>未生成版本</option><option v-for="v in versions" :value="v.id">#{{v.id}}　{{describe(v)}}</option></select>
<template v-if="result?.checksum"><p><span class="tag">已生成</span>　队列 #{{design.cohort}}　·　字段字典 V{{result.dictionary}}</p>
<details><summary>文件与校验信息</summary><p>{{result.files?.join('　')}}</p><small>SHA-256</small><p><code>{{result.checksum}}</code></p></details>
<button class="primary" @click="run(download)">下载核验包 ZIP</button></template>
</article>
<article v-if="result" class="results"><div class="row"><b class="metric">{{result.total}} / {{result.rows.length}}</b> 人可用<span class="grow"/><small>样本分配</small></div>
<div class="splitScale" aria-hidden="true" v-if="result.rows.length"><i v-for="(x,i) in counts" :data-key="i" :style="{flex:x.n||0}"/><i class="remainder" :style="{flex:result.rows.length-result.total}"/></div><div class="sampleTabs" role="group" aria-label="按分组查看样本"><button v-for="(x,i) in counts" :key="x.key" :data-key="i" :aria-pressed="subset===x.key" @click="subset=subset===x.key?'':x.key">{{x.label}} <b>{{x.n}}</b></button><button data-key="3" :aria-pressed="subset==='out'" @click="subset=subset==='out'?'':'out'">不可用 <b>{{result.rows.length-result.total}}</b></button></div>

<div class="row buttons"><select aria-label="样本分组" v-model="subset" style="width:auto"><option value="">全部样本</option><option v-for="(label,k) in labels" :value="k">{{label}}</option><option value="out">不可用 {{result.rows.length-result.total}}</option></select><span class="grow"/><NavLink v-if="links?.has('cohorts')" @click="links?.open('cohorts',id,design.cohort)">查看来源队列</NavLink></div>
<details class="line" v-for="r in result.rows.filter(r=>!subset||(subset==='out'?!!r.reason:r.split===subset))" :key="r.case"><summary><code>{{r.case}}</code>　<span class="tag" :class="{off:r.reason}">{{r.reason||labels[r.split!]}}</span></summary>
<p v-for="e in r.evidence"><small>{{e.code===design.label?'标签':'特征'}} · {{e.code}}　#{{e.rid}} V{{e.revision}}　可见于 {{e.seen.replace('T',' ')}}</small></p></details></article><div v-else class="workEmpty"><img src="/studio/K04.webp" alt="">等待预览样本</div>
</div></div></ResearchWorkspace></fieldset></section>
</template>
<style scoped>
.features{max-height:156px;overflow:auto;border:1px solid var(--line);border-radius:6px;padding:8px;display:grid;grid-template-columns:1fr 1fr;gap:8px}.features label{margin:0;font-size:13px;color:var(--ink);cursor:pointer}.features label:has(:checked){color:var(--tea);font-weight:bold}
</style>
