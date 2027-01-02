<script setup lang="ts">
import {computed,ref} from 'vue'
import {roseColors,roseSector,type RoseItem} from './rose'
const props=withDefaults(defineProps<{data:RoseItem[];selected?:string;label?:string;unit?:string;totalLabel?:string}>(),
 {selected:'',label:'资料分类玫瑰图',unit:'项',totalLabel:'资料总数'})
const emit=defineEmits<{'update:selected':[id:string];select:[item:RoseItem|null]}>()
const hover=ref('')
const rows=computed(()=>props.data.map((r,i)=>({...r,value:Number.isFinite(r.value)?Math.max(0,r.value):0,color:r.color||roseColors[i%roseColors.length]})))
const total=computed(()=>rows.value.reduce((sum,r)=>sum+r.value,0))
const peak=computed(()=>Math.max(1,...rows.value.map(r=>r.value)))
const groups=computed(()=>[...new Set(rows.value.map(r=>r.group||''))].map(title=>({title,rows:rows.value.filter(r=>(r.group||'')===title)})))
const active=computed(()=>hover.value||props.selected)
function pick(r:RoseItem){
 const id=props.selected===r.id?'':r.id
 emit('update:selected',id)
 emit('select',id?r:null)
}
</script>
<template>
<figure class="db-rose-chart" :aria-label="label" :style="{'--groups':Math.max(1,groups.length)}">
 <svg class="rose" viewBox="0 0 220 220" role="img" :aria-label="label">
  <g v-for="(r,i) in rows" :key="r.id" :style="{'--tone':r.color}"
   :class="{lit:active===r.id,dimmed:active&&active!==r.id}" role="button" tabindex="0"
   :aria-label="r.name+' '+r.value+' '+unit" :aria-pressed="selected===r.id"
   @mouseenter="hover=r.id" @mouseleave="hover=''" @focus="hover=r.id" @blur="hover=''"
   @click="pick(r)" @keydown.enter.prevent="pick(r)" @keydown.space.prevent="pick(r)">
   <title>{{r.name}} {{r.value}} {{unit}}</title>
   <path class="track" :d="roseSector(i,rows.length,1)"/>
   <path v-if="r.value" class="petal" :d="roseSector(i,rows.length,r.value/peak)"/>
  </g>
  <circle cx="110" cy="110" r="32" fill="white" stroke="#e2ebf3"/>
  <text x="110" y="111" class="total">{{total}}</text>
  <text x="110" y="127" class="label">{{totalLabel}}</text>
 </svg>
 <div v-for="group in groups" :key="group.title" class="legend">
  <h3 v-if="group.title">{{group.title}}<span>{{group.rows.reduce((sum,r)=>sum+r.value,0)}} {{unit}}</span></h3>
  <button v-for="r in group.rows" :key="r.id" type="button" :aria-pressed="selected===r.id"
   :class="{lit:hover===r.id}" @mouseenter="hover=r.id" @mouseleave="hover=''"
   @focus="hover=r.id" @blur="hover=''" @click="pick(r)">
   <i :style="{background:r.color}"/><span class="name">{{r.name}}</span><b>{{r.value}}</b><small>{{(100*r.value/(total||1)).toFixed(1)}}%</small>
  </button>
 </div>
 <span v-if="!rows.length" class="empty">暂无数据</span>
</figure>
</template>
<style scoped>
.db-rose-chart{display:grid;grid-template-columns:minmax(150px,.8fr) repeat(var(--groups),minmax(0,1fr));gap:4%;align-items:center;margin:8px 0 0;color:#253e57;font:inherit;min-width:0}
.rose{width:100%;max-height:222px;overflow:visible}.rose g{cursor:pointer}.rose path{fill:var(--tone);stroke:none;transform-origin:110px 110px}.track{opacity:.085}.lit .track{opacity:.19}.lit .petal{transform:scale(1.035)}.dimmed .petal{opacity:.4}
.rose text{text-anchor:middle;pointer-events:none}.total{font-size:23px;font-weight:700;fill:#193853}.label{font-size:10px;font-weight:500;fill:#48627b}
.legend{align-self:start;min-width:0}.legend h3,.legend button{display:flex;align-items:center;width:100%;gap:8px;font-size:14px;padding:5px 9px;box-sizing:border-box}
.legend h3{margin:0 0 4px;font-weight:650}.legend h3 span,.legend b{margin-left:auto;white-space:nowrap}.legend h3 span{font-size:13px;color:#6d8397;font-weight:500}
.legend button{background:transparent;border:0;border-radius:4px;font-family:inherit;color:inherit;text-align:left;cursor:pointer;line-height:1.5}.legend small{text-align:right;width:49px;flex:none;font-size:12px;color:#6d8397}
.legend i{width:10px;height:10px;border-radius:3px;flex:none}.name{min-width:0;overflow-wrap:anywhere}.legend b{font-weight:650}
.legend button[aria-pressed=true]{color:#087f78;font-weight:650;text-decoration:underline;text-underline-offset:4px}.legend button:hover,.legend button.lit{background:#f6f9fb}.legend button:focus-visible,.rose g:focus-visible{outline:2px solid #8cacf0;outline-offset:3px}
.empty{color:#6d8397}
@media(max-width:1190px){.legend h3,.legend button{gap:5px;padding-inline:4px;font-size:13px}.legend small{width:42px}.db-rose-chart{gap:3%}}
</style>
