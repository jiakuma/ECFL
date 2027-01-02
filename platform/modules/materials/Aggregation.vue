<script setup lang="ts">
import NavLink from '../../frontend/dashboard/NavLink.vue'
import {computed,inject,onMounted,onUnmounted,ref,watch} from 'vue'
import type {EChartsOption} from 'echarts'
import {api,type Session} from '../../frontend/api'
import Plot from '../../frontend/dashboard/Plot.vue'
import Batch from './Batch.vue'

type Entry={id:number;batch_no?:string;name:string;source:string;created:string;total:number;imported:number;published:number;excluded:number;completed:boolean;governance_status:string}
const props=defineProps<{session:Session}>()
const nav=inject<{open:(module:string,id?:number)=>void}>('intake.navigation')
const ctx=props.session.actor+':'+props.session.org
const batches=ref<Entry[]>([]),busy=ref(false),error=ref(''),query=ref(''),state=ref(''),page=ref(1),size=ref(10)
let alive=true
const time=(s:string)=>Date.parse(s.replace(' ','T')+'Z')
const date=(s:string)=>s?new Date(time(s)).toLocaleString('sv-SE',{hour12:false}):'—'
const done=computed(()=>batches.value.filter(b=>b.completed).length)
const statuses=['已完成','未完成']
const shown=computed(()=>batches.value.filter(b=>(!state.value||state.value===b.governance_status)&&[b.name,b.batch_no,b.source].some(s=>s?.toLowerCase().includes(query.value.trim().toLowerCase()))))
const pages=computed(()=>Math.max(1,Math.ceil(shown.value.length/size.value)))
watch([query,state,size],()=>page.value=1)
const recent=computed(()=>batches.value.filter(b=>b.created).slice().sort((a,b)=>time(b.created)-time(a.created)).slice(0,12).reverse())
const option=computed<EChartsOption|null>(()=>recent.value.length?{
 grid:{left:54,right:26,top:28,bottom:40},
 tooltip:{trigger:'axis',valueFormatter:v=>v+' 个文件'},
 xAxis:{type:'time',axisLine:{lineStyle:{color:'#dce5ef'}},axisTick:{show:false},axisLabel:{color:'#667b92',formatter:'{MM}-{dd}\n{HH}:{mm}',hideOverlap:true},splitLine:{show:false}},
 yAxis:{type:'value',name:'文件数',minInterval:1,axisLabel:{color:'#667b92'},splitLine:{lineStyle:{color:'#edf1f6'}}},
 series:[{type:'line',name:'导入文件数',symbol:'circle',symbolSize:8,lineStyle:{width:3,color:'#336bee'},itemStyle:{color:'#336bee',borderColor:'#fff',borderWidth:2},areaStyle:{color:'#336bee',opacity:.06},data:recent.value.map(b=>({name:b.name,value:[time(b.created),b.imported]}))}]
}:null)
async function load(){
 busy.value=true;error.value=''
 try{const data=await api('reviews/intake','GET',undefined,ctx);if(alive){batches.value=data.batches;page.value=Math.min(page.value,pages.value)}}
 catch(e){if(alive)error.value=(e as Error).message}
 finally{if(alive)busy.value=false}
}
onMounted(load)
onUnmounted(()=>alive=false)
</script>
<template>
<section class="aggregation">
 <header class="row studioHeading"><img class="pageArt" src="/studio/H05.webp" alt=""><h1>数据汇聚</h1><span class="grow"/>
 <button :disabled="busy" @click="load">刷新</button><Batch v-if="session.write" :ctx="ctx" import-only @refresh="load"/></header>
 <p v-if="error" role="alert">{{error}} <button @click="load">重试</button></p>
 <p v-if="busy" role="status">加载中…</p>
 <template v-if="!error">
 <section class="overview">
  <div class="trend"><div class="row"><h2>最近导入批次</h2><span class="grow"/><span class="range">最近 {{recent.length}} 个批次</span></div><Plot :option="option" label="最近导入批次的时间与文件数" :height="240"/></div>
  <div class="counts"><div class="metric"><span class="dot done"/><span>已完成治理</span><strong>{{done}}</strong><span>批次</span></div><div class="metric"><span class="dot pending"/><span>未完成治理</span><strong>{{batches.length-done}}</strong><span>批次</span></div></div>
 </section>
 <section class="batchList">
  <div class="row listTools"><h2>数据批次</h2><span class="grow"/><input v-model="query" type="search" placeholder="批次名称、编号或来源" aria-label="搜索数据批次"><select v-model="state" aria-label="批次治理状态"><option value="">全部状态</option><option v-for="s in statuses" :key="s">{{s}}</option></select></div>
  <table><colgroup><col style="width:27%"><col style="width:18%"><col style="width:15%"><col style="width:10%"><col style="width:14%"><col style="width:16%"></colgroup><thead><tr><th>批次名称</th><th>导入时间</th><th>数据来源</th><th>文件数</th><th>治理状态</th><th>操作</th></tr></thead>
  <tbody><tr v-for="b in shown.slice((page-1)*size,page*size)" :key="b.id"><td>{{b.name}}</td><td>{{date(b.created)}}</td><td>{{b.source||'本地导入'}}</td><td>{{b.imported}}</td><td><span class="batchState" :class="{finished:b.completed}">{{b.governance_status}}</span></td><td><NavLink v-if="nav" @click="nav.open('governance',b.id)">查看治理进展</NavLink></td></tr></tbody></table>
  <p v-if="!shown.length&&!busy" class="empty">{{batches.length?'暂无符合条件的批次':'暂无批次'}}</p>
  <footer v-if="shown.length" class="row pagination"><span>共 {{shown.length}} 个批次</span><span class="grow"/><select v-model.number="size" aria-label="批次每页条数"><option v-for="n in [10,20,30]" :value="n">{{n}} 条 / 页</option></select><button :disabled="page<=1" @click="page--">上一页</button><span>{{page}} / {{pages}}</span><button :disabled="page>=pages" @click="page++">下一页</button></footer>
 </section>
 </template>
</section>
</template>
<style scoped>
.aggregation{min-width:0}.aggregation h2{font-size:17px;margin:0;color:var(--ink)}
.overview{display:grid;grid-template-columns:minmax(0,1fr) 250px;gap:14px;margin:16px 0}
.trend,.counts,.batchList{background:white;border:1px solid var(--line);border-radius:12px}
.trend{min-width:0;padding:16px 18px 0}.range{font-size:14px;color:var(--muted)}
.counts{display:flex;flex-direction:column;padding:10px 22px}
.metric{flex:1;display:grid;grid-template-columns:10px 1fr;gap:10px;align-content:center;align-items:center}
.metric+.metric{border-top:1px solid var(--line)}.metric strong{grid-column:2;font-size:36px;line-height:1.15;color:var(--ink);font-weight:650;font-variant-numeric:tabular-nums}.metric>span:last-child{grid-column:2;color:var(--muted);font-size:14px}
.dot{width:8px;height:8px;border-radius:50%}.done{background:#169b85}.pending{background:#ecaa48}
.batchList{padding:16px 18px}.listTools{gap:10px;margin-bottom:14px}.listTools input{width:270px}
table{width:100%;border-collapse:collapse;table-layout:fixed;font-size:14px}th,td{text-align:left;padding:14px 12px;border-bottom:1px solid var(--line);overflow-wrap:anywhere}th{background:#f4f7fc;color:#536b86;font-weight:600}td:first-child{font-weight:500}tbody tr:hover{background:#f8fafc}td button{white-space:nowrap;padding:7px 0;color:#285edb;background:transparent}
.batchState{color:#8b672a}.batchState.finished{color:#138779}.pagination{margin-top:14px;gap:12px;color:var(--muted);font-size:14px}.empty{text-align:center;padding:30px;color:var(--muted)}
@media(max-width:1250px){.overview{grid-template-columns:minmax(0,1fr) 210px}.counts{padding-inline:16px}th,td{padding-inline:8px}.listTools input{width:240px}}
</style>
