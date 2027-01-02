<script setup lang="ts">
import NavLink from '../../frontend/dashboard/NavLink.vue'
import {inject,ref,computed,onUnmounted} from 'vue'
import {protect} from '../../frontend/leave'
import {api} from '../../frontend/api'
const props=defineProps<{ctx:string;importOnly?:boolean}>(),emit=defineEmits(['refresh'])
type Line={id:number;path:string;code:string;name:string;state:string;issue:string;retryable?:number}
const nav=inject<{open:(module:string,id:number)=>void}>('intake.navigation')
const title=ref(''),source=ref(''),parent=ref<number>()
const panel=ref<HTMLDialogElement>(),mode=ref(''),busy=ref(false),msg=ref(''),only=ref(false)
const batches=ref<{id:number;name:string;total:number;failures:number;pending:number;created:string}[]>([])
const lines=ref<Line[]>([]),files=ref<File[]>([]),index=ref<File>(),current=ref(0)
const visible=computed(()=>lines.value.filter(r=>!only.value||r.issue||r.state==='待上传'))
const path=(f:File)=>f.webkitRelativePath?f.webkitRelativePath.split('/').slice(1).join('/'):f.name
let alive=true
onUnmounted(()=>alive=false)
protect(()=>busy.value?'批次正在处理，离开将中断上传':'')
function start(next:string){
  title.value='';source.value='';parent.value=undefined;current.value=0
  panel.value?.showModal()
  mode.value=next;files.value=[];lines.value=[];index.value=undefined;msg.value='';only.value=false
  run(async()=>{batches.value=await api('batches','GET',undefined,props.ctx)})
}
async function run(fn:()=>Promise<void>){
  busy.value=true;msg.value=''
  try{await fn()}catch(e:any){msg.value=e.message}
  finally{busy.value=false}
}
async function send(url:string,file:File,method:string){
  const r=await fetch('/api/v1/batches/'+url,{method,body:file,headers:{'X-Context':props.ctx,'X-ECFL':'demo'}})
  const result=await r.json()
  if(!r.ok)throw Error(typeof result.detail==='string'?result.detail:'文件处理失败')
  return result
}
function pick(e:Event){
  files.value=Array.from((e.target as HTMLInputElement).files||[])
  if(mode.value==='批量导入'){
    lines.value=[]
    if(!title.value)title.value=(files.value[0]?.webkitRelativePath.split('/')[0]||files.value[0]?.name||'').slice(0,120)
    index.value=files.value.find(f=>f.name==='00_批次汇总.xlsx')
  }
}
async function plan(confirm:boolean){
  const list=files.value.filter(f=>f!==index.value)
  if(list.some(f=>f.size>20971520))throw Error('单份文件不能超过 20 MB')
  if(!list.length||list.length>1000)throw Error('每批请选择 1 至 1000 个文件')
  const idx=index.value?await send('index',index.value,'POST'):[]
  const name=title.value.trim()||'文件批次'
  const data=await api('batches/plan','POST',{paths:list.map(path),index:idx,confirm,name,source:source.value,parent:parent.value},props.ctx)
  lines.value=data.items
  if(confirm){current.value=data.id;mode.value='批次明细';await resume()}
}
async function resume(){
  const map=new Map(files.value.map(f=>[path(f),f]))
  for(const row of lines.value){
    if(!alive)break
    const file=map.get(row.path)
    if((row.state==='待上传'||row.retryable)&&file)Object.assign(row,await send('lines/'+row.id,file,'PUT'))
  }
  if(lines.value.some(r=>r.state==='待上传'))msg.value='请重新选择包含待上传文件的原目录'
  emit('refresh')
}
async function detail(id:number){
  current.value=id;mode.value='批次明细';lines.value=[];lines.value=await api('batches/'+id,'GET',undefined,props.ctx)
}
</script>
<template>
<button v-if="!importOnly" @click="start('批次记录')">批次记录</button><button :class="{primary:importOnly}" @click="start('批量导入')">批量导入</button>
<dialog ref="panel" @cancel="busy&&$event.preventDefault()">
<div class="row"><h2>{{mode}}</h2><span class="grow"/><button :disabled="busy" @click="panel?.close()">关闭</button></div>
<p v-if="msg" role="alert">{{msg}}</p>
<template v-if="mode==='批次记录'">
<button v-for="b in batches" :key="b.id" class="history" :disabled="busy" @click="run(()=>detail(b.id))"><span>#{{b.id}}　{{b.name}}</span><small>{{b.total}} 个文件　{{b.failures?'异常 '+b.failures:''}} {{b.pending?'待上传 '+b.pending:''}}　›</small></button>
<p v-if="!batches.length&&!busy">暂无记录</p></template>
<template v-else>
<div class="row" v-if="mode==='批量导入'">
<input v-model="title" maxlength="120" aria-label="批次名称" placeholder="批次名称">
<input v-model="source" maxlength="80" aria-label="数据来源" placeholder="来源科室或系统">
<select v-model="parent" aria-label="补充批次" style="max-width:260px"><option :value="undefined">独立批次</option><option v-for="b in batches" :value="b.id">补充 #{{b.id}} {{b.name}}</option></select>
</div>
<div class="row" v-if="mode==='批量导入'||lines.some(r=>r.state==='待上传'||r.retryable)">
<label>选择文件<input type="file" multiple hidden :disabled="busy" @change="pick"></label>
<label>选择文件夹<input type="file" webkitdirectory multiple hidden :disabled="busy" @change="pick"></label>
<small>{{files.length}} 个文件</small>
<label v-if="mode==='批量导入'">{{index?.name||'添加 Excel / JSON 索引'}}<input type="file" accept=".xlsx,.json" hidden :disabled="busy" @change="index=($event.target as HTMLInputElement).files?.[0];lines=[]"></label>
<span class="grow"/>
<button v-if="mode==='批量导入'" class="primary" :disabled="busy||!files.length" @click="run(()=>plan(lines.length>0))">{{lines.length?'确认导入':'预检'}}</button>
<button v-else class="primary" :disabled="busy||!files.length" @click="run(resume)">继续上传</button>
</div>
<div v-if="lines.length" class="row"><p>{{lines.length}} 项　已导入 {{lines.filter(x=>x.state==='已导入').length}}　异常 {{lines.filter(x=>x.issue).length}}</p><span class="grow"/><NavLink v-if="current&&nav" :disabled="busy" @click="nav.open('governance',current)">进入数据解析</NavLink><button @click="only=!only">{{only?'显示全部':'仅待处理'}}</button></div>
<div class="results"><div class="entry" v-for="r in visible" :key="r.path"><span>{{r.path}}</span><small>{{r.code}} {{r.name}}</small><span :class="{warn:r.issue}">{{r.issue||r.state}}</span></div></div>
</template></dialog>
</template>
<style scoped>
dialog{border:0;border-radius:9px;width:min(960px,96vw);padding:22px 30px;color:var(--ink)}dialog::backdrop{background:#14242a80}
label{color:var(--tea);cursor:pointer;border-bottom:1px solid;padding:8px 0}.row{flex-wrap:wrap}
.history{width:100%;display:flex;justify-content:space-between;padding:18px 0;border-bottom:1px solid var(--line)}
.results{max-height:52vh;overflow:auto}.entry{display:grid;grid-template-columns:2fr 1fr 1fr;gap:10px;padding:14px 0;border-top:1px solid var(--line);overflow-wrap:anywhere;font-size:14px}
.warn{color:#a44b15}
</style>
