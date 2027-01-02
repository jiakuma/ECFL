<script setup lang="ts">
import {computed,ref} from 'vue'
import RoseChart from '../../frontend/dashboard/RoseChart.vue'
import NavLink from '../../frontend/dashboard/NavLink.vue'
import {roseExample} from './roseData'
const selected=ref(''),mode=ref('normal')
const data=computed(()=>mode.value==='empty'?[]:mode.value==='single'?[roseExample[0]]:roseExample.map(r=>({...r,value:mode.value==='zero'?0:r.value})))
</script>
<template>
<main>
<header><h1>南丁格尔玫瑰图</h1><span>仿真数据</span><NavLink href="./打开大屏组件库.html">返回组件库</NavLink></header>
<section>
<div class="tools"><h2>资料分类</h2><select v-model="mode" aria-label="示例数据" @change="selected=''"><option value="normal">分类资料</option><option value="zero">零值资料</option><option value="single">单一分类</option><option value="empty">无资料</option></select><button :disabled="!selected" @click="selected=''">全部分类</button></div>
<RoseChart :data="data" v-model:selected="selected"/>
</section>
<p role="status">{{selected?'当前分类 · '+selected:'全部分类'}}</p>
</main>
</template>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f6fa;color:#253e57;font:14px/1.5 "Segoe UI","Microsoft YaHei",sans-serif}main{max-width:1160px;margin:28px auto;padding:0 24px}header,.tools{display:flex;align-items:center;gap:14px}header{margin-bottom:18px}h1{font-size:23px;margin:0}header span{color:#6d8397;border:1px solid #dde7ef;border-radius:5px;padding:2px 8px;font-size:12px}header .ecfl-nav-link{margin-left:auto}
section{background:white;border:1px solid #dde7ef;border-radius:14px;padding:20px 24px}.tools{margin-bottom:20px}h2{font-size:17px;margin:0}.tools select{margin-left:auto}.tools select,.tools button{border:1px solid #d8e3ec;border-radius:5px;background:white;color:inherit;font:inherit;padding:5px 9px}.tools button{cursor:pointer}.tools button:disabled{opacity:.5;cursor:default}p{color:#6d8397}
</style>
