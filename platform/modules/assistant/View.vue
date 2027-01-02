<script setup lang="ts">
import NavLink from '../../frontend/dashboard/NavLink.vue'
import ProjectAccess from '../../frontend/ProjectAccess.vue'
import Icon from '../../frontend/Symbol.vue'
import {ref,watch,onBeforeUnmount} from 'vue'
import type {Session} from '../../frontend/api'
import {useProjects,type Result} from '../../frontend/research'
const props=defineProps<{session:Session}>()
type Clause={code:string;op:string;value:string}
type Answer={type:string;dictionary:number;plan:number;engine:string;suggestions:string[];rows:Result[];included:number;labels:Record<string,string>;preview:string
 rule?:{name:string;index:string;days:number;mode:string;conditions:Clause[];exclude:Clause[]}
 metric:string;stats?:{value:number|null;unit:string;label:string;items:{case:string;seen:string;value:string;rid:number;revision:number}[]}
 total:number;patients:number;state:string;groups:{code:string;label:string;items:{case:string;date:string;state:string;closed:boolean;rid:number;revision:number}[]}[]
 ideas:{question:string;count:number;total:number}[]}
const hints=ref<string[]>([]),query=ref(''),answer=ref<Answer>(),confirm=ref(false),saved=ref(''),name=ref('')
const {links,id,items,active,error,busy,message,call,run,refresh}=useProjects(props.session,init,reset)
const recent=ref<string[]>([]),frozen=ref(0)
let clock=0
function invalidate(){answer.value=undefined;confirm.value=false;saved.value='';clearTimeout(clock)}
function reset(){recent.value=[];hints.value=[];query.value='';name.value='';invalidate()}
async function init(){hints.value=await call('assistant');query.value=''}
watch([query,name],invalidate,{flush:'sync'})
async function ask(q=query.value){
 invalidate();query.value=q
 const d:Answer=await call('assistant',{question:q,name:name.value})
 recent.value=[q,...recent.value.filter(x=>x!==q)].slice(0,5)
 answer.value=d
 clock=window.setTimeout(()=>{invalidate();message.value='预览已过期，请重新查询最新资料。'},120000)
}
onBeforeUnmount(()=>clearTimeout(clock))
async function freeze(){
 const d=answer.value
 if(!d?.rule||!confirm.value)return
 try{
  const v=await call('cohorts',{rule:d.rule,preview:d.preview})
  frozen.value=v.id
  saved.value=d.rule.name+' V'+v.version+' 已冻结，可在队列中查看'
 }catch(e){invalidate();throw e}
}
function describe(c:Clause){return (answer.value?.labels[c.code]||c.code)+' '+c.op+' '+c.value}
</script>
<template>
<section class="research ai"><fieldset :disabled="busy">
<div class="row hero studioHeading"><img class="pageArt" src="/studio/K03.webp" alt=""><div><small>{{session.orgs[session.org]}}　/　单中心仿真研究</small><h1>科研助手</h1></div><span class="grow"/>
<select v-if="active" aria-label="当前项目" :value="id" @change="run(()=>refresh(Number(($event.target as HTMLSelectElement).value)))"><option v-for="p in items" :value="p.id">{{p.plans[0].name}}</option></select>
<button @click="run(()=>refresh())">刷新项目</button></div>
<p v-if="error" role="alert">{{error}}</p><p v-if="message" class="info">{{message}}</p>
<ProjectAccess v-if="!active&&!busy&&!error" :owner="session.actor==='chen'"/>
<div v-if="active" class="grid" :class="{startQuery:!answer}"><div>
<article class="tint askPanel"><h2><Icon name="assistant"/>项目查询</h2>
<textarea aria-label="研究问题" v-model="query" maxlength="180" @keydown.ctrl.enter.prevent="run(()=>ask())" placeholder="例如首次内镜前30天血红蛋白的平均值是多少"></textarea>
<div class="row buttons"><small>Ctrl + Enter 查询</small><span class="grow"/><button class="primary" :disabled="!query.trim()" @click="run(()=>ask())"><img v-if="busy" class="busyArt" src="/studio/L04.webp" alt="">{{busy?'查询中…':'查询项目资料'}}</button></div>
<details><summary>支持的查询范围和队列命名</summary><p>从首次内镜、CT、病理、诊断、手术、随访或检验向前回看 1 至 3650 天。可组合字段有值、缺失、数值比较及报告出现条件。统计支持均值、中位数、最大值、最小值。质量核对覆盖项目全病程。</p><label v-if="active">自定义队列名称（可选，修改后需重新查询）</label><input v-if="active" v-model="name" maxlength="60" placeholder="默认按索引事件和回看天数命名，同名追加版本"></details>
</article>
<article v-if="recent.length"><details><summary>本页最近查询（{{recent.length}}）</summary><button class="prompt" v-for="q in recent" @click="query=q">{{q}}</button><button @click="recent=[]">清空记录</button></details></article>
<article v-if="answer" class="again"><h2>常用查询</h2>
<button class="prompt" v-for="q in hints" @click="run(()=>ask(q))">{{q}}</button></article>
</div><div>
<article v-if="!answer" class="library"><h2>常用查询</h2>
<div v-for="(category,i) in ['队列筛选','数据质量','研究方向']">
<h3><Icon :name="['cohorts','governance','trend'][i]"/>{{category}}<img alt="" :src="['/studio/H03.webp','/studio/G03.webp','/studio/G10.webp'][i]"/></h3>
<button class="prompt" v-for="q in hints.slice([0,6,8][i],[6,8,9][i])" @click="run(()=>ask(q))">{{q}}<span aria-hidden="true">›</span></button>
</div></article>
<template v-else>
<article><div class="row"><strong>查询结果</strong><span class="grow"/><small>方案 V{{answer.plan}}　字典 V{{answer.dictionary}}</small></div>
<template v-if="answer.rule">
<p v-if="answer.stats"><b class="metric">{{answer.stats.value??'无可用值'}}</b> {{answer.stats.value===null?'':answer.stats.unit}}　{{answer.stats.label}} · {{answer.metric}}<br>
<small>每人取窗内最近一次定量结果，参与统计 {{answer.stats.items.length}} 人</small></p>
<p><b :class="{metric:!answer.stats}">{{answer.included}} / {{answer.rows.length}}</b> 人符合条件</p>
<div class="info"><b>条件预览</b><p>首次{{answer.rule.index}}报告可见时点向前 {{answer.rule.days}} 天，含边界</p>
<div>满足{{answer.rule.mode}}　{{answer.rule.conditions.map(describe).join('　·　')}}</div>
<p v-if="answer.rule.exclude.length">排除任一　{{answer.rule.exclude.map(describe).join('　·　')}}</p></div>
<p v-if="!answer.included" class="warning">当前时间窗没有匹配记录。无法据此判断患者没有相关疾病。</p>
<details class="line" v-for="r in answer.rows"><summary>
<span class="tag" :class="{off:!r.included}">{{r.reason}}</span>　<code>{{r.case}}</code>　
<b v-if="answer.stats&&r.included">{{answer.stats.items.find(x=>x.case===r.case)?.value}} {{answer.stats.unit}}</b></summary>
<p>{{r.tests?.join('　')}}</p>
<template v-if="!answer.stats"><p v-for="m in r.measurements">{{m.label}}　<b>{{m.value}} {{m.unit}}</b>　<small>#{{m.rid}} · V{{m.revision}}　{{m.seen.replace('T',' ')}}</small></p></template>
<p v-for="e in r.evidence"><small>{{e.kind}}　#{{e.rid}} · V{{e.revision}}　首次可见 {{e.seen.replace('T',' ')}}</small></p>
<template v-if="answer.stats"><small v-for="x in answer.stats.items.filter(x=>x.case===r.case)">统计来源 #{{x.rid}} · V{{x.revision}}　{{x.seen}}</small></template>
</details>
<div v-if="answer.included" class="line">
<p class="info" v-if="saved">{{saved}} <NavLink v-if="links?.has('cohorts')" @click="links?.open('cohorts',id,frozen)">查看冻结版本</NavLink></p>
<template v-else><label>拟冻结队列　{{answer.rule.name}}</label>
<label><input v-model="confirm" type="checkbox"> 已核对入排条件、时间窗和来源</label>
<button class="primary" :disabled="!confirm" @click="run(freeze)">确认冻结队列</button>
</template></div></template>
<template v-else-if="answer.type==='quality'">
<p><b class="metric">{{answer.total}}</b> 条{{answer.state||'待核对'}}记录　涉及 {{answer.patients}} 人</p>
<p><small>本项目全病程 · {{answer.state?'按原始标记统计，含已核对记录':'仅列尚未核对的问题'}}，同一人可以有多条记录。</small></p>
<details class="line" v-for="g in answer.groups"><summary>{{g.label}}　<span class="tag">{{g.items.length}} 条</span></summary>
<p v-for="x in g.items"><code>{{x.case}}</code>　{{x.state}} {{x.closed?'已核对':''}}　<small>#{{x.rid}} V{{x.revision}}　{{x.date.slice(0,10)}}</small></p></details>
</template>
<template v-else-if="answer.type==='ideas'"><p>以下候选问题在本项目中有可用记录。点击查看条件和证据。</p>
<p v-if="!answer.ideas.length">当前没有足够记录支持候选问题。</p>
<button v-for="x in answer.ideas" class="prompt" @click="run(()=>ask(x.question))">{{x.question}}<br><small>可用 {{x.count}} / {{x.total}} 人</small></button></template>
<p v-else class="warning">无法完整识别问题，未执行资料检索。请明确索引事件、回看天数和指标阈值，或选择下方问法。助手不推断诊断、因果关系或治疗效果。</p>
</article>
<article><h2>相近问法</h2><p><small>{{answer.engine}}　·　选择后填入提问框，可修改再查询</small></p>
<button class="prompt" v-for="q in answer.suggestions" @click="query=q">{{q}}</button></article></template>
</div></div>

</fieldset></section>
</template>
<style scoped>
#app #main .ai .startQuery{display:block}
#app #main .ai .startQuery .askPanel{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;gap:10px 18px;background:linear-gradient(110deg,#edf5ff,#f5f4ff)}
.startQuery .askPanel h2,.startQuery .askPanel details{grid-column:1/-1;margin:0}
#main .ai .startQuery .askPanel textarea{min-height:80px}
.startQuery .askPanel .buttons{margin:0;flex-direction:column-reverse}
.startQuery .library{display:grid;grid-template-columns:1.35fr 1fr;gap:12px 24px}
.startQuery .library h2{grid-column:1/-1;margin:0}
.startQuery .library>div:first-of-type{grid-row:2/4}
#main .ai .startQuery .library h3{margin:0;min-height:52px}
#main .ai .startQuery .library button.prompt{padding:10px 14px}
#main .ai .again{max-height:320px;overflow:auto}

.ai textarea{min-height:112px;line-height:1.7;font-size:16px}.ai button.prompt{text-align:left;display:block;width:100%;padding:11px 2px;border:0;border-bottom:1px solid var(--line);border-radius:0;line-height:1.5}.ai button.prompt:hover{background:var(--wash)}.ai details{margin-top:8px}.ai .info{line-height:1.7}.ai input[type=checkbox]{accent-color:var(--tea)}
.library h3{padding:10px 0 4px;font-size:13px;color:var(--muted)}.library button.prompt{display:flex;align-items:center;justify-content:space-between;gap:16px}.library button.prompt span{font-size:18px;color:var(--muted)}
@media(max-width:900px){.again{display:none}}
</style>
