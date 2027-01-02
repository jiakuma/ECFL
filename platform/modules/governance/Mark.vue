<script setup lang="ts">
defineProps<{name:string}>()
</script>
<template>
<svg class="emblem" width="32" height="32" viewBox="0 0 40 40" aria-hidden="true">
<g v-if="name==='graph'"><path fill="#57cbb7" d="M18 5a15 15 0 1 0 16 17H18Z"/><path fill="#116e72" d="M18 22h16a16 16 0 0 1-6 11Z"/><path class="lift" fill="#637bea" d="M21 2a16 16 0 0 1 16 17H21Z"/></g>
<g v-if="name==='tasks'"><rect x="7" y="6" width="25" height="31" rx="5" fill="#ffc26b"/><rect x="11" y="10" width="17" height="22" rx="2" fill="#fff7e9"/><rect x="14" y="3" width="11" height="7" rx="3" fill="#d77628"/><path stroke="#d08b53" stroke-width="2" d="M14 16h11m-11 5h7"/><g class="lift"><circle cx="29" cy="29" r="9" fill="#159685"/><path stroke="white" stroke-width="2.5" fill="none" d="m24 29 3 3 6-6"/></g></g>
<g v-if="name==='folder'"><path fill="#4369c6" d="M3 31V9q0-4 4-4h9l5 5h12q4 0 4 4v17Z"/><path fill="#e6edff" d="M8 13h25v18H8Z"/><path class="lift" fill="#7aa4f6" d="M3 17h35l-3 15q0 3-4 3H9q-4 0-4-3Z"/><path stroke="white" stroke-width="2" d="M11 24h10"/></g>
<g v-if="name==='people'"><circle cx="14" cy="11" r="7" fill="#46b5a5"/><circle cx="28" cy="12" r="6" fill="#82a6dd"/><path fill="#4369c6" d="M22 20Q38 17 38 34H24Z"/><path fill="#087f78" d="M2 34Q2 19 14 19T27 34Z"/></g>
</svg>
</template>
