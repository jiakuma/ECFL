<script setup lang="ts">
import {ref,computed,onMounted,onUnmounted} from 'vue'
import {api,type Session} from '../../frontend/api'
import Icon from '../../frontend/Symbol.vue'
defineOptions({panelLabel:'已发布结果'})
type Field={key:string;value:string;unit:string;source:string}
type Pub={id:number;version:number;filename:string;fields:Field[]}
const props=defineProps<{session:Session;patient:{id:number}}>()
const rows=ref<Pub[]>([]),term=ref(''),kind=ref(''),picked=ref(0),error=ref(''),busy=ref(true)
const val=(r:Pub,k:string)=>r.fields.find(x=>x.key===k)?.value||''
const docs=computed(()=>rows.value.map(r=>({...r,
 type:val(r,'报告类型')||(/\.dcm$/i.test(r.filename)?'DICOM':'其他'),
 date:val(r,'报告日期'),stage:val(r,'诊疗阶段')
})).sort((a,b)=>b.date.localeCompare(a.date)||b.id-a.id))
const kinds=computed(()=>[...new Set(docs.value.map(d=>d.type))])
const match=computed(()=>docs.value.filter(r=>(!kind.value||r.type===kind.value)&&
 [r.filename,r.type,r.date,...r.fields.map(f=>f.key)].join(' ').toLowerCase().includes(term.value.toLowerCase().trim())))
const current=computed(()=>match.value.find(r=>r.id===picked.value)||match.value[0])
const records=computed(()=>current.value?.fields.filter(f=>!['报告类型','报告日期','诊疗阶段'].includes(f.key))||[])
let token=0
async function reload(){
 const n=++token
 try{
  const data=await api('publications/'+props.patient.id,'GET',undefined,props.session.actor+':'+props.session.org)
  if(token===n){rows.value=data;error.value=''}
 }catch(e:any){if(token===n){rows.value=[];error.value=e.message}}
 finally{if(token===n)busy.value=false}
}
onMounted(()=>{reload();window.addEventListener('focus',reload)})
onUnmounted(()=>{++token;window.removeEventListener('focus',reload)})
</script>
<template>
<div class="publication">
<aside>
<div class="row"><strong>发布记录</strong><small>{{match.length}} / {{rows.length}} 份</small><span class="grow"/><button @click="reload">刷新</button></div>
<input class="publicationSearch" v-model="term" type="search" aria-label="搜索已发布结果" placeholder="文件名、字段或日期">
<select aria-label="发布类型" v-model="kind"><option value="">全部类型</option><option v-for="t in kinds">{{t}}</option></select>
<div class="pubList"><button v-for="r in match" :key="r.id" :aria-pressed="current?.id===r.id" @click="picked=r.id">
<b>{{r.type}}</b><small>{{r.date||'日期未明'}}</small><span>{{r.filename}}</span>
</button></div>
</aside>
<article v-if="current" :key="current.id" class="publicationBody">
<div class="row"><Icon name="checkList"/><h2>{{current.type}}</h2><small>版本 V{{current.version}}</small><span class="grow"/>{{current.stage}}　{{current.date}}</div>
<p>{{current.filename}}</p>
<div class="data legend"><span>字段</span><span>发布值</span><span>原始位置</span></div>
<div class="data" v-for="(f,i) in records" :key="i"><span>{{f.key.split('::').pop()}}</span><span>{{f.value||'—'}} {{f.unit}}</span><small>{{f.source||'—'}}</small></div>
<p v-if="!records.length">未提取其他字段</p>
</article>
<p v-else>{{busy?'读取中…':error||(!rows.length?'暂无已发布结果':'没有匹配的发布记录')}}</p>
</div>
</template>
<style scoped>
.publication{display:grid;grid-template-columns:292px minmax(0,1fr);gap:24px;padding:18px 22px 24px}
aside{border-right:1px solid var(--line);padding-right:16px}
input,select{display:block;width:100%;margin-top:8px}
.pubList{margin-top:12px;max-height:56vh;overflow:auto}
.pubList button{width:100%;display:grid;grid-template-columns:1fr auto;gap:5px;text-align:left;padding:12px;border-bottom:1px solid var(--line)}
.pubList span{grid-column:1/-1;overflow-wrap:anywhere;font:13px Consolas,monospace;color:var(--muted)}
.pubList button[aria-pressed=true]{background:var(--wash);box-shadow:inset 3px 0 var(--tea);color:var(--tea)}
h2{margin:0;font-size:20px}.publicationBody{overflow-wrap:anywhere;padding-top:6px}
.publicationBody .row svg{color:var(--tea)}p{color:var(--muted)}
.data{display:grid;grid-template-columns:24% minmax(0,1fr) 24%;gap:12px;padding:12px 14px;border-bottom:1px solid var(--line);white-space:pre-wrap;line-height:1.7}
.data.legend{color:var(--muted);background:#f2f6f7;font-size:13px}
@media(max-width:850px){.publication{display:block;padding:12px}aside{border:none;padding:0}.pubList{max-height:185px;margin-bottom:15px}.data{padding:10px 3px}}
</style>
