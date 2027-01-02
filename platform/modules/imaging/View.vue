<script setup lang="ts">
import NavLink from '../../frontend/dashboard/NavLink.vue'
import Icon from '../../frontend/Symbol.vue'
import {ref,computed,onActivated,onDeactivated,onBeforeUnmount,watch} from 'vue'
import {api,type Session} from '../../frontend/api'
import Media from './Media.vue'
import Volume from './Volume.vue'
import {inject} from 'vue'
const switchSpace=inject<(org:string)=>void>('workspace.open')
const advanced=ref(false)
type MediaRef={id:number;version:number}
type Study={kind:string;stamp:string;event:string;accession:string;series:{name:string;uid:string;frames:MediaRef[]}[];reports:(MediaRef&{title:string;text:string})[]}
type Pane={study:Study;series:number;index:number;width:number;level:number;scale:number;x:number;y:number}
const props=defineProps<{patient:{id:number;name:string;code:string};session:Session;focusEvent:string}>()
const emit=defineEmits<{navigate:[string,string]}>()
const ctx=props.session.actor+':'+props.session.org
const studies=ref<Study[]>([]),filter=ref(''),error=ref(''),active=ref(false),first=ref<Study>(),panes=ref<Pane[]>([]),origin=ref<Pane>(),side=ref(0)
const modal=ref<HTMLDialogElement>(),report=ref<Study>(),info=ref(true),seriesBar=ref(true)
const cts=computed(()=>studies.value.filter(v=>v.kind==='CT'&&v.series.length))
const current=computed(()=>panes.value[side.value])
const query=ref(''),linked=ref(false)
const listed=computed(()=>studies.value.filter(v=>(!filter.value||filter.value===v.kind)&&[date(v),v.accession,...v.reports.map(r=>r.title)].join(' ').toLowerCase().includes(query.value.trim().toLowerCase())))
const kinds=computed(()=>[...new Set(studies.value.map(x=>x.kind))])
const path=(r:MediaRef)=>props.patient.id+'/'+r.id+'/'+r.version
const date=(s:Study)=>s.stamp?.replace('T',' ')||'日期未明'
const frames=(p:Pane)=>p.study.series[p.series].frames
function source(p:Pane){
  const list=frames(p)
  return 'ct/patient/'+path(list[0])+'?revision='+list.map(f=>f.id+'-'+f.version).sort().join(',')
}
const count=(s:Study)=>s.series.reduce((a,v)=>a+v.frames.length,0)
let seq=0,timer=0,lastFocus='',returnY=0,drag:{p:Pane;x:number;y:number}|undefined
function stop(){
  linked.value=false;advanced.value=false
  panes.value=[];origin.value=undefined;side.value=0;drag=undefined
  if(modal.value?.open)modal.value.close()
  report.value=undefined
}
function back(){stop();if(props.focusEvent)emit('navigate','course','');window.scrollTo(0,returnY)}
function open(s:Study){
  returnY=window.scrollY
  if(!s.series.length){report.value=s;modal.value?.showModal();return}
  origin.value=make(s);panes.value=[origin.value];side.value=0;info.value=window.innerWidth>850;seriesBar.value=info.value
}
function make(s:Study):Pane{return {study:s,series:0,index:0,width:400,level:40,scale:1,x:0,y:0}}
function compare(s:Study){
  if(!first.value){first.value=s;return}
  if(first.value.event===s.event){first.value=undefined;return}
  open(first.value)
  panes.value=[origin.value!,make(s)].sort((a,b)=>a.study.stamp.localeCompare(b.study.stamp))
  first.value=undefined;info.value=false;seriesBar.value=false
}
function sync(p:Pane){
  if(!linked.value||panes.value.length!==2)return
  const other=panes.value.find(q=>q!==p)!
  other.index=Math.round(p.index/Math.max(1,frames(p).length-1)*(frames(other).length-1))
}
function step(p:Pane,amount:number){p.index=Math.max(0,Math.min(frames(p).length-1,p.index+amount));sync(p)}
function begin(e:PointerEvent,p:Pane,i:number){
  side.value=i;drag={p,x:e.clientX-p.x,y:e.clientY-p.y}
  ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
}
function move(e:PointerEvent){if(drag&&e.buttons){drag.p.x=e.clientX-drag.x;drag.p.y=e.clientY-drag.y}}
function reset(p:Pane){Object.assign(p,{width:400,level:40,scale:1,x:0,y:0})}
function key(e:KeyboardEvent){
  const p=current.value
  if(!p||modal.value?.open||advanced.value)return
  if(e.key==='Escape'){back();return}
  if((e.target as HTMLElement)?.matches('select,input'))return
  if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key)){e.preventDefault();step(p,['ArrowLeft','ArrowUp'].includes(e.key)?-1:1)}
}
async function load(focus=false){
  const n=++seq
  try{
    const data:Study[]=await api('imaging/'+props.patient.id,'GET',undefined,ctx)
    if(n!==seq)return
    const changed=JSON.stringify(data)!==JSON.stringify(studies.value)
    if(changed){stop();first.value=undefined;studies.value=data}
    error.value=''
    if(focus&&props.focusEvent){
      const s=data.find(v=>v.event===props.focusEvent)
      if(s)open(s);else error.value='此检查当前无可访问的影像'
    }
  }catch(e:any){if(n===seq){stop();studies.value=[];first.value=undefined;error.value=e.message}}
}
function refresh(){if(active.value)load()}
onActivated(()=>{active.value=true;lastFocus=props.focusEvent;load(true);window.addEventListener('focus',refresh);window.addEventListener('keydown',key);timer=window.setInterval(refresh,12000)})
watch(()=>props.focusEvent,value=>{if(active.value&&value!==lastFocus){lastFocus=value;load(true)}})
function clear(){active.value=false;++seq;stop();first.value=undefined;clearInterval(timer);window.removeEventListener('focus',refresh);window.removeEventListener('keydown',key)}
onBeforeUnmount(clear);onDeactivated(clear)
</script>
<template>
<section v-if="active" class="studyDesk">
<div class="row studyTools"><img alt="" class="pageArt" src="/studio/G08.webp"><button :class="{chosen:!filter}" @click="filter=''">全部检查 {{studies.length}}</button><button v-for="k in kinds" :class="{chosen:filter===k}" @click="filter=k">{{k}}</button><span class="grow"/><NavLink v-if="session.orgs.IDC&&switchSpace" @click="switchSpace('IDC')">公开 CT 阅片 · 数字病理</NavLink><button @click="load()">刷新</button></div>
<p v-if="error" role="alert">{{error}}</p>
<div v-if="studies.length" class="row studySearch"><input type="search" v-model="query" aria-label="查找检查" placeholder="检查号、日期或报告标题"><small>{{listed.length}} 项检查</small><button v-if="filter||query" @click="filter=query=''">清除筛选</button></div>
<p v-if="studies.length&&!listed.length">没有符合条件的检查</p>
<p v-if="first" class="chosen prompt">已选择 {{date(first)}}　请选择另一期 CT <button @click="first=undefined">取消</button></p>
<p v-if="!studies.length&&!error">暂无已发布的检查</p>
<div class="shelf">
<div class="study" v-for="s in listed" :key="s.kind+s.event" :class="{chosen:s===first}">
<div class="thumbnail" :data-kind="s.kind" :class="{reportOnly:!s.series.length}" @click="open(s)"><Media v-if="s.series.length" :ctx="ctx" :path="path(s.series[0].frames[0])+'?thumb=true'" :label="s.kind+'预览'"/><small v-else><Icon :name="s.kind==='病理'?'slide':'file'"/>{{s.kind==='病理'?'未关联切片':'未关联图像'}}</small></div>
<div class="studyMeta"><strong>{{s.kind==='CT'?'CT 检查':s.kind==='病理'?(s.reports[0]?.title||'病理报告'):'消化内镜'}}</strong><time>{{date(s)}}</time><p>检查号　{{s.accession}}</p><small v-if="s.kind==='病理'">{{s.reports.length}} 份报告　·　仅报告原件</small><small v-else>{{s.series.length}} 组　{{count(s)}} {{s.kind==='CT'?'层':'张'}}　·　{{s.reports.length?'已关联报告':'暂无关联报告'}}</small></div>
<div class="row studyAct"><button v-if="s.kind==='CT'&&s.series.length&&cts.length>1" @click="compare(s)">{{first===s?'取消选择':first?'与此期对照':'对照检查'}}</button><button class="primary" @click="open(s)">{{s.series.length?'打开影像':'阅读报告'}}</button></div>
</div></div>
<Teleport to="body">
<Volume v-if="advanced&&current" :ctx="ctx" :title="patient.name+' · '+date(current.study).slice(0,10)" :source="source(current)" @exit="advanced=false"/>
<div class="viewer" v-else-if="current" role="dialog" aria-label="影像阅片" aria-modal="true">
<div class="bar"><NavLink @click="back">返回</NavLink><b>{{patient.name}}</b><span>{{patient.code}}</span><span class="grow"/><small>合成影像 · 仅供演示</small>
<template v-if="panes.length===2"><button :class="{lit:linked}" :aria-pressed="linked" @click="linked=!linked;sync(current)">按比例联动</button><small v-if="linked">仅同步层序，未做配准</small><button @click="panes.reverse();side=1-side">交换左右</button><button @click="linked=false;panes=[origin!];side=0;info=true;seriesBar=true">退出对照</button></template>
<button v-if="panes.length===1&&current.study.kind==='CT'&&frames(current).length>1" class="lit" @click="advanced=true">MPR / 3D</button>
<button @click="seriesBar=!seriesBar">序列</button><button @click="info=!info">报告</button></div>
<div class="bar controls">
<template v-if="current.study.kind==='CT'"><button @click="current.width=400;current.level=40">纵隔窗</button><button @click="current.width=1500;current.level=-600">肺窗</button>
<label>窗宽 {{current.width}} <input type="range" min="1" max="3000" v-model.number="current.width"></label>
<label>窗位 {{current.level}} <input type="range" min="-1200" max="1500" v-model.number="current.level"></label></template>
<span class="grow"/><button @click="current.scale=Math.max(.25,current.scale-.25)">−</button>{{Math.round(current.scale*100)}}%<button @click="current.scale=Math.min(8,current.scale+.25)">＋</button>
<button @click="reset(current)">复位</button></div>
<div v-if="panes.length>1" class="mobile"><button v-for="(p,i) in panes" :class="{lit:side===i}" @click="side=i">{{date(p.study).slice(0,10)}}</button></div>
<div class="main">
<aside v-if="seriesBar"><h4>序列 · {{current.study.series.length}}</h4>
<button v-for="(v,j) in current.study.series" :class="{lit:j===current.series}" @click="current.series=j;current.index=0;sync(current);reset(current)">
<Media :ctx="ctx" :path="path(v.frames[0])+'?thumb=true'" label="序列预览"/>{{current.study.kind}}　{{v.frames.length}} {{current.study.kind==='CT'?'层':'张'}}</button></aside>
<div v-for="(p,i) in panes" :key="p.study.event" class="pane" :class="{selected:side===i}" @click="side=i">
<div class="caption">{{date(p.study)}}　{{p.study.accession}}<small v-if="p.study.kind==='CT'">　W {{p.width}}　L {{p.level}}</small></div>
<div class="screen" @wheel.prevent="step(p,$event.deltaY>0?1:-1)" @pointerdown="begin($event,p,i)" @pointermove="move" @pointerup="drag=undefined" @pointercancel="drag=undefined">
<Media :ctx="ctx" :path="path(frames(p)[p.index])+'?width='+p.width+'&level='+p.level" :style-image="{transform:'translate('+p.x+'px,'+p.y+'px) scale('+p.scale+')',width:'100%',height:'100%'}" :label="p.study.kind+' 第 '+(p.index+1)+' 帧'"/>
</div>
<div class="bar"><button aria-label="上一帧" :disabled="!p.index" @click="step(p,-1)">‹</button><input type="range" class="grow" aria-label="图像位置" min="0" :max="frames(p).length-1" :value="p.index" @input="side=i;p.index=Number(($event.target as HTMLInputElement).value);sync(p)">{{p.index+1}} / {{frames(p).length}}<button aria-label="下一帧" :disabled="p.index===frames(p).length-1" @click="step(p,1)">›</button></div></div>
<aside class="report" v-if="info"><button @click="info=false">收起 ›</button><h4>{{date(current.study)}}</h4>
<p v-if="!current.study.reports.length">暂无关联报告</p>
<div v-for="r in current.study.reports"><h3>{{r.title}}</h3><p>{{r.text}}</p></div>
<NavLink v-if="current.study.reports.length" @click="report=current.study;modal?.showModal()">查看报告原件</NavLink></aside>
</div></div>
<dialog ref="modal"><button @click="modal?.close();report=undefined">关闭</button>
<template v-if="report"><div class="doc" v-for="r in report.reports"><Media :ctx="ctx" :path="path(r)+'?report=true'" label="检查报告"/></div></template></dialog>
</Teleport>
</section>
</template>
<style scoped>
.chosen{background:var(--wash);color:var(--tea)}.prompt{padding:8px 14px}.study{display:grid;grid-template-columns:142px 1fr auto;align-items:center;gap:24px;padding:22px 8px;border-bottom:1px solid var(--line)}.study p{margin:10px 0;color:var(--muted);font-size:14px;overflow-wrap:anywhere}.thumbnail{height:94px;display:grid;place-items:center;background:#101819;border-radius:6px;overflow:hidden;cursor:pointer}.thumbnail :deep(img){height:94px}.thumbnail small{color:white}
.viewer{position:fixed;inset:0;z-index:50;background:#0d1418;color:#dae6e9;display:flex;flex-direction:column;font-size:14px}.bar,.main,.mobile{display:flex;align-items:center;gap:12px}.bar{padding:10px 16px;flex-wrap:wrap;background:#182329}.viewer small{color:#a4bbbf}.viewer button{background:#25343a;color:#e0e9ed}.viewer button:hover,.viewer button.lit{background:#196558;color:white}.controls{background:#111b20}.viewer input{padding:0;max-width:100%;accent-color:#55c6ac}.controls input{vertical-align:middle;width:92px}.main{align-items:stretch;flex:1;min-height:0;gap:3px}aside{width:172px;padding:14px;overflow:auto;line-height:1.8}aside h4{font-weight:400;color:#aec5c8;margin-top:6px}aside button{line-height:1.85}aside :deep(img){margin-bottom:10px}.report{width:min(28%,350px);padding:18px;background:#131e23;white-space:pre-line}.pane{flex:1;min-width:0;display:flex;flex-direction:column;background:black;border:1px solid #354048}.selected{border-color:#54b6a6}.caption{padding:12px;color:#b4ddd5;font:13px monospace}.screen{flex:1;min-height:0;overflow:hidden;display:flex;align-items:center;justify-content:center;cursor:move;touch-action:none}.mobile{display:none}dialog{width:min(90vw,940px);height:90vh;border:0;padding:10px}dialog::backdrop{background:#0008}.doc{height:calc(100% - 45px);overflow:auto}
@media(max-width:850px){.study{grid-template-columns:92px 1fr;gap:12px}.study .row{grid-column:1/-1}.thumbnail,.thumbnail :deep(img){height:76px}.viewer .bar{gap:5px;padding:6px}.bar button{padding:7px}.bar>small{display:none}.pane:not(.selected){display:none}.mobile{display:flex;padding:6px}aside,.report{position:absolute;right:0;bottom:0;max-height:55vh;width:75%;z-index:3;background:#182329}aside:not(.report){left:0;width:125px;max-height:26vh}.controls input{width:62px}.caption{font-size:12px}}
</style>
