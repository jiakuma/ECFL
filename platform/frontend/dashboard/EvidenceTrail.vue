<script setup lang="ts">
defineProps<{steps:{label:string;value:string;missing?:boolean}[]}>()
</script>
<template>
<ol class="db-trail">
<li v-for="(s,i) in steps" :key="i" :class="{missing:s.missing}"><small>{{s.label}}</small><strong>{{s.value}}</strong></li>
</ol>
</template>
<style scoped>
.db-trail{display:flex;list-style:none;gap:15px;margin:14px 0;padding:0}
.db-trail li{flex:1;min-width:0;background:#eef5ff;color:#1954b9;border-radius:9px;padding:10px;position:relative;overflow-wrap:anywhere}
.db-trail li+li:before{position:absolute;content:'›';left:-11px;top:29%;color:#7294c4;font-size:18px}
.db-trail small{display:block;color:#617898;font-size:12px;margin-bottom:5px}
.db-trail strong{font-size:14px}.db-trail .missing{background:#fff5e4;color:#995508}
</style>
