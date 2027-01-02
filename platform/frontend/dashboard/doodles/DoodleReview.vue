<script setup lang="ts">
import DoodleFrame from './DoodleFrame.vue'
import type { DoodleProps } from './types'
defineProps<DoodleProps>()
</script>
<template>
<DoodleFrame :label="label" :active="active" :disabled="disabled">
  <g transform="rotate(-9 142 107)">
    <rect x="81" y="40" width="126" height="151" rx="13" fill="var(--ink)"/>
    <rect x="75" y="34" width="126" height="151" rx="13" fill="var(--mint)"/>
    <rect x="87" y="46" width="102" height="126" rx="5" fill="var(--paper)" stroke-width="2.5"/>
    <path d="M111 54V37h16q0-21 22-11 5 3 4 11h12v17Z" fill="var(--gold)"/>
    <path d="M139 34h1" stroke-width="5"/>
    <path d="M103 76h12m10 0h44m-66 19h12m10 0h34m-56 19h12m10 0h50m-72 19h12m10 0h38m-60 19h12m10 0h37" class="thin"/>
  </g>
  <g class="move" style="--motion:translate(-27px,17px) rotate(-9deg)">
    <path d="M213 127l37 36" stroke-width="25"/><path d="M213 127l37 36" stroke="var(--blue)" stroke-width="17"/>
    <circle cx="188" cy="99" r="48" fill="var(--ink)"/>
    <circle cx="184" cy="94" r="48" fill="var(--gold)"/>
    <circle cx="184" cy="94" r="37" fill="#e8f9ff"/>
    <path d="M155 89q3-18 22-24" class="shine"/>
    <path d="M165 94h8l6-12 8 23 7-11h10" class="hide" stroke="var(--red)" stroke-width="5"/>
    <path d="M166 93l14 14 23-27" class="show" stroke="#09896e" stroke-width="9"/>
  </g>
</DoodleFrame>
</template>
