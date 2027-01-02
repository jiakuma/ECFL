<script setup lang="ts">
import NavLink from '../../frontend/dashboard/NavLink.vue'
import {computed,inject,onMounted,onBeforeUnmount,ref,shallowRef} from 'vue'
import {api,type Session} from '../../frontend/api'
import {StatusTiles,BoardTools,DashboardPanel as Panel,PeriodSwitch,MetricCard,TrendChart,RankChart,DonutChart,CoverageMatrix,SiteMap,AgePyramid,RatioList,PathSankey,DetailDrawer,ActivityList} from '../../frontend/dashboard'
import type {Item,Timeline,Matrix,Pyramid,Flow,Activity} from '../../frontend/dashboard'
import './overview.css'

interface Common {updated:string;total:number;metrics:{title:string;unit:string;value:number}[]}
interface Clinical extends Common {kinds:Item[];media:Item[];states:Item[];recent:Activity[];matrix:Matrix;trend:Timeline;undated:number}
interface Research extends Common {version:number;sexCount:number;pyramid:Pyramid;sites:[Item,Item,Item,Item];other:number;stages:Item[];quality:Item[];groups:(Item&{total:number})[];flow:Flow;projects:Item[]}
interface Detail {rows:{id:number|null;code:string;text:string}[];total:number}
const props=defineProps<{session:Session}>()
const patients=inject<{open:(id:number)=>void}>('overview.patient')
const tabs=['临床数据总览','专病科研总览']
const mode=ref(0),period=ref('全程'),page=ref(1),sex=ref(''),host=ref<HTMLElement>()
const busy=ref(false),error=ref(''),warning=ref(''),clinical=shallowRef<Clinical>(),research=shallowRef<Research>()
const active=computed(()=>mode.value?research.value:clinical.value)
const icons=[['H01','H05','G03','G08','K04'],['H01','G03','G04','K04','H03']]
const selected=ref(''),group=ref(''),offset=ref(1),detail=shallowRef<Detail>(),issue=ref('')
let request=0,drill=0
const query=()=>({board:mode.value?'research':'clinical',months:String(parseInt(period.value)||0),page:String(page.value),sex:sex.value})
const fetchBoard=(params:Record<string,string>)=>api('overview?'+new URLSearchParams(params),'GET',undefined,props.session.actor+':'+props.session.org)
function close(){drill++;selected.value='';detail.value=undefined;issue.value=''}
async function load(){
 const token=++request
 close();busy.value=true;error.value='';warning.value=''
 research.value=undefined;clinical.value=undefined
 try{
  const d=await fetchBoard(query())
  if(token!==request)return
  if(mode.value)research.value=d
  else if(page.value>1&&!d.matrix.rows.length){page.value=1;return void load()}
  else clinical.value=d
 }catch(e){if(token===request)error.value=(e as Error).message}
 finally{if(token===request)busy.value=false}
}
async function inspect(category:string,key:string,n=1){
 const token=++drill
 selected.value=key;group.value=category;offset.value=n;issue.value='';detail.value=undefined
 try{
  const rows=await fetchBoard({...query(),group:category,key,offset:String(n)})
  if(token===drill)detail.value=rows
 }catch(e){if(token===drill)issue.value=(e as Error).message}
}
async function openPatient(id:number){
 close()
 if(document.fullscreenElement===host.value)await document.exitFullscreen()
 patients?.open(id)
}
onMounted(load)
onBeforeUnmount(()=>{request++;drill++})
</script>
<template>
<section class="overview" ref="host">
 <header class="boardTop">
  <nav aria-label="数据总览"><button v-for="(t,i) in tabs" :key="t" :aria-pressed="mode===i" @click="mode=i;load()">{{t}}</button></nav>
  <BoardTools :target="host" :busy="busy" :updated="active?.updated" @refresh="load" @error="warning='无法进入全屏，请检查浏览器设置'">
   <select v-if="mode===1" v-model="sex" aria-label="患者性别" @change="load"><option value="">全部性别</option><option>男</option><option>女</option><option>未知</option></select>
  </BoardTools>
 </header>
 <div v-if="mode===0" class="scopeNote"><strong>{{session.orgs[session.org]}}</strong></div>
 <p v-if="warning" role="alert">{{warning}}</p>
 <Panel v-if="busy||error" title="数据总览" :loading="busy" :error="error" @retry="load"/>
 <div v-if="active" class="boardMetrics">
  <MetricCard v-for="(metric,i) in active.metrics" :key="metric.title" v-bind="metric" :icon="'/studio/'+icons[mode][i]+'.webp'" @select="inspect('metric',metric.title)"/>
 </div>
 <div class="boardGrid operations" v-if="clinical">
  <Panel class="span7" title="已发布文书趋势">
   <template #tools><PeriodSwitch :model-value="period" :options="['全程','6 个月','12 个月']" @update:model-value="v=>{period=v;load()}"/></template>
   <TrendChart label="各期文书数量"  :height="204" :data="clinical.trend" @select="e=>inspect('month',e.name)"/>
  </Panel>
  <Panel class="span5" title="临床文书构成">
   <DonutChart label="临床文书构成" :height="204" :data="clinical.kinds" @select="e=>inspect('kind',e.name)"/>
  </Panel>
  <Panel class="span7" title="患者资料覆盖">
   <template #tools><div class="pageBar"><button aria-label="上一组患者" :disabled="page===1" @click="page--;load()">‹</button>{{page}} / {{Math.max(1,Math.ceil(clinical.total/6))}}<button aria-label="下一组患者" :disabled="page*6>=clinical.total" @click="page++;load()">›</button></div></template>
   <CoverageMatrix label="按病例与文书类型统计" :height="217" :data="clinical.matrix" @select="e=>inspect('coverage',e.name)"/>
  </Panel>
  <Panel class="span5" title="我的资料处理状态">
   <StatusTiles :rows="clinical.states" @select="e=>inspect('status',e.name)"/>
  </Panel>
  <Panel class="span5" title="影像资源">
   <DonutChart :height="211" label="影像资源" :data="clinical.media" @select="e=>inspect('media',e.name)"/>
  </Panel>
  <Panel class="span7" title="最近提交">
   <ActivityList :rows="clinical.recent" @select="e=>inspect('status',e.status)"/>
  </Panel>
 </div>
 <div v-if="research" class="boardGrid science">
  <Panel class="span4" title="年龄与性别" :empty="!research.sexCount">
   <AgePyramid :height="210" label="按年龄与性别分组" :data="research.pyramid" @select="e=>inspect('age',e.series+' · '+e.name)"/>
  </Panel>
  <Panel class="span4" title="病理取材部位" :empty="!research.other&&!research.sites.some(s=>s.value)">
   <template #tools><button class="tiny" @click="inspect('site','其他部位')">其他部位 {{research.other}}</button></template>
   <SiteMap :segments="research.sites" :selected="group==='site'?selected:''" @select="e=>inspect('site',e.name)"/>
  </Panel>
  <Panel class="span4" title="临床 TNM 分期">
   <DonutChart :height="210" label="临床分期记录" :data="research.stages" @select="e=>inspect('stage',e.name)"/>
  </Panel>
  <Panel class="span7" title="诊疗文书路径">
   <PathSankey label="文书路径人数" :data="research.flow" :height="220" @select="e=>inspect('path',e.name)"/>
  </Panel>
  <Panel class="span5" title="专病字段覆盖率" :empty="!research.total">
   <RatioList :rows="research.groups" @select="e=>inspect('fields',e.name)"/>
  </Panel>
  <Panel class="span7" title="待核对字段">
   <RankChart label="待核对字段数量" :data="research.quality" :height="206" @select="e=>inspect('quality',e.name)"/>
  </Panel>
  <Panel class="span5" title="我的科研资产">
   <div class="assets"><button v-for="(r,i) in research.projects" :key="r.name" class="assetLine" @click="inspect('projects',r.name)"><img :src="'/studio/'+['G07','G09','K04'][i]+'.webp'" alt="">{{r.name}}<b>{{r.value}}</b></button></div>
  </Panel>
 </div>
 <DetailDrawer :open="!!selected" :title="selected" @close="close">
  <div class="db-state" v-if="issue">{{issue}}<button @click="inspect(group,selected,offset)">重试</button></div>
  <div class="db-state" v-else-if="!detail">加载中…</div>
  <template v-else>
   <div class="detailHead"><span>当前匹配 {{detail.total}} 条</span><div v-if="detail.total>20||offset>1" class="pageBar">
   <button :disabled="offset===1" @click="inspect(group,selected,offset-1)">上一页</button>{{offset}}<button :disabled="offset*20>=detail.total" @click="inspect(group,selected,offset+1)">下一页</button></div></div>
   <div class="detailLine" v-for="(row,i) in detail.rows" :key="i"><div><strong>{{row.code}}</strong><small>{{row.text}}</small></div><NavLink v-if="row.id" @click="openPatient(row.id)">查看患者</NavLink></div>
   <p v-if="!detail.rows.length">暂无记录</p>
  </template>
 </DetailDrawer>
</section>
</template>

