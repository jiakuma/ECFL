<script setup lang="ts">
import type {Item} from './charts'
defineProps<{rows:Item[]}>()
defineEmits<{select:[item:Item]}>()
</script>
<template>
<div class="db-status" v-if="rows.length">
 <button type="button" v-for="r in rows" :key="r.name" @click="$emit('select',r)"><span>{{r.name}}</span><b>{{r.value.toLocaleString()}}</b></button>
</div>
<div v-else class="db-state">暂无数据</div>
</template>
<style scoped>
.db-status{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.db-status button{display:flex;align-items:center;gap:8px;padding:10px 12px;border:1px solid #e2ebfa;background:linear-gradient(115deg,#f7faff,#edf4ff);border-radius:9px;color:#435d82;font:inherit;cursor:pointer}
.db-status button:before{content:"";background:#477de3;width:7px;height:7px;border-radius:50%}
.db-status b{font:600 21px "Segoe UI",sans-serif;margin-left:auto;color:#1b365c}
.db-status button:nth-child(2):before{background:#1aab93}
.db-status button:nth-child(3):before{background:#efa14a}
.db-status button:nth-child(4):before{background:#9769d8}
.db-status button:hover{border-color:#689bed}
</style>
