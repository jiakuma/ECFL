<script setup lang="ts">
export interface EventEntry {id:string;date:string;title:string;subtitle:string;alert:boolean}
defineProps<{entries:EventEntry[];active:string}>()
defineEmits<{select:[id:string]}>()
</script>
<template>
<div class="eventTimeline">
<button v-for="e in entries" :key="e.id" :aria-pressed="e.id===active" @click="$emit('select',e.id)">
<time>{{e.date}}</time><b>{{e.title}}</b><small :class="{warn:e.alert}">{{e.subtitle}}</small>
</button><p v-if="!entries.length">暂无匹配事件</p>
</div>
</template>
<style scoped>
.eventTimeline{min-height:0;overflow:auto;padding:2px 5px 6px 0;scrollbar-width:thin}
.eventTimeline button{position:relative;width:100%;text-align:left;padding:10px 10px 10px 26px;font-size:14px;color:#2b4369;background:transparent;border:none;border-radius:9px;cursor:pointer}
.eventTimeline button:before{content:'';position:absolute;top:0;bottom:0;left:11px;width:1px;background:#cfdff5}
.eventTimeline button:after{content:'';position:absolute;left:7px;top:15px;width:7px;height:7px;background:white;border:1px solid #91b1e7;border-radius:50%}
.eventTimeline button:hover{background:#f5f8ff}
.eventTimeline button[aria-pressed=true]{background:#eaf2ff;color:#194ebc}
.eventTimeline button[aria-pressed=true]:after{background:#306fee}
.eventTimeline b{display:block;margin:5px 0;overflow-wrap:anywhere}
.eventTimeline time,.eventTimeline small,.eventTimeline p{color:#617896;font-size:12px}
.eventTimeline .warn{color:#9b5b10}
</style>
