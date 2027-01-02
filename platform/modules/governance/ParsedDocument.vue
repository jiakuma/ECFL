<script setup lang="ts">
import {computed,onMounted,onBeforeUnmount,ref} from 'vue'
import {marked,Renderer} from 'marked'
import DOMPurify from 'dompurify'
import {api,type Session} from '../../frontend/api'
import type {Material} from './intake'
type Result={available:boolean;filename:string;revision:number;markdown:string;document:{parser:string;parser_version:string;file_id:string;content:unknown}}
const props=defineProps<{row:Material;session:Session}>()
const emit=defineEmits<{close:[];generated:[]}>()
const dialog=ref<HTMLDialogElement>(),data=ref<Result>(),busy=ref(true),error=ref('')
let alive=true
const renderer=new Renderer()
renderer.image=({text})=>text.replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]!))
const html=computed(()=>DOMPurify.sanitize(marked.parse(data.value?.markdown||'',{async:false,gfm:true,breaks:true,renderer}),{
 FORBID_TAGS:['img','iframe','form','input','button','video','audio','style'],
 FORBID_ATTR:['style']
}))
const native=computed(()=>JSON.stringify(data.value?.document,null,2))
const path='reviews/intake/item/'+props.row.id+'/document'
const context=props.session.actor+':'+props.session.org
async function load(){
 busy.value=true;error.value=''
 try{
  let result:Result=await api(path,'GET',undefined,context)
  if(!alive)return
  if(!result.available){
   if(!props.session.write&&!props.session.review){error.value='尚未保存原始解析结果';return}
   result=await api(path,'POST',undefined,context)
   if(alive)emit('generated')
  }
  if(alive)data.value=result
 }catch(e){if(alive)error.value=(e as Error).message}
 finally{if(alive)busy.value=false}
}
function download(){
 if(!data.value)return
 const url=URL.createObjectURL(new Blob([data.value.markdown],{type:'text/markdown;charset=utf-8'}))
 const a=document.createElement('a');a.href=url;a.download=props.row.filename.replace(/\.[^.]+$/,'')+'.md';a.click()
 window.setTimeout(()=>URL.revokeObjectURL(url),1000)
}
onMounted(()=>{dialog.value?.showModal();load()})
onBeforeUnmount(()=>{alive=false;dialog.value?.close()})
</script>
<template>
<dialog ref="dialog" class="parsedDocument" aria-label="解析结果" @cancel.prevent="emit('close')">
<header class="row"><h2>解析结果</h2><span class="filename" :title="row.filename">{{row.filename}}</span><span class="grow"/>
<small v-if="data">{{data.document.parser}} {{data.document.parser_version}}</small>
<button class="link" :disabled="!data" @click="download">下载 Markdown</button><button class="link" @click="emit('close')">关闭</button></header>
<div class="parsedScroll">
<div v-if="busy" class="documentMessage">正在读取解析结果…</div>
<div v-else-if="error" class="documentMessage" role="alert">{{error}}<button class="link" @click="load">重试</button></div>
<article v-else-if="data" class="markdownResult">
<div class="documentMeta"><span>{{data.document.file_id}}</span><small>版本 {{data.revision}}</small></div>
<div class="markdownBody" v-html="html"/>
<details class="nativeResult"><summary>原始解析数据</summary><pre>{{native}}</pre></details>
</article>
</div>
</dialog>
</template>
<style>
html:has(dialog.parsedDocument[open]){overflow:hidden}
#app #main .intake dialog.parsedDocument{
 position:fixed;inset:0;margin:0;width:100vw;height:100dvh;max-width:none;max-height:none;padding:0;border:0;border-radius:0;background:#f3f6fa;display:grid;grid-template-rows:auto minmax(0,1fr);overflow:hidden;color:var(--ink);
 >header{padding:12px 20px;background:white;border-bottom:1px solid var(--line);gap:14px}
 >header h2{font-size:18px;flex:none}
 >header .filename{max-width:40vw;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:13px;color:var(--dim)}
 .parsedScroll{overflow:auto;padding:24px}
 .documentMessage{padding:50px;text-align:center;color:var(--dim)}
 .documentMessage button{margin:14px auto}
 .markdownResult{background:white;max-width:1050px;margin:auto;padding:30px 38px;border:1px solid #e0e8ef;border-radius:10px}
 .documentMeta{display:flex;align-items:center;gap:14px;padding-bottom:14px;border-bottom:1px solid #e7edf3;color:var(--dim);font-size:12px}
 .markdownBody{font:14px/1.85 "Segoe UI","Microsoft YaHei",sans-serif;color:#30465e;overflow-wrap:anywhere}
 .markdownBody h1{font-size:22px;margin:22px 0 18px}
 .markdownBody h2{font-size:18px;margin:22px 0 12px;display:block}
 .markdownBody h3{font-size:16px;margin:18px 0 9px}
 .markdownBody h4{font-size:14px;margin:16px 0 8px}
 .markdownBody p{margin:10px 0;white-space:normal}
 .markdownBody ul,.markdownBody ol{padding-left:24px}
 .markdownBody table{border-collapse:collapse;width:100%;margin:16px 0;table-layout:auto}
 .markdownBody th,.markdownBody td{padding:8px 10px;border:1px solid #e1e8ef;text-align:left;font-size:13px;overflow-wrap:anywhere}
 .markdownBody th{background:#f5f8fc}
 .markdownBody pre,.nativeResult pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f6f8fb;border:1px solid #e3eaf0;border-radius:8px;padding:15px;font:12px/1.8 Consolas,"Microsoft YaHei",monospace;tab-size:4;max-width:100%}
 .markdownBody blockquote{margin:12px 0;padding:8px 14px;border-left:3px solid #b6ccd8;color:var(--dim)}
 .markdownBody a{color:var(--teal)}
 .nativeResult{margin-top:28px;border-top:1px solid #e7edf3;padding-top:14px;color:var(--dim);font-size:13px}
}
</style>
