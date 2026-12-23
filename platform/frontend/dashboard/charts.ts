import {defineComponent,h,type PropType} from 'vue'
import type {EChartsOption} from 'echarts'
import Plot from './Plot.vue'

export interface Item { name:string; value:number }
export interface Series { name:string; values:(number|null)[]; type?:'bar'|'line' }
export interface Timeline { labels:string[]; series:Series[]; unit?:string }
export interface Matrix { columns:string[]; rows:string[]; cells:[number,number,number][]; levels:string[] }
export interface Flow { links:{source:string;target:string;value:number}[] }
export interface Pyramid { labels:string[]; left:ItemSide; right:ItemSide }
interface ItemSide { name:string; values:number[] }
export interface Survival { curves:{name:string;points:[number,number][]}[]; months:number[]; atRisk:number[][] }
export interface Pick { name:string; series:string; value:number|string; index:number; coordinates?:number[] }
const colors=['#336bee','#11ac98','#f8a24e','#8b74e6','#51b6ed','#e67183','#8193b0']
const legend={top:0,left:0,itemGap:16,itemWidth:12,itemHeight:9,textStyle:{color:'#49607c',fontSize:12}}
const grid={top:48,left:10,right:18,bottom:5,containLabel:true}
const axis={axisLine:{show:false},axisTick:{show:false},axisLabel:{color:'#667d99',fontSize:12,hideOverlap:true},splitLine:{lineStyle:{color:'#eaf0f7',type:'dashed' as const}}}
const cat=(data:string[])=>({...axis,type:'category' as const,data,splitLine:{show:false}})
const val={...axis,type:'value' as const}
const tooltip={trigger:'axis' as const,axisPointer:{type:'shadow' as const}}
type Options=EChartsOption
function plot<T>(name:string,make:(d:T)=>Options,blank:(d:T)=>boolean){
 return defineComponent({
  name,props:{data:{type:[Object,Array] as PropType<T>,required:true},height:{type:Number,default:246},label:{type:String,required:true}},
  emits:{select:(_p:Pick)=>true},
  setup(props,{emit}){return ()=>{
   const d=props.data as T
   return h(Plot,{label:props.label,height:props.height,option:!d||blank(d)?null:make(d),onSelect:(p:Pick)=>emit('select',p)})
  }}
 })
}
function trend(d:Timeline,stacked:boolean):Options{
 return {legend,grid,tooltip,xAxis:cat(d.labels),yAxis:{...val,name:d.unit||'',nameGap:12},
 series:d.series.map((s,i)=>stacked||s.type==='bar'?{
 name:s.name,type:'bar',stack:stacked?'group':undefined,data:s.values,barMaxWidth:28,
 itemStyle:{borderRadius:stacked?0:[5,5,0,0],color:colors[i%colors.length],opacity:.86}
 }:{name:s.name,type:'line',smooth:false,connectNulls:false,data:s.values,showSymbol:true,symbol:'circle',symbolSize:7,lineStyle:{width:3},areaStyle:d.series.length===1?{opacity:.09}:undefined})}
}
const noPoints=(d:Timeline)=>!d.series.some(s=>s.values.some(v=>v!=null))
export const TrendChart=plot<Timeline>('TrendChart',d=>trend(d,false),noPoints)
export const StackedChart=plot<Timeline>('StackedChart',d=>trend(d,true),noPoints)
export const RankChart=plot<Item[]>('RankChart',d=>({
 grid:{...grid,right:50,top:4},xAxis:{...val,show:false},yAxis:{...cat(d.map(x=>x.name)),inverse:true},
 series:[{name:'数量',type:'bar',barWidth:13,showBackground:true,backgroundStyle:{color:'#f1f5fb',borderRadius:7},
 itemStyle:{borderRadius:7},label:{show:true,position:'right',color:'#294561'},data:d.map((x,i)=>({...x,itemStyle:{color:colors[i%colors.length]}}))}]
}),d=>!d.length)
export const DonutChart=plot<Item[]>('DonutChart',d=>({
 legend:{...legend,type:'scroll',orient:'vertical',top:'middle',left:'56%',pageIconSize:10,formatter:n=>n+'   '+d.find(r=>r.name===n)?.value},
 title:{text:d.reduce((s,r)=>s+r.value,0).toLocaleString(),subtext:'合计',left:'28%',top:'middle',textVerticalAlign:'top',itemGap:4,padding:0,textAlign:'center',textStyle:{fontSize:22,color:'#1f365b'}},
 series:[{name:'构成',type:'pie',width:'56%',left:0,radius:['56%','84%'],center:['50%','50%'],label:{show:false},stillShowZeroSum:false,itemStyle:{borderColor:'#fff',borderWidth:3,borderRadius:5},data:d}]
}),d=>!d.length)
export const FunnelChart=plot<Item[]>('FunnelChart',d=>({
 series:[{name:'处理环节',type:'funnel',sort:'none',minSize:'35%',top:6,left:'5%',right:'5%',bottom:6,gap:4,
 label:{show:true,position:'inside',formatter:'{b}   {c}',fontWeight:600,color:'white'},
 data:d.map((v,i)=>({...v,itemStyle:{color:['#3067dc','#377abf','#147e96','#0e877b','#6359b6'][i%5]}}))}]
}),d=>!d.length)
export const CoverageMatrix=plot<Matrix>('CoverageMatrix',d=>({
 grid:{...grid,top:45,bottom:8},xAxis:cat(d.columns),yAxis:{...cat(d.rows),inverse:true},
 visualMap:{type:'piecewise',orient:'horizontal',top:0,left:0,itemWidth:13,itemHeight:10,selectedMode:false,
 pieces:d.levels.map((label,i)=>({value:i,label,color:['#e7edf6','#9bc9ff','#427be8','#12b59b','#f4ad59'][i%5]}))},
 series:[{type:'heatmap',name:'资料覆盖',itemStyle:{borderColor:'#fff',borderWidth:4,borderRadius:5},
 data:d.cells.map(([x,y,v])=>({name:d.rows[y]+' · '+d.columns[x],value:[x,y,v],level:d.levels[v]})),
 tooltip:{formatter:p=>{const t=Array.isArray(p)?p[0]:p;return t.name+'  '+d.levels[(t.value as number[])[2]]}}}]
}),d=>!d.cells.length)
export const PathSankey=plot<Flow>('PathSankey',d=>({
 series:[{type:'sankey',animation:false,left:8,right:8,top:16,bottom:16,nodeGap:22,nodeWidth:13,draggable:false,
 emphasis:{focus:'adjacency'},lineStyle:{color:'gradient',opacity:.29,curveness:.5},
 data:[...new Set(d.links.flatMap(x=>[x.source,x.target]))].map(name=>({name,label:{position:d.links.some(x=>x.source===name)?'right':'left',color:'#193757',fontWeight:600}})),links:d.links}]
}),d=>!d.links.length)
export const AgePyramid=plot<Pyramid>('AgePyramid',d=>{
 const end=Math.max(...d.left.values,...d.right.values,1)
 return {legend,grid,xAxis:{...val,minInterval:1,min:-end,max:end,axisLabel:{formatter:(v:number)=>String(Math.abs(Number(v)))}},yAxis:cat(d.labels),
 series:[d.left,d.right].map((s,i)=>({name:s.name,type:'bar',stack:'age',barMaxWidth:19,
 data:s.values.map((v,k)=>({value:i?v:-v,name:d.labels[k],actual:v})),tooltip:{valueFormatter:v=>String(Math.abs(Number(v)))}}))}
},d=>!d.labels.length)
export const SurvivalChart=plot<Survival>('SurvivalChart',d=>({
 legend,grid,xAxis:{...val,min:0,name:'月',nameGap:4},yAxis:{...val,min:0,max:1,axisLabel:{formatter:(v:number)=>Math.round(Number(v)*100)+'%'}},
 series:d.curves.map(s=>({name:s.name,type:'line',tooltip:{formatter:p=>{const t=Array.isArray(p)?p[0]:p;return t.seriesName+' · '+t.name+'  '+(t.data as {actual:string}).actual}},step:'end',showSymbol:true,symbolSize:7,lineStyle:{width:2.5},data:s.points.map(([m,v])=>({name:m+' 个月',value:[m,v],actual:(v*100).toFixed(1)+'%'}))}))
}),d=>!d.curves.some(c=>c.points.length))


