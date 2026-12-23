import {defineComponent,h,type PropType} from 'vue'
import type {Survival} from './charts'
export const MetricCard=defineComponent({
 name:'MetricCard',props:{title:{type:String,required:true},unit:String,value:[String,Number],change:Number,icon:String,history:Array as PropType<number[]>},
 emits:['select'],
 setup(p,{emit}){return ()=>{
  const values=p.history||[],low=Math.min(...values),span=Math.max(...values)-low
  return h('button',{class:'db-metric',type:'button',disabled:p.value==null,onClick:()=>emit('select',p.title)},[
   p.icon?h('img',{src:p.icon,alt:''}):null,h('span',p.title),h('strong',[p.value?.toLocaleString()??'—',h('small',p.unit)]),
   h('div',{class:'db-change'},[p.change!=null&&p.value!=null?'较上期 '+(p.change>0?'+':'')+p.change+'%':'',
   values.length>1&&p.value!=null?h('svg',{viewBox:'0 0 84 24','aria-hidden':true},[h('polyline',{points:values.map((v,i)=>[i*82/(values.length-1)+1,span?21-(v-low)/span*18:12].join(',')).join(' '),stroke:'currentColor','stroke-width':2.4,fill:'none'})]):null])])
 }}
})
export const DashboardPanel=defineComponent({
 name:'DashboardPanel',props:{title:{type:String,required:true},note:String,loading:Boolean,error:String,empty:Boolean},emits:['retry'],
 setup(p,{slots,emit}){return ()=>h('section',{class:'db-panel','aria-busy':p.loading},[
 h('header',[h('h3',p.title),slots.tools?.()]),
 p.loading||p.error||p.empty?h('div',{class:'db-state',role:p.error?'alert':'status'},p.error?[p.error,h('button',{type:'button',onClick:()=>emit('retry')},'重试')]:p.loading?'加载中…':'暂无数据'):slots.default?.(),
 p.note?h('footer',p.note):null])}
})
export const PeriodSwitch=defineComponent({
 name:'PeriodSwitch',props:{modelValue:{type:String,required:true},options:{type:Array as PropType<string[]>,required:true}},emits:['update:modelValue'],
 setup(p,{emit}){return ()=>h('div',{class:'db-period',role:'group','aria-label':'时间范围'},p.options.map(o=>h('button',{type:'button','aria-pressed':o===p.modelValue,onClick:()=>emit('update:modelValue',o)},o)))}
})
export const RiskTable=defineComponent({
 name:'RiskTable',props:{data:{type:Object as PropType<Survival>,required:true}},
 setup(p){return ()=>h('table',{class:'db-table'},[
 h('thead',h('tr',[h('th','风险集人数'),...p.data.months.map(m=>h('th',m+' 月'))])),
 h('tbody',p.data.curves.map((c,i)=>h('tr',[h('th',c.name),...p.data.months.map((_,j)=>h('td',p.data.atRisk[i]?.[j]??'—'))])))])}
})
export interface Activity {id:string;name:string;time:string;status:string;tone:'ok'|'warn'|'error'|'idle'}
export const ActivityList=defineComponent({
 name:'ActivityList',props:{rows:{type:Array as PropType<Activity[]>,required:true}},emits:['select'],
 setup(p,{emit}){return ()=>p.rows.length?h('div',{class:'db-list'},p.rows.map(r=>h('button',{type:'button',key:r.id,onClick:()=>emit('select',r)},[h('time',r.time),h('span',r.name),h('b',{'data-tone':r.tone},r.status)]))):h('div',{class:'db-state'},'暂无记录')}
})

