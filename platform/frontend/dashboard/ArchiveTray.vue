<script setup lang="ts">
import NavLink from './NavLink.vue'
import type {ArchiveFile} from './archive'
defineProps<{items:ArchiveFile[];notice:string}>()
defineEmits<{remove:[ArchiveFile];compare:[];enter:[]}>()
</script>
<template>
<div class="reading-tray">
<span v-if="notice" class="notice" role="status">{{notice}}</span>
<b>阅览篮</b><small>{{items.length}} / 4</small>
<div class="chip" v-for="file in items" :key="file.id" :data-chip="file.id" :title="file.title">
<span>{{file.stage}} · {{file.category}}<small>{{file.stamp.slice(0,10)}}</small></span>
<button type="button" :aria-label="'移出'+file.title" @click="$emit('remove',file)">×</button>
</div>
<span class="spacer"/>
<button type="button" class="compare" :disabled="!items.length" @click="$emit('compare')">{{items.length===1?'打开文件':'并排查看'}}</button>
<NavLink type="button" class="enter" @click="$emit('enter')">阅览区</NavLink>
</div>
</template>
<style scoped>
.reading-tray{box-sizing:border-box;display:flex;align-items:center;gap:10px;position:relative;width:min(100%,1360px);margin:auto;height:64px;padding:0 16px;border-radius:14px;border:1px solid #dbe5f1;background:white;box-shadow:0 3px 16px #2548730c;color:#1d395b;font-size:14px;white-space:nowrap}
.cabinet-scene>.reading-tray{position:absolute;bottom:12px;width:min(94vw,1360px);left:50%;transform:translateX(-50%)}
.spacer{flex:1}
.chip{min-width:0;display:flex;align-items:center;background:#f2f7ff;border-radius:9px;padding:5px 8px 5px 13px;gap:6px;font-size:13px}
.chip span{overflow:hidden;text-overflow:ellipsis}
small{display:block;color:#667e99;font-size:12px}
.reading-tray button{border:0;background:transparent;color:#597aa2;padding:4px;cursor:pointer;font-size:18px}
.reading-tray .compare,.reading-tray .enter{border-radius:9px;padding:10px 16px;background:#edf4ff;color:#175cbf;font-size:14px}
.reading-tray .compare{background:#1864d9;color:white}
.reading-tray .compare:disabled{background:#edf1f6;color:#8295ad;cursor:default}
.reading-tray button:hover:not(:disabled){filter:brightness(.91)}
.notice{position:absolute;bottom:76px;left:50%;transform:translateX(-50%);border-radius:10px;background:#153452;color:white;padding:10px 18px}
</style>
