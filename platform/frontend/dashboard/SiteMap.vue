<script setup lang="ts">
import type {Item} from './charts'
defineProps<{segments:[Item,Item,Item,Item];selected?:string}>()
defineEmits<{select:[item:Item]}>()
const paths=['M92 18C96 37 105 45 102 68','M102 68C100 92 89 100 90 123','M90 123Q93 149 99 178','M99 178Q100 215 123 224']
</script>
<template>
<div class="db-site">
<svg viewBox="0 0 220 272" role="img" aria-label="食管分段示意">
 <path fill="#eff5fd" d="M61 4L51 45 7 67Q-6 105 12 209Q24 242 27 270H190Q196 241 207 213Q227 106 213 67L156 45 146 4Z"/>
 <path fill="#d7e6fa" d="M80 70Q14 80 25 184Q31 196 78 171ZM117 69Q194 71 190 167Q176 186 128 162Z"/>
 <path fill="#f8c6ba" d="M110 210Q134 226 139 198C159 164 209 209 167 239Q142 252 117 237Z"/>
 <path v-for="(d,i) in paths" :key="d" :d="d" fill="none" :stroke="['#6c8cf1','#416ee1','#15ab9a','#f29c59'][i]" stroke-width="19" :opacity="!selected||selected===segments[i].name?1:.35"/>
 <path v-for="y in [68,123,178]" :key="y" :d="'M77 '+y+'h42'" stroke="white" stroke-width="3"/>
</svg>
<div><button type="button" v-for="(s,i) in segments" :key="s.name" :aria-pressed="s.name===selected" @click="$emit('select',s)"><i :style="{background:['#6c8cf1','#416ee1','#15ab9a','#f29c59'][i]}"></i>{{s.name}}<b>{{s.value}}</b></button></div>
</div>
</template>
