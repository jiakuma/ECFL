<script setup lang="ts">
import {computed,ref,useId,onMounted,onBeforeUnmount,watch} from 'vue'
import {palette,numberOf,duration,type ArchiveFile} from './archive'
const props=defineProps<{files:ArchiveFile[];label:string;tone:number;offset:number;hot:number;open:boolean}>()
const emit=defineEmits<{select:[index:number];hover:[index:number];toggle:[open:boolean]}>()
const svg=ref<SVGSVGElement>()
const uid=useId()+'-'
const paint=(key:string)=>'url(#'+uid+key+')'
const colors=computed(()=>palette(props.tone))
const gradients=computed(()=>({lid:'fdfefe eaf1fa c9d9eb',shell:'fdfefe d7e3f1 afc2da',rim:'8198b4 c9d9e9 f8fbff',void:'172c49 476481 192e49',porcelain:'ffffff f1f6fd e3ecf8 d2dfef',edge:'ecf4ff bfd0e4 9cafc9',metal:'edf5ff 91a4bd e6f2ff ffffff a0b6d0',grip:'1b324e 50647c 94a9c0',gripBar:'ffffff e3edf9 c3d4e7 f3faff',rail:'ecf6ff 718aa4 3e5a79',paper:'ffffff fbfaf3 c7cfe0',side:'5e7898 adc1db eff6ff 516d8e 9bb4cf',folder:[colors.value[0],colors.value[0],colors.value[1],colors.value[1]].join(' ')}))
const progress=ref(0)
const p=computed(()=>Math.max(0,Math.min(1.03,progress.value)))
const depth=computed(()=>110+(props.files.length-1)*42.15)
const dy=computed(()=>p.value*depth.value)
const rails=computed(()=>{
 const y=175+dy.value,x=140-p.value*51
 return [
  ['#243f61',`M140 153L${x} ${y}V${y+135}L140 342Z`],
  [paint('side'),`M143 155H170L${x+34} ${y}H${x}Z`],
  ['#fff',`M147 155H150L${x+8} ${y}H${x+5}Z`],
  ['#6484a8',`M166 156H169L${x+32} ${y}H${x+27}Z`]
 ]
})
function geometry(i:number){
 const x=19+(i%4)*159,t=i/Math.max(1,props.files.length-1),scale=1+t*.14*p.value
 const y=177+p.value*(t*(depth.value-78)-12)+Math.sin(Math.PI*p.value)*16*t
 return {x,transform:`translate(500 ${y}) scale(${scale} ${scale*(.55+.45*p.value)}) translate(-330 0)`}
}
function silhouette(x:number){
 return `M0 134V51Q0 39 13 39H${x-10}Q${x} 39 ${x+5} 27L${x+13} 9Q${x+17} 0 ${x+28} 0h102q10 0 15 11l9 19q4 9 13 9H648Q660 39 660 51V134Z`
}
let frame=0,last=0,velocity=0
let drag:{id:number;y:number;start:number;delta:number}|null=null
function tick(now:number){
 frame=0
 if(drag)return
 const dt=Math.min(.05,Math.max(0,(now-last)/1000))/5,goal=Number(props.open)
 last=now
 let position=progress.value
 for(let j=0;j<5;j++){
  velocity+=((goal-position)*147-20*velocity)*dt
  position+=velocity*dt
 }
 if(!duration(1)||(Math.abs(position-goal)<.0004&&Math.abs(velocity)<.008)){
  progress.value=goal;velocity=0
 }else{progress.value=position;frame=requestAnimationFrame(tick)}
}
function spring(){if(!frame){last=performance.now();frame=requestAnimationFrame(tick)}}
function start(e:PointerEvent){
 if(e.button||drag)return
 drag={id:e.pointerId,y:e.clientY,start:progress.value,delta:0}
 velocity=0
 ;(e.currentTarget as Element).setPointerCapture(e.pointerId)
}
function move(e:PointerEvent){
 if(!drag||drag.id!==e.pointerId)return
 drag.delta=e.clientY-drag.y
 progress.value=Math.min(1,Math.max(0,drag.start+drag.delta/((svg.value?.getScreenCTM()?.a||1)*230)))
}
function end(e:PointerEvent){
 if(!drag||drag.id!==e.pointerId)return
 const next=Math.abs(drag.delta)<5?!props.open:progress.value>.5
 drag=null
 if(e.type==='pointerup')emit('toggle',next)
 spring()
}
watch(()=>props.open,spring)
onMounted(spring)
onBeforeUnmount(()=>cancelAnimationFrame(frame))
defineExpose({tag:(i:number)=>svg.value?.querySelectorAll('.tag')[i]})
</script>
<template>
<svg ref="svg" viewBox="0 0 1000 830" :aria-label="label" xmlns="http://www.w3.org/2000/svg">
<defs>
<linearGradient v-for="(palette,name) in gradients" :key="name" :id="uid+name" :x2="name==='side'?1:0" :y2="name==='side'?0:1">
 <stop v-for="(color,i) in palette.split(' ')" :key="i" :offset="i/(palette.split(' ').length-1)" :stop-color="'#'+color"/>
</linearGradient>
<filter :id="uid+'blur'"  x="-50%" y="-100%" width="200%" height="300%"><feGaussianBlur stdDeviation="23"/></filter>
<filter :id="uid+'soft'"  x="-50%" y="-100%" width="200%" height="300%"><feGaussianBlur stdDeviation="7"/></filter>

<pattern :id="uid+'vents'"  width="8" height="20" patternUnits="userSpaceOnUse"><rect x="1" y="0" width="3" height="15" rx="1.5" fill="#abbdd1"/></pattern>
</defs>
<g :transform="`translate(0 ${175*(1-p)+p*(405-depth)/2})`">
<ellipse cx="500" cy="375" rx="340" ry="46" fill="#20426b" opacity=".34" :filter="paint('blur')" />
<path d="M115 133 181 36 Q190 22 212 22 H788 Q810 22 819 36 L885 133Z" :fill="paint('lid')"  stroke="#c3d2e3" stroke-width="2"/>
<path d="M138 128 193 43 Q198 35 213 35 H787 Q802 35 807 43 L862 128" fill="none" stroke="white" stroke-width="3"/>
<path d="M148 117 198 46 Q202 40 215 40 H785 Q798 40 802 46 L852 117" fill="none" stroke="#c1d1e5" stroke-width="1.5"/>
<rect x="110" y="107" width="780" height="284" rx="32" :fill="paint('shell')"  stroke="#b9cadc" stroke-width="2"/>
<rect x="114" y="109" width="772" height="277" rx="30" fill="none" stroke="white" stroke-width="4"/>
<rect x="130" y="139" width="740" height="231" rx="18" :fill="paint('rim')" />
<rect x="138" y="147" width="724" height="216" rx="14" :fill="paint('void')" />
<circle cx="163" cy="124" r="6" fill="#3a516f"/><circle cx="163" cy="123" r="4" fill="#41dfc1"/>
<rect x="781" y="116" width="65" height="17" rx="3" :fill="paint('vents')" />
<g v-show="p>.015">
<path :d="`M135 190H865L${874+p*54} ${365+dy}H${126-p*54}Z`" fill="#19385f" opacity=".28" :filter="paint('blur')" />
<path :d="`M140 153H860L${860+p*52} ${240+dy}H${140-p*52}Z`" :fill="paint('void')" />
<g v-for="side in [0,1]" :key="side" :transform="side?'translate(1000 0) scale(-1 1)':''">
 <path v-for="([fill,d],k) in rails" :key="k" :fill="fill" :d="d"/>
</g>
<g v-for="(file,i) in files" :key="file.id" class="record" :class="{hot:hot===i}" role="button" :tabindex="open?0:-1"
 :aria-label="file.stamp+' '+file.title" :transform="geometry(i).transform"
 @mouseenter="emit('hover',i)" @mouseleave="emit('hover',-1)" @focus="emit('hover',i)" @blur="emit('hover',-1)"
 @click="emit('select',i)" @keydown.enter.prevent="emit('select',i)" @keydown.space.prevent="emit('select',i)">
 <g class="lift"><rect x="5" y="19" width="650" height="110" rx="8" fill="#102749" opacity=".22"/>
 <rect x="3" y="25" width="654" height="113" rx="6" :fill="'#'+colors[1]" />
 <g :transform="`translate(${i%2?19:24} 0)`"><g class="sheet">
 <rect x="1" y="20" width="615" height="110" rx="5" fill="#ecf2fc" stroke="#92a6c1"/>
 <rect x="6" y="16" width="602" height="100" rx="3" fill="#fff" stroke="#abb7c3"/>
 <rect x="4" y="12" width="603" height="110" rx="3" :fill="paint('paper')"  stroke="#b3c0d3"/>
 <path d="M19 23h32m6 0h65m10 0h99m20 0h52M19 29h63m6 0h43m4 0h147M19 36h189m5 0h99" stroke="#abbacf" stroke-width="2.5" opacity=".65"/>
 <g fill="#657995" opacity=".58" transform="translate(-31 0)"><rect v-for="j in 21" :key="j" :x="552+j*3" y="17" :width="1+j%3*.65" height="13"/></g></g>
 </g>
 <path :d="silhouette(geometry(i).x)" transform="translate(0 3)" :fill="'#'+colors[1]"  :stroke="'#'+colors[1]"  stroke-width="2"/>
 <path :d="silhouette(geometry(i).x)" :fill="paint('folder')"  :stroke="'#'+colors[0]"  stroke-width="2"/>
 <path :d="silhouette(geometry(i).x)" fill="none" stroke="#fff" stroke-opacity=".44" transform="translate(0 1.5)" stroke-width="1.6"/>
 <g :transform="`translate(${geometry(i).x+18} 6)`"><g class="tab">
 <rect class="tag" width="123" height="31" rx="5" fill="#fff" :stroke="'#'+colors[1]"  stroke-opacity=".35"/>
 <text x="9" y="21.5" :fill="'#'+colors[1]"  font-size="14" font-weight="700">{{numberOf(offset+i)}}</text>
 <path d="M31 7v17" stroke="#cbdaeb"/>
 <text x="76" y="22" text-anchor="middle" fill="#1f3857" font-size="17" font-weight="600" letter-spacing="1">{{file.stamp?file.stamp.slice(5,10).replace('-',' / '):'未记录'}}</text></g>
 </g>
 <path d="M12 47h636" stroke="#fff" stroke-opacity=".32" stroke-width="2"/>
 <rect x="0" y="50" width="660" height="65" fill="#172a46" opacity=".08"/></g></g>
</g>
<g :transform="`translate(500 ${142+dy}) scale(${1+.145*p}) translate(-500 -142)`">
<rect x="117" y="330" width="766" height="47" rx="22" fill="#132c52" opacity=".45" :filter="paint('blur')" />
<rect x="150" y="353" width="700" height="21" rx="10" fill="#122c4d" opacity=".42" :filter="paint('soft')" />
<g class="face" role="button" tabindex="0" :aria-label="open?'收起抽屉':'打开抽屉'" :aria-expanded="open"
 @pointerdown.prevent="start" @pointermove="move" @pointerup="end" @pointercancel="end"
 @keydown.space.prevent="emit('toggle',!open)" @keydown.enter.prevent="emit('toggle',!open)" >
<rect x="136" y="142" width="728" height="225" rx="20" :fill="paint('edge')"  stroke="#8ba4c2" stroke-width="2"/>
<rect x="138" y="144" width="724" height="214" rx="18" :fill="paint('porcelain')"  stroke="#fff" stroke-width="3"/>
<rect class="outline" x="146" y="151" width="708" height="201" rx="14" fill="none" stroke="#b6c7df" stroke-width="1.5"/>
<rect x="148" y="153" width="704" height="197" rx="13" fill="none" stroke="white" stroke-width="1.5"/>

<g transform="translate(185 206)">
<rect width="122" height="86" rx="9" :fill="paint('metal')"  stroke="#99acc5"/>
<rect x="5" y="6" width="112" height="74" rx="4" fill="#748ba6"/>
<rect x="7" y="8" width="108" height="70" rx="3" fill="#fffef9"/>
<text  x="61" y="50" :font-size="label.length>7?13:17" font-weight="600" text-anchor="middle" fill="#355579">{{label}}</text>
</g>
<g class="handle">
<rect x="351" y="209" width="298" height="94" rx="21" fill="white"/>
<rect x="351" y="205" width="298" height="94" rx="21" :fill="paint('rim')" />
<rect x="358" y="211" width="284" height="81" rx="15" :fill="paint('grip')" />
<rect x="365" y="232" width="270" height="44" rx="11" fill="#091d3b" :filter="paint('soft')"  opacity=".74"/>
<rect x="346" y="212" width="308" height="40" rx="11" fill="#546e93"/>
<rect x="345" y="204" width="310" height="42" rx="11" :fill="paint('metal')"  stroke="#9fb4ce"/>
<rect x="350" y="207" width="300" height="34" rx="8" :fill="paint('gripBar')"  stroke="#fff" stroke-width="1.5"/>
<path d="M477 224h46m-46 5h46" stroke="#8099b7" opacity=".5" stroke-width="2" stroke-linecap="round"/>
</g>
<g transform="translate(757 247)">
<circle r="31" cy="2" fill="#fff"/><circle r="31" :fill="paint('rim')" /><circle r="25" :fill="paint('metal')"  stroke="#526981" stroke-width="2"/><circle r="19" :fill="paint('gripBar')"  stroke="#8195ae"/>
<path d="M-3-10H3V0L1 3V10H-4V1H-3Z" fill="#263955"/>
</g>

</g></g></g>
</svg>
</template>
<style scoped>
svg{display:block;width:100%;height:100%;touch-action:none;user-select:none;overflow:visible}
text{pointer-events:none}
.face,.record{cursor:pointer;outline:none}
.face:focus-visible .outline,.record:focus-visible .tag{stroke:#0052de;stroke-width:4}
.handle{cursor:grab}
.handle:active{cursor:grabbing}
.lift,.tab,.sheet{transition:transform .24s cubic-bezier(.18,.9,.3,1.25)}
.hot .lift{transform:translateY(-7px)}
.hot .tab{transform:translateY(-16px)}
.hot .sheet{transform:translateY(-4px)}
@media(prefers-reduced-motion:reduce){.lift,.tab,.sheet{transition:none}}
</style>
