<script setup lang="ts">
import {computed,ref,useId} from 'vue'
import type {Level,RelationOverviewData,RelationStat} from './types'
const props=defineProps<{data:RelationOverviewData}>()
const emit=defineEmits<{select:[row:RelationStat|null];scope:[level:Level|'all']}>()
const scope=ref<Level|'all'>('all'),hover=ref(''),selected=ref('')
const uid=useId().replace(/[^a-zA-Z0-9_-]/g,'')
const colors={file:'#0c9c9c',content:'#7961c7'}
const rows=computed(()=>props.data.rows.filter(r=>scope.value==='all'||r.level===scope.value))
const confirmed=computed(()=>rows.value.reduce((sum,r)=>sum+r.confirmed,0))
const pending=computed(()=>rows.value.reduce((sum,r)=>sum+r.pending,0))
const max=computed(()=>Math.max(1,...props.data.rows.map(r=>r.confirmed+r.pending)))
const sums=computed(()=>['file','content'].map(level=>{
 const items=props.data.rows.filter(r=>r.level===level)
 return {level:level as Level,confirmed:items.reduce((s,r)=>s+r.confirmed,0),pending:items.reduce((s,r)=>s+r.pending,0)}
}))
function arc(r:number,start:number,end:number){
 const point=(angle:number)=>[142+r*Math.cos(angle*Math.PI/180),146+r*Math.sin(angle*Math.PI/180)].join(' ')
 return 'M'+point(start)+' A'+r+' '+r+' 0 '+(end-start>180?1:0)+' 1 '+point(end)
}
function change(level:Level|'all'){
 scope.value=level;selected.value='';hover.value=''
 emit('scope',level);emit('select',null)
}
function pick(row:RelationStat){
 selected.value=selected.value===row.id?'':row.id
 emit('select',selected.value?row:null)
}
const active=computed(()=>hover.value||selected.value)
</script>
<template>
<section class="relation-overview" aria-label="关联治理统计">
 <header>
  <div class="title"><span class="brand"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 8V6a4 4 0 018 0v5a4 4 0 01-4 4m2 1v2a4 4 0 01-8 0v-5a4 4 0 014-4"/></svg></span><h2>关联概览</h2></div>
  <div class="units"><span>患者 <b>{{data.patients}}</b> 人</span><span>参与关联资料 <b>{{data.files}}</b> 份</span></div>
  <div class="filters" aria-label="关联层级">
   <button :aria-pressed="scope==='all'" @click="change('all')">全部</button>
   <button :aria-pressed="scope==='file'" @click="change('file')">资料级</button>
   <button :aria-pressed="scope==='content'" @click="change('content')">内容级</button>
  </div>
 </header>
 <div class="content">
  <div class="relation-orbit">
   <svg viewBox="0 0 284 292" aria-label="资料级与内容级关联分布">
    <defs>
     <radialGradient :id="uid+'-wash'"><stop stop-color="#f4fafb"/><stop offset="1" stop-color="white"/></radialGradient>
     <linearGradient :id="uid+'-file'" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#64d7c6"/><stop offset="1" stop-color="#078b94"/></linearGradient>
     <linearGradient :id="uid+'-content'" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#b6a8ee"/><stop offset="1" stop-color="#7961c7"/></linearGradient>
    </defs>
    <circle cx="142" cy="146" r="106" :fill="'url(#'+uid+'-wash)'"/>
    <circle cx="142" cy="146" r="125" class="ticks"/>
    <g v-for="(s,i) in sums" :key="s.level" :class="{muted:scope!=='all'&&scope!==s.level}" class="ring" role="button" tabindex="0"
     :aria-label="(i===0?'资料级':'内容级')+' '+s.confirmed+' 条已确认，'+s.pending+' 条待核对'" :aria-pressed="scope===s.level"
     @click="change(scope===s.level?'all':s.level)" @keydown.enter.prevent="change(scope===s.level?'all':s.level)" @keydown.space.prevent="change(scope===s.level?'all':s.level)">
     <title>{{i===0?'资料级':'内容级'}} · 已确认 {{s.confirmed}} · 待核对 {{s.pending}}</title>
     <path :d="arc(i===0?108:88,-80,250)" stroke="#eef2f6" stroke-width="12"/>
     <path v-if="s.confirmed" :d="arc(i===0?108:88,-80,-80+330*s.confirmed/Math.max(1,s.confirmed+s.pending))" :stroke="'url(#'+uid+'-'+s.level+')'" stroke-width="12"/>
     <path v-if="s.pending" :d="arc(i===0?108:88,-80+330*s.confirmed/Math.max(1,s.confirmed+s.pending)+3,250)" stroke="#dba55b" stroke-width="7" stroke-dasharray="2 7"/>
     <circle cx="163" :cy="i===0?40:60" r="4" fill="white" :stroke="colors[s.level]" stroke-width="2"/>
    </g>
    <circle cx="142" cy="146" r="63" fill="white" stroke="#edf2f7"/>
    <text x="142" y="137" class="major">{{confirmed}}</text>
    <text x="142" y="160" class="caption">已确认关联</text>
    <text x="142" y="184" class="denominator">{{confirmed+pending}} 条关系</text>
   </svg>
   <div class="scope-key"><span><i class="file"/>资料级</span><span><i class="content-dot"/>内容级</span></div>
  </div>
  <div class="relations">
   <div class="table-heading"><span>关联对象</span><span class="key"><i/>已确认<i class="dashed"/>待核对</span><span>已确认 / 待核对</span></div>
   <div class="relation-list">
   <button v-for="row in rows" :key="row.id" class="relation-row" :class="{active:active===row.id,selected:selected===row.id}"
    :aria-pressed="selected===row.id" :aria-label="row.from+'与'+row.to+'，已确认'+row.confirmed+'条，待核对'+row.pending+'条'"
    :style="{'--color':colors[row.level]}" @mouseenter="hover=row.id" @mouseleave="hover=''" @focus="hover=row.id" @blur="hover=''" @click="pick(row)">
    <span class="objects"><svg viewBox="0 0 24 24" aria-hidden="true"><template v-if="row.level==='file'"><path d="M6 3h8l4 4v14H6zM14 3v5h4M9 12h6M9 16h6"/></template><template v-else><circle cx="6" cy="12" r="3"/><circle cx="18" cy="6" r="3"/><circle cx="18" cy="18" r="3"/><path d="M9 11l6-4M9 13l6 4"/></template></svg><span>{{row.from}}<span class="join">—</span>{{row.to}}</span></span>
    <span class="band">
     <svg viewBox="0 0 360 42" preserveAspectRatio="none" aria-hidden="true">
      <path d="M0 21H360" class="baseline"/>
      <path :d="'M0 21H'+(360*row.confirmed/max)" class="ribbon-back"/>
      <path :d="'M0 21H'+(360*row.confirmed/max)" class="ribbon"/>
      <path v-if="row.confirmed" :d="'M0 21H'+(360*row.confirmed/max)" class="travel"/>
      <path v-if="row.pending" :d="'M'+(360*row.confirmed/max+4)+' 21H'+(360*(row.confirmed+row.pending)/max)" class="pending"/>
      <circle v-if="row.confirmed" :cx="360*row.confirmed/max" cy="21" r="5" fill="white" :stroke="colors[row.level]" stroke-width="2"/>
     </svg>
    </span>
    <span class="numbers"><b>{{row.confirmed}}</b><span>/</span><em>{{row.pending}}</em></span>
   </button>
   <div v-if="!rows.length" class="empty">暂无关联关系</div>
   </div>
   <footer><span>待核对 <b>{{pending}}</b> 条关系</span><span>当前范围 <b>{{rows.length}}</b> 类关系</span></footer>
  </div>
 </div>
</section>
</template>
<style scoped>
.relation-overview{container-type:inline-size;color:#273b53;border:1px solid #dfe7ee;border-radius:16px;background:white;font:14px/1.5 "Segoe UI","Microsoft YaHei",sans-serif;overflow:hidden}
header{display:flex;align-items:center;gap:24px;padding:18px 24px;border-bottom:1px solid #eef2f6}
.title{display:flex;align-items:center;gap:10px;flex:none}h2{font-size:18px;letter-spacing:.5px;margin:0}.brand{display:grid;place-items:center;width:34px;height:34px;background:#eaf6f4;color:#128e92;border-radius:10px}.brand svg{width:24px;height:24px;fill:none;stroke:currentColor;stroke-width:1.6;stroke-linecap:round}
.units{display:flex;gap:20px;font-size:13px;color:#718197}.units b{color:#293f56;font-size:17px;margin-inline:4px;font-weight:650}.units span+span{border-left:1px solid #e5ebf1;padding-left:20px}
.filters{display:flex;gap:3px;background:#f2f5f8;padding:3px;border-radius:7px;margin-left:auto}.filters button{font:inherit;font-size:13px;border:0;border-radius:5px;padding:5px 12px;background:transparent;color:#718197;cursor:pointer;white-space:nowrap}.filters button[aria-pressed=true]{background:white;color:#28435e;box-shadow:0 1px 3px #19385310;font-weight:650}
.content{display:grid;grid-template-columns:300px minmax(0,1fr);gap:24px;padding:6px 24px 20px}
.relation-orbit{position:relative;border-right:1px solid #eef2f6;padding:0 18px 0 0;align-self:center}.relation-orbit svg{display:block;width:100%;max-height:292px}.ticks{fill:none;stroke:#e4ebf0;stroke-width:2;stroke-dasharray:1 9}
.ring{cursor:pointer}.ring path{fill:none;stroke-linecap:round}.ring.muted{opacity:.2}.ring:hover path{filter:brightness(1.04)}.relation-orbit text{text-anchor:middle;fill:#283e56;pointer-events:none}.major{font-size:42px;font-weight:680;letter-spacing:-1px}.caption{font-size:12px;fill:#7a8ba0!important}.denominator{font-size:11px;fill:#8290a3!important}
.scope-key{display:flex;justify-content:center;gap:22px;margin-top:-6px;color:#64788e;font-size:12px}.scope-key span{display:flex;align-items:center;gap:6px}.scope-key i{width:7px;height:7px;border-radius:50%;background:#0c9c9c}.scope-key .content-dot{background:#7961c7}
.relations{min-width:0;padding-top:12px}.relation-list{max-height:260px;overflow:auto;scrollbar-width:thin;padding-right:5px}.table-heading{display:grid;grid-template-columns:200px 1fr 116px;align-items:center;gap:12px;font-size:12px;color:#91a0b2;margin-bottom:7px}.table-heading>span:last-child{text-align:right}.key{display:flex;align-items:center;gap:6px;justify-content:center;white-space:nowrap}.key i{height:3px;width:16px;background:#77c4bc;border-radius:3px}.key .dashed{margin-left:10px;background:transparent;border-top:2px dashed #dba55b}
.relation-row{width:100%;display:grid;grid-template-columns:200px minmax(0,1fr) 116px;align-items:center;gap:12px;padding:6px 0;background:white;border:0;border-radius:8px;font:inherit;text-align:left;color:inherit;cursor:pointer;min-height:45px}
.objects{display:flex;gap:10px;align-items:center;white-space:nowrap;font-size:13px}.objects>svg{width:28px;height:28px;padding:5px;background:color-mix(in srgb,var(--color) 7%,white);border-radius:8px;fill:none;stroke:var(--color);stroke-width:1.5;flex:none}.join{color:#9dafc0;padding-inline:9px}
.band{display:block;min-width:0}.band svg{width:100%;height:36px;display:block;overflow:visible}.baseline{stroke:#eef2f6;stroke-width:1;fill:none}.ribbon-back{stroke:var(--color);stroke-opacity:.09;stroke-width:15;fill:none;stroke-linecap:round}.ribbon{stroke:var(--color);stroke-opacity:.5;stroke-width:7;fill:none;stroke-linecap:round}.pending{stroke:#dba55b;stroke-width:5;stroke-dasharray:2 7;stroke-linecap:round;fill:none}.travel{stroke:white;stroke-opacity:.65;stroke-width:2;stroke-dasharray:1 44;fill:none;animation:travel 7s linear infinite}
.numbers{display:flex;justify-content:flex-end;gap:12px;align-items:baseline;font-variant-numeric:tabular-nums}.numbers b{font-size:21px;font-weight:650;color:var(--color);min-width:30px;text-align:right}.numbers>span{color:#c4ccd6}.numbers em{font-size:15px;font-style:normal;color:#b68a52;width:23px;text-align:right}
.relation-row.active{background:#f8fafc}.relation-row.selected .objects{font-weight:700}.relation-row.selected .ribbon{stroke-opacity:.95}.relation-row.selected .numbers b{text-decoration:underline;text-underline-offset:5px}
footer{display:flex;justify-content:space-between;gap:16px;border-top:1px solid #eef2f6;margin-top:9px;padding:11px 0 0;color:#8a98aa;font-size:12px}footer b{color:#4a6279;font-size:14px;margin-inline:3px;font-weight:650}.empty{padding:60px 0;color:#8494a5;text-align:center}
button:focus-visible{outline:2px solid #8cacf0;outline-offset:3px}
.ring:focus{outline:none}.ring:focus-visible path{filter:drop-shadow(0 0 3px #8cacf0)}
@keyframes travel{to{stroke-dashoffset:-180}}
@media(prefers-reduced-motion:reduce){.travel{animation:none}}
@media(max-width:1190px){header{gap:18px;padding-inline:20px}.units{gap:12px}.units span+span{padding-left:12px}.content{grid-template-columns:265px minmax(0,1fr);gap:18px;padding-inline:20px}.table-heading,.relation-row{grid-template-columns:174px minmax(0,1fr) 102px;gap:8px}.objects{gap:7px}.join{padding-inline:6px}}
@container(max-width:950px){
 header{gap:12px;padding:14px 16px}.title{gap:8px}h2{font-size:16px}.brand{width:30px;height:30px}.units{gap:12px;font-size:12px}.units b{font-size:15px}.units span+span{padding-left:12px}.filters button{padding:4px 9px;font-size:12px}
 .content{grid-template-columns:200px minmax(0,1fr);padding:6px 16px 16px;gap:16px}.relation-orbit{padding-right:12px}.table-heading,.relation-row{grid-template-columns:148px minmax(0,1fr) 80px;gap:8px}.table-heading{font-size:11px}.key{font-size:10px;gap:4px}.key .dashed{margin-left:4px}.numbers{gap:8px}.numbers b{font-size:18px;min-width:24px}.numbers em{font-size:13px;width:20px}.objects{gap:6px;font-size:12px}.objects>svg{width:24px;height:24px;padding:4px}.join{padding-inline:5px}.relation-row{min-height:43px}
}
</style>
