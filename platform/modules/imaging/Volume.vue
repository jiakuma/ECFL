<script setup lang="ts">
import NavLink from '../../frontend/dashboard/NavLink.vue'
import {ref,computed,watch,onMounted,onBeforeUnmount,nextTick,defineAsyncComponent} from 'vue'
const Cornerstone=defineAsyncComponent(()=>import('./Cornerstone.vue'))
import {renderer} from './raycast'
import {api} from '../../frontend/api'
type Meta={dims:number[];pitch:number[];plane:number;count:number;oblique:boolean}
const props=defineProps<{ctx:string;source?:string;title?:string}>()
const emit=defineEmits<{exit:[];slides:[]}>()
const modes=['单层序列','MPR 三视图','3D 旋转','Cornerstone3D']
const names=['轴位','冠状位','矢状位'],axes=[[0,1,2],[0,2,1],[1,2,0]]
const colors=['#55d9c2','#e7b66c','#a89bff']
const presets:[string,number,number][]=[['肺窗',1500,-600],['纵隔窗',400,40],['骨窗',2000,400],['腹窗',350,50]]
const openSource=!props.source&&location.hash!=='#native'&&(location.hash==='#cornerstone'||window.innerWidth>=900)
const mode=ref(openSource?3:1),plane=ref(0),sample=ref(''),error=ref(''),gpuError=ref(''),busy=ref(false)
const choices=ref<(Meta&{key:string;label:string})[]>([])
const tool=ref('定位'),w=ref(1500),l=ref(-600),hu=ref(''),quality=ref(0)
const cross=ref([0,0,0]),meta=ref<Meta>(),rot=ref([.28,.12]),mag=ref(1),playing=ref(false)
const threshold=ref(155),posterior=ref(100)
function preset3d(n:number){quality.value=n;threshold.value=[155,-130,340][n];schedule()}
const resetView=()=>[0,1,2].map(()=>({x:0,y:0,scale:1}))
const views=ref(resetView())
const activePlanes=computed(()=>mode.value===0?[plane.value]:[0,1,2])
const box=ref<HTMLElement>(),three=ref<HTMLCanvasElement>()
const canvases:Record<number,HTMLCanvasElement>={}
const frames:Record<number,HTMLElement>={}
const measures=ref<Record<number,{slice:number;start:number[];end:number[]}>>({})
let voxels=new Int16Array(),gpu:ReturnType<typeof renderer>|undefined,abort:AbortController|undefined
let raf=0,timer=0,poll=0
let drag:{id:number;x:number;y:number;origin:number[]}|undefined
function selectPreset(v:[string,number,number]){w.value=v[1];l.value=v[2];schedule()}
function bind(el:unknown,i:number){if(el)canvases[i]=el as HTMLCanvasElement}
function size(i:number){
 const m=meta.value!,[a,b]=axes[i],v=views.value[i]
 const cw=frames[i].clientWidth,ch=frames[i].clientHeight
 const width=m.dims[a]*m.pitch[a],height=m.dims[b]*m.pitch[b]
 const ratio=Math.min(cw/width,ch/height)*v.scale
 return {x:(cw-width*ratio)/2+v.x,y:(ch-height*ratio)/2+v.y,width:width*ratio,height:height*ratio}
}
function sampleValue(x:number,y:number,z:number){const [nx,ny]=meta.value!.dims;return voxels[x+nx*(y+ny*z)]}
function renderPlane(i:number){
 const canvas=canvases[i],m=meta.value!
 if(!canvas||!frames[i]?.clientWidth)return
 const [a,b,c]=axes[i],nx=m.dims[a],ny=m.dims[b],slice=cross.value[c]
 const {x,y,width,height}=size(i)
 const ctx=canvas.getContext('2d')!
 const dpr=Math.min(2,window.devicePixelRatio)
 canvas.width=Math.round(frames[i].clientWidth*dpr);canvas.height=Math.round(frames[i].clientHeight*dpr)
 ctx.scale(dpr,dpr)
 const buf=document.createElement('canvas');buf.width=nx;buf.height=ny
 const off=buf.getContext('2d')!,pixels=off.createImageData(nx,ny),gain=255/Math.max(1,w.value)
 const stride=[1,m.dims[0],m.dims[0]*m.dims[1]],low=l.value-w.value/2
 for(let j=0,t=0;j<ny;j++){
   let k=slice*stride[c]+j*stride[b]
   for(let u=0;u<nx;u++,k+=stride[a]){
     const val=(voxels[k]-low)*gain
     pixels.data[t++]=val;pixels.data[t++]=val;pixels.data[t++]=val;pixels.data[t++]=255
   }
 }
 off.putImageData(pixels,0,0)
 ctx.drawImage(buf,x,y,width,height)
 const px=(v:number)=>x+(v+.5)*width/nx,py=(v:number)=>y+(v+.5)*height/ny
 function line(color:string,x1:number,y1:number,x2:number,y2:number){
   ctx.strokeStyle=color;ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.stroke()
 }
 if(mode.value===1){
   const sx=px(cross.value[a]),sy=py(cross.value[b])
   ctx.globalAlpha=.7
   line(colors[2-a],sx,y,sx,sy-6);line(colors[2-a],sx,sy+6,sx,y+height)
   line(colors[2-b],x,sy,sx-6,sy);line(colors[2-b],sx+6,sy,x+width,sy)
   ctx.globalAlpha=1
 }
 const mark=measures.value[i]
 if(mark&&mark.slice===slice){
   const [u,v]=mark.start,[q,r]=mark.end
   const length=Math.hypot((u-q)*m.pitch[a],(v-r)*m.pitch[b])
   ctx.lineWidth=2;line('#ffe58d',px(u),py(v),px(q),py(r))
   ctx.fillStyle='#ffe58d';ctx.font='bold 14px Arial'
   for(const [u,v] of [mark.start,mark.end]){ctx.beginPath();ctx.arc(px(u),py(v),3,0,Math.PI*2);ctx.fill()}
   ctx.shadowBlur=4;ctx.shadowColor='black';ctx.fillText(length.toFixed(1)+' mm',Math.max(12,Math.min(px(q)+8,canvas.width/dpr-95)),Math.max(35,py(r)-9))
 }
}
function schedule(){
 cancelAnimationFrame(raf)
 raf=requestAnimationFrame(()=>{
   if(!meta.value||!voxels.length||mode.value===3)return
   if(mode.value===2&&three.value){
     try{
       gpu??=renderer(three.value,voxels,meta.value.dims,meta.value.pitch)
       gpu.paint(rot.value[0],rot.value[1],mag.value,quality.value,!!drag,threshold.value,posterior.value/100)
     }catch(e:any){gpuError.value=e.message}
   }else for(const i of activePlanes.value)renderPlane(i)
 })
}
function reset(){
 if(!meta.value)return
 measures.value={};views.value=resetView();rot.value=[.28,.12];mag.value=1
 posterior.value=100;preset3d(0)
 cross.value=meta.value.dims.map(n=>Math.floor(n/2));hu.value='';schedule()
}
function stop(){clearInterval(timer);playing.value=false}
function play(){
 if(playing.value){stop();return}
 playing.value=true
 timer=window.setInterval(()=>{
   if(!meta.value)return
   const k=axes[plane.value][2];cross.value[k]=(cross.value[k]+1)%meta.value.dims[k];schedule()
 },120)
}
function change(i:number){
 if(i===3){gpu?.dispose();gpu=undefined}
 stop();drag=undefined;mode.value=i;tool.value=i===1?'定位':'平移';gpuError.value=''
 if(i===0&&meta.value)plane.value=meta.value.plane
 nextTick(schedule)
}
function scroll(i:number,n:number){
 if(!meta.value)return
 const k=axes[i][2];cross.value[k]=Math.max(0,Math.min(meta.value.dims[k]-1,cross.value[k]+n))
 plane.value=i;schedule()
}
function zoom(sign:number){
 const scale=(v:number)=>Math.min(8,Math.max(.3,v*Math.pow(1.15,sign)))
 if(mode.value===2)mag.value=scale(mag.value)
 else views.value[plane.value].scale=scale(views.value[plane.value].scale)
 schedule()
}
function coords(e:PointerEvent,i:number){
 const [a,b]=axes[i],m=meta.value!,s=size(i),r=frames[i].getBoundingClientRect()
 const u=(e.clientX-r.left-s.x)/s.width,v=(e.clientY-r.top-s.y)/s.height
 if(u<0||u>=1||v<0||v>=1)return
 return [Math.floor(u*m.dims[a]),Math.floor(v*m.dims[b])]
}
function begin(e:PointerEvent,i:number){
 stop();(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
 if(i!==3)plane.value=i
 const view=views.value[i]
 drag={id:i,x:e.clientX,y:e.clientY,origin:i===3?[...rot.value]:[view.x,view.y,view.scale,w.value,l.value]}
 if(i!==3&&tool.value==='测距'){
   const p=coords(e,i)
   if(!p){drag=undefined;return}
   measures.value[i]={start:p,end:p,slice:cross.value[axes[i][2]]}
 }
 move(e,i)
}
function move(e:PointerEvent,i:number){
 if(i!==3){
   const pair=coords(e,i),[a,b]=axes[i]
   if(pair){
     const p=[...cross.value];p[a]=pair[0];p[b]=pair[1]
     hu.value=sampleValue(p[0],p[1],p[2])+' HU'
     if(drag?.id===i&&tool.value==='定位')cross.value=p
     if(drag?.id===i&&tool.value==='测距')measures.value[i].end=pair
   }else hu.value=''
 }
 if(drag?.id!==i)return
 const dx=e.clientX-drag.x,dy=e.clientY-drag.y,o=drag.origin
 if(i===3)rot.value=[o[0]-dx*.009,Math.min(1.55,Math.max(-1.55,o[1]+dy*.009))]
 else if(tool.value==='平移'){views.value[i].x=o[0]+dx;views.value[i].y=o[1]+dy}
 else if(tool.value==='缩放')views.value[i].scale=Math.max(.3,Math.min(8,o[2]*Math.exp(-dy*.006)))
 else if(tool.value==='调窗'){w.value=Math.max(1,Math.round(o[3]+dx*4));l.value=Math.round(o[4]-dy*3)}
 schedule()
}
function end(){drag=undefined;schedule()}
function destroy(){
 stop();abort?.abort();gpu?.dispose();gpu=undefined;meta.value=undefined;voxels=new Int16Array();cancelAnimationFrame(raf)
}
async function load(){
 destroy();error.value='';busy.value=true
 const ctrl=abort=new AbortController()
 try{
   if(!props.source&&!choices.value.length){
     const list=await api('ct/samples','GET',undefined,props.ctx)
     if(ctrl.signal.aborted)return
     choices.value=list
     if(!list.length)throw Error('未安装公开 CT 序列')
     sample.value=list.find((v:{key:string})=>v.key==='AA7D')?.key||list[0].key
   }
   const path=props.source||'ct/samples/'+sample.value
   const res=await fetch('/api/v1/'+path,{headers:{'X-Context':props.ctx},signal:ctrl.signal})
   if(!res.ok)throw Error((await res.json()).detail||'序列加载失败')
   const data=await res.arrayBuffer()
   if(ctrl.signal.aborted)return
   const m:Meta=JSON.parse(res.headers.get('X-Volume')!)
   if(m.dims.reduce((a,b)=>a*b,1)*2!==data.byteLength)throw Error('影像数据不完整')
   voxels=new Int16Array(data);meta.value=m;plane.value=m.plane
   selectPreset(presets[sample.value==='A8EQ'?1:sample.value==='A8ER'?3:0])
   reset();change(mode.value)
 }catch(e:any){if(!ctrl.signal.aborted)error.value=e.message}
 finally{if(!ctrl.signal.aborted){busy.value=false;await nextTick();schedule()}}
}
function key(e:KeyboardEvent){
 if(e.key==='Escape'&&!document.fullscreenElement){emit('exit');return}
 if((e.target as HTMLElement).matches('select,input'))return
 if(e.key.startsWith('Arrow')){e.preventDefault();scroll(plane.value,['ArrowLeft','ArrowUp'].includes(e.key)?-1:1)}
}
function fullscreen(){if(document.fullscreenElement)document.exitFullscreen();else box.value?.requestFullscreen()}
const observer=new ResizeObserver(schedule)
onMounted(()=>{
 load();observer.observe(box.value!);window.addEventListener('keydown',key)
 poll=window.setInterval(async()=>{
  try{
   const session=await api('session')
   if(!session||session.actor+':'+session.org!==props.ctx)throw Error()
  }catch{destroy();emit('exit');window.dispatchEvent(new Event('expired'))}
 },10000)
})
watch(()=>props.source,load)
onBeforeUnmount(()=>{destroy();observer.disconnect();window.removeEventListener('keydown',key);clearInterval(poll)})
</script>
<template>
<div class="lab" ref="box">
<div class="top"><NavLink @click="emit('exit')">返回</NavLink><b>{{title||'公开 CT'}}</b>
<button v-if="!source" @click="emit('slides')">数字病理</button>
<select v-if="!source" v-model="sample" @change="load" aria-label="公开序列"><option v-for="s in choices" :value="s.key">{{s.label}}　{{s.key}} · {{s.count}} 层</option></select>
<div class="seg"><button v-for="(v,i) in modes" :class="{on:mode===i}" @click="change(i)">{{v}}</button></div>
<span class="fill"></span><small>{{source?'模拟病例':'IDC / TCGA-ESCA'}}　仅供研究演示</small><button @click="fullscreen">全屏</button></div>
<div class="bar" v-if="meta&&mode!==3">
<template v-if="mode!==2"><button v-for="v in presets" :class="{lit:w===v[1]&&l===v[2]}" @click="selectPreset(v)">{{v[0]}}</button>
<span class="sep"/><button v-for="v in mode===1?['定位','调窗','平移','缩放','测距']:['调窗','平移','缩放','测距']" :class="{on:tool===v}" @click="tool=v">{{v}}</button>
<button v-if="Object.keys(measures).length" @click="measures={};schedule()">清除测距</button>
<span class="fill"/><small>W {{w}}　L {{l}}　{{hu}}</small></template>
<template v-else><button v-for="(t,n) in ['骨骼','灰阶','高密度']" :class="{on:quality===n}" @click="preset3d(n)">{{t}}</button><span class="sep"/>
<label>阈值 {{threshold}} HU <input type="range" min="-500" max="950" step="5" v-model.number="threshold" @input="schedule"></label>
<label>后侧裁剪 {{100-posterior}}% <input type="range" min="10" max="100" v-model.number="posterior" @input="schedule"></label><span class="fill"/></template>
<button aria-label="缩小" @click="zoom(-1)">−</button><button aria-label="放大" @click="zoom(1)">＋</button><button @click="reset">复位</button>
</div>
<div class="status" v-if="error||busy">{{error||'正在载入 CT 序列…'}} <button v-if="error" @click="load">重试</button></div>
<Cornerstone v-else-if="meta&&mode===3" :data="voxels" :meta="meta"/>
<div v-else-if="meta" class="stage" :class="{multi:mode===1}">
<div v-for="i in activePlanes" v-show="mode!==2" class="plane" :class="{active:plane===i}" :key="i" :ref="el=>{if(el)frames[i]=el as HTMLElement}" @wheel.prevent="scroll(i,$event.deltaY>0?1:-1)" @pointerdown="begin($event,i)" @pointermove="move($event,i)" @pointerup="end" @pointercancel="end">
<canvas :ref="el=>bind(el,i)"/>
<div class="tag"><strong :style="{color:colors[i]}">{{names[i]}}</strong>　{{cross[axes[i][2]]+1}} / {{meta.dims[axes[i][2]]}}</div>
<div class="corner">{{Math.round(views[i].scale*100)}}%　{{meta.pitch[axes[i][2]].toFixed(2)}} mm</div>
<span class="left">{{i===2?'A':'R'}}</span><span class="right">{{i===2?'P':'L'}}</span>
</div>
<div class="volume" v-show="mode===2" @pointerdown="begin($event,3)" @pointermove="move($event,3)" @pointerup="end" @pointercancel="end" @wheel.prevent="zoom($event.deltaY>0?-1:1)">
<canvas ref="three"/><div v-if="gpuError" class="status">{{gpuError}}</div></div>
</div>
<div v-if="meta&&mode!==3" class="foot">
<template v-if="mode!==2"><button @click="play">{{playing?'暂停':'播放'}}</button><button @click="scroll(plane,-1)">‹</button>
<span>{{names[plane]}}　{{cross[axes[plane][2]]+1}} / {{meta.dims[axes[plane][2]]}}</span>
<input type="range" min="0" :max="meta.dims[axes[plane][2]]-1" v-model.number="cross[axes[plane][2]]" @input="schedule" aria-label="切片位置"><button @click="scroll(plane,1)">›</button></template>
<span v-else>拖动旋转　滚轮缩放</span>
<small>{{meta.dims.join(' × ')}}　{{meta.oblique?'斜冠状采集 · ':''}}原始层距 {{meta.pitch[axes[meta.plane][2]].toFixed(2)}} mm</small></div>
</div>
</template>
<style scoped>
.lab{position:fixed;inset:0;z-index:80;display:flex;flex-direction:column;background:#070b0f;color:#e4ebef;font:14px Arial,"Microsoft YaHei",sans-serif;user-select:none}.top,.bar,.foot,.seg{display:flex;align-items:center;gap:7px}.top,.bar,.foot{background:#172229;padding:10px 16px}.top{gap:16px;border-bottom:1px solid #2d3941}.bar{background:#10191f;padding-block:7px}.lab button,.lab select{background:none;color:inherit;border-radius:5px;padding:8px 12px}.lab select{background:#24343e;border:1px solid #354a52}.lab .on,.lab button:hover{color:#80edda;background:#224842}.lab .lit{color:#6adac8}.seg{background:#0b141b;border-radius:6px;padding:3px}.fill{flex:1}.sep{height:19px;border-left:1px solid #3d494f;margin:0 7px}.lab small{color:#abc0ca;font-size:13px}.stage{flex:1;min-height:0;display:grid;gap:3px;background:#223038}.multi{grid-template-columns:57fr 43fr;grid-template-rows:1fr 1fr}.plane,.volume{min-width:0;min-height:0;position:relative;background:#000;touch-action:none;cursor:crosshair;overflow:hidden}.plane.active{box-shadow:inset 0 0 0 1px #50bcad}.multi .plane:first-child{grid-row:span 2}.plane canvas{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}.tag,.corner,.left,.right{position:absolute;color:#c6dadf;font:13px Consolas,monospace;text-shadow:0 1px 4px black;pointer-events:none}.tag{top:14px;left:16px}.corner{bottom:12px;right:16px}.left,.right{top:50%;color:#87c6cf}.left{left:8px}.right{right:8px}.volume{grid-column:1/-1;cursor:grab}.volume canvas{width:100%;height:100%;object-fit:contain}.status{position:absolute;top:50%;width:100%;text-align:center}.foot{justify-content:center;gap:15px}.foot input{flex:1;max-width:650px;accent-color:#64c8b7}.lab button{white-space:nowrap}
@media(max-width:1000px){.top,.bar,.foot{gap:4px;padding:6px;flex-wrap:wrap}.lab button{padding:7px}.top small,.foot small,.bar small,.sep{display:none}.top select{max-width:60%}.foot{font-size:12px}.multi{grid-template-columns:1fr 1fr;grid-template-rows:58fr 42fr}.multi .plane:first-child{grid-row:auto;grid-column:span 2}.tag,.corner{font-size:11px}.seg{order:4}.lab .foot input{min-width:40px;width:60px}.top b{max-width:60%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.plane .tag,.plane .corner,.plane .left,.plane .right{background:#080e12a6;padding:4px 6px;border-radius:3px}.plane.active:after{content:'';position:absolute;inset:0;box-shadow:inset 0 0 0 1px #48bdaa;pointer-events:none}.plane .tag{left:10px;top:9px}.plane .corner{right:10px;bottom:8px}
.bar label{display:flex;align-items:center;gap:4px;font-size:13px;color:#b3ced6}.bar label input{padding:0;accent-color:#64c8b7;width:105px}
@media(max-width:1100px){.top{gap:5px;flex-wrap:wrap}.top small{display:none}.seg{gap:1px;flex-wrap:wrap}.seg button{padding:7px;font-size:13px}}
</style>
