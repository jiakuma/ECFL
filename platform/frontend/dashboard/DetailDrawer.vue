<script setup lang="ts">
import {watch,ref} from 'vue'
const p=defineProps<{open:boolean;title:string}>()
defineEmits<{close:[]}>()
const el=ref<HTMLDialogElement>()
watch(()=>[p.open,el.value] as const,()=>{
 if(p.open&&!el.value?.open)el.value?.showModal()
 else if(!p.open&&el.value?.open)el.value.close()
},{flush:'post'})
</script>
<template>
<dialog ref="el" class="db-drawer" :aria-label="title" @cancel.prevent="$emit('close')" @click.self="$emit('close')">
<section><header><h2>{{title}}</h2><button type="button" aria-label="关闭" @click="$emit('close')">×</button></header><slot/></section>
</dialog>
</template>
