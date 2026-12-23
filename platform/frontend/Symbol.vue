<script setup lang="ts">
defineProps<{name:string}>()
const icons:Record<string,string>={
 file:'M5 2.5h9l5 5v14H5z M14 3v5h5 M9 12h6 M9 16h5',
 lab:'M8 3h8 M10 3v7L4 20q0 1 1 1h14q1 0 1-1l-6-10V3 M8 14h8',
 slide:'M3 5h18v14H3Z M7 5v14 M17 12a3 3 0 1 1-6 0a3 3 0 1 1 6 0',
 scan:'M3 9V4h5 M16 4h5v5 M21 15v5h-5 M8 20H3v-5 M17 12a5 5 0 1 1-10 0a5 5 0 1 1 10 0',
 checkList:'M4 4h16v16H4z M8 12l3 3 5-6',
 trend:'M3 19V4 M3 19h18 M6 14l4-5 4 3 6-7',
 person:'M19 21v-2a7 6 0 0 0-14 0v2 M16 7a4 4 0 1 1-8 0a4 4 0 1 1 8 0',
 layers:'M2 8l10-5 10 5-10 5-10-5 M2 12l10 5 10-5 M2 16l10 5 10-5',
 patients:'M14 20v-2a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v2M11.5 7a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0',
 materials:'M3 17V6q0-2 2-2h5l3 3h6q2 0 2 2v1',
 registry:'M4 6a8 3 0 1 0 16 0 8 3 0 1 0-16 0M4 6v12q0 3 8 3t8-3V6',
 projects:'M8 5H6q-2 0-2 2v12q0 2 2 2h12q2 0 2-2V7q0-2-2-2h-2M8 3h8v5H8Z',
 cohorts:'M2 4h20l-8 9v6l-4 2v-8Z',
 datasets:'M3 5q0-2 2-2h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2ZM9 9v12M3 15h18',
 assistant:'M9 18H7l-5 3V6q0-2 2-2h15q2 0 2 2v4M7 9h8M7 13h2',
 governance:'M12 2l8 3v7q0 6-8 10-8-4-8-10V5Z',
 admin:'M5 3h14v7M9 21H5V3M9 8h6M9 12h2',
 IDC:'M3 3h18v18H3Z M3 12h18 M12 3v18 M16 12a4 4 0 1 0-8 0a4 4 0 1 0 8 0',
 panel:'M3 4h18v16H3Z M9 4v16',
 building:'M4 21V4h12v17 M16 10h5v11H2 M8 9h4 M10 7v4 M8 21v-6h4v6',
 arrow:'M5 12h14m-6-6 6 6-6 6',
 next:'M9 6l6 6-6 6',
 exit:'M10 4H4v16h6 M10 12h12m-5-5 5 5-5 5',
 search:'M17 10a7 7 0 1 0-14 0a7 7 0 1 0 14 0 M15 15l6 6',
 check:'M4 12l5 5L20 6',
 logo:'M21 3H11a9 9 0 0 0 0 18h10 M21 7.5H11a4.5 4.5 0 0 0 0 9h10 M11 12h10'
}
const accents:Record<string,string>={
 patients:'M15 4a3.5 3.5 0 0 1 0 6.5M17 14q4 1 4 6',
 materials:'M2 11h20l-2 9H4Z',
 registry:'M4 12c2 4 14 4 16 0',
 projects:'M8 13h8M8 17h5',
 cohorts:'M6 8h12',
 datasets:'M3 9h18',
 assistant:'M19.5 15.5a4 4 0 1 1-8 0 4 4 0 1 1 8 0M18.5 18.5 22 22',
 governance:'M8 12l3 3 5-6',
 admin:'M22 17a5 5 0 1 1-10 0 5 5 0 1 1 10 0M17 14.5V17l2 1'
}
</script>
<template><svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" :stroke-width="name==='logo'?2.6:1.7" stroke-linecap="round" stroke-linejoin="round" width="19" height="19"><path :d="icons[name]||icons.projects"/><path v-if="accents[name]" :d="accents[name]" stroke="var(--icon-accent,#13877a)" stroke-width="2.1"/></svg></template>
