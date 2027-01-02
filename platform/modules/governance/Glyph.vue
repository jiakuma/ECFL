<script setup lang="ts">
defineProps<{name:string}>()
const paths:Record<string,string>={
 lock:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3',
 shield:'M12 2 3 6v6q0 6 9 10 9-4 9-10V6zM12 8v4m0 4v.1',
 exclude:'M3 3h18v4H3zM5 7v13h14V7M10 11l4 5m0-5-4 5',
 down:'M5 9l7 7 7-7',
 right:'M9 5l7 7-7 7',
 file:'M5 3h9l5 5v13H5zM14 3v6h5M8 13h8M8 17h5',
 check:'M9 4H5v17h14V4h-4M9 2h6v4H9zM8 13l3 3 5-6',
 alert:'M12 3a9 9 0 1 1-.01 0M12 8v5m0 3v.1',
 scan:'M3 8V3h5m8 0h5v5m0 8v5h-5M8 21H3v-5M7 10h10M7 14h8',
 search:'M10 3a7 7 0 1 1-.01 0M15 15l6 6',
 refresh:'M20 10a8 8 0 1 0-1 6M20 4v6h-6',
 plus:'M10 3a7 7 0 1 1-.01 0M15 15l6 6M7 10h6M10 7v6',
 minus:'M10 3a7 7 0 1 1-.01 0M15 15l6 6M7 10h6',
 expand:'M3 8V3h5m8 0h5v5m0 8v5h-5M8 21H3v-5'
}
</script>
<template><svg class="fileGlyph" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path :d="paths[name]"/></svg></template>
