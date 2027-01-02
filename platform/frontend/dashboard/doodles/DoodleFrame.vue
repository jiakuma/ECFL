<script setup lang="ts">
import type { DoodleProps } from './types'
defineProps<DoodleProps>()
</script>
<template>
<button type="button" class="db-doodle" :aria-label="label" :aria-pressed="!!active" :disabled="disabled">
  <svg viewBox="0 0 320 208" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linejoin="round" stroke-linecap="round">
    <path fill="var(--halo,#ffe5bf)" stroke="none" d="M46 107Q39 67 85 53T174 25Q244 11 263 68T244 159Q212 193 136 188T46 107"/>
    <ellipse cx="161" cy="184" rx="102" ry="11" fill="#d5974d" opacity=".44" stroke="none"/>
    <g class="spark" stroke-width="2.5">
      <path fill="#ffbd43" d="M44 56q2 13 12 14-10 2-12 14-2-12-12-14 10-1 12-14Z"/>
      <path fill="#ff7850" d="M267 24q1 10 10 12-9 2-10 12-2-10-10-12 8-2 10-12Z"/>
      <path fill="#52d7b5" d="M266 146q2 13 14 15-12 2-14 16-2-14-13-16 11-2 13-15Z"/>
      <circle cx="59" cy="158" r="4" fill="#ff7551"/><circle cx="285" cy="95" r="4" fill="#ffbf40"/>
    </g>
    <g class="figure"><slot/></g>
  </svg>
</button>
</template>
<style>
.db-doodle{--ink:#17263d;--gold:#ffbf41;--blue:#405df5;--red:#ff7850;--mint:#53d9b5;--paper:#fffdf6;display:block;color:var(--ink);width:100%;padding:0;border:0;background:none;cursor:pointer;border-radius:16px}
.db-doodle svg{display:block;width:100%;height:auto;overflow:visible}
.db-doodle:focus-visible{outline:3px solid var(--blue);outline-offset:2px}
.db-doodle:disabled{opacity:.5;filter:grayscale(.7);cursor:default}
.db-doodle .figure,.db-doodle .spark,.db-doodle .move,.db-doodle .show,.db-doodle .hide{transform-box:fill-box;transform-origin:center;transition:transform .42s cubic-bezier(.22,1.45,.48,1),opacity .24s}
.db-doodle:enabled:hover .figure{transform:translateY(-4px) rotate(-2deg)}
.db-doodle:enabled:active .figure{transform:scale(.96)}
.db-doodle .show,.db-doodle[aria-pressed=true] .hide{opacity:0;transform:scale(.65)}
.db-doodle[aria-pressed=true] .show{opacity:1;transform:scale(1)}
.db-doodle[aria-pressed=true] .spark{transform:scale(1.09) rotate(5deg)}
.db-doodle[aria-pressed=true] .move{transform:var(--motion)}
.db-doodle .shine{stroke:white;stroke-width:5;opacity:.65}
.db-doodle .thin{stroke-width:2.3}
@media(prefers-reduced-motion:reduce){.db-doodle *{transition:none!important;animation:none!important}.db-doodle:enabled:hover .figure{transform:none}}
</style>
