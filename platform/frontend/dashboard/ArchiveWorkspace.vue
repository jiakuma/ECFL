<script setup lang="ts">
import {computed,ref,onBeforeUnmount,onDeactivated,nextTick,watch} from 'vue'
import type {ArchiveFile} from './archive'
import FileCabinet from './FileCabinet.vue'
import ArchiveTray from './ArchiveTray.vue'
import workerURL from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import readerURL from './reader/app.js?worker&url'

const props=defineProps<{
 files:ArchiveFile[];owner:string;categories:string[];stages:string[]
 original:(file:ArchiveFile,page:number,signal:AbortSignal,thumb?:boolean)=>Promise<Blob>
}>()
defineEmits<{select:[ArchiveFile];release:[]}>()
const bag=ref<string[]>([]),notice=ref(''),modal=ref<HTMLDialogElement>(),frame=ref<HTMLIFrameElement>()
const enabled=ref(false),failure=ref(''),ready=ref(false)
const lookup=computed(()=>new Map(props.files.map(f=>[String(f.id),f])))
const items=computed(()=>bag.value.flatMap(id=>lookup.value.get(id)||[]))
type Controller={open:(ids:string[],file?:string,compare?:boolean)=>HTMLElement[];canOpen:(id:string)=>boolean}
let controller:Controller|undefined,abort=new AbortController(),timer=0,source:Element|undefined
function warn(text:string){
 notice.value=text;clearTimeout(timer);timer=window.setTimeout(()=>notice.value='',2400)
}
function toggle(file:ArchiveFile,event?:MouseEvent){
 const id=String(file.id)
 if(bag.value.includes(id)){bag.value=bag.value.filter(x=>x!==id);return}
 if(bag.value.length===4)return warn('阅览篮已满，请先移出一份')
 const from=(event?.currentTarget as Element)?.getBoundingClientRect()
 bag.value.push(id)
 if(from)nextTick(()=>fly(Array.from(document.querySelectorAll<HTMLElement>('.reading-tray .chip')).find(el=>el.dataset.chip===id&&el.offsetWidth>0),from))
}
function fly(target:Element|undefined,from:DOMRect|undefined){
 if(!target||!from?.width||matchMedia('(prefers-reduced-motion: reduce)').matches)return
 const b=target.getBoundingClientRect()
 if(!b.width)return
 const dx=from.x+from.width/2-b.x-b.width/2,dy=from.y+from.height/2-b.y-b.height/2
 target.animate([{transform:'translate('+dx+'px,'+dy+'px) scale('+Math.min(1,from.width/b.width)+')',opacity:.15},{transform:'none',opacity:1}],{duration:290,easing:'cubic-bezier(.22,.74,.22,1)'})
}
function back(){
 modal.value?.close()
 if(source?.isConnected)source.closest<SVGElement>('.record')?.focus({preventScroll:true})
}
function dispose(){
 abort.abort();abort=new AbortController()
 clearTimeout(timer);modal.value?.close();controller=undefined;enabled.value=false;ready.value=false;bag.value=[];notice.value='';source=undefined
}
onBeforeUnmount(dispose)
onDeactivated(dispose)
watch(()=>JSON.stringify([props.owner,props.files.map(f=>[f.id,f.version,f.frames])]),dispose)
async function open(file?:ArchiveFile,origin?:Element,compare=false){
 const id=file?String(file.id):undefined
 if(id&&controller&&!controller.canOpen(id))return warn('已打开四份文件，请先在阅览区关闭一份')
 source=origin
 const from=origin?.getBoundingClientRect()
 const chips=Array.from(document.querySelectorAll<HTMLElement>('.reading-tray .chip')).filter(el=>el.offsetWidth>0)
 const rects=chips.slice(-items.value.length).map(el=>el.getBoundingClientRect())
 const signal=abort.signal
 enabled.value=true;failure.value=''
 await nextTick()
 if(signal.aborted||!frame.value||!modal.value)return
 modal.value.showModal()
 const display=(reader:Controller)=>{
   if(signal.aborted||!modal.value?.open)return
   controller=reader;ready.value=true
   const panes=reader.open([...bag.value],id,compare)
   if(file)fly(panes[0],from)
   if(compare)panes.forEach((p,i)=>fly(p,rects[i]))
   frame.value?.focus()
 }
 if(controller)return display(controller)
 const child=frame.value.contentDocument!
 const bridge={
  workerURL:new URL(workerURL,location.href).href,owner:props.owner,stages:props.stages,
  files:props.files.map((f,i)=>({key:String(f.id),id:String(i+1),title:f.title,date:f.stamp,cat:f.category,stage:f.stage,pages:f.frames?.length||1,image:!!f.frames})),
  original:(key:string,page:number,thumb=false)=>props.original(lookup.value.get(key)!,page,signal,thumb),
  sync:(ids:string[])=>{if(!signal.aborted)bag.value=Array.from(ids)},
  back,display
 }
 Object.assign(frame.value,{workspace:bridge})
 child.body.innerHTML='<div id="app"></div>'
 const script=child.createElement('script')
 script.type='module';script.src=new URL(readerURL,location.href).href
 script.onerror=()=>{failure.value='阅览组件加载失败，请返回重试'}
 child.head.append(script)
}
function cancel(){back();if(!ready.value)dispose()}
</script>
<template>
<FileCabinet linked :files="files" :owner="owner" :categories="categories" :stages="stages" @read="open" @select="$emit('select',$event)" @release="$emit('release')">
 <template #preview="{file}"><slot name="preview" :file="file"/></template>
 <template #actions="{file}">
  <button class="choose-file" type="button" :aria-pressed="bag.includes(String(file.id))" :aria-label="(bag.includes(String(file.id))?'移出阅览篮':'加入阅览篮')+file.title" @click="toggle(file,$event)">{{bag.includes(String(file.id))?'✓':'+'}}</button>
 </template>
 <template #tray><ArchiveTray :items="items" :notice="notice" @remove="toggle" @enter="open()" @compare="open(undefined,undefined,true)"/></template>
</FileCabinet>
<ArchiveTray :items="items" :notice="notice" @remove="toggle" @enter="open()" @compare="open(undefined,undefined,true)"/>
<dialog ref="modal" class="reading-window" aria-label="患者原件阅览区" @cancel.prevent="cancel">
 <iframe v-if="enabled" ref="frame" title="原件阅览工作区" allowfullscreen/>
 <div v-if="!ready" class="opening">{{failure||'正在打开阅览区…'}} <button @click="cancel">返回档案柜</button></div>
</dialog>
</template>
<style scoped>
.entry button.choose-file{width:32px;height:32px;display:grid;place-items:center;border-radius:50%;border:1px solid #dce7f3;padding:0;color:#2466ce;font-size:21px;flex:none}
.entry button.choose-file:hover,.entry button.choose-file[aria-pressed=true]{background:#226be0;color:white}
dialog.reading-window{position:fixed;inset:0;padding:0;border:0;border-radius:0;margin:0;width:100vw;height:100vh;max-width:none;max-height:none;overflow:hidden;background:#edf4fc}
dialog.reading-window iframe{width:100%;height:100%;display:block;border:0}
.opening{position:absolute;inset:0;display:grid;place-content:center;gap:16px;text-align:center;background:white}
</style>
