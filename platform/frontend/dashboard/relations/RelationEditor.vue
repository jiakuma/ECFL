<script setup lang="ts">
import {computed,ref,nextTick,onMounted,onUnmounted,watch} from 'vue'
import {protect} from '../../leave'
import {VueFlow,Handle,BaseEdge,Position,MarkerType,ConnectionMode,getBezierPath,useVueFlow} from '@vue-flow/core'
import type {Connection,Edge,NodeDragEvent,EdgeProps} from '@vue-flow/core'
import '@vue-flow/core/dist/style.css'
import NavLink from '../NavLink.vue'
import OriginalReader from './OriginalReader.vue'
import type {Originals,Target,Original} from './original'
import type {GraphData,Node} from './types'
import {kinds,locked,verb,clone,changes,type State,type Link,type RecordItem} from './graph'

const props=defineProps<{data:GraphData;originals:Originals;initial?:State;history?:RecordItem[];readOnly?:boolean;initialSelection?:string;loadOriginal?:(target:Target)=>Promise<Original>;save:(state:State,entry:RecordItem)=>void|Promise<void>}>()
const {fitView,zoomIn,zoomOut,viewport,connectionStartHandle}=useVueFlow()
const root=ref<HTMLElement>(),review=ref<HTMLDialogElement>(),reader=ref<InstanceType<typeof OriginalReader>>(),historyBox=ref<HTMLDialogElement>()
const palette=(n:Node)=>kinds[n.kind]
const db=new Map(props.data.nodes.map(n=>[n.id,n]))
const name=(id:string)=>db.get(id)?.title||id
const original:LayoutType=Object.fromEntries(props.data.nodes.map(n=>[n.id,{x:n.x*1.24-94,y:n.y*1.22-36}]))
type LayoutType=State['layout']
const activeExam=ref(''),showPending=ref(true)
const levels=['全部','检查与资料','病灶与标本'] as const
const level=ref<typeof levels[number]>('全部')
const base=ref<State>(clone(props.initial||{links:props.data.relations,layout:original}))
const draft=ref<State>(clone(base.value))
const past=ref<State[]>([]),future=ref<State[]>([])
const dirty=computed(()=>JSON.stringify(draft.value)!==JSON.stringify(base.value))
const diff=computed(()=>changes(base.value,draft.value,name))
const selected=ref(props.initialSelection||draft.value.links.find(r=>!r.confirmed)?.id||activeExam.value)
const node=computed(()=>db.get(selected.value))
const edge=computed(()=>draft.value.links.find(r=>r.id===selected.value))
const examList=props.data.nodes.filter(n=>n.kind==='exam')
const deepExams=new Set(props.data.nodes.filter(n=>n.deep).map(n=>n.exam))
const visible=computed(()=>props.data.nodes.filter(n=>{
 if(n.kind==='patient')return true
 const exam=n.kind==='exam'?n.id:n.exam
 if(activeExam.value&&exam!==activeExam.value&&!n.exams?.includes(activeExam.value))return false
 if(level.value==='检查与资料')return !n.deep
 if(level.value==='病灶与标本')return deepExams.has(exam)&&(n.deep||n.kind==='exam'||n.kind==='image')
 return true
}))
const ids=computed(()=>new Set(visible.value.map(n=>n.id)))
const nodes=computed(()=>visible.value.map(n=>({id:n.id,type:'medical',position:{...draft.value.layout[n.id]},data:n,selectable:false})))
const links=computed(()=>draft.value.links.filter(r=>ids.value.has(r.from)&&ids.value.has(r.to)&&(r.confirmed||showPending.value)))
const related=computed(()=>links.value.filter(r=>r.from===selected.value||r.to===selected.value))
const pending=computed(()=>links.value.filter(r=>!r.confirmed))
const edges=computed<Edge[]>(()=>links.value.map(r=>{
 const chosen=selected.value===r.id,protect=locked(r,db)
 const color=chosen?'#148779':r.confirmed?'#9baec6':'#d39131'
 const down=db.get(r.from)?.kind==='result'
 const from=draft.value.layout[r.from],to=draft.value.layout[r.to]
 const vertical=down&&to.y>from.y&&!nodes.value.some(n=>n.position.x===from.x&&n.position.y>from.y&&n.position.y<to.y)
 return {id:r.id,source:r.from,target:r.to,type:'medical',sourceHandle:r.start||(vertical?'bottom':'right'),
  targetHandle:r.end||(down?(vertical?'top':'right'):'left'),
  data:{chosen,protect:protect||props.readOnly,color,pending:!r.confirmed},selectable:false,updatable:chosen&&!protect&&!props.readOnly?'target':false,
  zIndex:chosen?5:0,markerEnd:{type:MarkerType.ArrowClosed,color,width:6,height:6}}
}))
function curve(e:EdgeProps){
 if(e.sourcePosition===Position.Right&&e.targetPosition===Position.Right){
  const x=Math.max(e.sourceX,e.targetX)+40
  return 'M '+e.sourceX+' '+e.sourceY+' C '+x+' '+e.sourceY+' '+x+' '+e.targetY+' '+e.targetX+' '+e.targetY
 }
 return getBezierPath(e)[0]
}
const note=ref(''),notice=ref(''),busy=ref(false),updating=ref(''),failed=ref('')
protect(()=>busy.value?'正在保存关联关系':dirty.value?'关联关系有未保存的修改':'')
let timer:number
function tell(text:string){
 notice.value=text;clearTimeout(timer);timer=window.setTimeout(()=>notice.value='',2400)
}
function fit(){nextTick(()=>requestAnimationFrame(()=>fitView({padding:.085,maxZoom:1.14})))}
function expandAll(){
 activeExam.value=''
 level.value='全部'
 showPending.value=true
 fit()
}
function record(edit:(s:State)=>void){
 if(props.readOnly)return
 if(busy.value)return
 const next=clone(draft.value);edit(next)
 if(JSON.stringify(next)===JSON.stringify(draft.value))return
 past.value.push(draft.value);if(past.value.length>80)past.value.shift()
 future.value=[];draft.value=next
}
function step(redo=false){
 const from=redo?future:past,to=redo?past:future
 if(!from.value.length||busy.value)return
 to.value.push(draft.value);draft.value=from.value.pop()!
 if(!edge.value&&!node.value)selected.value=activeExam.value
}
function arrange(){record(s=>s.layout=clone(original));fit()}
function moved(e:NodeDragEvent){
 record(s=>{for(const n of e.nodes)s.layout[n.id]={...n.position}})
}
function allowed(a:string,b:string,skip=''){
 if(props.readOnly)return false
 const x=db.get(a),y=db.get(b)
 return !!(x&&y&&verb(x,y)&&!draft.value.links.some(r=>r.id!==skip&&r.from===a&&r.to===b))
}
// Vue Flow also validates committed edges when the rendered list changes.
function validateConnection(c:Connection){return 'id' in c||valid(c)}
function valid(c:Connection){
 return allowed(c.source,c.target,updating.value)||(!updating.value&&allowed(c.target,c.source))
}
function join(c:Connection,id=''){
 let {source:a,target:b,sourceHandle:start,targetHandle:end}=c
 const prior=draft.value.links.find(r=>r.id===id)
 if(id&&(!prior||locked(prior,db)||prior.from!==a))return
 if(!id&&!allowed(a,b)){[a,b]=[b,a];[start,end]=[end,start]}
 if(!allowed(a,b,id))return
 const key=id||crypto.randomUUID()
 record(s=>{
  const label=verb(db.get(a)!,db.get(b)!)
  const item:Link={id:key,from:a,to:b,label,start:start||'right',end:end||'left',confirmed:true,manual:true,
    evidence:[prior?'人工改绑，原目标为'+name(prior.to):'手动建立关联']}
  if(prior){
   const i=s.links.findIndex(r=>r.id===id)
   s.links[i]=prior.to===b?{...prior,start:item.start,end:item.end}:item
  }else s.links.push(item)
 })
 selected.value=key
}
function remove(){
 if(props.readOnly)return
 const r=edge.value
 if(!r||locked(r,db))return
 record(s=>s.links=s.links.filter(e=>e.id!==r.id))
 selected.value=r.from
 tell(r.confirmed?'已移除连线，可撤销':'已排除候选，可撤销')
}
function confirmLink(){
 if(props.readOnly)return
 const r=edge.value
 if(!r||r.confirmed)return
 record(s=>{const item=s.links.find(v=>v.id===r.id)!;item.confirmed=true;item.manual=true})
}
function details(id:string){
 const r=draft.value.links.find(v=>v.id===id)
 if(!r)return
 selected.value=id
}
function desc(n:Node){
 const items=draft.value.links.filter(r=>r.confirmed)
 if(n.kind==='image'&&n.fields.some(([k])=>k==='病灶关联')&&!n.subtitle?.includes('张图片'))return items.filter(r=>r.from===n.id).map(r=>name(r.to)).join('、')||'病灶未关联'
 if(n.kind==='specimen')return items.filter(r=>r.to===n.id).map(r=>name(r.from)).join('、')||'未关联病灶'
 if(n.kind==='result')return items.filter(r=>r.to===n.id).map(r=>name(r.from)).join('、')||'未关联标本'
 return n.subtitle
}
const fields=computed(()=>node.value?.fields.map(([k,v])=>{
 if(k==='检查关联'||k==='病灶关联'){
  const kind=k==='检查关联'?'exam':'lesion'
  v=draft.value.links.some(r=>(r.from===selected.value||r.to===selected.value)&&r.confirmed&&db.get(r.from===selected.value?r.to:r.from)?.kind===kind)?'已关联':'未关联'
 }
 return [k,v]
})||[])
const targets=computed(()=>{
 const list:Target[]=[]
 for(const id of edge.value?[edge.value.from,edge.value.to]:[selected.value]){
  const n=db.get(id)
  if(!n)continue
  const sources=n.sources?.length?n.sources:n.source?[{source:n.source,label:n.title,quote:n.quote}]:[]
  for(const [index,source] of sources.entries()){
   const file=props.originals[source.source]
   if(!file||!file.frames.length&&!file.text&&!props.loadOriginal)continue
   const content=['lesion','specimen','result'].includes(n.kind)
   const anchor=content?file.anchors?.[id]:undefined
   const same=list.findIndex(t=>t.file===file&&!content&&!t.content)
   const target={id:sources.length>1?id+'@'+index:id,node:id,label:source.label,file,content,anchor,source:source.source,quote:source.quote}
   if(same<0)list.push(target)
   else list[same]=target
  }
 }
 return list
})
function openSave(){if(props.readOnly)return;failed.value='';note.value='';review.value?.showModal()}
async function commit(){
 if(busy.value||!dirty.value||diff.value.length&&!note.value.trim())return
 busy.value=true
 try{
  const entry={time:new Date().toLocaleString('zh-CN',{hour12:false}),note:note.value.trim(),changes:diff.value.length?[...diff.value]:['调整布局']}
  const state=clone(draft.value)
  for(const r of state.links)if(r.manual&&diff.value.length&&JSON.stringify(r)!==JSON.stringify(base.value.links.find(b=>b.id===r.id)))r.evidence.push(entry.note)
  await props.save(clone(state),entry)
  base.value=state;draft.value=clone(state);past.value=[];future.value=[]
  review.value?.close();tell('已保存')
 }catch(e){failed.value=(e as Error).message||'保存失败，修改已保留，请重试'}finally{busy.value=false}
}
function key(e:KeyboardEvent){
 if(e.target!==document.body&&!root.value?.contains(e.target as HTMLElement))return
 if(root.value?.querySelector('dialog[open]')||(e.target as HTMLElement)?.closest('input,textarea,select,[contenteditable]'))return
 if((e.ctrlKey||e.metaKey)&&['z','y','s'].includes(e.key.toLowerCase())){
  e.preventDefault()
  if(e.key.toLowerCase()==='s'){if(dirty.value)openSave()}
  else step(e.shiftKey||e.key.toLowerCase()==='y')
 }else if(e.key==='Delete'&&edge.value){e.preventDefault();remove()}
}
function leave(e:BeforeUnloadEvent){if(dirty.value){e.preventDefault();e.returnValue=true}}
function screen(){document.fullscreenElement?document.exitFullscreen():root.value?.requestFullscreen()}
watch(activeExam,id=>{if(id&&!deepExams.has(id)&&level.value==='病灶与标本')level.value='全部'})
watch([activeExam,level],()=>{if(!links.value.some(r=>r.id===selected.value)&&!ids.value.has(selected.value))selected.value=activeExam.value;fit()})
watch(showPending,v=>{if(!v&&edge.value&&!edge.value.confirmed)selected.value=activeExam.value})
onMounted(()=>{window.addEventListener('beforeunload',leave);window.addEventListener('keydown',key);window.addEventListener('resize',fit);document.addEventListener('fullscreenchange',fit)})
onUnmounted(()=>{clearTimeout(timer);window.removeEventListener('beforeunload',leave);window.removeEventListener('keydown',key);window.removeEventListener('resize',fit);document.removeEventListener('fullscreenchange',fit)})
</script>
<template>
<section class="editor" ref="root">
 <header class="tools">
  <strong>{{data.patient}}</strong><span class="no">{{data.number}}</span>
  <span role="status">{{notice||(dirty?'有未保存的修改':'')}}</span>
  <div class="spacer"/>
  <button title="Ctrl + Z" :disabled="!past.length" @click="step()">撤销</button>
  <button title="Ctrl + Shift + Z" :disabled="!future.length" @click="step(true)">重做</button>
  <button v-if="!readOnly" @click="arrange">自动布局</button>
  <span class="divider"/>
  <button aria-label="缩小" @click="zoomOut()">−</button><button title="适应画布" @click="fit">{{Math.round(viewport.zoom*100)}}%</button><button aria-label="放大" @click="zoomIn()">＋</button>
  <button @click="screen">全屏</button>
  <button v-if="!readOnly" class="save" :disabled="!dirty||busy" @click="openSave">保存</button>
 </header>
 <div class="body">
  <div class="board">
   <div class="topline">
    <div class="filters" role="group" aria-label="图谱筛选">
     <select v-if="examList.length" aria-label="当前检查" v-model="activeExam"><option value="">全部检查</option><option v-for="n in examList" :key="n.id" :value="n.id">{{n.title}}</option></select>
     <div class="switch"><button v-for="v in levels" :key="v" :aria-pressed="level===v" :class="{on:level===v}" :disabled="v==='病灶与标本'&&!!activeExam&&!deepExams.has(activeExam)" @click="level=v">{{v}}</button></div>
     <label><input type="checkbox" v-model="showPending">显示候选</label>
     <button class="expand" @click="expandAll">展开全部</button>
    </div>
    <div class="spacer"/>
    <span class="lineKey">已确认</span><span class="lineKey dashed">候选</span>
   </div>
   <VueFlow :nodes="nodes" :edges="edges" :nodes-draggable="!readOnly" :delete-key-code="null" :multi-selection-key-code="null" :min-zoom=".08" :max-zoom="2.5"
    :connection-mode="ConnectionMode.Loose" :connect-on-click="false" :connection-radius="47" :is-valid-connection="validateConnection"
    :edge-updater-radius="10" :connection-line-style="{stroke:'#178c7e',strokeWidth:2.5}" :auto-pan-on-connect="false"
    @nodes-initialized="fit" @node-drag-stop="moved" @node-click="selected=$event.node.id" @pane-click="selected=''"
    @edge-click="selected=$event.edge.id" @connect="join($event)" @edge-update-start="updating=$event.edge.id"
    @edge-update="join($event.connection,$event.edge.id)" @edge-update-end="updating=''">
    <template #node-medical="{data:n}">
     <div class="card" :data-node="n.id" :title="n.title" :style="{'--tone':palette(n).color,'--wash':palette(n).wash}"
      :class="{chosen:selected===n.id,person:n.kind==='patient',eligible:connectionStartHandle&&valid({source:connectionStartHandle.nodeId,target:n.id})}">
      <div class="icon"><svg viewBox="0 0 24 24"><path :d="palette(n).icon"/></svg></div>
      <div><b>{{n.title}}</b><small>{{desc(n)}}</small></div>
      <Handle v-for="side in [Position.Left,Position.Right,Position.Top,Position.Bottom]" :key="side" :id="side" type="source" :position="side" :connectable="n.kind!=='patient'&&!(n.kind==='report'&&n.deep)"/>
     </div>
    </template>
    <template #edge-medical="e">
     <BaseEdge :id="e.id" :path="curve(e)" :marker-end="e.markerEnd" :interaction-width="20"
       :style="{stroke:e.data.color,strokeWidth:e.data.chosen?3.5:2.2,strokeDasharray:e.data.pending?'7 5':undefined}"/>
     <g v-if="e.data.chosen&&!e.data.protect" class="cut" :transform="'translate('+getBezierPath(e)[1]+' '+getBezierPath(e)[2]+')'"
       role="button" tabindex="0" aria-label="删除连线" @mousedown.stop @click.stop="remove" @keydown.enter.stop="remove">
      <title>删除连线 · Delete</title><circle r="14"/><path d="M-4 -4L4 4M4 -4L-4 4"/>
     </g>
    </template>
   </VueFlow>
   <footer><span v-for="k in kinds"><i :style="{background:k.color}"/>{{k.name}}</span></footer>
  </div>
  <aside>
   <header><b>{{edge?'关联详情':node?'资料详情':'患者资料'}}</b><div class="spacer"/><NavLink @click="historyBox?.showModal()">修改记录</NavLink></header>
   <template v-if="edge">
    <div class="pair">
     <button @click="selected=edge.from">{{name(edge.from)}}</button>
     <div><i/>{{verb(db.get(edge.from)!,db.get(edge.to)!)||edge.label}}</div>
     <button @click="selected=edge.to">{{name(edge.to)}}</button>
    </div>
    <p class="method" :class="{pending:!edge.confirmed}">{{locked(edge,db)?'系统维护 · 只读':!edge.confirmed?'待核对':edge.manual?'人工关联':'系统自动关联'}}</p>
    <h3>关联依据</h3>
    <p v-for="v in edge.evidence" class="evidence">{{v}}</p>
    <div v-for="t in targets" :key="t.id" class="sources"><span>{{t.label}}</span><NavLink @click="reader?.open(t.id)">{{t.anchor||t.content&&loadOriginal?'定位原件':'查看原件'}}</NavLink></div>
    <div class="actions" v-if="!locked(edge,db)&&!readOnly">
     <button @click="remove">{{edge.confirmed?'解除关联':'排除关联'}}</button>
     <button v-if="!edge.confirmed" class="save" @click="confirmLink">确认关联</button>
    </div>
   </template>
   <template v-else-if="node">
    <h2>{{node.title}}</h2>
    <img v-if="node.image" :src="node.image" alt="原件缩略图"/>
    <dl><template v-for="[k,v] in fields"><dt>{{k}}</dt><dd>{{v}}</dd></template></dl>
    <NavLink v-if="targets.length" @click="reader?.open(node.id)">{{targets[0].anchor||targets[0].content&&loadOriginal?'定位原件':'查看原件'}}</NavLink>
    <h3>关联资料</h3>
    <button v-for="r in related" class="ref" @click="details(r.id)">{{name(r.from===node.id?r.to:r.from)}}<small>{{r.confirmed?'已关联':'候选'}}</small></button>
   </template>
   <template v-else><h2>{{data.patient}}</h2><p>{{data.number}}</p><h3>待核对</h3>
    <button v-for="r in pending" class="ref" @click="details(r.id)">{{name(r.from)}} · {{name(r.to)}}</button>
    <p v-if="!pending.length">暂无待核对关系</p>
   </template>
  </aside>
 </div>
 <dialog ref="review"><form @submit.prevent="commit"><h2>保存修改</h2><p v-for="item in diff">{{item}}</p><p v-if="!diff.length">调整节点布局</p>
  <textarea v-if="diff.length" v-model="note" rows="3" maxlength="500" placeholder="填写核对依据" aria-label="核对依据" required></textarea>
  <p v-if="failed" role="alert">{{failed}}</p><div class="actions"><button type="button" @click="review?.close()">取消</button><button class="save" :disabled="busy||!!diff.length&&!note.trim()">确认保存</button></div>
 </form></dialog>
 <OriginalReader ref="reader" :targets="targets" :patient="data.patient" :number="data.number" :load="loadOriginal"/>
 <dialog ref="historyBox"><header><b>修改记录</b><button @click="historyBox?.close()">关闭</button></header><p v-if="!history?.length">暂无修改记录</p><article v-for="item in history"><small>{{item.time}}</small><p v-for="change in item.changes">{{change}}</p><p>{{item.note}}</p></article></dialog>
</section>
</template>
<style scoped>
.editor{height:calc(100dvh - 100px);min-height:625px;display:flex;flex-direction:column;background:white;border:1px solid #dae4eb;border-radius:16px;overflow:hidden;color:#233e53;font:14px/1.5 'Segoe UI','Microsoft YaHei',sans-serif;--line:#e2eaf0;--accent:#168375}
.editor:fullscreen{height:100dvh;border:0;border-radius:0;min-height:0}
button,textarea,select{font:inherit;color:inherit;border:1px solid #d8e3ec;background:white;cursor:pointer;border-radius:7px;padding:7px 12px;white-space:nowrap}
textarea{width:100%;cursor:text;resize:vertical;white-space:pre-wrap}
button:hover{background:#f0f6f9}button:disabled{opacity:.45;cursor:default}
.save{background:var(--accent);border-color:var(--accent);color:white;padding-inline:19px}.save:hover{background:#116e65}
header,.topline,.actions,footer,.sources{display:flex;align-items:center;gap:10px}
.tools{padding:13px 19px;border-bottom:1px solid var(--line);gap:6px;flex-wrap:wrap}
.tools strong{font-size:16px}.tools strong:before,footer i{content:'';display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--accent);margin-right:8px}
.tools button:not(.save){border-color:transparent;padding:6px 9px}
.no,small{color:#74889c;font-size:13px}.no{margin:0 15px 0 5px}
label{display:flex;align-items:center;gap:5px;margin-left:10px;color:#597087;accent-color:var(--accent)}
.spacer{flex:1}.divider{height:20px;width:1px;background:var(--line)}
.body{display:grid;grid-template-columns:minmax(0,1fr) clamp(276px,22vw,350px);min-height:0;flex:1}
.board{display:flex;flex-direction:column;min-width:0;min-height:0;background:radial-gradient(#dce6ed .85px,transparent .85px) 0 0/19px 19px,#fbfcfe}
.topline{padding:16px 20px 0;font-size:13px;gap:18px;color:#71859a}.switch{padding:3px;background:#edf2f6;border-radius:8px}
.switch button{border:none;padding:5px 12px;background:transparent}.switch .on{background:white;color:#187d72;font-weight:600;box-shadow:0 1px 4px #18365212}
.filters{display:flex;align-items:center;gap:12px;color:#425b73;white-space:nowrap}
.filters label{margin:0}.filters select{padding:7px 10px}.filters .expand{color:var(--accent);font-weight:600}
@media(max-width:1250px){.filters{gap:8px}.switch button{padding-inline:9px}.topline{padding-inline:14px;gap:11px}}
[role=status]{color:#147869}
.lineKey:before{content:'';display:inline-block;width:24px;vertical-align:middle;border-top:2px solid #9baec6;margin-right:7px}.dashed:before{border-top:2px dashed #d39131}
footer{justify-content:center;gap:22px;color:#667d92;font-size:12px;padding:6px 14px 16px}
.board :deep(.vue-flow){flex:1;min-height:0}
.card{position:relative;display:flex;align-items:center;gap:10px;width:188px;height:76px;padding:10px;background:white;border:1.5px solid #d3e1ed;border-radius:13px;box-shadow:0 3px 7px #14395306;cursor:grab}
.card:hover,.card.chosen,.card.eligible{border-color:var(--tone)}
.card.eligible{box-shadow:0 0 0 4px var(--wash)}
.card>div:nth-child(2){flex:1;min-width:0}
.card b,.card small{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.card b{font-size:16px;font-weight:600;color:var(--tone)}.card small{font-size:15px;margin-top:3px}
.icon{background:var(--wash);color:var(--tone);width:32px;height:43px;border-radius:10px;display:grid;place-items:center;flex:none}
.icon svg{width:25px;height:25px;fill:none;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}
.person{width:102px;height:102px;border-radius:50%;padding:10px;margin:0 36px}.person .icon{width:100%;height:100%;border-radius:50%}.person .icon svg{width:38px;height:38px}
.person div:nth-child(2){position:absolute;width:176px;text-align:center;top:114px;left:50%;transform:translateX(-50%)}
.card :deep(.vue-flow__handle){opacity:0;width:14px;height:14px;border-radius:50%;border:2px solid var(--accent);background:white}
.card:hover :deep(.connectable),.card.chosen :deep(.connectable),.eligible :deep(.connectable){opacity:1;cursor:crosshair}
.card :deep(.connectable:hover),.card :deep(.valid){background:var(--accent)}
.board :deep(.vue-flow__edge:hover .vue-flow__edge-path){stroke-width:3.6!important}
.board :deep(.vue-flow__edgeupdater-target){fill:white;stroke:#17897b;stroke-width:2.5;cursor:crosshair}
.cut{pointer-events:all;cursor:pointer}.cut circle{fill:white;stroke:#de8888;stroke-width:1.5}.cut path{stroke:#c64949;stroke-width:2.3;stroke-linecap:round}
.cut:hover circle{fill:#c64949}.cut:hover path{stroke:white}
aside{background:white;border-left:1px solid var(--line);overflow:auto;padding:16px 21px 24px}
aside header{padding-bottom:14px;border-bottom:1px solid var(--line)}header b{font-size:16px}
h2{font-size:20px;margin:18px 0;overflow-wrap:anywhere}h3{font-size:14px;margin:23px 0 12px}
.pair{margin:22px 0 12px}.pair button{display:block;width:100%;padding:12px 14px;text-align:left;font-weight:600}
.pair div{margin-left:22px;display:flex;align-items:center;gap:9px;font-size:13px;color:#678198}
.pair i{height:37px;width:1px;background:#abc1cd;position:relative}.pair i:after{content:'';position:absolute;bottom:0;left:-3px;border:solid #abc1cd;border-width:0 1px 1px 0;transform:rotate(45deg);width:6px;height:6px}
.method{color:#147967;font-size:13px}.pending{color:#a97428}
.evidence{color:#526980;line-height:1.8;font-size:14px;margin:10px 0}
.sources{flex-wrap:wrap}.actions{justify-content:flex-end;border-top:1px solid var(--line);padding-top:20px;margin-top:24px}
.ref{display:flex;justify-content:space-between;width:100%;padding:12px 0;border:0;border-bottom:1px solid var(--line);border-radius:0}
dl{display:grid;grid-template-columns:78px 1fr;gap:14px 8px}dt{color:#70889e}dd{margin:0;overflow-wrap:anywhere}
dialog{color:inherit;border:1px solid var(--line);border-radius:15px;width:460px;padding:24px;max-height:85vh}
dialog header{justify-content:space-between}dialog::backdrop{background:#1e384968}dialog h2{margin-top:0}
article{border-top:1px solid var(--line);margin-top:18px;padding-top:12px}
.sources{justify-content:space-between;border-top:1px solid var(--line);padding:4px 0}
img{max-width:100%;display:block;border-radius:9px;margin:16px auto}
</style>
