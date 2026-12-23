<script setup lang="ts">
import {ref,onMounted,onBeforeUnmount,watch} from 'vue'
import {init,use,type ECharts} from 'echarts/core'
import {LineChart,BarChart,PieChart,HeatmapChart,FunnelChart,SankeyChart} from 'echarts/charts'
import {GridComponent,TooltipComponent,LegendComponent,TitleComponent,VisualMapComponent,AriaComponent} from 'echarts/components'
import {SVGRenderer} from 'echarts/renderers'
import type {EChartsOption} from 'echarts'
import type {Pick} from './charts'
use([LineChart,BarChart,PieChart,HeatmapChart,FunnelChart,SankeyChart,GridComponent,TooltipComponent,LegendComponent,TitleComponent,VisualMapComponent,AriaComponent,SVGRenderer])
const props=defineProps<{option:EChartsOption|null;label:string;height:number}>()
const emit=defineEmits<{select:[event:Pick]}>()
const host=ref<HTMLDivElement>()
let chart:ECharts|undefined,ro:ResizeObserver
function draw(){
 const el=host.value
 if(!props.option){chart?.clear();return}
 if(!el?.clientWidth)return
 if(!chart){
  chart=init(el,undefined,{renderer:'svg'})
  chart.on('click',p=>{
   if(p.componentType!=='series')return
   const d=p.data as {actual?:number|string;level?:string;source?:string;target?:string}|undefined
   const coords=Array.isArray(p.value)?p.value.map(Number):undefined
   const value=d?.level??d?.actual??coords?.at(-1)??p.value??'—'
   emit('select',{name:d?.source?d.source+' → '+d.target:p.name,series:p.seriesName||'',index:p.dataIndex,value:typeof value==='number'?value:String(value),coordinates:coords})
  })
 }
 chart.setOption({
  color:['#336bee','#11ac98','#f8a24e','#8b74e6','#51b6ed','#e67183','#8193b0'],
  animation:!matchMedia('(prefers-reduced-motion: reduce)').matches,
  animationDuration:matchMedia('(prefers-reduced-motion: reduce)').matches?0:350,
  textStyle:{fontFamily:'Segoe UI, Microsoft YaHei, sans-serif'},aria:{enabled:true},
  ...props.option,tooltip:{trigger:'item',renderMode:'richText',confine:true,...props.option.tooltip}
 },{notMerge:true})
}
onMounted(()=>{
 ro=new ResizeObserver(()=>{if(host.value?.clientWidth){if(chart)chart.resize();else draw()}})
 ro.observe(host.value!);draw()
})
watch(()=>props.option,draw,{deep:true,flush:'post'})
onBeforeUnmount(()=>{ro.disconnect();chart?.dispose()})
</script>
<template><div :style="{height:height+'px',position:'relative'}">
<div ref="host" :aria-label="label" role="img" style="width:100%;height:100%"></div>
<div v-if="!option" class="db-blank">暂无数据</div>
</div></template>
