<script setup lang="ts">
import {ref} from 'vue'
import RelationEditor from '../../../frontend/dashboard/relations/RelationEditor.vue'
import {sample} from './sample'
import {originals} from './originals'
import type {State,RecordItem} from '../../../frontend/dashboard/relations/graph'
const key='ecfl:relations:library-v1:'+sample.number
const seed=ref(0)
const saved=ref<State>(),history=ref<RecordItem[]>([])
const example=structuredClone(sample)
// Reserve the lower row for CT. Keep positions the user already moved.
const rows:Record<string,number>={patient:362,endo:230,'endo-report':75,'images-a':205,
 'images-b':325,'image-7':445,'lesion-a':205,'lesion-b':325,'sample-a':205,'sample-b':325,
 'result-a':205,'result-b':325,'path-report':445,ct:625,'ct-report':565,'ct-series':685}
try{
 const raw=localStorage.getItem(key)
 if(raw){const data=JSON.parse(raw);saved.value=data.state;history.value=data.history}
}catch{}
for(const n of example.nodes){
 if(n.kind==='exam')n.source=n.id+'-report'
 if(n.id==='ct-series')n.source=n.id
 if(n.kind==='image'&&n.source)n.image=originals[n.source]?.frames[0]
 const y=rows[n.id]
 if(y===undefined)continue
 const pos=saved.value?.layout[n.id]
 if(pos&&pos.y===n.y*1.22-36&&pos.x===n.x*1.24-94)pos.y=y*1.22-36
 n.y=y
}
function save(state:State,entry:RecordItem){
 const records=[entry,...history.value]
 localStorage.setItem(key,JSON.stringify({state,history:records}))
 saved.value=state;history.value=records
}
function reset(){
 if(!confirm('清除本次演示的修改和记录，恢复初始图谱？'))return
 localStorage.removeItem(key);saved.value=undefined;history.value=[];seed.value++
}
</script>
<template>
<main>
 <header class="heading"><svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M8 7h8v18H8m8-9h9"/><circle v-for="[x,y] in [[7,7],[7,25],[25,16]]" :cx="x" :cy="y" r="3" fill="white"/></svg>
 <h1>患者资料关联</h1><span>仿真数据</span><button @click="reset">重置演示</button></header>
 <RelationEditor :key="seed" :data="example" :originals="originals" :initial="saved" :history="history" :save="save"/>
</main>
</template>
<style>
*{box-sizing:border-box}body{margin:0;color:#223b52;background:#f2f6f9;font:14px/1.5 'Segoe UI','Microsoft YaHei',sans-serif}
main{padding:0 22px 18px;max-width:1920px;margin:auto}
.heading{display:flex;height:78px;align-items:center;gap:12px}
.heading svg{width:40px;height:40px;padding:6px;border-radius:11px;color:#198576;background:#dcefe9}
.heading h1{font-size:23px;margin:0}.heading span{color:#6c8094;border:1px solid #d8e3ec;border-radius:5px;font-size:12px;padding:3px 9px}
.heading button{margin-left:auto;background:white;border:1px solid #d6e2ec;border-radius:7px;padding:7px 14px;font:inherit;color:#496078;cursor:pointer}
</style>
