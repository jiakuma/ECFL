<script setup lang="ts">
import {ref,computed,inject} from 'vue'
import DrawerVisual from './DrawerVisual.vue'
import {type ArchiveFile,theme,chronological,numberOf} from './archive'
const props=withDefaults(defineProps<{files:ArchiveFile[];label:string;owner?:string;tone?:number}>(),{tone:0})
const emit=defineEmits<{select:[file:ArchiveFile];release:[]}>()
const sorted=computed(()=>[...props.files].sort(chronological))
const page=ref(0),hot=ref(-1),index=ref(-1),expanded=ref(true)
const offset=computed(()=>page.value*8)
const visible=computed(()=>sorted.value.slice(offset.value,offset.value+8))
const scene=ref<HTMLElement>(),visual=ref<InstanceType<typeof DrawerVisual>>()
const bridge=inject<any>('workspace')
function toggle(value:boolean){hot.value=-1;expanded.value=value}
function changePage(n:number){toggle(true);page.value=n}
function show(n:number){
 const doc=sorted.value[n]
 if(doc)bridge.open(doc,visual.value?.tag(n-offset.value))
}
function collapse(){toggle(false)}
defineExpose({collapse,scene})
</script>
<template>
<div class="files-view" :style="theme(tone)">
<div v-if="!files.length" class="no-files">暂无文件</div>
<template v-else>
<div class="drawer-model" ref="scene">
<DrawerVisual ref="visual" :files="visible" :label="label" :tone="tone" :hot="hot" :offset="offset" :open="expanded" @hover="hot=$event" @toggle="toggle" @select="show(offset+$event)"/>
</div>
<div class="file-index">
<div class="file-owner"><span>{{owner}}</span><span>{{files.length}} 份</span></div>
<h2>{{label}}</h2>
<div class="file-list">
<div v-for="(f,i) in visible" :key="f.id" :data-entry="f.id" class="entry">
<button type="button" :class="{active:i===hot}" @mouseenter="hot=i" @mouseleave="hot=-1" @focus="hot=i" @blur="hot=-1" @click="show(offset+i)">
<b>{{numberOf(i+offset)}}</b><span>{{f.title}}<small>{{f.stamp?.replace('T',' ')||'日期未记录'}}</small></span><i>›</i>
</button>
<button type="button" class="select-file" :aria-pressed="bridge.ids.includes(f.id)" :aria-label="(bridge.ids.includes(f.id)?'移出阅览篮':'加入阅览篮')+f.title" @click="bridge.collect(f,$event.currentTarget)">{{bridge.ids.includes(f.id)?'✓':'+'}}</button>
</div></div>
<div v-if="files.length>8" class="paging"><button type="button" :disabled="page===0" @click="changePage(page-1)">上一组</button>{{page+1}} / {{Math.ceil(files.length/8)}}<button type="button" :disabled="offset+8>=files.length" @click="changePage(page+1)">下一组</button></div>
</div>
</template>

</div>
</template>
<style scoped>
.files-view{display:flex;align-items:center;justify-content:center;gap:2%;width:100%;color:#1c3452;font:15px/1.5 "Segoe UI","Microsoft YaHei",sans-serif}
.drawer-model{width:60%;height:min(80vh,740px)}
.file-index{width:36%;max-width:470px;background:#ffffffef;border-radius:22px;padding:clamp(18px,2.6vh,30px);box-shadow:0 22px 48px #284c801f;max-height:82vh;display:flex;flex-direction:column;box-sizing:border-box}
.file-index h2{margin:9px 0 16px;font-size:23px}
.file-owner,.paging{display:flex;align-items:center;justify-content:space-between;color:var(--deep);font-weight:600;font-size:14px}
.file-list{overflow:auto;overscroll-behavior:contain;min-height:0}
.files-view button{cursor:pointer;background:transparent;border:none;color:inherit;font:inherit}
.files-view button:disabled{cursor:default;opacity:.35}
.file-list button{display:flex;align-items:center;width:100%;padding:clamp(8px,1.35vh,17px) 8px;text-align:left;gap:13px;border-radius:11px;border-top:1px solid #edf2f8}
.file-list button span{font-weight:600;line-height:1.5;overflow-wrap:anywhere}
.file-list button small{display:block;font-weight:400;font-size:13px;color:#5a7393;margin-top:2px}
.file-list button i{margin-left:auto;font:25px Arial;color:#708fb3}
.file-list button b{min-width:36px;height:36px;display:grid;place-items:center;border-radius:9px;color:var(--deep);background:var(--light)}
.file-list button.active{background:var(--light);color:var(--deep)}
.file-list button.active b{background:white}
.paging{padding-top:10px}.paging button{padding:6px}
.entry{display:flex;align-items:center;gap:8px}
.entry button:first-child{flex:1}
.entry .select-file{display:grid;place-items:center;border:1px solid #dce7f3;border-radius:50%;font-size:22px;line-height:1;width:34px;height:34px;padding:0;color:#286be1}
.entry .select-file:hover,.entry .select-file[aria-pressed=true]{background:#256ce4;color:white}
</style>
