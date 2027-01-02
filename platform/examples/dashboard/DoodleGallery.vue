<script setup lang="ts">
import { ref } from 'vue'
import { DoodleAssistant, DoodleFolder, DoodleReview, DoodleLab, DoodleVault, DoodleExchange } from '../../frontend/dashboard'
const scenes = [
  [DoodleAssistant, '智能助手', '唤醒助手', '待机', '#ffdfc6'],
  [DoodleFolder, '患者档案', '抽出原件', '收回原件', '#c8eee3'],
  [DoodleReview, '资料核验', '核对报告', '重新核对', '#ffdfab'],
  [DoodleLab, '科研实验', '混合试剂', '恢复原样', '#d9e4ff'],
  [DoodleVault, '数据保险箱', '打开保险箱', '锁好保险箱', '#ffe1bd'],
  [DoodleExchange, '跨院协作', '发送申请', '收回申请', '#d3efe5']
] as const
const active = ref(scenes.map(()=>false))
function toggle(i:number){active.value[i]=!active.value[i]}
</script>
<template>
<section class="sketch">
  <header><h2>手绘动效</h2><button type="button" @click="active.fill(false)">全部复位</button></header>
  <div class="sheet">
    <article v-for="([component,title,start,stop,color],i) in scenes" :key="title" :style="{'--halo':color}">
      <component :is="component" :label="title" :active="active[i]" @click="toggle(i)"/>
      <footer><strong>{{title}}</strong><button type="button" :aria-pressed="active[i]" @click="toggle(i)">{{active[i]?stop:start}}</button></footer>
    </article>
  </div>
</section>
</template>
<style scoped>
.sketch{max-width:1460px;margin:22px auto;color:#17263d;font:16px/1.5 "Microsoft YaHei",sans-serif}
header,footer{display:flex;justify-content:space-between;align-items:center}
header{margin:0 0 16px}
h2{font-size:22px;margin:0}
.sheet{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:20px}
article{background:radial-gradient(#ddcfb8 1px,transparent 1.2px) center/15px 15px,#fffaf0;border:2px solid #17263d;border-radius:22px;box-shadow:3px 4px #17263d;overflow:hidden}
.db-doodle{max-width:390px;margin:0 auto;padding:4px 10px;box-sizing:border-box;outline-offset:-6px}
footer{background:#fffdf7;padding:12px 20px;border-top:2px solid #17263d;font-size:18px}
header button,footer button{border:2px solid #17263d;box-shadow:2px 2px #17263d;background:#fffdf7;color:inherit;border-radius:12px;padding:6px 16px;font:600 14px/1.4 "Microsoft YaHei",sans-serif;cursor:pointer}
footer button{background:#ffcb59}
footer button[aria-pressed=true]{background:#62dfbe}
header button:hover,footer button:hover{transform:translateY(-2px)}
header button:active,footer button:active{transform:translate(2px,2px);box-shadow:none}
</style>
