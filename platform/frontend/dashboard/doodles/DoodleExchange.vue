<script setup lang="ts">
import DoodleFrame from './DoodleFrame.vue'
import type { DoodleProps } from './types'
defineProps<DoodleProps>()
</script>
<template>
<DoodleFrame :label="label" :active="active" :disabled="disabled">
  <path d="M80 117Q86 24 225 64M243 122q-84 108-163 13" stroke-dasharray="5 8" stroke-width="3"/>
  <path d="M217 53l12 12-16 4m-119 74-15-10 1 17" fill="currentColor"/>
  <g v-for="i in [0,1]" :key="i" :transform="i?'translate(205 91) rotate(6)':'translate(26 103) rotate(-6)'">
    <rect x="5" y="6" width="83" height="68" rx="12" fill="currentColor"/>
    <rect width="83" height="68" rx="12" :fill="i?'var(--mint)':'var(--blue)'"/>
    <path d="M9 20Q8 9 21 9h40" class="shine"/>
    <path d="M35 15h13v11h11v13H48v11H35V39H24V26h11Z" fill="var(--paper)"/>
    <path d="M16 58h10m30 0h10" class="thin"/>
  </g>
  <g class="move" style="--motion:translate(52px,4px) rotate(22deg)">
    <g transform="rotate(-11 142 62)">
      <rect x="108" y="35" width="62" height="43" rx="6" fill="var(--red)"/>
      <rect x="103" y="30" width="62" height="43" rx="6" fill="var(--gold)"/>
      <path d="M104 35l30 23 30-23M106 70l19-18m36 18-18-18" class="thin"/>
    </g>
  </g>
  <g class="move" style="--motion:translate(-8px,0) rotate(-10deg)">
    <path d="M161 93l31 10q1 36-31 49-32-14-31-49Z" fill="var(--paper)"/>
    <path class="hide" d="M149 119h24m-9-9 9 9-9 9" stroke-width="5"/>
    <path class="show" d="M147 118l10 10 18-21" stroke="#09896e" stroke-width="6"/>
  </g>
</DoodleFrame>
</template>
