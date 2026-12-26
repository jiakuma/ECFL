<script setup lang="ts">
export interface ModalityCell {label:string;detail?:string;alert?:boolean;hint?:string}
export interface ModalityRow {id:number;name:string;code:string;cells:ModalityCell[]}
defineProps<{columns:string[];rows:ModalityRow[]}>()
defineEmits<{select:[id:number,column:number]}>()
</script>
<template>
<div class="modalityMatrix">
<table aria-label="患者多模态覆盖矩阵">
<thead><tr><th>患者</th><th v-for="col in columns" :key="col">{{col}}</th></tr></thead>
<tbody><tr v-for="row in rows" :key="row.id">
<td><button class="who" @click="$emit('select',row.id,-1)"><strong>{{row.name}}</strong><small>{{row.code}}</small></button></td>
<td v-for="(cell,i) in row.cells" :key="columns[i]">
<button v-if="cell.label" :class="{attention:cell.alert}" :title="cell.hint" :aria-label="[row.name,columns[i],cell.label,cell.detail].join(' ')" @click="$emit('select',row.id,i)">
<b>{{cell.label}}</b><small v-if="cell.detail">{{cell.detail}}</small>
</button><span v-else aria-label="未记录" title="未记录">—</span>
</td></tr></tbody></table>
<p v-if="!rows.length">没有匹配的患者</p>
</div>
</template>
<style scoped>
.modalityMatrix{overflow:auto;border:1px solid #e1e9f4;border-radius:13px;background:white;color:#234065}
.modalityMatrix table{width:100%;border-collapse:collapse;white-space:nowrap;font-size:14px;font-variant-numeric:tabular-nums}
.modalityMatrix :is(th,td){padding:7px 5px;text-align:center;border-bottom:1px solid #edf1f8}
.modalityMatrix th{background:#f4f8fe;padding-block:15px;color:#50678a;font-weight:600}
.modalityMatrix tr:last-child td{border:0}
.modalityMatrix :is(th,td):first-child{text-align:left;padding-left:16px}
.modalityMatrix tr:hover{background:#f8fbff}
.modalityMatrix button{display:block;width:100%;text-align:center;min-width:64px;color:#2855a8;border:1px solid transparent;border-radius:9px;padding:9px 6px;background:#f0f6ff;font:inherit;cursor:pointer}
.modalityMatrix button:has(small):not(.who){background:#eaf9f6;color:#137466}
.modalityMatrix button.who{background:none;color:#203f68;text-align:left}
.modalityMatrix small{display:block;margin-top:3px;font-size:12px;color:inherit;font-weight:400}
.modalityMatrix .who small{color:#71849e}
.modalityMatrix button.attention.attention{color:#995500;background:#fff3df}
.modalityMatrix button:hover,.modalityMatrix button:focus-visible{border-color:#7da6f9;box-shadow:0 2px 6px #2163cb14}
.modalityMatrix span{color:#91a3be}
.modalityMatrix p{text-align:center;color:#70839b;padding:22px}
</style>
