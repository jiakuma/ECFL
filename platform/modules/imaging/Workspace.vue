<script setup lang="ts">
import {ref,inject,defineAsyncComponent} from 'vue'
import Volume from './Volume.vue'
import type {Session} from '../../frontend/api'
const Slides=defineAsyncComponent(()=>import('./Slides.vue'))
const slides=ref(location.hash==='#pathology')
defineProps<{session:Session}>()
const opened=ref(true),go=inject<(org:string)=>void>('workspace.open')
</script>
<template>
<Slides v-if="opened&&slides" :ctx="session.actor+':'+session.org" @exit="opened=false" @ct="slides=false"/>
<Volume v-else-if="opened" @slides="slides=true"  :ctx="session.actor+':'+session.org" @exit="opened=false"/>
<div v-else class="row"><h1>独立影像样本</h1><span class="grow"/><button @click="go?.('H01')">返回模拟病例</button><button class="primary" @click="slides=false;opened=true">公开 CT 阅片</button><button @click="slides=true;opened=true">数字病理</button></div>
</template>
