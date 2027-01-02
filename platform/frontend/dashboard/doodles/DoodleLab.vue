<script setup lang="ts">
import DoodleFrame from './DoodleFrame.vue'
import type { DoodleProps } from './types'
defineProps<DoodleProps>()
</script>
<template>
<DoodleFrame :label="label" :active="active" :disabled="disabled">
  <g transform="rotate(7 160 117)">
    <g class="move" style="--motion:rotate(-13deg)">
      <path d="M139 50h47v44l42 57q16 28-11 32H109q-25-3-12-29l42-60Z" fill="var(--ink)"/>
      <path d="M134 50h47v39l42 57q16 28-11 32H104q-25-3-12-29l42-60Z" fill="#ebfaff"/>
      <rect x="123" y="38" width="69" height="17" rx="7" fill="var(--blue)"/>
      <path d="M128 113q15-8 32 0t26-1l29 40q9 16-7 16H108q-15 0-7-15Z" fill="var(--mint)"/>
      <path class="show" d="M128 113q15-8 32 0t26-1l29 40q9 16-7 16H108q-15 0-7-15Z" fill="var(--gold)"/>
      <path class="shine" d="M143 65v25l-14 19m-8 13-11 18"/>
      <path class="thin" d="M181 69h-16m16 10h-9m9 10h-16"/>
      <circle cx="141" cy="138" r="7" fill="var(--paper)" class="thin"/>
      <circle cx="169" cy="150" r="4" fill="var(--paper)" class="thin"/>
      <circle cx="186" cy="130" r="6" fill="var(--paper)" class="thin"/>
    </g>
  </g>
  <g fill="var(--red)" class="move" style="--motion:translate(-15px,-9px) scale(1.1)">
    <circle cx="111" cy="58" r="10"/><circle cx="139" cy="24" r="5" fill="var(--mint)"/>
  </g>
  <g class="show" fill="var(--gold)"><circle cx="212" cy="43" r="11"/><circle cx="227" cy="72" r="5"/></g>
  <path d="M69 123l-11-8m18-1-7-13m155-8 12-11m-6 21 16-4" class="thin"/>
</DoodleFrame>
</template>
