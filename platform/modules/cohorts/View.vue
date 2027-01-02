<script setup lang="ts">
import NavLink from '../../frontend/dashboard/NavLink.vue'
import ResearchWorkspace from '../../frontend/ResearchWorkspace.vue'
import ProjectAccess from '../../frontend/ProjectAccess.vue'
import {ref,watch,computed} from 'vue'
import type {Session} from '../../frontend/api'
import {useProjects,describe,type Version,type Result} from '../../frontend/research'
const props=defineProps<{session:Session}>()
type Condition={code:string;op:string;value:string}
type Rule={name:string;index:string;days:number;mode:string;conditions:Condition[];exclude:Condition[];start:string;end:string}
type Snapshot={rule:Rule;rows:Result[];included:number;dictionary:number;preview?:string;diff?:{added?:string[];removed:string[];same:number;before:Rule}}
const defaults=():Rule=>({name:'初次内镜队列',index:'内镜',days:30,mode:'全部',conditions:[{code:'lab_WBC',op:'有值',value:''}],exclude:[],start:'',end:''})
const rule=ref(defaults()),versions=ref<Version[]>([]),result=ref<Snapshot>(),key=ref(0),compare=ref(0)
const fields=ref<{code:string;label:string;unit:string;lab:string}[]>([]),dict=ref(0)
const anchors=['内镜','病理','CT','诊断','手术','随访','检验']
const lists=['conditions','exclude'] as const
const {links,incoming,items,id,active,busy,error,message,run,call,refresh}=useProjects(props.session,init,reset)
function reset(){result.value=undefined;versions.value=[];fields.value=[];key.value=0;compare.value=0;rule.value=defaults()}
async function init(){
 versions.value=await call('cohorts')
 const chosen=incoming.value?versions.value.find(v=>v.id===incoming.value):versions.value[0]
 if(incoming.value&&!chosen)error.value='所选队列版本不可用，请重新选择'
 if(chosen){
  key.value=chosen.id;compare.value=versions.value.find(x=>x.name===chosen.name&&x.id!==key.value)?.id||0
  try{await detail()}catch(e:any){
   error.value=e.message
   if(compare.value){compare.value=0;try{await detail()}catch{key.value=0}}
  }
 }
 const d=await call('cohorts/fields');fields.value=d.fields;dict.value=d.version
}
watch(rule,()=>{result.value=undefined;key.value=0;compare.value=0},{deep:true,flush:'sync'})
async function detail(){
 result.value=undefined
 const d=await call('cohorts/'+key.value+'?compare='+compare.value)
 const k=key.value,b=compare.value
 rule.value=structuredClone(d.rule);key.value=k;compare.value=b;result.value=d
}
function add(which:'conditions'|'exclude'){rule.value[which].push({code:'lab_HGB',op:'有值',value:''})}
function change(cond:Condition){cond.value='';cond.code=['出现','未出现'].includes(cond.op)?'病理':'lab_HGB'}
async function preview(){
 result.value=undefined;key.value=0;compare.value=0
 result.value=await call('cohorts/preview',rule.value)
}
async function freeze(){
 const v=await call('cohorts',{rule:rule.value,preview:result.value?.preview})
 await refresh();message.value='已冻结队列 V'+v.version
}
const scope=ref('')
watch(result,()=>scope.value='')
const diff=computed(()=>result.value?.diff)
const summary=(r:Rule)=>[r.index+'前 '+r.days+' 天',r.mode,...[...r.conditions,...r.exclude].map((x,i)=>(i>=r.conditions.length?'排除 ':'')+(fields.value.find(f=>f.code===x.code)?.label||x.code)+x.op+x.value)].join(' · ')
const entries=computed(()=>versions.value.map(v=>({...v,summary:v.total+' 人'})))
function openVersion(next:number){
 key.value=next
 compare.value=0
 run(detail)
}
</script>
<template>
<section class="research"><fieldset :disabled="busy">
<div class="row hero studioHeading"><img class="pageArt" src="/studio/G09.webp" alt=""><div><h1>科研队列</h1></div><span class="grow"/>
<select v-if="active" aria-label="当前项目" :value="id" @change="run(()=>refresh(Number(($event.target as HTMLSelectElement).value)))"><option v-for="p in items" :value="p.id">{{p.plans[0].name}}</option></select><button @click="run(()=>refresh())">刷新</button></div>
<p v-if="error" role="alert">{{error}}</p><p v-if="message" class="info">{{message}}</p><ProjectAccess v-if="!active&&!busy&&!error" :owner="session.actor==='chen'"/>
<ResearchWorkspace v-if="active" kind="队列" section="筛选与入组" :entries="entries" :selected="key" @open="openVersion">
<div class="grid workDetail cohortDetail"><article>
<div class="row"><h2>筛选规则</h2><span class="grow"/><button @click="rule=defaults()">重置</button></div>
<label>队列名称</label><input v-model="rule.name" maxlength="60">
<div class="pair"><div><label>首次索引报告</label><select v-model="rule.index"><option v-for="a in anchors">{{a}}</option></select></div><div><label>回看天数</label><input type="number" min="1" max="3650" v-model.number="rule.days"></div></div>
<label>报告可见日期范围 · 可选</label><div class="pair"><input type="date" v-model="rule.start"><input type="date" v-model="rule.end"></div>
<div v-for="list in lists" class="block">
<div class="row"><strong>{{list==='conditions'?'入组条件':'排除条件'}}</strong><span class="grow"/><select v-if="list==='conditions'" v-model="rule.mode" style="width:100px"><option>全部</option><option>任一</option></select><small v-else>命中任一项</small>
<button @click="add(list)">＋ 添加</button></div>
<div v-for="(cond,i) in rule[list]" class="condition">
<select v-if="['出现','未出现'].includes(cond.op)" v-model="cond.code"><option v-for="k in [...anchors,'问卷','治疗记录']">{{k}}</option></select>
<select v-else v-model="cond.code" aria-label="筛选字段"><option v-for="f in fields.filter(x=>!['≥','≤','>','<'].includes(cond.op)||x.lab)" :value="f.code">{{f.label}}{{f.unit?' · '+f.unit:''}}</option></select>
<select aria-label="比较方式" v-model="cond.op" @change="change(cond)"><option v-for="op in ['有值','缺失','等于','≥','≤','>','<','出现','未出现']">{{op}}</option></select>
<button aria-label="删除条件" @click="rule[list].splice(i,1)">×</button>
<input v-if="['等于','≥','≤','>','<'].includes(cond.op)" style="grid-column:1/3" placeholder="比较值" v-model="cond.value">
</div></div>

<div class="row ruleActions"><button class="primary" @click="run(preview)">预览入组</button><button :disabled="!result?.preview||!result.included" @click="run(freeze)">冻结版本</button></div>
</article>
<div class="resultArea"><article class="versionBar"><div class="pair"><label>冻结版本
<select aria-label="冻结版本" v-model="key" @change="compare=0;run(detail)"><option :value="0" disabled>正在编辑筛选规则</option><option v-for="v in versions" :value="v.id">#{{v.id}}　{{describe(v)}}</option></select></label>
<label v-if="key">对比基准<select aria-label="对比基准" v-model="compare" @change="run(detail)"><option :value="0">不对比</option><option v-for="v in versions.filter(x=>x.id!==key)" :value="v.id">{{describe(v)}}</option></select></label></div>
<div v-if="diff?.added"><p>新增 {{diff.added.length}} 人　·　移出 {{diff.removed.length}} 人　·　共同 {{diff.same}} 人</p>
<details><summary>查看差异</summary><p>基准规则　{{summary(diff.before)}}</p><p>新增　{{diff.added.join('、')||'无'}}</p><p>移出　{{diff.removed.join('、')||'无'}}</p></details></div></article>
<article v-if="result" class="results"><div class="row"><strong class="metric">{{result.included}} / {{result.rows.length}}</strong> 人入组<span class="grow"/><small>{{result.preview?'实时预览':'已冻结'}}　字典 V{{result.dictionary}}</small></div>
<div class="splitScale" aria-hidden="true" v-if="result.rows.length"><i :style="{flex:result.included}"/><i class="remainder" :style="{flex:result.rows.length-result.included}"/></div><div class="sampleTabs" role="group" aria-label="按入组情况筛选"><button :aria-pressed="scope==='in'" @click="scope=scope==='in'?'':'in'">入组 <b>{{result.included}}</b></button><button data-key="3" :aria-pressed="scope==='out'" @click="scope=scope==='out'?'':'out'">未入组 <b>{{result.rows.length-result.included}}</b></button></div>
<p>{{summary(result.rule)}}</p>
<div class="row buttons"><select aria-label="入组状态" style="width:auto" v-model="scope"><option value="">全部样本</option><option value="in">入组 {{result.included}}</option><option value="out">未入组 {{result.rows.length-result.included}}</option></select><span class="grow"/><NavLink v-if="key&&links?.has('datasets')" @click="links?.open('datasets',id,key)">用此队列构建数据集</NavLink></div>
<details class="line" v-for="r in result.rows.filter(r=>!scope||!!r.included===(scope==='in'))" :key="r.case"><summary><span class="tag" :class="{off:!r.included}">{{r.reason}}</span>　<code>{{r.case}}</code>　<small>{{r.date?.replace('T',' ')}}</small></summary>
<p>{{r.tests?.join('　')||r.reason}}</p><p v-for="e in r.evidence"><small>{{e.kind}} #{{e.rid}} · V{{e.revision}}　首次可见 {{e.seen.replace('T',' ')}}</small></p></details>
</article><div v-else class="workEmpty"><img src="/studio/G09.webp" alt="">等待预览入组</div></div>
</div></ResearchWorkspace></fieldset></section>
</template>
<style scoped>
.ruleActions{margin-top:20px;padding-top:16px;border-top:1px solid var(--line)}
.versionBar label{margin:0;min-width:0}
.versionBar select{display:block;margin-top:8px}
.versionBar label:only-child{grid-column:1/-1}
#main .cohortDetail .results{max-height:560px;overflow:auto;scrollbar-width:thin}
#main .cohortDetail .results .line{padding:7px 10px}
#main .cohortDetail .results .line summary{padding-block:3px}

.block{border-top:1px solid var(--line);margin-top:16px;padding-top:14px}.condition{display:grid;grid-template-columns:1fr 92px 38px;gap:6px;margin-top:9px}
</style>
