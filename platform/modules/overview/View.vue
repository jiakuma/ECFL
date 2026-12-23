<script setup lang="ts">
import {defineAsyncComponent} from 'vue'
import type {Session} from '../../frontend/api'
defineProps<{session:Session}>()
const Board=defineAsyncComponent(()=>import('./Board.vue'))
</script>
<template><Suspense><Board :session="session"/><template #fallback><p role="status">正在加载总览…</p></template></Suspense></template>
