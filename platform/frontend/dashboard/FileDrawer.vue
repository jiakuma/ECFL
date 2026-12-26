<script setup lang="ts">
import {ref,computed,nextTick,watch,onBeforeUnmount,onDeactivated} from 'vue'
import DrawerVisual from './DrawerVisual.vue'
import {type ArchiveFile,theme,chronological,numberOf,duration} from './archive'
const props=withDefaults(defineProps<{files:ArchiveFile[];label:string;owner?:string;tone?:number;linked?:boolean}>(),{tone:0})
const emit=defineEmits<{select:[file:ArchiveFile];release:[];read:[file:ArchiveFile,source:Element|undefined]}>()
const sorted=computed(()=>[...props.files].sort(chronological))
const page=ref(0),hot=ref(-1),index=ref(-1),expanded=ref(true)
const offset=computed(()=>page.value*8)
const visible=computed(()=>sorted.value.slice(offset.value,offset.value+8))
const current=computed(()=>sorted.value[index.value])
const reader=ref<HTMLDialogElement>(),paper=ref<HTMLElement>(),visual=ref<InstanceType<typeof DrawerVisual>>()
const scene=ref<HTMLElement>()
let ticket=0,animation:Animation|undefined,timer=0
function invalidate(){
 ++ticket
 animation?.cancel()
 window.clearTimeout(timer)
 reader.value?.close()
 if(index.value>=0)emit('release')
 index.value=-1;hot.value=-1
}
watch(()=>JSON.stringify([props.owner,props.label,props.files.map(f=>[f.id,f.version,f.stamp])]),()=>{invalidate();page.value=0})
onBeforeUnmount(invalidate)
onDeactivated(invalidate)
function toggle(value:boolean){window.clearTimeout(timer);hot.value=-1;expanded.value=value}
function changePage(n:number){toggle(true);page.value=n}
function frames(){
 const tag=visual.value?.tag(index.value-offset.value)
 if(!tag||!paper.value)return [{opacity:0},{opacity:1}]
 const a=tag.getBoundingClientRect(),b=paper.value.getBoundingClientRect()
 const x=a.x+a.width/2-b.x-b.width/2,y=a.y-b.y-b.height/2
 return [{transform:`translate(${x}px,${y+46}px) scale(.22,.06)`,opacity:0},
 {transform:`translate(${x*.72}px,${y*.68-60}px) scale(.42,.48) rotate(-2deg)`,opacity:1,offset:.36},
 {transform:'translate(0,0) scale(1.014)',offset:.83},{transform:'none',opacity:1}]
}
function openFile(n:number){
 if(!props.linked)return show(n)
 const file=sorted.value[n]
 if(file)emit('read',file,visual.value?.tag(n-offset.value))
}
async function show(n:number){
 if(n<0||n>=sorted.value.length)return
 if(!expanded.value){
  toggle(true)
  timer=window.setTimeout(()=>show(n),duration(520))
  return
 }
 window.clearTimeout(timer)
 const token=++ticket,wasOpen=reader.value?.open,dir=n-index.value
 animation?.cancel()
 page.value=Math.floor(n/8);index.value=n;hot.value=-1
 await nextTick()
 if(ticket!==token||!current.value||!paper.value)return
 if(!wasOpen)reader.value?.showModal()
 paper.value.scrollTop=0
 animation=paper.value.animate(wasOpen?[{transform:'translateX('+Math.sign(dir)*65+'px)',opacity:.2},{transform:'none',opacity:1}]:frames(),
 {duration:duration(wasOpen?230:510),easing:'cubic-bezier(.28,.05,.22,1)'})
 emit('select',current.value)
}
async function putBack(){
 if(!reader.value?.open)return
 const token=++ticket
 animation?.cancel()
 animation=paper.value?.animate(frames(),{duration:duration(315),direction:'reverse',easing:'ease-in-out'})
 await animation?.finished.catch(()=>{})
 if(ticket===token){
  const tag=visual.value?.tag(index.value-offset.value)
  invalidate()
  tag?.closest<SVGElement>('.record')?.focus({preventScroll:true})
 }
}
function collapse(){invalidate();toggle(false)}
defineExpose({collapse,scene})
</script>
<template>
<div class="files-view" :style="theme(tone)">
<div v-if="!files.length" class="no-files">暂无文件</div>
<template v-else>
<div class="drawer-model" ref="scene">
<DrawerVisual ref="visual" :files="visible" :label="label" :tone="tone" :hot="hot" :offset="offset" :open="expanded" @hover="hot=$event" @toggle="toggle" @select="openFile(offset+$event)"/>
</div>
<div class="file-index">
<div class="file-owner"><span>{{owner}}</span><span>{{files.length}} 份</span></div>
<h2>{{label}}</h2>
<div class="file-list">
<div v-for="(f,i) in visible" :key="f.id" class="entry" :data-file-id="f.id">
<button type="button" :class="{active:i===hot}" @mouseenter="hot=i" @mouseleave="hot=-1" @focus="hot=i" @blur="hot=-1" @click="openFile(offset+i)">
<b>{{numberOf(i+offset)}}</b><span>{{f.title}}<small>{{f.stamp?.replace('T',' ')||'日期未记录'}}</small></span><i>›</i>
</button>
<template v-if="linked">
<button type="button" class="details" title="报告详情、资料来源及关联影像" @click="show(offset+i)">详情</button>
<slot name="actions" :file="f"/>
</template>
</div></div>
<div v-if="files.length>8" class="paging"><button type="button" :disabled="page===0" @click="changePage(page-1)">上一组</button>{{page+1}} / {{Math.ceil(files.length/8)}}<button type="button" :disabled="offset+8>=files.length" @click="changePage(page+1)">下一组</button></div>
</div>
</template>
<dialog class="file-reader" ref="reader" :aria-label="current?.title" @cancel.prevent="putBack" @click.self="putBack" @keydown.left.prevent="show(index-1)" @keydown.right.prevent="show(index+1)">
<div v-if="current" class="file-paper" ref="paper">
<div class="file-owner"><span>{{owner}}　/　{{label}}</span><span>{{numberOf(index)}} / {{sorted.length}}</span></div>
<h2>{{current.title}}</h2>
<div class="file-stamp">{{current.stamp?.replace('T',' ')||'日期未记录'}}</div>
<div :key="current.id"><slot name="preview" :file="current"><p>{{current.summary||'暂无摘要'}}</p></slot></div>
</div>
<button class="reader-close" type="button" aria-label="放回文件" @click="putBack">×</button>
<button class="reader-prev" type="button" :disabled="index<=0" aria-label="上一份" @click="show(index-1)">‹</button>
<button class="reader-next" type="button" :disabled="index>=sorted.length-1" aria-label="下一份" @click="show(index+1)">›</button>
</dialog>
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
.files-view .file-reader{position:fixed;inset:0;margin:auto;padding:0;border:none;overflow:visible;background:none;color:#1b3653;width:min(730px,76vw);max-width:none;max-height:none;box-shadow:none}
.file-reader::backdrop{background:#142b49a6;backdrop-filter:blur(8px)}
.file-paper{height:min(840px,86vh);overflow:auto;overscroll-behavior:contain;box-sizing:border-box;background:white;border-radius:8px;padding:clamp(24px,4vh,42px);box-shadow:0 26px 70px #09192d66;border-top:7px solid var(--deep);line-height:1.8;overflow-wrap:anywhere}
.file-paper h2{text-align:center;font-size:23px;margin:17px 0 10px}
.file-stamp{border-bottom:2px solid #345374;padding-bottom:10px;margin-bottom:15px;text-align:center;color:#54708f}
.file-reader>button{position:absolute;display:grid;place-items:center;background:#ffffff21;color:white;width:46px;height:46px;padding:0;font:29px Arial;border-radius:50%;border:1px solid #ffffff85}
.file-reader>button:not(:disabled):hover{background:white;color:#334e77}
.reader-close{top:0;right:-68px}.reader-prev{top:48%;left:-68px}.reader-next{top:48%;right:-68px}
.entry{display:flex;align-items:center;gap:6px}
.entry>button:first-child{flex:1;min-width:0}
.entry button.details{width:auto;color:#2862af;font-size:13px;flex:none;border:none;white-space:nowrap}
.entry button.details:hover{background:#edf4ff}
.entry:has(.details) button:first-child i{display:none}
</style>
