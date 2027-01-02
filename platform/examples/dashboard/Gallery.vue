<script setup lang="ts">
import {ref,computed,shallowRef,type Component} from 'vue'
import DoodleGallery from './DoodleGallery.vue'
import RelationOverview from '../../frontend/dashboard/statistics/RelationOverview.vue'
import {sample as relationStatistics} from './statistics/sample'
import RoseChart from '../../frontend/dashboard/RoseChart.vue'
import {roseExample} from './roseData'
import {NavLink,IdentityFlow,FileDrawer,FileCabinet,EvidenceTrail,ModalityMatrix,EventTimeline,StatusTiles,RatioList,MetricCard,BoardTools,DashboardPanel,ActivityList,DetailDrawer,SiteMap,PeriodSwitch,RiskTable,
 TrendChart,StackedChart,AgePyramid,CoverageMatrix,DonutChart,RankChart,FunnelChart,PathSankey,SurvivalChart} from '../../frontend/dashboard'
import type {Timeline,Survival,Item,Activity,Pick as ChartPick} from '../../frontend/dashboard'
import folder from '../../public/studio/H01.webp?inline'
import report from '../../public/studio/G03.webp?inline'
import stack from '../../public/studio/K04.webp?inline'
import search from '../../public/studio/H03.webp?inline'
const choice=ref('2')
const roseSelected=ref('')
const demoColumns=['内镜检查','CT 检查','病理报告']
const demoRows=[
 {id:1,name:'病例 01',code:'S-001',cells:[{label:'2 次',detail:'4 帧'},{label:'1 次',detail:'12 张切片'},{label:'1'}]},
 {id:2,name:'病例 02',code:'S-002',cells:[{label:'1 次',detail:'仅报告',alert:true},{label:''},{label:'2'}]}
]
const demoEvents=[
 {id:'2',title:'CT 检查',date:'2026-04-09',subtitle:'治疗 · 12 张切片',alert:false},
 {id:'1',title:'内镜检查',date:'2026-03-02',subtitle:'诊断 · 待核对',alert:true}
]
const sections=['全部组件','临床数据','专病科研','运行监测','基础交互','档案查阅','手绘动效']
const stages=['早筛','诊断','治疗','随访']
const categories=['门诊','检验','内镜','CT','病理','住院']
const exampleFiles=[[5,2,1,0,0,0],[3,3,2,2,2,0],[2,10,1,0,4,5],[4,3,2,1,1,0]].flatMap((row,r)=>row.flatMap((n,c)=>
 Array.from({length:n},(_,i)=>({
 id:[r,c,i].join('-'),stage:stages[r],category:categories[c],title:categories[c]+['记录','报告','检查','检查报告','报告','记录'][c]+' · '+(i+1),
 stamp:'2026-0'+(r+1)+'-'+String(i*2+1).padStart(2,'0')+'T09:30',
 summary:stages[r]+'阶段第 '+(i+1)+' 份'+categories[c]+'资料，仅供组件交互演示。'
 }))))
const separate=exampleFiles.filter(f=>f.stage==='治疗'&&f.category==='病理')

const tab=ref(0),period=ref('近 7 天'),state=ref('正常'),selected=ref(''),busy=ref(false),updated=ref(''),focus=shallowRef<{title:string;rows:[string,string][]}|null>(null)
const metrics=[
 {title:'入库患者',unit:'人',value:1286,change:6.1,icon:folder,history:[48,56,49,66,64,77,83]},
 {title:'已发布资料',unit:'份',value:8420,change:12.4,icon:report,history:[52,45,71,63,72,70,91]},
 {title:'资料覆盖率',unit:'%',value:91.6,change:2.3,icon:stack,history:[84,85,88,84,89,91,91.6]},
 {title:'待复核',unit:'份',value:36,change:-8.2,icon:search,history:[49,46,47,44,32,39,36]}
]
const activity:Activity[]=[
 {id:'E01',name:'影像索引同步',time:'10:46',status:'完成',tone:'ok'},
 {id:'E02',name:'病理报告解析',time:'10:38',status:'处理中',tone:'idle'},
 {id:'E03',name:'资料归属校验',time:'10:25',status:'待核对',tone:'warn'},
 {id:'E04',name:'样本导出任务',time:'10:04',status:'失败',tone:'error'},
 {id:'E05',name:'队列版本冻结',time:'09:56',status:'完成',tone:'ok'}]
const segmentData:[Item,Item,Item,Item]=[{name:'颈段',value:42},{name:'胸上段',value:96},{name:'胸中段',value:217},{name:'胸下段',value:138}]
const survival:Survival={months:[0,6,12,18,24],curves:[
 {name:'队列甲',points:[[0,1],[3,.96],[6,.92],[11,.84],[14,.8],[19,.72],[24,.68]]},
 {name:'队列乙',points:[[0,1],[2,.94],[6,.86],[9,.8],[12,.72],[19,.62],[24,.56]]}],
 atRisk:[[50,48,42,40,36],[50,47,40,36,31]]}
const trend=computed<Timeline>(()=>{
 const days=period.value==='近 7 天'?7:14
 return {labels:Array.from({length:days},(_,i)=>'12/'+(22-days+i)),series:[
 {name:'新增资料',type:'bar',values:[76,98,92,134,111,109,103,125,152,114,142,176,128,167].slice(-days)},
 {name:'完成复核',values:[66,75,98,120,94,99,97,112,121,102,134,143,121,140].slice(-days)}]}
})
const matrix={columns:['病理','内镜','CT','检验','手术','随访'],rows:['病例 01','病例 02','病例 03','病例 04','病例 05'],levels:['未采集','待处理','已完成','不适用']}
const coverage={...matrix,cells:[[2,2,2,2,2,1],[2,2,0,2,3,0],[2,2,2,2,2,2],[1,2,1,2,3,0],[2,1,2,2,2,1]].flatMap((row,y)=>row.map((v,x)=>[x,y,v]))}
const items=(names:string[],values:number[])=>names.map((name,i)=>({name,value:values[i]}))
const flow={links:[{source:'首次就诊',target:'内镜检查',value:210},{source:'首次就诊',target:'外院病理',value:50},{source:'内镜检查',target:'病理确诊',value:165},{source:'内镜检查',target:'继续评估',value:45},{source:'外院病理',target:'病理确诊',value:50},{source:'病理确诊',target:'手术治疗',value:120},{source:'病理确诊',target:'放化疗',value:65},{source:'病理确诊',target:'其他方案',value:30}]}
type Example={title:string;id:string;component:Component;data:unknown;group:number;wide?:boolean;note?:string}
const samples=computed<Example[]>(()=>[
 {title:'资料接收与复核',id:'TrendChart',component:TrendChart,data:trend.value,group:1,wide:true},
 {title:'医疗资料构成',id:'DonutChart',component:DonutChart,data:items(['检验','病理','内镜','影像','其他'],[3420,1940,1280,1050,730]),group:1},
 {title:'资料覆盖矩阵',id:'CoverageMatrix',component:CoverageMatrix,data:coverage,group:1,wide:true},
 {title:'资料处理漏斗',id:'FunnelChart',component:FunnelChart,data:items(['接收','解析','复核','发布'],[10500,9680,8710,8420]),group:1},
 {title:'诊疗路径',id:'PathSankey',component:PathSankey,data:flow,group:2,wide:true},
 {title:'食管病灶分布',id:'SiteMap',component:SiteMap,data:segmentData,group:2,note:'分段示意 · 仅供界面展示'},
 {title:'年龄与性别',id:'AgePyramid',component:AgePyramid,data:{labels:['< 40','40–49','50–59','60–69','70–79','≥ 80'],left:{name:'男',values:[12,36,94,186,125,48]},right:{name:'女',values:[9,18,38,81,55,29]}},group:2},
 {title:'生存曲线与风险集',id:'SurvivalChart',component:SurvivalChart,data:survival,group:2,wide:true,note:'外部预计算示例 · 横轴为月，风险集取各时点事件发生前人数'},
 {title:'各节点任务状态',id:'StackedChart',component:StackedChart,data:{labels:['节点 A','节点 B','节点 C','节点 D','节点 E'],series:[{name:'已完成',values:[52,37,64,51,40]},{name:'运行中',values:[8,5,4,8,3]},{name:'排队中',values:[3,7,5,1,4]}]},group:3},
 {title:'待处理问题',id:'RankChart',component:RankChart,data:items(['必填字段缺失','归属待核对','影像未关联','日期冲突','重复文件'],[42,32,19,11,5]),group:3},
 {title:'处理动态',id:'ActivityList',component:ActivityList,data:activity,group:3}
])
function show(title:string,fields:Record<string,unknown>){focus.value={title,rows:Object.entries(fields).map(([k,v])=>[k,String(v)])}}
function pick(s:Example,p:ChartPick|Activity){

 if('status' in p)return show(p.name,{'时间':p.time,'状态':p.status,'示例编号':p.id})
 show(s.title,{'项目':p.name,'系列':p.series||s.title,'示例值':p.value,'组件':s.id})
}
function refresh(){busy.value=true;setTimeout(()=>{updated.value=new Date().toLocaleTimeString('zh-CN');busy.value=false},400)}
function toggle(i:number){tab.value=i;window.scrollTo(0,0)}
</script>
<template>
<header class="mast"><b>ECFL</b><h1>数据大屏组件库</h1><span>独立示例数据 · 不接入业务库</span><small>Vue 3　 /　 ECharts 6</small></header>
<div class="tabs"><button v-for="(t,i) in sections" :key="t" :aria-pressed="tab===i" @click="toggle(i)">{{t}}</button><NavLink href="./患者资料关联.html" target="_blank" rel="noopener">患者资料关联</NavLink><span>34 个组件</span></div>
<main>
<div v-if="[0,4].includes(tab)" class="heading"><h2>核心指标</h2><BoardTools :busy="busy" :updated="updated" @refresh="refresh" @error="show('全屏不可用',{'提示':'请检查浏览器权限'})"/></div>
<div v-if="[0,4].includes(tab)" class="metrics"><MetricCard v-for="m in metrics" :key="m.title" v-bind="m" @select="show(m.title,{'示例值':m.value+m.unit,'较上期':m.change+'%','组件':'MetricCard'})"/></div>
<template v-for="n in [1,2,3]" :key="n">
<template v-if="!tab||tab===n">
<div class="heading"><h2>{{sections[n]}}</h2><small>{{['','点选数据查看详情','各图使用独立示例队列','模拟任务与节点状态'][n]}}</small></div>
<div class="cards">
<DashboardPanel v-for="s in samples.filter(e=>e.group===n)" :key="s.id" :class="{wide:s.wide}" :title="s.title" :note="s.note" :loading="busy">
<template #tools><PeriodSwitch v-if="s.id==='TrendChart'" v-model="period" :options="['近 7 天','近 14 天']"/><button class="code" @click="show(s.title,{'组件名称':s.id,'数据参数':JSON.stringify(s.data,null,2)})">{{s.id}}</button></template>
<SiteMap v-if="s.id==='SiteMap'" :segments="segmentData" :selected="selected" @select="e=>{selected=e.name;show(e.name,{'示例病例数':e.value})}"/>
<ActivityList v-else-if="s.id==='ActivityList'" :rows="activity" @select="e=>pick(s,e)"/>
<component v-else :is="s.component" :label="s.title" :data="s.data" :height="s.id==='AgePyramid'?374:246"  @select="(p:ChartPick)=>pick(s,p)"/>
<RiskTable v-if="s.id==='SurvivalChart'" :data="survival"/>
</DashboardPanel>
<DashboardPanel v-if="n===1" title="南丁格尔玫瑰图" class="wide">
<template #tools><NavLink href="./南丁格尔玫瑰图.html" target="_blank" rel="noopener">独立预览</NavLink></template>
<RoseChart :data="roseExample" v-model:selected="roseSelected"/>
</DashboardPanel>
<DashboardPanel v-if="n===1" title="关联治理统计" class="wide"><template #tools><NavLink href="./关联治理统计.html" target="_blank" rel="noopener">独立预览</NavLink></template><RelationOverview :data="relationStatistics"/></DashboardPanel>
<template v-if="n===2">
<DashboardPanel title="多模态覆盖矩阵" class="wide"><ModalityMatrix :columns="demoColumns" :rows="demoRows" @select="(id,i)=>show('资料明细',{'病例':id,'维度':demoColumns[i]||'全部'})"/></DashboardPanel>
<DashboardPanel title="诊疗事件时间线"><EvidenceTrail :steps="[{label:'图像',value:'F05'},{label:'病灶',value:'B'},{label:'标本',value:'S02'},{label:'病理',value:'待核对',missing:true}]"/><EventTimeline :entries="demoEvents" :active="choice" @select="choice=$event"/></DashboardPanel>
</template>
</div></template></template>
<template v-if="!tab||tab===4">
<div class="heading"><h2>基础交互</h2><PeriodSwitch :model-value="state" :options="['正常','加载','空数据','失败']" @update:model-value="v=>state=v"/></div>
<div class="cards"><DashboardPanel title="状态分类" note="StatusTiles"><StatusTiles :rows="items(['已发布','待复核','已退回','解析中'],[86,9,2,3])" @select="r=>show(r.name,{'示例数量':r.value})"/></DashboardPanel><DashboardPanel title="字段覆盖率" note="示例人数 / 分母"><RatioList :rows="[{name:'病理',value:86,total:100},{name:'随访',value:65,total:100},{name:'检验',value:92,total:100}]" @select="r=>show(r.name,{'覆盖人数':r.value,'总人数':r.total,'组件':'RatioList'})"/></DashboardPanel><DashboardPanel title="面板状态" :loading="state==='加载'" :empty="state==='空数据'" :error="state==='失败'?'加载失败':''" @retry="state='正常'">

<div class="db-state">内容已加载</div></DashboardPanel>
<DashboardPanel title="组件索引" class="wide"><div class="guide" v-for="(note,id) in {MetricCard:'指标与迷你趋势',BoardTools:'刷新和全屏',PeriodSwitch:'分段切换',DashboardPanel:'内容及请求状态',DetailDrawer:'下钻详情',RiskTable:'风险集人数'}" :key="id">{{id}}<span>{{note}}</span></div></DashboardPanel></div>
</template>
<template v-if="!tab||tab===5">
<div class="heading"><h2>身份关联</h2><nav class="archive-links"><a href="./院内身份归集.html" target="_blank" rel="noopener">独立预览 ↗</a><small>IdentityFlow</small></nav></div>
<IdentityFlow :counts="[103,44,145]" :patients="6" :received="292" style="max-width:1220px"/>
<div class="heading"><h2>患者档案柜</h2><nav class="archive-links"><a href="./文档阅览工作区/preview/index.html" target="_blank" rel="noopener">独立阅览工作区 ↗</a><a href="./档案柜与阅览区联动/preview/index.html" target="_blank" rel="noopener">档案柜与阅览区联动 ↗</a></nav></div>
<FileCabinet :stages="stages" :categories="categories" :files="exampleFiles" owner="仿真患者 01"/>
<div class="heading"><h2>独立文件抽屉</h2><small>FileDrawer</small></div>
<FileDrawer label="治疗 · 病理" owner="仿真患者 01" :tone="4" :files="separate"/>
</template>
<DoodleGallery v-if="!tab||tab===6"/>
</main>
<DetailDrawer :open="!!focus" :title="focus?.title||''" @close="focus=null"><div v-for="[k,v] in focus?.rows" :key="k" class="detail"><small>{{k}}</small><pre>{{v}}</pre></div></DetailDrawer>
</template>
<style>
*{box-sizing:border-box}body{margin:0;min-width:1024px;background:#f3f6fc;font:14px/1.5 "Segoe UI","Microsoft YaHei",sans-serif;color:#193452;font-variant-numeric:tabular-nums}
.mast,.tabs,.heading{display:flex;gap:18px;align-items:center}.mast,.tabs,main{padding-inline:max(3.5vw,(100vw - 1640px)/2)}
.mast{height:74px;color:white;background:linear-gradient(115deg,#13315e,#1e4f8b 70%,#117d89)}.mast b{font:bold 23px Arial;letter-spacing:2px;color:#a2efe6}.mast h1{font-size:19px}.mast span{font-size:12px;padding:3px 10px;background:#ffffff1c;border-radius:6px}.mast small,.tabs span{margin-left:auto}
.tabs{background:white;position:sticky;top:0;z-index:2;border-bottom:1px solid #dde5f0}.tabs button,.code{color:#526884;cursor:pointer;font:inherit;border:none;background:none}.tabs button{padding:16px 4px 13px;border-bottom:3px solid transparent}.tabs button[aria-pressed=true]{border-bottom-color:#2e64da;color:#2659cb;font-weight:bold}.tabs span,.heading small{color:#627795;font-size:13px}
main{padding-bottom:56px}.heading{margin:24px 0 14px;justify-content:space-between}.heading h2{font-size:18px;margin:0}
.metrics,.cards{display:grid;gap:16px;grid-template-columns:repeat(4,minmax(0,1fr))}.cards{grid-template-columns:repeat(3,minmax(0,1fr))}.wide{grid-column:span 2}
.metrics button:nth-child(2){background:linear-gradient(120deg,white,#e5fbf5)}.metrics button:nth-child(3){background:linear-gradient(120deg,white,#f1ebff)}.metrics button:nth-child(4){background:linear-gradient(120deg,white,#fff3df)}
.code{font:12px Consolas,monospace;padding:5px 7px;background:#f1f5fb;border-radius:5px}.code:hover{background:#dfedff;color:#215cb6}
.guide{display:flex;justify-content:space-between;padding:9px 0;border-bottom:1px solid #edf1f8;color:#486581;font-family:Consolas,"Microsoft YaHei",monospace}
.detail{padding-top:18px}.detail pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:15px;background:#f4f7fc;padding:12px;border-radius:8px}
@media(max-width:1240px){.metrics,.cards{gap:10px}.db-panel{padding:14px}.db-metric>img{width:44px;height:44px}.db-metric{padding:14px}.db-metric strong{font-size:25px}.db-panel h3{font-size:15px}.code{font-size:11px}}
.archive-links{display:flex;gap:12px}.archive-links a{color:#2366bd;background:#e8f2ff;padding:8px 14px;text-decoration:none;border-radius:8px;font-size:14px}
</style>
