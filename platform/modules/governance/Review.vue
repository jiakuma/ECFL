<script setup lang="ts">
import NavLink from '../../frontend/dashboard/NavLink.vue'
import Icon from '../../frontend/Symbol.vue'
import {ref,computed,onMounted,onUnmounted} from 'vue'
import {canLeave,protect} from '../../frontend/leave'
import {api,type Session} from '../../frontend/api'
const props=defineProps<{session:Session;initialState?:string;initialId?:number}>()
const ctx=props.session.actor+':'+props.session.org
type Row={id:number;material:number;patient:{name:string;code:string};method:string;issues:string[];kind:string;state:string;n:number;note:string}
type Field={key:string;value:string;source:string;raw:string;unit:string;code?:string;lower?:string;upper?:string;abnormal?:string;origin?:string}
type Review={id:number;state:string;version:number;person:{name:string;code:string};filename:string;mime:string;parsed:{fields:Field[];flags:string[];text:string;masked:string;method:string};fields:Field[];note:string;history:{version:number;action:string;actor:string;created:string;note:string;fields:string}[];evidence:{path?:string;row?:number;index?:string;labs?:any[]};digest:string}
const rows=ref<Row[]>([]),item=ref<Review>(),q=ref(''),state=ref(props.initialState??'待复核'),flag=ref(false),note=ref(''),error=ref(''),busy=ref(false)
const tab=ref('原件'),url=ref(''),picked=ref(''),sheet=ref<HTMLElement>(),notice=ref('')
const matching=computed(()=>rows.value.filter(r=>(!flag.value||r.issues.length)&&[r.patient.name,r.patient.code,r.kind,r.method,r.note,...r.issues].join(' ').toLowerCase().includes(q.value.trim().toLowerCase())))
const visible=computed(()=>matching.value.filter(r=>!state.value||r.state===state.value))
const stages=computed(()=>['','待复核','已退回','已发布'].map(key=>({
 key, count:key?matching.value.filter(r=>r.state===key).length:matching.value.length
})))
const running=computed(()=>rows.value.filter(r=>['排队中','解析中'].includes(r.state)).length)
const before=ref<string[]>([]),onlyChanged=ref(false)
const changes=computed(()=>item.value?.fields.filter((f,i)=>f.value!==before.value[i]).length||0)
protect(()=>item.value&&(changes.value||note.value.trim())?'复核字段或意见尚未保存':'')
let timer:number,alive=true,seq=0,scroll=0
const call=(path='',method='GET',data?:unknown)=>api('reviews'+path,method,data,ctx)
function clear(){seq++;if(url.value)URL.revokeObjectURL(url.value);url.value='';item.value=undefined;picked.value=''}
async function load(){
  clearTimeout(timer)
  rows.value=await call()
  if(running.value&&alive&&!item.value)timer=window.setTimeout(poll,2500)
}
function poll(){
 if(!alive||item.value)return
 if(busy.value){timer=window.setTimeout(poll,2500);return}
 run(load)
}
async function run(work:()=>Promise<void>){
  error.value='';busy.value=true
  try{await work()}catch(e:any){error.value=e.message}
  finally{busy.value=false}
}

async function show(id:number){
  if(!item.value)scroll=window.scrollY
  clear()
  const turn=seq
  const data=await call('/'+id)
  if(!alive||turn!==seq)return
  before.value=data.fields.map((f:Field)=>f.value);onlyChanged.value=false
  item.value=data;note.value='';tab.value=window.innerWidth<=800&&data.mime==='application/pdf'&&data.parsed.text?.trim()?'识别文本':'原件';window.scrollTo(0,0)
  await original(id,turn)
}
async function original(id:number,turn=seq){
  const res=await fetch('/api/v1/reviews/'+id+'/original',{headers:{'X-Context':ctx}})
  if(res.status===401)window.dispatchEvent(new Event('expired'))
  if(!res.ok)throw Error('原件加载失败')
  const blob=await res.blob()
  if(turn===seq&&alive)url.value=URL.createObjectURL(blob)
}
function back(){if(!canLeave())return;clear();notice.value='';error.value='';if(running.value)poll();requestAnimationFrame(()=>window.scrollTo(0,scroll))}
function highlighted(line:number){
  const range=picked.value.match(/^L(\d+)(?:–L(\d+))?$/)
  return range&&line>=Number(range[1])&&line<=Number(range[2]||range[1])
}
function locate(f:Field){
  picked.value=f.source
  tab.value=f.source.startsWith('L')?'识别文本':'索引'
  requestAnimationFrame(()=>sheet.value?.querySelector('mark')?.scrollIntoView({block:'center'}))
}
async function act(action:string){
  const r=item.value!
  if(['发布','撤回','退回','确认原归属'].includes(action)&&!confirm(action+' '+r.person.code+' 的 '+r.filename+'？'))return
  const res=await call('/'+r.id,'POST',{action,version:r.version,values:r.fields.map(f=>f.value),note:note.value})
  notice.value=action==='保存'?'草稿已保存':res.state
  clear();note.value='';await load();await show(r.id)
}
onMounted(()=>run(async()=>{await load();if(props.initialId)await show(props.initialId)}))
onUnmounted(()=>{alive=false;clearTimeout(timer);clear()})
</script>
<template>
<p role="alert" v-if="error">{{error}}</p>
<template v-if="!item">
<div class="row"><h2>资料复核</h2><small v-if="running">解析中 {{running}}</small><span class="grow"/><button :disabled="busy" @click="run(load)">刷新</button></div>
<div v-if="!error&&rows.length" class="workFilters" role="group" aria-label="按复核状态查看">
<button v-for="(t,i) in stages" :key="t.key" :aria-pressed="state===t.key" @click="state=t.key"><img alt="" :src="'/studio/'+['H01','H03','G04','G03'][i]+'.webp'"><span>{{t.key||'全部资料'}}</span><b>{{t.count}}</b></button>
</div>
<div class="row tools"><input v-model="q" type="search" placeholder="姓名、编号、报告或问题" aria-label="搜索复核资料"><small>{{visible.length}} 份</small><button v-if="q||flag||state!=='待复核'" @click="q='';flag=false;state='待复核'">恢复待复核</button><span class="grow"/>
<label><input type="checkbox" v-model="flag"> 仅有疑点</label>
<select v-model="state" aria-label="复核状态"><option value="">全部状态</option><option v-for="t in ['待复核','已退回','已发布','已撤回','解析失败','解析中','排队中']">{{t}}</option></select></div>
<div class="line head"><span>患者</span><span>资料</span><span>提取方式</span><span>字段</span><span>待核对</span><span>状态</span></div>
<button class="line" v-for="r in visible" :key="r.id" :disabled="!r.method||busy" @click="notice='';run(()=>show(r.id))">
<span>{{r.patient.name}}　<small>{{r.patient.code}}</small></span><b>{{r.kind||'文件 #'+r.material}}</b><span>{{r.method}}</span><span>{{r.n}}</span><span class="warn"><Icon v-if="r.issues.length" name="governance"/>{{r.issues.join('、')||(r.note.startsWith('字段反馈')||!r.method?r.note:'')}}</span><small class="reviewState">{{r.state}}</small></button>
<p v-if="!busy&&!visible.length&&!error">暂无记录</p>
</template>
<template v-else>
<div class="row"><NavLink @click="back" :disabled="busy">复核</NavLink><h1>{{item.person.name}}</h1><small>{{item.person.code}}</small><b>{{item.filename}}</b><span class="grow"/><small>{{item.state}} · v{{item.version}}</small></div>
<div class="work">
<section><div class="row tabs"><button v-for="t in ['原件','识别文本','脱敏预览','索引','历史']" @click="tab=t" :class="{on:tab===t}">{{t}}</button></div>
<div class="row proof" v-if="item.mime==='application/pdf'&&url"><small v-if="tab==='识别文本'">识别结果需核对原件</small><span class="grow"/><NavLink :href="url" target="_blank" rel="noopener noreferrer">单独打开 PDF</NavLink></div>
<button v-if="!url&&!busy" @click="run(()=>original(item!.id))">重新加载原件</button>
<div class="paper" ref="sheet">
<template v-if="tab==='原件'">
<img v-if="item.mime.startsWith('image/')&&url" :src="url" alt="报告原件">
<iframe v-else-if="item.mime==='application/pdf'&&url" :src="url" title="报告原件"></iframe>
<a v-else-if="url" :href="url" :download="item.filename">下载原件</a>
</template>
<template v-if="tab==='识别文本'"><p v-for="(t,i) in item.parsed.text.split('\n')"><small>L{{i+1}}　</small><mark v-if="highlighted(i+1)">{{t}}</mark><template v-else>{{t}}</template></p></template>
<pre v-if="tab==='脱敏预览'">{{item.parsed.masked}}</pre>
<template v-if="tab==='索引'"><p>{{item.evidence.path||item.filename}}</p><p>{{item.evidence.index}} {{item.evidence.row?' · 第 '+item.evidence.row+' 行':''}}</p>
<small>SHA-256　{{item.digest}}</small>
<p v-for="lab in item.evidence.labs"><component :is="picked==='检验明细 第'+lab.row+'行'?'mark':'span'">第 {{lab.row}} 行　{{lab.检查项目}}　{{lab.结果}} {{lab.单位}}　{{lab.异常标记}}</component></p></template>
<template v-if="tab==='历史'"><p v-if="!item.history.length">暂无记录</p>
<details v-for="h in item.history"><summary>v{{h.version}}　{{h.action}}　{{h.actor}}　{{h.created}} UTC</summary><p>{{h.note}}</p><p v-for="f in JSON.parse(h.fields)">{{f.key}}　{{f.value}} {{f.unit}}</p></details></template>
</div></section>
<section><div class="row tabs"><b>{{item.parsed.method}}</b><small>{{item.fields.length}} 个字段</small><label v-if="changes||onlyChanged"><input type="checkbox" v-model="onlyChanged"> 仅本次修改（{{changes}}）</label></div>
<p class="warn" v-if="item.parsed.flags.length">{{item.parsed.flags.join('　·　')}}</p>
<div class="fields"><div class="field" v-for="(f,i) in item.fields" :key="i" v-show="!onlyChanged||f.value!==before[i]" :class="{changed:f.value!==before[i]}">
<button @click="locate(f)">{{f.key}}<small>{{f.code}}{{f.origin}}　{{f.source}}</small></button>
<div><textarea v-if="item.parsed.fields[i].value.length>35||item.parsed.fields[i].value.includes('\n')" v-model="f.value" :aria-label="f.key" rows="6" :disabled="item.state!=='待复核'||busy"/><input v-else v-model="f.value" :aria-label="f.key" :disabled="item.state!=='待复核'||busy"><small v-if="f.value!==item.parsed.fields[i].value">原值 {{item.parsed.fields[i].value}}</small><button v-if="f.value!==before[i]" :disabled="busy" @click="f.value=before[i]">撤销本次修改</button></div><small>{{f.unit}}</small></div></div>
<p v-if="item.note">{{item.note}}</p>
<input class="note" :disabled="busy" v-model="note" placeholder="复核依据或退回原因" maxlength="500">
<div class="row"><span>{{notice}}</span><span class="grow"/>
<template v-if="item.state==='待复核'"><button :disabled="busy" @click="run(()=>act('退回'))">退回</button><button v-if="item.parsed.flags.includes('归属隔离')" :disabled="busy||!note.trim()||!url" @click="run(()=>act('确认原归属'))">确认原归属</button><template v-else><button :disabled="busy" @click="run(()=>act('保存'))">保存</button><button class="primary" :disabled="busy||!url" @click="run(()=>act('发布'))">发布</button></template></template>
<button v-else :disabled="busy" @click="run(()=>act(item!.state==='已发布'?'撤回':'再审'))">{{item.state==='已发布'?'撤回':'再审'}}</button></div>
</section></div>
</template>
</template>
<style scoped>
.proof{padding:5px 0 12px}.proof a{color:var(--tea);font-size:14px}.field.changed{background:#fff8ec;border-left:3px solid #c78937;padding-left:8px}
.field textarea{width:100%;padding:8px;font:inherit;line-height:1.6;border:1px solid var(--line);border-radius:6px}
.row{flex-wrap:wrap}.tools{margin:26px 0}.tools input[type=search]{width:315px}
.line{display:grid;grid-template-columns:1.6fr 1fr 1fr .5fr 1.6fr .65fr;gap:10px;align-items:center;width:100%;border-bottom:1px solid var(--line);padding:16px;text-align:left;font-size:14px;border-radius:0}
.head{background:#f5f8f7;color:var(--muted)}b{color:var(--tea);overflow-wrap:anywhere}.warn{color:#98521c}
.work{display:grid;grid-template-columns:1.18fr 1fr;gap:32px;margin-top:20px;border-top:1px solid var(--line)}
section{min-width:0}.tabs{min-height:64px;gap:5px}.on{color:var(--tea);background:var(--wash)}
.paper,.fields{overflow:auto;overflow-wrap:anywhere}.paper{height:68vh;background:#f4f6f6;padding:12px;line-height:1.6}
.paper img,.note,iframe,.field input{width:100%}iframe{height:98%;border:0}.fields{max-height:48vh}.field{display:grid;grid-template-columns:36% 1fr 52px;align-items:center;gap:6px;padding:6px 0;border-bottom:1px solid var(--line)}
.field button{text-align:left;overflow-wrap:anywhere;font-size:14px}.field small{display:block;font-size:12px;margin:5px 0}
.note{margin:16px 0}pre{white-space:pre-wrap}summary{padding:10px;cursor:pointer}
@media(max-width:800px){.line{grid-template-columns:1fr 1fr}.work{display:block}.paper{height:42vh}.tabs button{padding:8px 5px}.head{display:none}}
@media(max-width:600px){
 .line{grid-template-columns:minmax(0,1fr) auto;padding:12px 2px;overflow-wrap:anywhere}
 .line span:first-child{grid-column:span 2}.line span:nth-child(4)::after{content:" 个字段"}
 .fields{max-height:none}.field{grid-template-columns:minmax(0,1fr) auto}
 .field>button{grid-column:span 2;padding-left:0}.field>div{min-width:0}
 .tabs{flex-wrap:wrap}.paper{height:36vh}
}
</style>
