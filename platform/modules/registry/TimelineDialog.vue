<script setup lang="ts">
import {computed,ref,watch,onMounted,onBeforeUnmount} from 'vue'
import {api} from '../../frontend/api'
import {protect,canLeave} from '../../frontend/leave'
import {EventTimeline} from '../../frontend/dashboard'
import {type Point,domains,dateLabel} from './events'
const props=defineProps<{
 person:{id:number;name:string;code:string;events:Point[]}
 fields:{rid:number;code:string;value:string;unit:string;state:string}[]
 labels:Record<string,{label:string}>
 assetId?:number;context:string;initial:string;focusId:string;write:boolean
}>()
const emit=defineEmits<{close:[];inspect:[index:number];refresh:[]}>()
const dialog=ref<HTMLDialogElement>(),domain=ref(props.initial),stage=ref(''),visit=ref(''),key=ref(props.focusId)
const reportIndex=ref(0),frameIndex=ref(0),tab=ref('字段'),preset=ref('纵隔窗')
const visible=computed(()=>props.person.events.filter(e=>(!domain.value||domain.value===e.domain)&&(!stage.value||stage.value===e.stage)&&(!visit.value||visit.value===e.encounter)))
const point=computed(()=>visible.value.find(e=>e.id===key.value)||visible.value[0])
const entries=computed(()=>visible.value.map(e=>({id:e.id,date:dateLabel(e.at),title:e.reports[0]?.title||e.domain+'影像',
 subtitle:[e.stage,e.issues.length?(e.logs[0]?.closed?'已核对':'待核对'):e.frames.length?e.frames.length+(e.domain==='CT'?' 张切片':' 帧'):e.domain].join(' · '),alert:!!e.issues.length})))
const report=computed(()=>point.value?.reports[reportIndex.value])
const frame=computed(()=>point.value?.frames[frameIndex.value])
const cells=computed(()=>props.fields.map((cell,i)=>({cell,i})).filter(x=>x.cell.rid===report.value?.id))
const series=computed(()=>[...new Set(point.value?.frames.map(f=>f.series)||[])])
const note=ref(''),saving=ref(false),error=ref(''),src=ref(''),loading=ref(false)
protect(()=>note.value.trim()?'关联核对意见尚未提交':'')
function dismiss(){
 if(!saving.value&&canLeave())emit('close')
}
function pick(id:string){
 if(!saving.value&&canLeave())key.value=id
}
watch(()=>point.value?.revision,()=>{
 note.value='';reportIndex.value=0;frameIndex.value=0
 tab.value=point.value?.paired||!point.value?.reports.length?'影像':cells.value.length?'字段':'报告原件'
 const i=point.value?.frames.findIndex(x=>x.id===props.assetId)??-1
 const j=point.value?.reports.findIndex(x=>x.id===props.assetId)??-1
 if(i>=0){frameIndex.value=i;tab.value='影像'}
 if(j>=0){reportIndex.value=j;tab.value='报告原件'}
},{immediate:true})
watch(()=>[domain.value,stage.value,visit.value],()=>{key.value=''})
const source=computed(()=>tab.value==='影像'?frame.value:report.value)
const path=computed(()=>{
 const r=source.value
 if(!r||tab.value==='字段')return ''
 const image=tab.value==='影像'
 const params=image&&point.value.domain==='CT'&&preset.value==='肺窗'?'?width=1500&level=-600':''
 return '/api/v1/'+(image?'imaging':'registry/original')+'/'+[props.person.id,r.id,r.version].join('/')+params
})
let run=0
function release(){
 ++run
 if(src.value)URL.revokeObjectURL(src.value)
 src.value='';loading.value=false;error.value=''
}
watch(path,async url=>{
 release()
 if(!url)return
 const token=run
 loading.value=true
 try{
  const r=await fetch(url,{headers:{'X-Context':props.context},cache:'no-store'})
  if(!r.ok)throw Error('来源已变化或不可读，请刷新')
  const blob=await r.blob()
  if(token===run)src.value=URL.createObjectURL(blob)
 }catch(e:any){if(token===run)error.value=e.message}
 finally{if(token===run)loading.value=false}
},{immediate:true})
async function decide(){
 const e=point.value
 saving.value=true;error.value=''
 try{
  await api('registry/links','POST',{pid:props.person.id,revision:e.revision,previous:e.logs[0]?.id||0,close:!e.logs[0]?.closed,note:note.value},props.context)
  note.value='';emit('refresh')
 }catch(e:any){error.value=e.message}finally{saving.value=false}
}
onMounted(()=>{dialog.value?.showModal();dialog.value?.querySelector('.eventTimeline [aria-pressed=true]')?.scrollIntoView({block:'nearest'})})
onBeforeUnmount(release)
</script>
<template>
<dialog ref="dialog" aria-label="患者全维时间线" @cancel.prevent="dismiss" class="timeViewer">
<header><strong>{{person.name}}</strong><span>{{person.code}}</span><span class="grow"/><button @click="dismiss">关闭</button></header>
<div class="timeGrid">
<section class="railPanel">
<div class="row"><b>诊疗时间线</b><span class="grow"/><small>{{visible.length}} 个事件</small></div>
<fieldset class="filtersPair" :disabled="saving||!!note.trim()">
<select v-model="domain" aria-label="资料维度"><option value="">全部维度</option><option v-for="d in [...new Set([...domains,...person.events.map(e=>e.domain)])]">{{d}}</option></select>
<select v-model="stage" aria-label="诊疗阶段"><option value="">全部阶段</option><option v-for="s in new Set(person.events.map(e=>e.stage))">{{s}}</option></select>
<select v-model="visit" aria-label="就诊编号"><option value="">全部就诊</option><option v-for="s in new Set(person.events.map(e=>e.encounter).filter(Boolean))" :value="s">{{s}}</option></select>
</fieldset>
<EventTimeline :entries="entries" :active="point?.id||''" @select="pick"/>
</section>
<section class="timeBody" v-if="point">
<h2>{{point.reports[0]?.title||point.domain+'影像'}}</h2>
<div class="meta"><span>发生 {{dateLabel(point.at)}}</span><span v-if="point.accession">检查号 {{point.accession}}</span>
<button v-if="point.encounter" :disabled="saving||!!note.trim()" @click="visit=point.encounter;domain='';stage=''">同次就诊</button></div>
<div v-if="point.issues.length" class="problem">
<strong>{{point.issues.join(' · ')}}</strong>
<details><summary>{{point.logs[0]?.closed?'已核对':'关联核对'}}</summary>
<p v-for="l in point.logs">{{l.actor}} · {{l.created}} · {{l.closed?'已核对':'重新打开'}}　{{l.note}}</p>
<div class="row" v-if="write"><input v-model="note" maxlength="240" placeholder="填写核对依据" class="grow">
<button :disabled="saving||!note.trim()" @click="decide">{{point.logs[0]?.closed?'重新打开':'记录已核对'}}</button></div></details>
</div>
<div class="modes">
<template v-if="point.reports.length">
<button v-for="t in ['字段','报告原件']" :aria-pressed="tab===t" @click="tab=t">{{t}}{{t==='字段'?' · '+cells.length:''}}</button>
</template>
<button v-if="point.frames.length" :aria-pressed="tab==='影像'" @click="tab='影像'">{{point.paired?'关联影像':'待核对影像'}} · {{point.frames.length}}</button>
<small v-else-if="point.domain==='病理'">未关联病理切片</small>
</div>
<select v-if="tab!=='影像'&&point.reports.length>1" v-model="reportIndex" aria-label="选择来源报告"><option v-for="(r,i) in point.reports" :value="i">{{r.title}} #{{r.id}}</option></select>
<details class="origin" v-if="source"><summary>来源 #{{source.id}} · V{{source.version}}　首次可见 {{dateLabel(source.available)}}</summary>
<p>事件 {{source.event}}　就诊 {{source.encounter||'未记录'}}　原件 #{{source.material}}</p>
<p>发生 {{dateLabel(source.at)}}　签发 {{dateLabel(source.signed)}}　报告日期 {{source.day||'未记录'}}</p>
<p v-if="tab==='影像'&&frame?.series">序列 {{frame.series}}　切片序号 {{frame.order}}</p></details>
<p v-if="error" role="alert">{{error}}</p>
<div v-if="tab==='字段'" class="facts">
<button v-for="{cell,i} in cells" :key="i" @click="emit('inspect',i)">
<span>{{labels[cell.code]?.label}}</span><b>{{cell.value||'—'}} {{cell.unit}}</b><small>{{cell.state}}　›</small></button>
<p v-if="!cells.length">当前字典未提取字段，可查看报告原件。</p>
</div>
<template v-else-if="tab==='影像'&&frame">
<div class="frameView"><img v-if="src" :src="src" :alt="point.domain+'影像 '+(frameIndex+1)"><span v-if="loading">读取中…</span></div>
<div v-if="point.domain==='CT'||point.frames.length>1" class="frameBar">
<select v-if="series.length>1" aria-label="切换序列" :value="frame.series" @change="frameIndex=point.frames.findIndex(f=>f.series===($event.target as HTMLSelectElement).value)"><option v-for="(u,i) in series" :value="u">序列 {{i+1}}</option></select>
<select v-if="point.domain==='CT'" aria-label="窗位预设" v-model="preset"><option>纵隔窗</option><option>肺窗</option></select>
<button :disabled="!frameIndex" @click="frameIndex--">上一张</button><input v-if="point.frames.length>1" type="range" min="0" :max="point.frames.length-1" v-model.number="frameIndex" aria-label="影像位置">
<span>{{frameIndex+1}} / {{point.frames.length}}</span><button :disabled="frameIndex===point.frames.length-1" @click="frameIndex++">下一张</button></div>
</template>
<iframe v-else-if="src" :src="src" title="来源报告"></iframe>
<p v-else-if="loading">读取中…</p>
</section>
<p v-else>请选择其他就诊或维度</p>
</div>
</dialog>
</template>
<style scoped>
.timeViewer{width:min(1220px,94vw);height:min(900px,92vh);padding:0;border:0;border-radius:17px;color:#213c62;box-shadow:0 24px 80px #102e5840}
.timeViewer::backdrop{background:#10284966}
header,.modes,.frameBar,.meta{display:flex;align-items:center;gap:12px}
header{height:64px;padding:0 24px;background:linear-gradient(105deg,#e8f1ff,#edfbfa)}
header strong{font-size:19px}
header span,.meta,.origin,small{color:#627694;font-size:13px}
.timeGrid{height:calc(100% - 64px);display:grid;grid-template-columns:300px minmax(0,1fr)}
.railPanel,.timeBody{display:flex;flex-direction:column;padding:20px;min-height:0;gap:12px}
.railPanel{border-right:1px solid #e0e9f6;background:#fafcff}
.filtersPair{display:grid;grid-template-columns:1fr 1fr;gap:8px;min-width:0;border:0;padding:0;margin:0}
.filtersPair select{min-width:0;padding:8px;font-size:13px}
.filtersPair select:last-child{grid-column:1/-1}
.timeBody{overflow:auto;padding-inline:24px}
.timeBody h2{margin:0;font-size:20px}
.timeBody>*{flex-shrink:0}
.meta{flex-wrap:wrap}
.meta button,.origin summary,.problem summary{cursor:pointer;color:#295ec2;padding:2px 0}
.modes{border-bottom:1px solid #e2e8f3}
.modes button{font-size:15px;color:#546785;background:none;border-bottom:3px solid transparent;border-radius:0;padding:11px 8px}
.modes button[aria-pressed=true]{color:#235bce;border-color:#346cec;font-weight:bold}
.problem{padding:10px 14px;background:#fff6e8;color:#91561c;border-radius:10px}
.problem details{margin-top:6px}
.origin{overflow-wrap:anywhere}
.facts button{display:grid;grid-template-columns:29% 1fr 96px;gap:12px;width:100%;text-align:left;padding:14px;border-bottom:1px solid #e8eef8;border-radius:0;align-items:center;color:#2d4566}
.facts button:hover{background:#f3f8ff}
.facts b{white-space:pre-line;overflow-wrap:anywhere;font-weight:500}
.facts small{text-align:right}
.frameView,iframe{width:100%;flex:1 0 210px;border:0;border-radius:10px}
.frameView{position:relative;background:#0b172a;color:white;display:grid;place-items:center}
.frameView img{position:absolute;width:100%;height:100%;object-fit:contain}
.frameBar{justify-content:center;font-size:14px}
.frameBar input{min-width:60px;flex:1;accent-color:#3560df}
</style>
