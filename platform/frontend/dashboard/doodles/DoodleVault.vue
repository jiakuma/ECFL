<script setup lang="ts">
import DoodleFrame from './DoodleFrame.vue'
import type { DoodleProps } from './types'
defineProps<DoodleProps>()
</script>
<template>
<DoodleFrame :label="label" :active="active" :disabled="disabled">
  <g transform="rotate(4 162 118)">
    <rect x="82" y="57" width="165" height="125" rx="17" fill="var(--ink)"/>
    <rect x="72" y="48" width="165" height="125" rx="17" fill="var(--blue)"/>
    <path class="shine" d="M81 76q0-19 17-19h54"/>
    <rect x="90" y="66" width="126" height="90" rx="9" fill="#233959"/>
    <path d="M111 143V86h59v57Z" fill="var(--paper)"/>
    <path d="M122 99h33m-33 12h19" class="thin"/>
    <circle cx="169" cy="124" r="20" fill="var(--gold)"/><path d="M160 124l7 7 12-14" stroke-width="4"/>
    <g class="move" style="--motion:translateX(-16px) skewY(-10deg) scaleX(.36);transform-origin:left center">
      <rect x="90" y="66" width="126" height="90" rx="9" fill="var(--mint)"/>
      <circle cx="153" cy="110" r="32" fill="var(--paper)"/>
      <circle cx="153" cy="110" r="20" fill="var(--gold)"/>
      <path d="M153 104v14" stroke-width="6"/><circle cx="153" cy="106" r="5" fill="currentColor"/>
      <path d="M201 91v35" stroke-width="7"/>
    </g>
    <g fill="var(--gold)"><rect x="82" y="75" width="17" height="22" rx="4"/><rect x="82" y="127" width="17" height="22" rx="4"/></g>
  </g>
  <g transform="rotate(-9 222 60)">
    <g class="move" style="--motion:translate(18px,-7px)">
      <path d="M207 56V40a16 16 0 0 1 32 0v16" stroke-width="13"/>
      <path d="M207 56V40a16 16 0 0 1 32 0v16" stroke="#fffcf3" stroke-width="6"/>
    </g>
    <rect x="195" y="49" width="56" height="41" rx="8" fill="var(--gold)"/>
    <path d="M223 65v9" stroke-width="6"/>
  </g>
</DoodleFrame>
</template>
