<script setup lang="ts">
import {ref} from 'vue'
import SelectionRow from '../../frontend/dashboard/SelectionRow.vue'
const selected=ref(0),patient=ref(0)
const files=[['内镜检查报告','2026-12-01'],['病理诊断报告','2026-12-03'],['CT 检查报告','2026-12-05']]
const people=[['李明','男','1968-03-12','P-001-00000001'],['李明','男','1972-09-26','P-001-00000002']]
</script>
<template>
<main class="selectionGallery">
<header><h1>资料与患者选择组件</h1><span>仿真数据</span></header>
<div class="samples">
<section><h2>资料列表项</h2><SelectionRow v-for="(f,i) in files" :title="'李明'" :selected="selected===i" @select="selected=i">
<template #status>已关联</template><template #meta><span>{{f[0]}}</span><span>{{f[1]}}</span></template><template #details>已有患者归属</template></SelectionRow></section>
<section><h2>患者选择项</h2><SelectionRow v-for="(p,i) in people" :title="p[0]" variant="profile" :selected="patient===i" @select="patient=i">
<template #status>{{p[1]}}</template><template #meta><div class="fields"><span><small>出生日期</small>{{p[2]}}</span><span><small>系统编号</small>{{p[3]}}</span></div></template>
<template #details><span>✓ 姓名一致</span><span>✓ 性别一致</span><span :class="{risk:i===1}">{{i===0?'✓ 出生日期一致':'出生日期不一致'}}</span></template></SelectionRow></section>
</div>
</main>
</template>
<style>
body{margin:0;background:#f1f4f7;color:#253e57;font:14px/1.5 "Segoe UI","Microsoft YaHei",sans-serif}
.selectionGallery{max-width:1050px;margin:45px auto;padding:0 24px}
.selectionGallery header{display:flex;align-items:center;justify-content:space-between;margin-bottom:24px}
.selectionGallery header span{color:#7c8c9e;font-size:12px}
.selectionGallery h1{font-size:22px;margin:0}
.samples{display:grid;grid-template-columns:330px minmax(0,1fr);gap:24px}
.samples section{min-width:0;background:white;padding:20px;border:1px solid #dde7ef;border-radius:14px}
 .samples .db-selection-row{margin-bottom:9px}
.samples h2{font-size:16px;font-weight:600;margin:0 0 15px}
.fields{display:grid;grid-template-columns:1fr 1fr;gap:14px;color:#455d74;font-variant-numeric:tabular-nums}
.fields span{display:grid;gap:4px}
.fields small{color:#8a99a7;font-size:11px}
.risk{color:#ae5149}
</style>
