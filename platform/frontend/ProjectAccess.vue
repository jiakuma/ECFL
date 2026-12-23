<script setup lang="ts">
defineProps<{owner:boolean}>()
</script>
<template>
<section class="accessEmpty">
<img class="accessLock" src="/studio/H04.webp" alt=""><svg viewBox="0 0 192 124" width="166" fill="none" aria-hidden="true" stroke-linejoin="round" stroke-linecap="round">
<ellipse cx="96" cy="110" rx="78" ry="6" fill="#edf2f4"/>
<path d="M22 56h10M27 51v10M148 19h12M154 13v12M57 14h5" stroke="#9cc7be" stroke-width="2"/>
<path d="M39 97V40q0-6 6-6h33l9 9h49q6 0 6 6v48z" fill="#aed5cd" stroke="#4e9489"/>
<g transform="rotate(-8 96 60)">
<rect x="61" y="22" width="68" height="82" rx="4" fill="#fff" stroke="#619c92"/>
<path d="M74 37h22M74 45h42M74 53h30" stroke="#9dbcb8" stroke-width="3"/>
</g>
<path d="M43 105q-4 0-5-5l-6-31q-1-6 5-6h94q5 0 6 5l6 37z" fill="#dfefec" stroke="#4e9489"/>
<path d="M48 79h16" stroke="#77ada5" stroke-width="4"/>
<circle cx="139" cy="87" r="24" fill="#fff" stroke="#fff" stroke-width="7"/>
<circle cx="139" cy="87" r="24" fill="#f9eee1" stroke="#b97c42"/>
<g stroke="#955a2d" stroke-width="2"><rect x="130" y="84" width="18" height="13" rx="3"/><path d="M133 84v-4a6 6 0 0 1 12 0v4m-6 5v3"/></g>
</svg>
<h2>本机构暂无可访问项目</h2>
<p>{{owner?'创建研究项目后，可在这里管理队列、数据集和成员授权。':'请联系项目负责人分配访问权限，授权后刷新项目列表。'}}</p>
</section>
</template>
<style scoped>
.accessEmpty{padding:clamp(44px,10vh,120px) 24px;text-align:center;background:white;border:1px solid var(--line);border-radius:10px}
.accessEmpty h2{margin:14px auto 8px}.accessEmpty p{color:var(--muted);margin:0}
</style>
