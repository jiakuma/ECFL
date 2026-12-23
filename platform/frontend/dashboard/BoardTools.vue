<script setup lang="ts">
import {onMounted,onBeforeUnmount,ref} from 'vue'
const props=defineProps<{target?:HTMLElement;busy?:boolean;updated?:string}>()
const emit=defineEmits<{refresh:[];error:[err:unknown]}>()
const full=ref(false),supported=ref(false)
function sync(){full.value=!!document.fullscreenElement}
async function toggle(){
 try{if(full.value)await document.exitFullscreen();else await (props.target||document.documentElement).requestFullscreen()}
 catch(err){emit('error',err)}
}
onMounted(()=>{supported.value=document.fullscreenEnabled;sync();document.addEventListener('fullscreenchange',sync)})
onBeforeUnmount(()=>document.removeEventListener('fullscreenchange',sync))
</script>
<template><div class="db-tools"><slot/><small v-if="updated">更新于 {{updated}}</small><button type="button" :disabled="busy" @click="$emit('refresh')">{{busy?'刷新中':'刷新'}}</button><button v-if="supported" type="button" @click="toggle">{{full?'退出全屏':'全屏'}}</button></div></template>
