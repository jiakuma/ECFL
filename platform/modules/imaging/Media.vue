<script setup lang="ts">
import {ref,watch,onBeforeUnmount} from 'vue'
const props=defineProps<{path:string;ctx:string;label:string;styleImage?:import('vue').CSSProperties}>()
const url=ref(''),error=ref(''),mime=ref(''),text=ref('')
let controller:AbortController|undefined
function clear(){controller?.abort();if(url.value)URL.revokeObjectURL(url.value);url.value='';text.value='';error.value=''}
async function load(){
  clear()
  const cur=controller=new AbortController()
  try{
    const res=await fetch('/api/v1/imaging/'+props.path,{headers:{'X-Context':props.ctx},signal:cur.signal})
    if(res.status===401)window.dispatchEvent(new Event('expired'))
    if(!res.ok)throw Error((await res.json()).detail||'读取失败')
    const blob=await res.blob()
    if(cur.signal.aborted)return
    mime.value=blob.type
    if(blob.type.startsWith('text/')){const t=await blob.text();if(!cur.signal.aborted)text.value=t}
    else url.value=URL.createObjectURL(blob)
  }catch(e:any){if(!cur.signal.aborted)error.value=e.message}
}
watch(()=>props.path,load,{immediate:true,flush:'sync'})
onBeforeUnmount(clear)
</script>
<template>
<div v-if="error" class="err">{{error}} <button @click.stop="load">重试</button></div>
<iframe v-else-if="url&&mime==='application/pdf'" :src="url" :title="label"/>
<pre v-else-if="text">{{text}}</pre>
<img v-else-if="url" :src="url" :alt="label" draggable="false" :style="styleImage" @error="error='图像加载失败'">
<span v-else>加载中…</span>
</template>
<style scoped>
img{display:block;max-width:100%;max-height:100%;object-fit:contain;user-select:none}iframe{width:100%;height:100%;border:0}.err{overflow-wrap:anywhere;font-size:13px}.err button{color:var(--tea);padding:6px}pre{white-space:pre-wrap}
</style>
