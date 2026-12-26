<script setup lang="ts">
import {watch,ref} from 'vue'
const props=defineProps<{path:string;context:string}>()
const url=ref('')
watch(()=>[props.path,props.context],async(_,__,cleanup)=>{
 const controller=new AbortController()
 cleanup(()=>{controller.abort();if(url.value)URL.revokeObjectURL(url.value);url.value=''})
 try{
  const r=await fetch('/api/v1/imaging/'+props.path+'?thumb=true',{headers:{'X-Context':props.context},signal:controller.signal,cache:'no-store'})
  if(r.ok){
   const blob=await r.blob()
   if(!controller.signal.aborted)url.value=URL.createObjectURL(blob)
  }
 }catch{}
},{immediate:true})
</script>
<template><img v-if="url" :src="url" alt="内镜预览"><span v-else>暂无预览</span></template>
