<script setup lang="ts">
withDefaults(defineProps<{title:string;selected?:boolean;disabled?:boolean;variant?:'list'|'profile'}>(),{
 selected:false,disabled:false,variant:'list'
})
defineEmits<{select:[]}>()
</script>
<template>
<button type="button" class="db-selection-row" :class="[variant,{selected}]" :aria-pressed="selected" :disabled="disabled" @click="$emit('select')">
 <span class="selectionTitle"><slot name="leading"/><strong>{{title}}</strong></span>
 <span class="selectionEnd"><slot name="status"/><span class="selectionMark" aria-hidden="true"><svg v-if="selected" viewBox="0 0 20 20"><path d="m4 10 4 4 8-9"/></svg></span></span>
 <span v-if="$slots.meta" class="selectionMeta"><slot name="meta"/></span>
 <span v-if="$slots.details" class="selectionDetails"><slot name="details"/></span>
</button>
</template>
<style scoped>
.db-selection-row,#app #main .intake .idCheck button.db-selection-row{box-sizing:border-box;display:grid;grid-template-columns:minmax(0,1fr) auto;gap:7px 14px;align-items:center;width:100%;padding:13px 14px;margin:0;border:1px solid #dfe7ef;border-radius:10px;background:#fff;box-shadow:none;appearance:none;text-align:left;color:#273d54;font:14px/1.5 "Segoe UI","Microsoft YaHei",sans-serif;cursor:pointer;white-space:normal}
.db-selection-row:hover:not(:disabled),#app #main .intake .idCheck button.db-selection-row:hover:not(:disabled){background:#fff;color:#19334d;border-color:#bdcddc}
.db-selection-row.selected,#app #main .intake .idCheck button.db-selection-row.selected{background:#fff;border-color:#dfe7ef}
.db-selection-row:focus-visible,#app #main .intake .idCheck button.db-selection-row:focus-visible{outline:2px solid #6bb1a9;outline-offset:2px}
.db-selection-row:disabled,#app #main .intake .idCheck button.db-selection-row:disabled{opacity:.65;cursor:default}
.selectionTitle{display:flex;align-items:center;gap:9px;min-width:0}
.selectionTitle strong{font-size:14px;font-weight:600;min-width:0;overflow-wrap:anywhere}
.selected .selectionTitle strong{color:#19354e;font-weight:700}
.selectionEnd{display:flex;align-items:center;gap:10px;font-size:12px;color:#687e92;white-space:nowrap}
.selectionMark{box-sizing:border-box;display:grid;place-items:center;width:19px;height:19px;border:1px solid #cfdae4;border-radius:50%;background:white;flex:none}
.selected .selectionMark{border-color:#07877b;background:#07877b}
.selectionMark svg{width:14px;height:14px;fill:none;stroke:#fff;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.selectionMeta,.selectionDetails{grid-column:1/-1;display:flex;flex-wrap:wrap;align-items:center;gap:5px 13px;min-width:0;color:#73879b;font-size:12px;overflow-wrap:anywhere}
.selectionDetails{color:#647b8c;line-height:1.6}
.db-selection-row.profile,#app #main .intake .idCheck button.db-selection-row.profile{padding:16px 18px;gap:12px 18px}
.db-selection-row.profile.selected,#app #main .intake .idCheck button.db-selection-row.profile.selected{padding-bottom:16px}
.profile .selectionTitle strong{font-size:16px;letter-spacing:.02em}
.profile .selectionMeta{display:block}
.profile .selectionDetails{gap:7px 15px;font-size:12px;padding-top:9px;border-top:1px solid #edf2f6}
</style>
