<script setup lang="ts">
import {ref} from 'vue'
import NavLink from '../../frontend/dashboard/NavLink.vue'
const selected=ref('数据汇聚')
</script>
<template>
<main><h1>跳转组件</h1><section><h2>页面跳转</h2><NavLink @click="selected='数据解析'">查看治理进展</NavLink><NavLink @click="selected='身份核对'">身份核对</NavLink><NavLink disabled>查看患者档案</NavLink></section>
<section><h2>{{selected}}</h2><NavLink @click="selected='数据汇聚'">返回数据汇聚</NavLink></section><section><h2>链接跳转</h2><NavLink href="#example">查看组件用法</NavLink><p id="example">NavLink 接收 href、disabled 与点击事件，业务页面负责跳转目标。</p></section></main>
</template>
<style>
body{margin:0;background:#f3f6fa;color:#253e57;font:14px/1.5 "Segoe UI","Microsoft YaHei",sans-serif}main{max-width:1000px;margin:40px auto;padding:0 24px}h1{font-size:24px}h2{font-size:17px;margin:0 0 14px}section{padding:22px;background:white;border:1px solid #dde7ef;border-radius:12px;margin-bottom:16px}section .ecfl-nav-link{margin-right:24px}
</style>
