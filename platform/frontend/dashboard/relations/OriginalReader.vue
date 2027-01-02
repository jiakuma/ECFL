<script setup lang="ts">
import {computed,nextTick,ref,watch,onBeforeUnmount} from 'vue'
import NavLink from '../NavLink.vue'
import type {Target,Original} from './original'
const props=defineProps<{targets:Target[];patient:string;number:string;load?:(target:Target)=>Promise<Original>}>()
const modal=ref<HTMLDialogElement>(),pane=ref<HTMLElement>(),mark=ref<HTMLElement>()
const active=ref(''),frame=ref(0),zoom=ref(100),broken=ref(false)
const loaded=ref<Record<string,Original>>({}),loading=ref(false),failure=ref('')
let serial=0
const target=computed(()=>props.targets.find(t=>t.id===active.value))
const doc=computed(()=>loaded.value[active.value]||target.value?.file)
const anchor=computed(()=>doc.value?.anchors?.[active.value]||target.value?.anchor)
const textLines=computed(()=>doc.value?.text?.split(/\r?\n/)||[])
const textLine=computed(()=>target.value?.quote?textLines.value.findIndex(line=>line.includes(target.value!.quote!)):-1)
const canLocate=computed(()=>!!anchor.value||textLine.value>=0)
const title=computed(()=>doc.value?.names?.[frame.value]||doc.value?.title)
function center(){
 const el=pane.value
 if(!el)return
 el.scrollLeft=(el.scrollWidth-el.clientWidth)/2
 el.scrollTop=0
 const marker=el.querySelector('.hit')||mark.value
 if(marker)el.scrollTop=marker.getBoundingClientRect().top-el.getBoundingClientRect().top-el.clientHeight*.42
}
function locate(){
 const page=anchor.value?.page||1
 frame.value=page-1
 nextTick(center)
}
async function paint(){
 const original=doc.value,seq=serial,index=frame.value
 if(!original?.loadFrame||original.frames[index])return
 loading.value=true
 try{const image=await original.loadFrame(index+1);if(seq===serial)original.frames[index]=image}
 catch(e){if(seq===serial)failure.value=(e as Error).message}
 finally{if(seq===serial)loading.value=false}
}
async function open(id:string){
 const choice=props.targets.find(t=>t.id===id)||props.targets.find(t=>t.node===id)
 if(!choice)return
 id=choice.id
 active.value=id
 if(!target.value)return
 const current=target.value,seq=++serial
 broken.value=false;zoom.value=100
 failure.value=''
 if(!modal.value?.open)modal.value?.showModal()
 if(props.load){
  loading.value=true
  try{const result=await props.load(current);if(seq!==serial)return;loaded.value[id]=result}
  catch(e){if(seq===serial)failure.value=(e as Error).message;return}
  finally{if(seq===serial)loading.value=false}
 }
 locate()
 await paint()
 nextTick(center)
}
function download(){
 const file=doc.value
 if(!file?.file)return
 const inline=file.file.startsWith('data:')
 const bytes=inline?Uint8Array.from(atob(file.file.split(',')[1]),s=>s.charCodeAt(0)):null
 const url=bytes?URL.createObjectURL(new Blob([bytes],{type:file.mime||'application/pdf'})):file.file
 const a=document.createElement('a')
 a.href=url;a.download=file.title;modal.value?.append(a);a.click();a.remove()
 if(inline)setTimeout(()=>URL.revokeObjectURL(url),30000)
}
function resize(step:number){zoom.value+=step;nextTick(center)}
function flip(step:number){
 const next=frame.value+step
 if(next>=0&&next<(doc.value?.frames.length||0)){frame.value=next;broken.value=false;failure.value='';paint()}
}
watch(()=>props.number,()=>{serial++;modal.value?.close();loaded.value={}})
onBeforeUnmount(()=>{serial++;modal.value?.close()})
defineExpose({open})
</script>
<template>
<dialog class="original" ref="modal" aria-label="原件阅览" @close="serial++;active=''" @keydown.left.prevent="flip(-1)" @keydown.right.prevent="flip(1)">
 <template v-if="target&&doc">
  <header><strong>{{title}}</strong><span>{{patient}}　{{number}}</span><div class="grow"/>
   <NavLink v-if="doc.file" @click="download">下载原件</NavLink>
   <button @click="modal?.close()">关闭</button></header>
  <nav>
   <div class="choices" v-if="targets.length>1"><button v-for="t in targets" :key="t.id" :aria-pressed="active===t.id" @click="open(t.id)">{{t.label}}</button></div>
   <span v-else>{{target.label}}</span>
   <button v-if="canLocate" class="position" @click="locate">定位原文</button>
   <span v-else-if="target.content">暂无原文位置</span>
   <div class="grow"/>
   <template v-if="doc.frames.length>1"><button :disabled="frame===0" @click="flip(-1)">上一张</button>
    <span>{{frame+1}} / {{doc.frames.length}}</span><button :disabled="frame===doc.frames.length-1" @click="flip(1)">下一张</button></template>
   <span v-else-if="doc.file">第 1 页</span>
   <button aria-label="缩小原件" :disabled="zoom<=50" @click="resize(-25)">−</button>
   <button aria-label="还原缩放" @click="resize(100-zoom)">{{zoom}}%</button>
   <button aria-label="放大原件" :disabled="zoom>=250" @click="resize(25)">＋</button>
  </nav>
  <div class="viewport" ref="pane" :class="{dark:!doc.file}">
   <p v-if="loading" role="status">正在读取原件…</p>
   <p v-else-if="failure" role="alert">{{failure}} <button @click="open(active)">重试</button></p>
   <div v-else-if="doc.text!==undefined" class="original-text"><div v-for="(line,i) in textLines" :key="i" :class="{hit:i===textLine}"><span>{{i+1}}</span><mark v-if="i===textLine">{{line}}</mark><pre v-else>{{line||' '}}</pre></div></div>
   <div class="sheet" v-else-if="!broken&&doc.frames.length" :style="{width:(doc.file?820:Math.min(720,pane?.clientHeight||580)-52)*zoom/100+'px'}">
    <img :key="active+'-'+frame" :src="doc.frames[frame]" :alt="title" @load="center" @error="broken=true">
    <mark v-if="anchor&&anchor.page===frame+1" ref="mark" :aria-label="anchor.quote" :title="anchor.quote" :style="{top:anchor.top+'%',height:anchor.height+'%'}"/>
   </div>
   <p v-else role="alert">{{broken?'原件加载失败':'当前格式暂无在线预览，可下载原件查看'}}</p>
  </div>
 </template>
</dialog>
</template>
<style scoped>
dialog.original{width:100vw;height:100dvh;max-width:none;max-height:none;border:0;margin:0;padding:0;background:white;color:#223b52;font:14px/1.5 'Segoe UI','Microsoft YaHei',sans-serif}
dialog[open]{display:flex;flex-direction:column}header,nav,.choices{display:flex;align-items:center;gap:12px}
header,nav{border-bottom:1px solid #dae5ed;padding:12px 24px}
strong{font-size:18px}span{color:#62798f}.grow{flex:1}
button{font:inherit;padding:6px 12px;background:white;color:#354e69;border:1px solid #d6e2ec;border-radius:7px;cursor:pointer}
button:disabled{opacity:.45;cursor:default}button:hover:not(:disabled){background:#f4f8fb}
nav{padding-block:9px;gap:8px}.choices{background:#edf2f6;padding:3px;border-radius:8px;gap:3px}
.choices button{border:0;background:transparent}.choices button[aria-pressed=true]{background:white;color:#137c72;font-weight:600;box-shadow:0 1px 4px #18365212}
.position{color:#18786e}
.viewport{flex:1;min-height:0;background:#e7edf3;overflow:auto;padding:24px;overscroll-behavior:contain}
.dark{background:#121e28;color:white}.sheet{position:relative;margin:0 auto;box-shadow:0 3px 15px #20375117}
img{display:block;width:100%}
.original-text{max-width:1100px;margin:auto;background:white;padding:24px;color:#263d54}.original-text>div{display:flex;gap:14px;align-items:start}.original-text>div>span{width:40px;flex:none;color:#91a0b2;text-align:right}.original-text pre{margin:0;white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}.original-text mark{position:static;display:block;flex:1;background:#fff1ba;color:inherit}
mark{position:absolute;left:6.8%;right:6.8%;background:#ffd85666;border:1.5px solid #d49619;border-radius:4px;mix-blend-mode:multiply}
</style>
