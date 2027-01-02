<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import RelationOverview from '../../../frontend/dashboard/statistics/RelationOverview.vue'
import NavLink from '../../../frontend/dashboard/NavLink.vue'
import {sample} from './sample'
import type {RelationStat} from '../../../frontend/dashboard/statistics/types'
const selected=ref<RelationStat|null>(null),mode=ref('normal')
const page=ref(0)
watch(selected,()=>page.value=0)
const data=computed(()=>mode.value==='empty'?{patients:0,files:0,rows:[]}:sample)
const labels:Record<string,[string,string]>={
 'report-image':['内镜报告.pdf','内镜图片.png'],
 'report-report':['内镜报告.pdf','病理报告.pdf'],
 'image-lesion':['内镜图片.png','病灶 A'],
 'lesion-specimen':['病灶 A','标本瓶 1'],
 'specimen-result':['标本瓶 1','病理诊断段落']
}
const records=computed(()=>{
 const row=selected.value
 if(!row)return []
 return Array.from({length:row.confirmed+row.pending},(_,i)=>({
  id:row.id+'-'+i,patient:'P-001-'+String(i%48+1).padStart(8,'0'),
  from:labels[row.id][0]+' · '+String(i+1).padStart(3,'0'),
  to:labels[row.id][1]+' · '+String(i+1).padStart(3,'0'),
  state:i<row.confirmed?'已确认':'待核对'
 }))
})
</script>
<template>
<main>
 <div class="page-heading"><h1>关联治理</h1><span>组件样稿 · 仿真数据</span><select v-model="mode" aria-label="预览数据" @change="selected=null"><option value="normal">导入批次 · 2027-01-02</option><option value="empty">空批次</option></select></div>
 <RelationOverview :key="mode" :data="data" @select="selected=$event"/>
 <section v-if="selected" class="detail" aria-label="关系明细">
  <header><h2>{{selected.from}} — {{selected.to}}</h2><span>{{selected.confirmed}} 条已确认 · {{selected.pending}} 条待核对</span><NavLink @click="selected=null">收起明细</NavLink></header>
  <table><thead><tr><th>系统编号</th><th>关联来源</th><th>关联对象</th><th>核对结果</th></tr></thead>
  <tbody><tr v-for="r in records.slice(page*6,(page+1)*6)" :key="r.id"><td>{{r.patient}}</td><td>{{r.from}}</td><td>{{r.to}}</td><td><span :class="{pending:r.state==='待核对'}">{{r.state}}</span></td></tr></tbody></table>
  <footer><span>{{page*6+1}}–{{Math.min((page+1)*6,records.length)}} / {{records.length}} 条</span><button :disabled="page===0" @click="page--">上一页</button><button :disabled="(page+1)*6>=records.length" @click="page++">下一页</button></footer>
 </section>
</main>
</template>
<style>
*{box-sizing:border-box}body{margin:0;background:#f2f5f8;color:#273b53;font:14px/1.5 "Segoe UI","Microsoft YaHei",sans-serif}
main{max-width:1440px;padding:30px 36px;margin:auto}.page-heading{display:flex;align-items:center;gap:14px;margin-bottom:18px}h1{font-size:24px;margin:0}.page-heading>span{font-size:12px;color:#8797a9;border:1px solid #d9e3ec;border-radius:5px;padding:3px 8px}
select{margin-left:auto;padding:7px 12px;font:inherit;color:#4a6279;background:white;border:1px solid #dce5ee;border-radius:6px}
.detail{margin-top:12px;background:white;border:1px solid #dfe7ee;border-radius:12px;padding:18px 24px}.detail header{display:flex;align-items:center;gap:18px}.detail h2{font-size:16px;margin:0}.detail header span{font-size:12px;color:#8797a9}.detail .ecfl-nav-link{margin-left:auto}
table{border-collapse:collapse;width:100%;margin-top:12px;font-size:13px;text-align:left}th{color:#8a9aab;font-weight:500;background:#f8fafc}td,th{padding:11px 12px;border-bottom:1px solid #eef2f6}td:last-child{color:#098c8c}td .pending{color:#b68a52}.detail footer{display:flex;align-items:center;gap:8px;margin-top:14px;color:#8a9aab;font-size:12px}.detail footer span{margin-right:auto}.detail footer button{padding:4px 10px;border:1px solid #dce5ee;background:white;border-radius:4px;font:inherit;color:#4a6279;cursor:pointer}.detail footer button:disabled{opacity:.4;cursor:default}
</style>
