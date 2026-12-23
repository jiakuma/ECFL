<script setup lang="ts">
import {ref,computed} from 'vue'
const props=defineProps<{kind:string;section:string;selected:number;entries:{id:number;name:string;version:number;created:string;summary:string}[]}>()
const emit=defineEmits<{open:[id:number]}>()
const listing=ref(false),query=ref('')
const visible=computed(()=>props.entries.filter(v=>v.name.toLowerCase().includes(query.value.trim().toLowerCase())))
function open(id:number){
 listing.value=false
 if(id!==props.selected)emit('open',id)
}
</script>
<template>
<div class="researchWorkspace">
<nav class="workTabs" :aria-label="kind+'工作区'">
<button :aria-pressed="listing" @click="listing=true">{{kind}}列表 <b>{{entries.length}}</b></button>
<button :aria-pressed="!listing" @click="listing=false">{{section}}</button>
<slot v-if="!listing" name="tools"/>
</nav>
<div v-if="listing" class="workList">
<input type="search" :aria-label="'搜索'+kind" :placeholder="'搜索'+kind+'名称'" v-model="query">
<div class="workRow"><span>{{kind}}名称</span><span>版本</span><span>{{kind==='项目'?'成员授权':'样本量'}}</span><span>创建时间</span><span></span></div>
<button class="workRow" v-for="v in visible" :key="v.id" @click="open(v.id)" :aria-current="v.id===selected">
<strong>{{v.name}}</strong><span>V{{v.version}}</span><span>{{v.summary}}</span><span>{{v.created?.replace('T',' ').slice(0,16)}}</span><b>{{v.id===selected?'当前':'查看详情'}}</b>
</button>
<p v-if="!visible.length" class="workEmpty">{{query?'没有匹配的'+kind:'暂无'+kind}}</p>
</div>
<slot v-else/>
</div>
</template>
