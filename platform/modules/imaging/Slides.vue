<script setup lang="ts">
import NavLink from '../../frontend/dashboard/NavLink.vue'
import {onMounted,onBeforeUnmount,ref} from 'vue'
import OSD from 'openseadragon'
import {api} from '../../frontend/api'
const props=defineProps<{ctx:string}>()
defineEmits<{exit:[];ct:[]}>()
const host=ref<HTMLDivElement>(),choices=ref<{key:string;name:string}[]>([])
const key=ref(''),error=ref(''),zoom=ref(0),bar=ref(0),microns=ref(0)
type Meta={width:number;height:number;objective:number;mpp:number;levels:number}
const meta=ref<Meta>()
let viewer:OSD.Viewer|undefined,epoch=0
function destroy(){epoch++;viewer?.destroy();viewer=undefined;meta.value=undefined;zoom.value=0}
onBeforeUnmount(destroy)
async function open(){
 destroy()
 const token=epoch,base='slides/'+key.value
 error.value=''
 try{
  const m:Meta=await api(base,'GET',undefined,props.ctx)
  if(token!==epoch||!host.value)return
  meta.value=m
  const source=new OSD.TileSource({width:m.width,height:m.height,tileSize:512,tileOverlap:1,minLevel:0,maxLevel:m.levels-1})
  source.getTileUrl=(z,x,y)=>'/api/v1/'+base+'/'+z+'/'+x+'/'+y
  const v=viewer=OSD({element:host.value,showNavigator:true,navigatorPosition:'BOTTOM_RIGHT',navigatorSizeRatio:.22,
   showNavigationControl:false,loadTilesWithAjax:true,ajaxHeaders:{'X-Context':props.ctx},maxZoomPixelRatio:1.1,
   animationTime:.38,visibilityRatio:.55,constrainDuringPan:true,showRotationControl:false})
  function update(){
   const item=v.world.getItemAt(0)
   if(!item)return
   const ratio=item.viewportToImageZoom(v.viewport.getZoom(true))
   zoom.value=ratio*m.objective
   const bound=110*m.mpp/ratio
   const unit=10**Math.floor(Math.log10(bound))
   microns.value=unit*(bound>=5*unit?5:bound>=2*unit?2:1)
   bar.value=microns.value*ratio/m.mpp
  }
  v.addHandler('animation',update)
  v.addHandler('resize',update)
  v.addHandler('open',()=>{if(key.value==='A7RE')v.viewport.zoomBy(1.95,undefined,true);update()})
  v.addHandler('tile-load-failed',()=>{if(token===epoch)error.value='图块加载失败，请重试或重新登录'})
  v.open({tileSource:source})
 }catch(e:any){if(token===epoch)error.value=e.message}
}
function magnify(n:number){
 const item=viewer?.world.getItemAt(0)
 if(item&&meta.value)viewer!.viewport.zoomTo(item.imageToViewportZoom(n/meta.value.objective))
}
onMounted(async()=>{
 const token=epoch
 try{
  choices.value=await api('slides','GET',undefined,props.ctx)
  if(token!==epoch)return
  if(!choices.value.length){error.value='本机尚未安装公开切片';return}
  key.value=choices.value[0].key
  await open()
 }catch(e:any){error.value=e.message}
})
</script>
<template>
<section class="wsi" aria-label="数字病理">
<header><NavLink @click="$emit('exit')">返回</NavLink><b>数字病理</b>
<select aria-label="公开切片" v-model="key" @change="open"><option v-for="s in choices" :value="s.key">{{s.name}}</option></select>
<span class="grow"></span><small>GDC / TCGA-ESCA　·　独立公开样本，仅供研究演示</small><button @click="$emit('ct')">公开 CT</button></header>
<nav><button @click="viewer?.viewport.goHome()">全片</button>
<button v-for="n in [2,5,10,20,40]" :disabled="!meta||n>meta.objective" @click="magnify(n)">{{n}}×</button>
<span class="grow"></span><small>滚轮缩放　拖动平移　右下角导航定位</small></nav>
<div class="stage"><div ref="host" class="slide"></div>
<div v-if="zoom" class="scale"><span :style="{width:bar+'px'}"></span>{{microns>=1000?microns/1000+' mm':microns+' μm'}}</div>
<div v-if="error" role="alert">{{error}} <button v-if="key" @click="open">重试</button></div></div>
<footer v-if="meta">SVS　{{meta.width}} × {{meta.height}} px　·　{{meta.mpp.toFixed(4)}} μm/px　·　扫描 {{meta.objective}}×<span class="grow"></span><b>约 {{zoom.toFixed(1)}}×</b></footer>
</section>
</template>
<style scoped>
.wsi{position:fixed;inset:0;z-index:90;display:flex;flex-direction:column;background:#101b23;color:#dae7ed}
header,nav,footer{position:static;background:#182832;display:flex;align-items:center;gap:10px;padding:10px 18px;flex-wrap:wrap;height:auto}
nav{background:#101b23}footer{font-size:12px;color:#bdd4df}b{color:#76e5cf}
button,select{background:#29404e;color:white;border:0;padding:8px 13px;border-radius:6px}
button:hover{background:#166f68;color:white}button:disabled{opacity:.4}
.stage{position:relative;flex:1;min-height:0}.slide{position:absolute;inset:0}
.scale,[role=alert]{position:absolute;left:18px;bottom:18px;padding:10px 14px;background:#10222ddb;border-radius:6px;text-align:center;font-size:12px}
.scale{pointer-events:none}.scale span{display:block;height:6px;border:solid white;border-width:0 2px 2px;margin:0 auto 5px}
[role=alert]{bottom:50%;background:#852e35}
@media(max-width:700px){header,nav,footer{gap:5px;padding:7px;font-size:12px}nav small{display:none}button,select{font-size:12px;padding:7px}select{max-width:51vw}}
</style>
