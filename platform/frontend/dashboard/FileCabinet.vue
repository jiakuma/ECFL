<script setup lang="ts">
import NavLink from './NavLink.vue'
import {computed,ref,watch,nextTick,onDeactivated,onBeforeUnmount} from 'vue'
import {theme,duration,type ArchiveFile} from './archive'
import FileDrawer from './FileDrawer.vue'
const props=defineProps<{files:ArchiveFile[];owner:string;stages:string[];categories:string[];linked?:boolean}>()
const emit=defineEmits<{select:[file:ArchiveFile];release:[];read:[file:ArchiveFile,source:Element|undefined]}>()
const stages=computed(()=>[...new Set([...props.stages,...props.files.map(f=>f.stage)])])
const columns=computed(()=>[...new Set([...props.categories,...props.files.map(f=>f.category)])])
const groups=computed(()=>stages.value.map(s=>columns.value.map(c=>props.files.filter(f=>f.stage===s&&f.category===c))))
const scene=ref<HTMLDialogElement>(),drawer=ref<InstanceType<typeof FileDrawer>>()
const row=ref(-1),col=ref(-1),hover=ref([-1,-1])
const files=computed(()=>groups.value[row.value]?.[col.value]||[])
const label=computed(()=>stages.value[row.value]+' · '+columns.value[col.value])
let source:HTMLElement|undefined,token=0
function journey(back=false){
 const model=drawer.value?.scene
 if(!model||!source)return
 const a=source.getBoundingClientRect(),b=model.getBoundingClientRect()
 const dx=a.x+a.width/2-b.x-b.width/2,dy=a.y+a.height/2-b.y-b.height/2
 return model.animate([{transform:'translate('+dx+'px,'+dy+'px) scale('+a.width/(b.width*.75)+')',opacity:.45},{transform:'none',opacity:1}],
 {duration:duration(330),direction:back?'reverse':'normal',easing:'cubic-bezier(.22,.69,.2,1)'}).finished.catch(()=>{})
}
async function enter(r:number,c:number,event:MouseEvent){
 const id=++token
 source=event.currentTarget as HTMLElement
 row.value=r;col.value=c
 await nextTick()
 if(token!==id||!files.value.length)return
 scene.value?.showModal()
 journey()
}
function reset(){
 ++token
 scene.value?.close()
 row.value=col.value=-1
 hover.value=[-1,-1]
}
async function back(){
 const id=++token
 drawer.value?.collapse()
 if(duration(1))await new Promise(resolve=>window.setTimeout(resolve,410))
 if(token!==id)return
 await journey(true)
 if(token===id)reset()
}
watch(()=>JSON.stringify([props.owner,props.files.map(f=>[f.id,f.stage,f.category,f.version])]),reset)
onDeactivated(reset)
onBeforeUnmount(reset)
</script>
<template>
<div class="cabinet-view" :class="{linked}">
<div class="lock-scroll">
<div class="locker" :style="{'--columns':columns.length,'--rows':stages.length}">
<div v-for="(title,c) in columns" :key="title" class="head" :class="{lit:hover[1]===c}" :style="{gridColumn:c+2,...theme(c)}">{{title}}</div>
<template v-for="(stage,r) in stages" :key="stage">
<div class="stage" :style="{gridRow:r+2}" :class="{lit:hover[0]===r}">{{stage}}</div>
<button v-for="(set,c) in groups[r]" :key="columns[c]" type="button" class="door" :style="{gridArea:(r+2)+'/'+(c+2),...theme(c)}"
 :aria-label="stage+' · '+columns[c]+'　'+(set.length?set.length+' 份':'暂无资料')" :disabled="!set.length"
 @mouseenter="hover=[r,c]" @mouseleave="hover=[-1,-1]" @focus="hover=[r,c]" @blur="hover=[-1,-1]" @click="enter(r,c,$event)"><span class="pull"></span></button>
</template>
</div>
</div>
<dialog ref="scene" class="cabinet-scene" :aria-label="label" @cancel.prevent="back" @click.self="back">
<NavLink class="cabinet-return" @click="back" type="button">返回档案柜</NavLink>
<FileDrawer :linked="linked" @read="(file,source)=>emit('read',file,source)" v-if="files.length" ref="drawer" :label="label" :tone="col" :owner="owner" :files="files" @select="emit('select',$event)" @release="emit('release')">
<template v-if="$slots.preview" #preview="slot"><slot name="preview" :file="slot.file"/></template>
<template #actions="{file}"><slot name="actions" :file="file"/></template>
</FileDrawer>
<slot name="tray"/>
</dialog>
</div>
</template>
<style scoped>
.lock-scroll{overflow-x:auto;padding:8px 30px 44px 0}
.cabinet-view{margin:auto;width:min(100%,1360px);font-family:"Segoe UI","Microsoft YaHei",sans-serif}
.locker{position:relative;display:grid;grid-template-columns:84px repeat(var(--columns),minmax(92px,1fr));grid-template-rows:58px repeat(var(--rows),clamp(80px,calc((100vh - 368px)/4),140px));gap:6px 7px;isolation:isolate;min-width:calc(84px + 99px * var(--columns))}
.locker:before{position:absolute;inset:0;content:'';grid-area:2/2/-1/-1;margin:-18px;z-index:-1;border-radius:24px;background:linear-gradient(#9bb0c9,#57738e);border:13px solid #dae6f5;box-shadow:inset 0 5px 8px #1b395c6b,0 -3px 0 #fff,0 0 0 1px #b0c5dd,0 4px 0 #bccfe6,0 9px 0 #a1b7d2,0 13px 0 #879fbc,0 24px 32px -8px #29497663}
.head,.stage{display:flex;align-items:center;justify-content:center;font-size:clamp(17px,1.42vw,22px);font-weight:600;letter-spacing:2px;color:#435f80;transition:.22s}
.head{grid-row:1;padding-bottom:22px}
.stage{grid-column:1;padding-right:30px}
.door{position:relative;background:linear-gradient(172deg,#fff,#f5f9ff 37%,#d8e5f6 92%);border-radius:10px;box-shadow:inset 0 2px 1px #fff,inset 0 -4px 3px #9eb5cf,inset 2px 0 2px #fff,0 3px 4px #1c375888;transition:transform .24s,box-shadow .24s}
.door:after{content:"";position:absolute;inset:6px 6px 9px;border:1px solid #cbd9eb;border-radius:7px;box-shadow:0 1px white,inset 0 1px white;pointer-events:none}
.pull{height:26%;max-height:36px;width:59%;border-radius:8px;background:linear-gradient(#112743,#516e90 50%,#a7bbd0);box-shadow:0 2px 2px #fff,0 -1px 2px #7e98b6;position:relative}
.pull:before{content:'';position:absolute;inset:-3px -4px 44%;border-radius:6px;border:1px solid #95abc6;background:linear-gradient(white,#e8f1fd 42%,#b5c9df 80%,#eff6ff);box-shadow:0 3px 4px #142f54a1}
.door:disabled{background:linear-gradient(#dbe6f3,#c4d3e5);cursor:default;box-shadow:inset 0 2px 4px #7591af8f,inset 0 -2px 1px #b0c2da}
.door:disabled .pull{opacity:.32}
.door:not(:disabled):is(:hover,:focus-visible),.door.picked{z-index:3;transform:translateY(6px) scale(1.045);box-shadow:inset 0 -3px 3px #8caac8,0 -7px 0 #38516f,0 10px 14px #203d6794;background:linear-gradient(#fff,#f9fcff 35%,var(--light))}
.head.lit,.stage.lit{color:var(--deep,#1c58b4);transform:scale(1.08)}

.locker button.door{padding:0;display:flex;align-items:center;justify-content:center;border:none;cursor:pointer}
.locker button.door:disabled{opacity:1;cursor:default}
.locker .head,.locker .stage{font-size:clamp(16px,1.2vw,20px);letter-spacing:1px}
.cabinet-view .cabinet-scene{position:fixed;inset:0;margin:0;width:100vw;height:100vh;max-height:none;max-width:none;padding:0;border:0;border-radius:0;box-shadow:none;background:transparent}
.cabinet-view .cabinet-scene{overscroll-behavior:contain}
.cabinet-scene::backdrop{background:#e5eefce8;backdrop-filter:blur(8px)}
.cabinet-scene[open]{display:flex;align-items:center;justify-content:center}
.cabinet-scene>.files-view{width:min(94vw,1410px);margin-top:4vh}
.cabinet-return{position:absolute;top:3vh;left:3vw;border:none;border-radius:25px;padding:12px 21px;font-weight:600;color:#2a527f;background:white;box-shadow:0 6px 18px #344a7a12;cursor:pointer;z-index:1}
.linked .locker{min-width:calc(72px + 79px * var(--columns));grid-template-columns:74px repeat(var(--columns),minmax(72px,1fr));grid-template-rows:52px repeat(var(--rows),clamp(60px,calc((100vh - 430px)/var(--rows)),130px))}
.linked .lock-scroll{padding-bottom:44px}
@media(max-width:1280px){.linked .locker .head{font-size:15px;letter-spacing:0}}
.linked .cabinet-scene>.files-view{margin-top:-20px}
.linked :deep(.drawer-model){height:min(72vh,710px)}
.linked :deep(.file-index){max-height:70vh}
</style>
