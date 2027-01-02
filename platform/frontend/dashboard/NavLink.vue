<script setup lang="ts">
defineProps<{href?:string;disabled?:boolean}>()
</script>
<template>
<a v-if="href&&!disabled" class="ecfl-nav-link" :href="href"><slot/></a>
<button v-else class="ecfl-nav-link" type="button" :disabled="disabled"><slot/></button>
</template>
<style scoped>
.ecfl-nav-link.ecfl-nav-link{display:inline-flex;align-items:center;justify-content:center;gap:0;padding:6px 4px;border:0;border-radius:4px;background:transparent;box-shadow:none;color:var(--link,#285edb);font:inherit;font-weight:500;line-height:1.4;white-space:nowrap;text-decoration:none;text-underline-offset:4px;cursor:pointer}
.ecfl-nav-link.ecfl-nav-link:hover:not(:disabled){background:transparent;color:#1748b4;text-decoration:underline}
.ecfl-nav-link.ecfl-nav-link:focus-visible{outline:2px solid #8cacf0;outline-offset:3px}
.ecfl-nav-link.ecfl-nav-link:disabled{color:var(--muted,#7b8a9b);opacity:.6;cursor:default}
</style>
