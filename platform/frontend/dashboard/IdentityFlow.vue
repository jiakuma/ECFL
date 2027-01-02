<script setup lang="ts">
import {ref,onMounted,watch} from 'vue'
import {drawIdentityFlow,type IdentityFlowData} from './identityFlow'

const props=defineProps<IdentityFlowData>()
const root=ref<HTMLElement>()
onMounted(()=>{
  const host=root.value!.attachShadow({mode:'open'})
  // Polling may replace the list without changing totals. Preserve pinned categories.
  watch(()=>[...props.counts,props.patients,props.received,props.patientSummary?.new,props.patientSummary?.existing,props.patientSummary?.unrecorded].join('/'),
    ()=>drawIdentityFlow(host,props),{immediate:true})
})
</script>

<template><div ref="root" class="db-identity-flow"/></template>
