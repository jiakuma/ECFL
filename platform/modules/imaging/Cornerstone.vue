<script lang="ts">
import {init,RenderingEngine,Enums,volumeLoader,cache,setVolumesForViewports,utilities,metaData,type Types} from '@cornerstonejs/core'
import {init as initTools,ToolGroupManager,Enums as ToolEnums,addTool,WindowLevelTool,ZoomTool,PanTool,LengthTool,CrosshairsTool,TrackballRotateTool,annotation} from '@cornerstonejs/tools'
const tools=[CrosshairsTool,WindowLevelTool,PanTool,ZoomTool,LengthTool]
let ready:Promise<void>|undefined
async function start(){
 // All four panes share a GPU context, including during rapid series changes.
 await init({debug:{statsOverlay:false},rendering:{webGlContextCount:1}})
 await initTools()
 for(const tool of [...tools,TrackballRotateTool])addTool(tool)
}
</script>
<script setup lang="ts">
import {ref,onMounted,onBeforeUnmount,nextTick} from 'vue'
const props=defineProps<{data:Int16Array;meta:{dims:number[];pitch:number[];axis?:number[]}}>()
const uid='ct-'+crypto.randomUUID()
const volumeId='local:'+uid
const ids=['axial','coronal','sagittal','bone'].map(v=>uid+'-'+v)
const panes:HTMLDivElement[]=[]
const names=['轴位','冠状位','矢状位','3D 体渲染']
const colors=['#56e3d1','#ffc879','#bdadff','#ebebeb']
const action=ref(0),loading=ref(true),problem=ref(''),preset=ref('CT-Bone'),activeWindow=ref(0),layout=ref(-1)
const windows:[string,number,number][]=[['肺窗',1500,-600],['纵隔窗',400,40],['骨窗',2000,400]]
const grid=ref<HTMLElement>()
let engine:RenderingEngine|undefined,group:ReturnType<typeof ToolGroupManager.createToolGroup>,alive=true,observer:ResizeObserver|undefined
let images:string[]=[]
const primary={bindings:[{mouseButton:ToolEnums.MouseBindings.Primary}]}
function tool(n:number){
 if(!group)return
 tools.forEach(t=>group!.setToolPassive(t.toolName))
 group.setToolActive(tools[n].toolName,primary)
 action.value=n
}
function windowing(index:number){
 activeWindow.value=index
 const [,w,c]=windows[index]
 for(const id of ids.slice(0,3)){
   const viewport=engine!.getViewport(id) as Types.IVolumeViewport
   viewport.setProperties({voiRange:{lower:c-w/2,upper:c+w/2}})
   viewport.render()
 }
}
function bone(){
 const viewport=engine!.getViewport(ids[3]) as Types.IVolumeViewport
 viewport.setProperties({preset:preset.value})
 viewport.render()
}
function wheel(i:number,e:WheelEvent){
 if(!engine||loading.value)return
 const vp=engine.getViewport(ids[i]) as Types.IVolumeViewport
 if(i===3){const scale=vp.getCamera().parallelScale||1;vp.setCamera({parallelScale:scale*(e.deltaY>0?1.12:.89)})}
 else utilities.scroll(vp,{delta:e.deltaY>0?1:-1,volumeId})
 vp.render()
}
function reset(){engine?.getViewports().forEach(v=>v.resetCamera());windowing(0);bone();engine?.render()}
function focus(i:number){layout.value=layout.value===i?-1:i;nextTick(()=>engine?.resize(true,true))}
function clearMarks(){
 for(const el of panes.slice(0,3)){
   for(const mark of annotation.state.getAnnotations(LengthTool.toolName,el)||[]){
     if(mark.annotationUID)annotation.state.removeAnnotation(mark.annotationUID)
   }
 }
 engine?.render()
}
onMounted(async()=>{
 try{
   await (ready??=start())
   if(!alive)return
   const {dims,pitch,axis=[1,0]}=props.meta
   const [nx,ny,nz]=dims,plane=nx*ny
   // API order runs from superior to inferior. VTK receives increasing patient Z.
   const scalarData=new Int16Array(props.data.length)
   for(let z=0;z<nz;z++)scalarData.set(props.data.subarray(z*plane,(z+1)*plane),(nz-1-z)*plane)
   const [a,b]=axis
   const volume=volumeLoader.createLocalVolume(volumeId,{
     dimensions:[nx,ny,nz],spacing:[pitch[0],pitch[1],pitch[2]],origin:[0,0,0],direction:[a,b,0,-b,a,0,0,0,1],scalarData,
     metadata:{Modality:'CT',FrameOfReferenceUID:uid,SeriesInstanceUID:uid,Columns:nx,Rows:ny,PixelSpacing:[pitch[1],pitch[0]],
      ImageOrientationPatient:[a,b,0,-b,a,0],BitsAllocated:16,BitsStored:16,HighBit:15,PixelRepresentation:1,
      PhotometricInterpretation:'MONOCHROME2',SamplesPerPixel:1,voiLut:[{windowWidth:1500,windowCenter:-600}],VOILUTFunction:'LINEAR'}
   })
   images=[...volume.imageIds]
   // Local volumes give each cached slice the same origin. Record its physical Z.
   images.forEach((imageId,z)=>{
     const plane=metaData.get('imagePlaneModule',imageId)
     utilities.genericMetadataProvider.add(imageId,{type:'imagePlaneModule',
       metadata:{...plane,frameOfReferenceUID:uid,imageOrientationPatient:[a,b,0,-b,a,0],
          imagePositionPatient:[0,0,z*pitch[2]],sliceThickness:pitch[2]}})
   })
   engine=new RenderingEngine(uid)
   const axisNames=[Enums.OrientationAxis.AXIAL,Enums.OrientationAxis.CORONAL,Enums.OrientationAxis.SAGITTAL,Enums.OrientationAxis.CORONAL]
   engine.setViewports(ids.map((viewportId,i)=>({viewportId,element:panes[i],
    type:i===3?Enums.ViewportType.VOLUME_3D:Enums.ViewportType.ORTHOGRAPHIC,
    defaultOptions:{orientation:axisNames[i],background:[0,0,0]}})))
   await setVolumesForViewports(engine,[{volumeId}],ids)
   if(!alive)return
   group=ToolGroupManager.createToolGroup(uid)!
   for(const t of tools)group.addTool(t.toolName,t===CrosshairsTool?{getReferenceLineColor:(id:string)=>colors[ids.indexOf(id)]}:{})
   for(const id of ids.slice(0,3))group.addViewport(id,uid)
   const rotate=ToolGroupManager.createToolGroup(uid+'-3d')!
   rotate.addTool(TrackballRotateTool.toolName)
   rotate.addViewport(ids[3],uid)
   rotate.setToolActive(TrackballRotateTool.toolName,primary)
   reset();tool(0)
   observer=new ResizeObserver(()=>engine?.resize(true,true))
   observer.observe(grid.value!)
 }catch(e){console.error(e);problem.value='开源引擎启动失败，请切换到 MPR 三视图或检查 WebGL 支持'}
 finally{loading.value=false}
})
onBeforeUnmount(()=>{
 alive=false;observer?.disconnect()
 if(group)clearMarks()
 for(const key of [uid,uid+'-3d'])if(ToolGroupManager.getToolGroup(key))ToolGroupManager.destroyToolGroup(key)
 engine?.destroy();engine=undefined
 if(cache.getVolume(volumeId))cache.removeVolumeLoadObject(volumeId)
 for(const image of images)if(cache.getImage(image))cache.removeImageLoadObject(image,{force:true})
})
</script>
<template>
<div class="cs">
<div class="ctools" v-if="!problem&&!loading">
<button v-for="(win,i) in windows" :class="{on:activeWindow===i}" @click="windowing(i)">{{win[0]}}</button>
<i/><button v-for="(s,i) in ['十字定位','调窗','平移','缩放','测距']" @click="tool(i)" :class="{on:action===i}">{{s}}</button>
<button v-if="action===4" @click="clearMarks">清除测距</button>
<span style="flex:1"></span>
<select v-model="preset" @change="bone" aria-label="三维预设"><option value="CT-Bone">3D · 骨骼</option><option value="CT-Soft-Tissue">3D · 软组织</option><option value="CT-AAA">3D · 高密度</option></select>
<button @click="reset">复位</button></div>
<div ref="grid" class="grid" :class="{solo:layout>=0}">
<section v-for="(name,i) in names" :key="name" :class="{large:layout===i,hidden:layout>=0&&i!==layout}">
<div class="target" :ref="el=>{if(el)panes[i]=el as HTMLDivElement}" @contextmenu.prevent @wheel.prevent="wheel(i,$event)"></div>
<span class="label" :style="{color:colors[i]}">{{name}}</span>
<button class="expand" :aria-label="name+'切换布局'" @click="focus(i)">{{layout===i?'四视图':'⛶'}}</button>
</section>
<div class="message" v-if="loading||problem">{{problem||'正在初始化 Cornerstone3D…'}}</div>
</div>
<footer>Cornerstone3D　3.33.5<span>{{meta.dims.join(' × ')}}　·　{{meta.pitch.map(x=>x.toFixed(2)).join(' × ')}} mm</span></footer>
</div>
</template>
<style scoped>
.cs{flex:1;min-height:0;display:flex;flex-direction:column}.ctools,footer{display:flex;align-items:center;padding:7px 12px;gap:7px;background:#10191f;flex-wrap:wrap}.ctools i{height:16px;border-left:1px solid #475965;margin:0 5px}.cs button,.cs select{color:#e4eff1;background:transparent;padding:8px 11px}.cs select{background:#21333e;border:0}.cs button.on,.cs button:hover{background:#235048;color:#91ebd9}.grid{background:#29363d;display:grid;flex:1;min-height:0;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:2px;position:relative;overflow:hidden}.grid section{position:relative;min-height:0;min-width:0;background:black}.target{position:absolute;inset:0;touch-action:none}.label,.cs .expand{position:absolute;top:9px;background:#0c161bb8;border-radius:4px;padding:5px 9px}.label{left:12px;pointer-events:none}.cs .expand{right:12px;font-size:17px;cursor:pointer}.large{grid-column:1/-1;grid-row:1/-1}.hidden{position:absolute!important;visibility:hidden;width:30%;height:30%}.message{position:absolute;inset:0;display:grid;place-items:center;background:#10191f}footer{justify-content:space-between;color:#98b2bc;font-size:12px;padding:9px 18px}@media(max-width:750px){.ctools{gap:3px;padding:4px}.cs button,.cs select{padding:5px}.label{left:4px;font-size:11px}.cs .expand{right:4px}.ctools i{display:none}}
</style>
