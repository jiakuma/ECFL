<script setup lang="ts">
import DoodleFrame from './DoodleFrame.vue'
import type { DoodleProps } from './types'
defineProps<DoodleProps>()
</script>
<template>
<DoodleFrame :label="label" :active="active" :disabled="disabled">
  <g transform="rotate(-7 147 115)">
    <g class="move" style="--motion:translate(4px,-9px) rotate(11deg)">
      <path d="M142 62V34"/><circle cx="142" cy="30" r="8" fill="var(--gold)"/>
      <rect x="59" y="87" width="175" height="45" rx="15" fill="var(--red)"/>
      <rect x="76" y="57" width="148" height="110" rx="26" fill="var(--ink)"/>
      <rect x="70" y="49" width="148" height="110" rx="25" fill="var(--blue)"/>
      <path class="shine" d="M80 79q0-19 18-20h28"/>
      <rect x="87" y="69" width="114" height="67" rx="18" fill="#223650"/>
      <path stroke="#324963" stroke-width="7" d="M96 89q0-11 16-11h70"/>
      <g stroke="#a8ffea" stroke-width="8">
        <path class="hide" d="M118 94v10m51-10v10"/>
        <path class="show" d="M108 101q9-20 19 0m32 0q9-20 19 0"/>
        <path d="M136 109q8 10 16 0" stroke-width="4"/>
      </g>
      <path class="thin" d="M168 147h26"/><circle cx="101" cy="147" r="4" fill="var(--mint)" class="thin"/>
    </g>
    <path d="M87 160h119l12 12q2 8-9 9H84q-14-2-8-10Z" fill="var(--blue)"/>
    <path d="M109 168h49m7 0h13" class="thin"/>
  </g>
  <g transform="rotate(10 231 56)">
    <path d="M210 72q-12-3-12-16V36q0-14 15-14h34q14 0 14 13v22q0 14-13 14h-22l-17 13Z" fill="var(--mint)"/>
    <path d="M216 46h.1m13 0h.1m13 0h.1" stroke-width="7" class="hide"/>
    <path d="M214 48l10 10 19-24" stroke-width="6" class="show"/>
  </g>
</DoodleFrame>
</template>
