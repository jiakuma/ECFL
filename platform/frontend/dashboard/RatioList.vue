<script setup lang="ts">
type Ratio={name:string;value:number;total:number}
defineProps<{rows:Ratio[]}>()
defineEmits<{select:[row:Ratio]}>()
</script>
<template>
<div class="db-ratios" v-if="rows.length">
<button v-for="r in rows" :key="r.name" type="button" :disabled="!r.total" @click="$emit('select',r)">
 <span>{{r.name}}</span><small>{{r.value}} / {{r.total}}</small><strong>{{r.total?Number((100*r.value/r.total).toFixed(1))+'%':'—'}}</strong>
 <i aria-hidden="true"><b :style="{width:(r.total?Math.min(100,100*r.value/r.total):0)+'%'}"></b></i>
</button></div>
<div class="db-state" v-else>暂无数据</div>
</template>
<style scoped>
.db-ratios button{display:grid;grid-template-columns:1fr auto 60px;align-items:center;text-align:left;width:100%;padding:6px;gap:5px 8px;background:transparent;border:0;font:inherit;cursor:pointer;color:#304f74}
.db-ratios button:hover{background:#f4f8ff}
.db-ratios strong{text-align:right;font-size:13px}
.db-ratios small{color:#677f99}
.db-ratios i{grid-column:1/-1;height:6px;background:#edf2f9;border-radius:6px;overflow:hidden}
.db-ratios b{display:block;height:100%;background:linear-gradient(90deg,#4381ed,#29b7ac);border-radius:6px}
</style>
