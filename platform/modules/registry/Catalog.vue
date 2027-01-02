<script setup lang="ts">
import NavLink from '../../frontend/dashboard/NavLink.vue'
import {computed,ref,watch} from 'vue'
import {type Point,unresolved,dateLabel} from './events'
import {protect} from '../../frontend/leave'
import {api} from '../../frontend/api'
import {DetailDrawer,EvidenceTrail} from '../../frontend/dashboard'
import Thumbnail from './Thumbnail.vue'
type Asset={linkProblem:string;id:number;v:number;pid:number;master:number;code:string;name:string;title:string;domain:string;event:string;kind:string;image:boolean;eligible:boolean;pair:boolean;same:boolean;ready:boolean;at:string;seen:string;signed:string;stage:string;series:string;order:number;thickness:number;meta:any;report:string;acc:string;gap:string;hash:string;format:string;clearance:string;subject:string;linked?:string;examSubject:string;candidates:any[];pairedReport:number;manual:boolean;action:string;options:any[];labels:string[];paths:any[];sites:any[];issues:string[];snippets:string[][];fields:any[]}
const props=defineProps<{data:any;mode:string;context:string;write:boolean;work?:string;subject?:string}>()
const emit=defineEmits<{refresh:[];event:[pid:number,id:string];open:[asset:Asset];fields:[]}>()
const cat=computed(()=>props.data.catalog)
const rows=computed<Asset[]>(()=>cat.value.rows)
const domains=['内镜','CT','病理','临床','检验','治疗','随访']
const domain=ref('内镜'),query=ref(''),filter=ref('全部图片'),page=ref(1),view=ref('图片'),selected=ref(0)
const from=ref(''),until=ref(''),state=ref(''),manifest=ref<any>()
const left=ref(0),right=ref(0),reason=ref(''),target=ref(''),err=ref(''),saving=ref(false)
protect(()=>reason.value.trim()&&(identity.value||selected.value)?'核对依据尚未提交':'')
const candidate=ref(''),mapping=ref({system:'',issuer:'',type:'',number:'',start:'',end:''})
const identity=computed(()=>props.work==='身份异常'&&props.mode==='质量核对')
const people=computed<any[]>(()=>props.data.people)
const person=(pid:number)=>people.value.find(p=>p.id===pid)
const source=computed(()=>rows.value.find(a=>a.id===selected.value))
const ids=(a:Asset[])=>new Set(a.map(x=>x.master)).size
const total=(a:Asset[],key:keyof Asset)=>new Set(a.map(x=>x[key]).filter(Boolean)).size
const lesions=(a:Asset[])=>new Set(a.flatMap(x=>x.sites.map(l=>(x.linked||x.event)+l.key))).size
const reportCount=(a:Asset[])=>total(a.filter(x=>!x.image),'report')
const imgs=computed(()=>rows.value.filter(x=>x.domain==='内镜'&&x.image))
const filters=['全部图片','同患者有病理','同次检查有报告','同病灶有病理','有据鳞癌','仅检查级']
function match(a:Asset,f:string){
 return [true,a.same,a.pair,a.labels.length>0,a.labels.includes('鳞癌'),a.pair&&!a.sites.length][filters.indexOf(f)]
}
const hit=(a:Asset)=>(!from.value||a.at&&a.at.slice(0,10)>=from.value)&&(!until.value||a.at&&a.at.slice(0,10)<=until.value)
 &&(!state.value||(state.value==='已配对'?a.pair:state.value==='需核对'?a.issues.length||a.gap:state.value==='已登记标本'?a.meta.sample:state.value==='有切片引用'?a.meta.slide:!a.pair))
 &&(!query.value||[a.code,a.name,a.title,a.acc,a.kind,a.at,a.stage,a.series,a.thickness,...a.labels,...a.issues,a.gap,JSON.stringify(a.meta),JSON.stringify(a.fields)].join(' ').toLowerCase().includes(query.value.trim().toLowerCase()))
const analysis=computed(()=>props.mode==='关联分析')
const audit=computed(()=>props.mode==='质量核对')
const grid=computed(()=>!audit.value&&domain.value==='内镜'&&view.value==='图片')
const subset=computed(()=>rows.value.filter(a=>a.domain===domain.value&&hit(a)))
const filtered=computed(()=>grid.value?subset.value.filter(a=>a.image&&match(a,filter.value)):
 subset.value.filter(a=>view.value==='切片'?a.image:!a.image))
const labs=computed(()=>filtered.value.flatMap(a=>a.fields.filter(f=>f.code)))
const labCount=(a:Asset)=>a.fields.filter(f=>f.code).length
function summary(a:Asset){
 const finding=a.fields.find(f=>['病理诊断','复发状态','影像诊断','内镜诊断','诊断意见'].includes(f.key))
 if(a.domain==='检验')return labCount(a)+' 项检验'
 if(a.series)return a.thickness?'层厚 '+a.thickness+' mm':'层厚未记录'
 if(a.domain==='CT'&&!a.image){
  const slices=rows.value.filter(x=>x.event===a.event&&x.image)
  return total(slices,'series')+' 序列 · '+slices.length+' 张切片'
 }
 return finding?.value?.slice(0,34)||a.meta.label||(a.pair?'检查已配对':a.stage)
}
const shown=computed(()=>filtered.value.slice((page.value-1)*12,page.value*12))
const count=computed(()=>Math.max(1,Math.ceil((props.work==='关联异常'?related.value.length:filtered.value.length)/12)))
watch([domain,query,view,filter,state,from,until],()=>page.value=1)
watch(()=>props.mode,()=>{selected.value=0;choose('内镜');filter.value=analysis.value?filters[1]:filters[0]})
watch(()=>cat.value.revision,()=>{selected.value=0;manifest.value=undefined;page.value=Math.min(page.value,count.value)})
function choose(d:string){domain.value=d;query.value='';state.value='';from.value='';until.value='';view.value=d==='内镜'?'图片':'报告';filter.value=filters[0];page.value=1}
function inspect(a:Asset){candidate.value='';selected.value=a.id;reason.value='';target.value=a.sites[0]?.key||'';err.value=''}
if(props.work==='关联异常'&&props.subject?.startsWith('asset:')){
 const found=rows.value.find(a=>a.linkProblem&&['asset',a.id,a.v].join(':')===props.subject)
 if(found)inspect(found)
 else err.value='证据状态已变化，请重新选择'
}
function open(a:Asset){selected.value=0;emit('open',a)}
function byId(n:number){return rows.value.find(x=>x.id===n)!}
const identityIssues=computed(()=>cat.value.pending.filter((i:any)=>i.identity))
const identityHistory=computed(()=>cat.value.logs.filter((x:any)=>left.value&&
 (x.subject==='person:'+left.value||x.subject==='alias:'+left.value||
 (x.subject.startsWith('person:')&&Number(x.target)===left.value))))
const logIndex=computed(()=>{
 const index=new Map<string,any[]>()
 for(const x of cat.value.logs){
  if(!index.has(x.subject))index.set(x.subject,[])
  index.get(x.subject)!.push(x)
 }
 return index
})
function historyFor(a:Asset){
 return [...(logIndex.value.get(a.subject)||[]),...(logIndex.value.get(a.examSubject)||[])].sort((x,y)=>y.id-x.id)
}
const actions=computed(()=>source.value?historyFor(source.value):[])
const scope=ref('待处理'),patient=ref(0)
type LinkRow={pid:number;name:string;code:string;title:string;number:string;at:string|null;problem:string;last:string;key:string;event:string;asset?:Asset}
const related=computed(()=>{
 const list:LinkRow[]=[]
 const pending=scope.value==='待处理',images=scope.value==='全部内镜图片'
 if(!images)for(const p of people.value){
  for(const e of p.events as Point[]){
   if(!e.issues.length||!(pending?unresolved(e):e.logs.length))continue
   list.push({pid:p.id,name:p.name,code:p.code,title:e.domain,number:e.accession||e.event,at:e.at,
    problem:e.issues.join('、'),last:e.logs.length?(e.logs[0].closed?'已核对':'重新打开'):'',
    key:'event:'+e.id,event:e.id})
  }
 }
 for(const a of rows.value){
  const log=historyFor(a)[0]
  if(!(images?a.kind==='内镜关键帧':pending?a.linkProblem:log))continue
  list.push({pid:a.pid,name:a.name,code:a.code,title:a.title,number:a.meta.frame||a.meta.sample||a.acc||a.kind,
   at:a.at,problem:a.linkProblem,last:log?.action||'',key:'asset:'+a.id,event:a.event,asset:a})
 }
 const q=query.value.trim().toLowerCase()
 return list.filter(r=>(!patient.value||patient.value===r.pid)&&[r.name,r.code,r.title,r.number,r.problem,r.asset?.acc,r.at].join(' ').toLowerCase().includes(q))
})
watch([scope,patient],()=>page.value=1)
const merged=computed(()=>left.value&&cat.value.groups[left.value]!==left.value)
const impact=computed(()=>rows.value.filter(a=>[left.value,merged.value?cat.value.groups[left.value]:right.value].includes(a.pid)))
const confirmed=ref<number[]>([]),isolate=ref(false)
watch([left,right,()=>cat.value.revision],()=>{confirmed.value=[];reason.value='';isolate.value=false})
const splitReady=computed(()=>confirmed.value.length===impact.value.length||isolate.value)
async function save(action:string,exam=false){
 if(saving.value)return
 saving.value=true;err.value=''
 try{
  await api('registry/decision','POST',{action,revision:cat.value.revision,subject:identity.value?'person:'+left.value:exam?source.value?.examSubject:source.value?.subject,target:identity.value?right.value:exam?candidate.value:target.value,note:reason.value,mapping:mapping.value,confirmed:confirmed.value},props.context)
  reason.value='';selected.value=0;emit('refresh')
 }catch(e:any){err.value=e.message}
 finally{saving.value=false}
}
async function check(id:number){
 try{manifest.value=await api('registry/manifest/'+id,'GET',undefined,props.context)}
 catch(e:any){err.value=e.message;manifest.value=undefined}
}
function steps(a:Asset,path:any){
 return [{label:'图片',value:a.meta.frame||'#'+a.id},{label:'病灶',value:path?.lesion||a.sites[0]?.key||'待定位',missing:!a.sites.length},{label:'标本',value:path?.tube||'待核对',missing:!path},{label:'病理',value:path?.label||'无依据',missing:!path}]
}
</script>
<template>
<div class="catalog">
<div v-if="mode==='资源目录'" class="domains">
<button v-for="d in domains" :aria-pressed="domain===d" @click="choose(d)">{{d}}<b>{{reportCount(rows.filter(a=>a.domain===d))}}</b></button>
<span class="grow"/><small>按报告去重</small><NavLink aria-label="字段明细" @click="emit('fields')">字段明细</NavLink>
</div>
<div v-if="analysis" class="compare">
<button v-for="f in filters.slice(1,4)" :aria-pressed="filter===f" @click="filter=f">{{f}}<b>{{imgs.filter(a=>match(a,f)).length}} 张</b><small>{{ids(imgs.filter(a=>match(a,f)))}} 位患者</small></button>
</div>
<template v-if="mode==='字典与版本'">
<div class="row"><b>资源快照</b><small>规则 {{cat.rule}}　·　字典 V{{data.version}}　·　{{rows.length}} 份资产</small><span class="grow"/><button class="edge" v-if="write" @click="save('保存快照')" :disabled="saving||cat.history[0]?.valid">保存快照</button></div>
<p v-for="h in cat.history">#{{h.id}}　{{h.created}} UTC　{{h.revision.slice(0,16)}}　{{h.valid?'当前可核验':'已失效，需按当前来源重新核对'}} <button v-if="h.valid" @click="check(h.id)">核验清单</button></p>
<details open v-if="manifest"><summary>{{manifest.refs.length}} 条有效来源引用 · {{manifest.decisions.length}} 条裁决</summary>
<p v-for="r in manifest.refs">#{{r[1]}}　版本 {{r[2]}}　摘要 {{r[3].slice(0,16)}}　事件 {{r[4]}}</p></details>
</template>
<template v-else-if="identity">
<details v-if="identityIssues.length" open><summary>已隔离的身份冲突 · {{identityIssues.length}} 条</summary>
<p v-for="i in identityIssues">{{i.object}}　{{i.issue}}</p></details>
<div class="compare two">
<section v-for="side in [0,1]">
<b>{{side?'目标身份':'来源身份'}}</b>
<select :value="side?right:left" @change="side?right=Number(($event.target as HTMLSelectElement).value):left=Number(($event.target as HTMLSelectElement).value)">
<option value="0">选择本院身份</option><option v-for="p in people" :value="p.id">{{p.name}} · {{p.code}}</option></select>
<template v-for="pid in [side?right:left]">
<p v-if="pid">{{person(pid)?.sex}}　归属 {{person(cat.groups[pid])?.code}}　·　{{rows.filter(a=>a.pid===pid).length}} 份</p>
<p v-for="m in cat.aliases[pid]">{{m.system}}　{{m.raw}}　{{m.start||'不限'}} 至 {{m.end||'不限'}}</p>
</template>
</section>
</div>
<details v-if="left" open><summary>处理记录 · {{identityHistory.length}} 条</summary>
<p v-for="x in identityHistory">{{x.created}} UTC　{{x.actor}}　{{x.action}}　{{x.subject.startsWith('alias:')?x.target:person(Number(x.target))?.name}}　{{x.note}}</p></details>
<details v-if="write&&left"><summary>为来源身份登记院内编号</summary>
<div class="row tools"><input v-model="mapping.system" placeholder="来源系统"><input v-model="mapping.issuer" placeholder="签发方"><input v-model="mapping.type" placeholder="编号类型"><input v-model="mapping.number" placeholder="原始编号"><label>起始日 <input v-model="mapping.start" type="date"></label><label>截止日（不含） <input v-model="mapping.end" type="date"></label>
<button class="edge" :disabled="!reason.trim()||saving" @click="save('登记编号')">登记编号</button></div></details>
<details v-if="merged" open><summary>逐项确认原始身份，未勾选项进入隔离。</summary>
<label v-if="confirmed.length<impact.length"><input type="checkbox" v-model="isolate"> 将未确认的 {{impact.length-confirmed.length}} 份资料送回复核</label><p v-for="r in impact"><label><input type="checkbox" v-model="confirmed" :value="r.id"> {{r.code}}　{{r.title}}　{{r.at}} </label><button @click="open(r)">核对来源</button></p></details>
<p>涉及 {{impact.length}} 份来源资料。合并调整本院资源统计，原件归属保持不变，拆分按原来源恢复。变更后旧引用与当前快照需重新核验。</p>
<div class="row" v-if="write"><input v-model="reason" placeholder="核对依据" maxlength="400"><button v-for="a in ['合并','拆分','不同人','暂缓']" class="edge" :disabled="saving||!reason.trim()||!left||(a==='拆分'&&(!merged||!splitReady))||(['合并','不同人'].includes(a)&&(!right||right===left))" @click="save(a)">{{a}}</button></div>
</template>
<template v-else-if="work==='关联异常'">
<div class="row tools">
<input type="search" v-model="query" placeholder="患者、资料、检查号或问题">
<select v-model="patient" aria-label="患者"><option :value="0">全部患者</option><option v-for="p in people" :value="p.id">{{p.name}} · {{p.code}}</option></select>
<select v-model="scope" aria-label="关联范围"><option>待处理</option><option>有处理记录</option><option>全部内镜图片</option></select>
<span class="grow"/><small>{{related.length}} 条</small>
<button :disabled="page<=1" @click="page--">上一页</button>{{page}} / {{count}}<button :disabled="page>=count" @click="page++">下一页</button>
</div>
<div class="links">
<table v-if="related.length"><thead><tr><th>患者</th><th>检查或资料</th><th>发生时间</th><th>关联问题</th><th>操作</th></tr></thead>
<tbody><tr v-for="r in related.slice((page-1)*12,page*12)" :key="r.key">
<td>{{r.name}}<small>{{r.code}}</small></td><td>{{r.title}}<small>{{r.number}}</small></td>
<td>{{dateLabel(r.at)}}</td><td>{{r.problem||'—'}}<small v-if="r.last">{{r.last}}</small></td>
<td><button @click="r.asset?inspect(r.asset):emit('event',r.pid,r.event)">{{r.asset?'查看依据':'查看事件'}}</button></td>
</tr></tbody></table>
<p v-else class="empty">暂无符合条件的关联记录</p>
</div>
</template>
<template v-else>
<div class="row tools">
<div class="modes" v-if="!analysis&&!audit&&['内镜','CT'].includes(domain)"><button v-for="t in ['报告',domain==='内镜'?'图片':'切片']" :aria-pressed="view===t" @click="view=t">{{t}}</button></div>
<select v-if="grid" v-model="filter" aria-label="关联依据"><option v-for="f in filters">{{f}}</option></select>
<input type="search" v-model="query" placeholder="编号、部位、标本、结果或日期">
<select v-if="!grid" v-model="state" aria-label="资料状态"><option value="">全部状态</option><option>已配对</option><option>需核对</option><template v-if="domain==='病理'"><option>已登记标本</option><option>有切片引用</option></template></select>
<span class="grow"/>
<small v-if="grid">{{imgs.filter(a=>match(a,filters[3])).length}} 张有病理依据　·　{{imgs.filter(a=>match(a,filters[5])).length}} 张仅检查级</small>
</div>
<details class="dates" v-if="!grid"><summary>发生日期范围 {{from}} {{until}}</summary>
<label>开始 <input type="date" v-model="from"></label>　<label>结束 <input type="date" v-model="until"></label></details>
<div class="totals">
<b>{{grid||view==='切片'?filtered.length+' 张':audit?filtered.length+' 份':reportCount(filtered)+' 份报告'}}</b>
<span>{{ids(filtered)}} 位患者</span><span>{{new Set(filtered.map((a:any)=>a.linked||a.event)).size}} 个事件</span>
<span v-if="grid">{{lesions(filtered)}} 个已定位病灶</span>
<span v-if="!audit&&view==='切片'">{{filtered.filter(x=>x.eligible).length}} 张通过检查配对与质控</span>
<span v-if="!audit&&domain==='检验'">{{labs.length}} 个检验项目</span>
<span v-if="!audit&&domain==='CT'">{{total(rows.filter(x=>x.series&&filtered.some(y=>y.event===x.event)),'series')}} 个序列</span>
<template v-if="!audit&&domain==='病理'"><span>{{new Set(filtered.filter(a=>a.meta.sample).map(a=>a.pid+a.meta.parent+a.meta.sample)).size}} 个已登记标本</span><span>{{filtered.filter(a=>a.meta.slide).length}} 条切片引用</span></template>
<span class="grow"/><button @click="page--" :disabled="page===1">上一页</button>{{page}} / {{count}}<button @click="page++" :disabled="page>=count">下一页</button>
</div>
<div v-if="grid" class="frames">
<button v-for="a in shown" :key="a.id" @click="inspect(a)"><div><Thumbnail v-if="a.ready" :path="[a.pid,a.id,a.v].join('/')" :context="context"/><span v-else>无法读取</span><i>{{a.meta.frame||'#'+a.id}}</i></div>
<strong>{{a.name}}　{{a.at?.slice(0,10)||'时间未明'}}</strong>
<small :class="{confirmed:a.labels.length}">{{a.labels.join('、')||a.gap}} {{a.sites[0]?.site?.replace(/ /g,'')}}</small></button>
</div>
<table v-else><thead><tr><th>资料 / 来源</th><th>患者</th><th>发生时间</th><th>依据与质量</th><th></th></tr></thead>
<tbody><tr v-for="a in shown" :key="a.id"><td>{{a.title}}<small>{{a.acc||a.meta.sample||a.kind}} {{a.series?' · 序列 '+a.series.slice(-6)+' / '+a.order:''}}</small></td><td>{{a.name}}<small>{{a.code}}</small></td><td>{{a.at||'未记录'}}</td><td>{{a.issues.join('、')||a.gap||(a.meta.targets?.length>1?'混合取材':a.meta.prior?'病灶连续性未确认':summary(a))}}</td><td><NavLink @click="inspect(a)">查看依据</NavLink></td></tr></tbody></table>
<p v-if="!filtered.length" class="empty">当前范围没有符合条件的资料</p>
</template>
<p role="alert" v-if="err&&!source">{{err}}</p>
<DetailDrawer :open="!!source" title="资料与关联依据" @close="selected=0">
<div class="proof" v-if="source">
<b>{{source.title}}　·　{{source.name}}</b>
<p>{{source.code}}　/　{{source.meta.system||source.kind}}　/　{{source.format.toUpperCase()}} V{{source.v}}</p>
<p>发生 {{source.at||'未记录'}}　·　签发 {{source.signed||'未记录'}}</p>
<p>首次可见 {{source.seen||'未记录'}}　·　{{source.clearance}}</p>
<div class="row"><button class="edge" @click="open(source)">{{source.image?'查看图像':'查看原件'}}</button><button v-if="source.pair&&source.image" @click="open(source.pairedReport?byId(source.pairedReport):rows.find(x=>x.event===source?.event&&!x.image)!)">检查报告</button></div>
<p v-if="source.issues.length">{{source.issues.join(' · ')}}</p>
<template v-if="source.subject">
<div class="frameProof"><Thumbnail v-if="source.ready" :path="[source.pid,source.id,source.v].join('/')" :context="context"/></div>
<p>{{source.meta.resolution}}　{{source.acc||'缺少检查号'}}　{{source.gap}}</p>
<p v-if="source.meta.locationSource && source.sites.length">{{source.meta.locationSource}} · {{source.sites.map((s:any)=>s.site).join('、')}}</p>
<template v-for="path in source.paths.length?source.paths:[null]">
<EvidenceTrail :steps="steps(source,path)"/>
<p v-if="path">病理原文　{{byId(path.report)?.meta.quote||byId(path.report)?.fields.find((f:any)=>f.key==='正文')?.value?.split('\n')[0]||'核对原件'}}</p>
<NavLink v-if="path" @click="open(byId(path.report))">{{path.site}} · 取材 {{path.collection}} · 病理原件 V{{path.version}}</NavLink>
</template>
<div v-if="write" class="decision">
<div v-if="source.candidates.length">
<b>同日候选检查 · {{source.manual?'人工配对':'尚未确认'}}</b>
<select v-model="candidate"><option value="">选择候选报告</option><option v-for="c in source.candidates" :value="c.key">{{c.name}}</option></select>
<button v-if="candidate" @click="open(byId(source.candidates.find(c=>c.key===candidate).id))">核实候选报告</button>
<button :disabled="!reason.trim()||saving||!candidate" @click="save('配对',true)">确认配对</button>
<button v-if="source.manual" :disabled="!reason.trim()||saving" @click="save('解除',true)">解除配对</button>
</div>
<b>图像与病灶核对</b>
<select v-model="target"><option value="">选择病灶</option><option v-for="l in source.options" :value="l.key">{{l.key}} · {{l.site}}</option></select>
<input v-model="reason" maxlength="400" placeholder="定位证据或处置原因">
<button class="edge" v-for="act in ['确认','改绑','否认','解除','暂缓']" @click="save(act)" :disabled="saving||!reason.trim()||(['确认','改绑'].includes(act)&&!target)">{{act}}</button>
<p role="alert" v-if="err">{{err}}</p>
</div>
<details v-if="actions.length" open><summary>处理记录 · {{actions.length}} 条</summary>
<p v-for="x in actions">{{x.created}} UTC · {{x.actor}} · {{x.action}} {{x.target}} · {{x.note}}</p></details>
</template>
<p v-if="source.meta.collectionNote">取材记录　{{source.meta.collectionNote}}</p>
<p v-if="source.meta.sample&&source.meta.targets">标本 {{source.meta.sample}}　病灶 {{source.meta.targets.join('、')||'未关联'}}　切片 {{source.meta.slide||'未登记'}}</p>
<p v-for="s in source.snippets">{{s.join(' · ')}}</p>
<details v-if="!source.image"><summary>查看字段及来源</summary><p v-for="f in source.fields">{{f.key}}　{{f.raw}} {{f.unit}} {{f.reference}}　·　{{f.source}}</p></details>
<small>SHA-256　{{source.hash}}</small>
</div>
</DetailDrawer>
</div>
</template>
<style scoped>
.frameProof{background:#102037;margin:14px 0;border-radius:8px;text-align:center}.frameProof :deep(img){height:155px;vertical-align:middle}
.dates{margin:10px 0;color:#516782}.dates summary{cursor:pointer;margin-bottom:8px}
.catalog{margin:16px 0;color:#294465}.domains,.totals,.modes{display:flex;align-items:center;gap:7px}
.domains{flex-wrap:wrap}.domains b{font-size:12px;margin-left:7px;opacity:.8}.domains button,.modes button{padding:9px 12px;border-radius:7px;color:#506787}
.domains button[aria-pressed=true],.modes button[aria-pressed=true]{background:#e2eeff;color:#1754c4;font-weight:bold}
.catalog .tools{margin:14px 0;flex-wrap:wrap}.tools input{width:240px}.totals{padding:8px 12px;background:#f0f6ff;border-radius:8px;gap:15px;color:#4a6385;margin-bottom:14px}.totals b{color:#124ea9}
.frames{display:grid;grid-template-columns:repeat(auto-fill,minmax(188px,1fr));gap:14px}
.catalog .frames button{padding:0;background:white;text-align:left;border-radius:11px;border:1px solid #dbe5f5;overflow:hidden;box-shadow:0 4px 12px #1e447506}
.frames button:hover{border-color:#518bee;box-shadow:0 5px 15px #265da623}
.frames div{height:146px;background:#101f31;position:relative;text-align:center;color:white}
.frames div :deep(img){width:100%;height:100%;object-fit:contain}
.frames i{position:absolute;top:9px;left:9px;background:#0b1f3dcc;padding:3px 7px;border-radius:4px;color:white;font:12px Consolas}
 .frames strong,.frames small{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin:11px 12px;font-size:13px}.frames small{margin-top:-4px;color:#89602c}.frames .confirmed{color:#047c70}
.compare{display:grid;grid-template-columns:repeat(3,1fr);gap:13px;margin:15px 0}.two{grid-template-columns:1fr 1fr}
.compare button,.compare section{background:#f7faff;padding:15px;border:1px solid #dbe6f5;border-radius:10px;text-align:left}
.compare button[aria-pressed=true]{background:#edf4ff;border-color:#6595ee}.compare b{display:block;margin:7px 0;color:#164eac;font-size:17px}
.catalog table{width:100%;border-collapse:collapse;background:white}
.catalog td,.catalog th{padding:12px;text-align:left;border-bottom:1px solid #e2e9f5}.catalog th{background:#f5f8fe}.catalog td small{display:block;margin-top:5px}
.catalog td button,.edge{color:#235dc2}.edge{border:1px solid #cbdaf4}.catalog .empty{text-align:center;padding:35px;background:white}
.catalog :deep(.db-drawer){width:530px}.proof{padding-top:20px;overflow-wrap:anywhere;line-height:1.7}.proof details,.decision{margin:18px 0;padding:12px;background:#f6f9fe;border-radius:8px}
.decision input,.decision select{width:100%;display:block;margin:10px 0}.decision button{margin-right:5px}.proof small{display:block;margin-top:18px}
</style>
