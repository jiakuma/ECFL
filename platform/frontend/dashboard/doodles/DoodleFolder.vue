<script setup lang="ts">
import DoodleFrame from './DoodleFrame.vue'
import type { DoodleProps } from './types'
defineProps<DoodleProps>()
</script>
<template>
<DoodleFrame :label="label" :active="active" :disabled="disabled">
  <g transform="rotate(-4 160 120)">
    <path d="M68 173 57 66q-1-11 9-11h48l14 12h113q12 0 10 12l-4 94Z" fill="var(--red)"/>
    <g class="move" style="--motion:translateY(-23px) rotate(7deg)">
      <path d="M90 154 84 49l121-3 26 21-2 98Z" fill="#bed7ff"/>
      <path d="M94 160V50h104l22 22v85Z" fill="var(--paper)"/>
      <path d="M198 50v22h22" fill="#ccddfa"/>
      <path d="M109 71h43m-43 11h64" class="thin"/>
      <path d="M108 106h17l7-10 9 19 11-25 8 16h32" stroke="#ed6745"/>
    </g>
    <g class="move" style="--motion:translateY(8px) scaleY(.83);transform-origin:center bottom">
      <path fill="var(--ink)" d="M56 111h205l-14 64q-2 12-17 12H87q-12 0-14-10Z"/>
      <path fill="var(--gold)" d="M52 104q-3-12 9-12h52l14 13h123q14 0 11 13l-15 51q-3 11-14 11H83q-13 0-15-11Z"/>
      <path class="shine" d="M76 118h151"/>
      <rect x="113" y="127" width="82" height="38" rx="7" fill="var(--paper)"/>
      <path fill="var(--red)" d="M149 133h10v8h8v10h-8v8h-10v-8h-8v-10h8Z" stroke-width="2.3"/>
    </g>
  </g>
  <g class="show"><circle cx="220" cy="159" r="27" fill="var(--mint)"/><path d="M207 160l9 8 16-20" stroke-width="6"/></g>
</DoodleFrame>
</template>
