<script setup lang="ts">
import Icon from '../../frontend/Symbol.vue'
import {nextTick,ref,computed,watch,onActivated,onDeactivated,onBeforeUnmount} from 'vue'
import {protect,canLeave} from '../../frontend/leave'
import {api,type Session} from '../../frontend/api'
type Field={key:string;value:string;unit:string;source:string;raw?:string;original_unit?:string;code?:string;dictionary?:string;abnormal?:string;lower?:string;upper?:string}
type Doc={id:number;version:number;title:string;filename:string;stage:string;kind:string;stamp:string;when:string;day:string;signed:string;available:string;images:number;event:string;encounter:string;dept:string;accession:string;fields:Field[]}
const props=defineProps<{session:Session;patient:{id:number};tabs:string[]}>()
const emit=defineEmits<{navigate:[string,string]}>()
const ctx=props.session.actor+':'+props.session.org,base='course/'+props.patient.id
const rows=ref<Doc[]>([]),stage=ref(''),kind=ref(''),picked=ref(0),search=ref(''),mode=ref('报告'),error=ref(''),loading=ref(true)
const stages=computed(()=>[...new Set(rows.value.map(r=>r.stage))])
const filtered=computed(()=>rows.value.filter(r=>(!stage.value||stage.value===r.stage)&&(!kind.value||kind.value===r.kind)&&[r.title,r.kind,r.accession,r.stamp,r.dept,...r.fields.map(f=>f.key+' '+f.value)].join(' ').toLowerCase().includes(search.value.trim().toLowerCase())))
const item=computed(()=>filtered.value.find(r=>r.id===picked.value)||filtered.value[0])
const selected=ref(0),reason=ref(''),identity=ref(false),sending=ref(false),notice=ref('')
const history=ref<{version:number;action:string;created:string;actor:string;values:string[]}[]>([])
const original=ref(''),mime=ref(''),plain=ref(''),pending=ref(false)
let seq=0,turn=0,timer=0,active=false
const abnormalOnly=ref(false),folded=ref(false)
const draft=computed(()=>!!reason.value.trim()||identity.value||sending.value)
protect(()=>draft.value?'报告纠错尚未提交':'')
const flagged=(f:Field)=>f.value===f.raw&&!!f.abnormal&&!['正常','N','-','—'].includes(f.abnormal.trim())
const fields=computed(()=>item.value?.fields.map((f,i)=>({f,i}))||[])
const alerts=computed(()=>fields.value.filter(({f})=>flagged(f)))
const metaKeys=['报告类型','报告日期','诊疗阶段','记录年龄']
const body=computed(()=>fields.value.filter(x=>!metaKeys.includes(x.f.key)&&x.i!==(item.value?headline(item.value):-1)))
const analytes=computed(()=>body.value.filter(x=>x.f.code&&x.f.dictionary))
const prose=computed(()=>body.value.filter(x=>!x.f.code||!x.f.dictionary))
function reference(f:Field){
 if(f.value!==f.raw)return '核对原值'
 if(f.lower&&f.upper)return f.lower+' – '+f.upper
 return f.upper?'上限 '+f.upper:f.lower?'下限 '+f.lower:'—'
}
const traces=computed(()=>{
 const selectedDoc=item.value
 const out=new Map<number,{last?:{date:string;value:string};path:string;end:number}>()
 if(!selectedDoc)return out
 for(const {f,i} of analytes.value){
  const hits=rows.value.filter(r=>r.stamp&&r.stamp<selectedDoc.stamp)
   .flatMap(r=>r.fields.filter(v=>v.dictionary===f.dictionary&&v.code===f.code&&v.unit===f.unit)
   .map(v=>({date:r.stamp,value:v.value})))
  const values=[...hits.slice(0,7).reverse().map(v=>v.value),f.value]
  const nums=values.map(Number)
  const lo=Math.min(...nums),hi=Math.max(...nums)
  const path=values.length>1&&values.every(v=>/^-?\d+(\.\d+)?$/.test(v))?
   nums.map((v,n)=>(n?'L':'M')+(3+66*n/(nums.length-1))+','+(hi===lo?13:22-18*(v-lo)/(hi-lo))).join(''):''
  out.set(i,{last:hits[0],path,end:hi===lo?13:22-18*(nums.at(-1)!-lo)/(hi-lo)})
 }
 return out
})
function showTrend(f:Field){
 metric.value=f.code+'|'+f.unit
 trend.value=true
}
const position=computed(()=>filtered.value.findIndex(r=>r.id===item.value?.id))
function clear(discard=true){
  ++turn
  if(original.value)URL.revokeObjectURL(original.value)
  original.value='';history.value=[];plain.value='';if(discard){reason.value='';identity.value=false;abnormalOnly.value=false}pending.value=false
}
function reset(){clear();mode.value='报告';selected.value=0}
watch(()=>[item.value?.id,item.value?.version].join('/'),reset)
async function load(silent=false){
  const n=++seq
  if(!silent)loading.value=true
  try{
    const data:Doc[]=await api(base,'GET',undefined,ctx)
    if(n!==seq)return
    if(!silent||data.map(x=>x.id+'-'+x.version).join()!==rows.value.map(x=>x.id+'-'+x.version).join())rows.value=data
    error.value=''
  }catch(e:any){if(n===seq){rows.value=[];reset();error.value=e.message}}
  finally{if(n===seq)loading.value=false}
}
function refresh(){if(active)load(true)}
onActivated(()=>{active=true;load();window.addEventListener('focus',refresh);timer=window.setInterval(refresh,15000)})
function close(){active=false;++seq;reset();window.clearInterval(timer);window.removeEventListener('focus',refresh)}
onDeactivated(close);onBeforeUnmount(close)
function choose(r:Doc){if(!canLeave())return;picked.value=r.id;reset();notice.value='';nextTick(()=>{const el=document.querySelector<HTMLElement>('.course .rail .chosen');if(el?.parentElement){const box=el.parentElement,dy=el.getBoundingClientRect().top-box.getBoundingClientRect().top;if(dy<0||dy+el.offsetHeight>box.clientHeight)box.scrollTop+=dy-40}})}
async function detail(tab:string,i=selected.value){
  const r=item.value
  if(!r)return
  if(i!==selected.value&&!canLeave())return
  clear(i!==selected.value);selected.value=i;mode.value=tab;notice.value=''
  if(tab==='报告')return
  const token=turn,url=base+'/'+r.id+'/'+r.version
  pending.value=true
  try{
    if(tab==='原件'){
      const res=await fetch('/api/v1/'+url+'?original=true',{headers:{'X-Context':ctx}})
      if(!res.ok)throw Error('原件不可用，请重新核对发布状态')
      const blob=await res.blob()
      if(token!==turn)return
      mime.value=blob.type
      if(blob.type.startsWith('text/')){const text=await blob.text();if(token===turn)plain.value=text}
      else original.value=URL.createObjectURL(blob)
    }else{
      const h=await api(url,'GET',undefined,ctx)
      if(token===turn)history.value=h
    }
  }catch(e:any){if(token===turn){notice.value=e.message;refresh()}}
  finally{if(token===turn)pending.value=false}
}
function selectField(e:Event){
 const el=e.target as HTMLSelectElement,i=Number(el.value)
 el.value=String(selected.value)
 detail('证据与纠错',i)
}
async function submit(){
  const r=item.value
  if(!r||!reason.value.trim()||sending.value)return
  if(!confirm(identity.value?'隔离本次检查的关联资料并提交复核？':'暂时撤回这份报告并提交复核？'))return
  sending.value=true
  try{
    const data=await api('publications/'+props.patient.id+'/'+r.id+'/feedback','POST',{version:r.version,field:selected.value,identity:identity.value,reason:reason.value},ctx)
    notice.value=data.affected+' 份资料已转入复核';reset();await load()
  }catch(e:any){notice.value=e.message;refresh()}
  finally{sending.value=false}
}
const metrics=computed(()=>{
  const m=new Map<string,string>()
  for(const r of rows.value)for(const f of r.fields)if(f.dictionary&&f.code)m.set(f.code+'|'+f.unit,f.key.split('::').pop()+' · '+f.code+'  '+f.unit)
  return m
})
const metric=ref('HGB|g/L'),trend=ref(false)
const series=computed(()=>{
  const key=metrics.value.has(metric.value)?metric.value:[...metrics.value.keys()][0]
  return rows.value.flatMap(r=>r.fields.filter(f=>f.dictionary&&f.code+'|'+f.unit===key).map(f=>({r,f}))).reverse()
})
const points=computed(()=>{
  const list=series.value.filter(x=>x.r.stamp&&/^-?\d+(\.\d+)?$/.test(x.f.value))
  const values=list.map(x=>Number(x.f.value)),min=Math.min(...values),max=Math.max(...values)
  const start=Date.parse(list[0]?.r.stamp||''),span=Date.parse(list.at(-1)?.r.stamp||'')-start
  return list.map((p,i)=>({...p,x:44+712*(span?(Date.parse(p.r.stamp)-start)/span:i/Math.max(1,list.length-1)),y:max===min?100:153-(Number(p.f.value)-min)/(max-min)*112}))
})
function jump(r:Doc){stage.value=kind.value=search.value='';trend.value=false;choose(r)}
function dateText(s:string){return s?s.replace('T',' '):'日期未明'}
function headline(r:Doc){return r.fields.findIndex(f=>['病理诊断','内镜诊断','诊断意见','影像诊断','出院诊断','补充意见'].includes(f.key))}
</script>
<template>
<div class="course" :class="{split:!trend&&rows.length&&!loading}">
<div v-if="draft||error||notice" class="courseBanner" role="region"><div v-if="draft" class="row courseBanner" role="status">纠错意见尚未提交 <button @click="trend=false;detail('证据与纠错')">继续填写</button><button :disabled="sending" @click="canLeave()&&reset()">放弃填写</button></div>
<p role="alert" v-if="error">{{error}}</p><p role="status" v-if="notice">{{notice}}</p></div>
<div class="courseNavigator">
<div class="row tools"><button :class="{on:!trend}" @click="trend=false"><Icon name="layers"/>诊疗时间轴</button><button :class="{on:trend}" @click="trend=true" :disabled="draft" v-if="metrics.size"><Icon name="trend"/>指标趋势</button><span class="grow"/><button @click="load()">刷新</button></div>

<aside v-if="!loading&&rows.length&&!(trend&&metrics.size)"><fieldset :disabled="draft" class="filters"><input type="search" v-model="search" placeholder="标题、正文、日期或检查号"><select aria-label="阶段" v-model="stage"><option value="">全部阶段</option><option v-for="v in stages">{{v}}</option></select><select aria-label="文书类型" v-model="kind"><option value="">全部类型</option><option v-for="v in [...new Set(rows.map(r=>r.kind))]">{{v}}</option></select><button v-if="stage||kind||search" @click="stage=kind=search=''">清除筛选</button></fieldset>
<div class="row count"><small>{{position+1}} / {{filtered.length}} 份</small><span class="grow"/><button :disabled="position<=0" @click="choose(filtered[position-1])">上一篇</button><button :disabled="position<0||position===filtered.length-1" @click="choose(filtered[position+1])">下一篇</button></div>
<button class="foldRail" :aria-label="folded?'展开时间轴':'收起时间轴'" :aria-expanded="!folded" @click="folded=!folded"><Icon name="layers"/>{{folded?'展开时间轴':'收起时间轴'}}<span class="grow"/>{{folded?'＋':'−'}}</button>
<div class="rail" :class="{folded}"><p v-if="!filtered.length">没有匹配记录</p>
<template v-for="(r,i) in filtered" :key="r.id">
<h4 v-if="!i||r.stamp.slice(0,10)!==filtered[i-1].stamp.slice(0,10)">{{r.stamp.slice(0,10)||'日期未明'}}</h4>
<button :class="{chosen:item?.id===r.id}" @click="choose(r)"><small>{{r.stamp.slice(11)||'—'}}　{{r.stage}}<span v-if="r.images">　影像 {{r.images}}</span></small><b><img class="timelineArt" alt="" :src="'/studio/'+(r.kind==='检验'?'B09':r.kind==='病理'?'B12':r.kind==='CT'?'B11':'B21')+'.svg'"><Icon :name="r.kind==='检验'?'lab':r.kind==='病理'?'slide':r.kind==='CT'?'scan':'file'"/>{{r.title}}</b></button>
</template></div></aside>
</div>
<p class="empty" v-if="loading">正在加载病程…</p><p class="empty" v-else-if="!rows.length&&!error">暂无已发布的诊疗记录</p>
<div v-else-if="trend&&metrics.size" class="chart">
<select aria-label="趋势指标" :value="metrics.has(metric)?metric:[...metrics.keys()][0]" @change="metric=($event.target as HTMLSelectElement).value"><option v-for="[k,v] of metrics" :value="k">{{v}}</option></select>
<div class="plot" v-if="points.length"><svg viewBox="0 0 800 204" role="img" aria-label="按检查时间排列的检验结果">
<defs><linearGradient id="trendWash" x1="0" x2="0" y1="0" y2="1"><stop stop-color="#388d81" stop-opacity=".18"/><stop offset="1" stop-color="#388d81" stop-opacity=".02"/></linearGradient></defs>
<polygon v-if="points.length>1" :points="[points[0].x+',166',...points.map(p=>p.x+','+p.y),points.at(-1)!.x+',166'].join(' ')" fill="url(#trendWash)"/>
<path v-for="y in [42,98,154]" :d="'M25 '+y+'H775'" stroke="#dfe9e7" stroke-dasharray="4 4"/>
<polyline :points="points.map(p=>p.x+','+p.y).join(' ')" stroke="var(--tea)" fill="none" stroke-width="2.5"/>
<g v-for="(p,i) in points" @click="jump(p.r)" style="cursor:pointer"><circle :cx="p.x" :cy="p.y" r="5" fill="white" stroke-width="3" stroke="var(--tea)"/><text v-if="!i||p.x-points[i-1].x>45||Math.abs(p.y-points[i-1].y)>24" :x="p.x" :y="p.y-13" text-anchor="middle">{{p.f.value}}</text><title>{{dateText(p.r.stamp)}} · {{p.f.value}} {{p.f.unit}}</title></g>
<text x="28" y="192">{{points[0].r.stamp.slice(0,10)}}</text><text v-if="points.length>1" x="770" y="192" text-anchor="end">{{points.at(-1)?.r.stamp.slice(0,10)}}</text>
</svg></div><p v-else>无可绘制的定量结果</p>
<button class="measure" v-for="{r,f} in [...series].reverse()" @click="jump(r)"><span>{{dateText(r.stamp)}}</span><strong>{{f.value}} {{f.unit}}</strong><small>参考 {{f.lower||'—'}} ～ {{f.upper||'—'}}</small><span>查看报告 ›</span></button>
</div>
<div v-else-if="rows.length" class="workspace">

<article v-if="item" :key="item.id">
<div class="reportMast">
<svg class="mastPattern" aria-hidden="true" viewBox="0 0 220 135" fill="none"><path v-for="n in 20" :d="'M'+(5+n*7)+' 0 Q '+(8+n*6)+' '+(114-n*4)+' 222 '+(86+n*3)" stroke="currentColor" stroke-width="1.1"/></svg>
<div class="row"><h2>{{item.title}}</h2><span class="grow"/><button class="primary" v-if="item.images&&tabs.includes('imaging')" @click="emit('navigate','imaging',item.event)">打开影像 ›</button></div>
</div>
<div class="row sub"><button v-for="t in ['报告','原件','证据与纠错']" :class="{on:mode===t}" @click="detail(t)">{{t}}</button></div>
<p v-if="pending">加载中…</p>
<template v-else-if="mode==='报告'">
<button v-if="headline(item)>=0&&!abnormalOnly" class="summary" @click="detail('证据与纠错',headline(item))"><strong>{{item.fields[headline(item)].key}} ›</strong>{{item.fields[headline(item)].value}}</button>
<div class="labTools" v-if="analytes.length"><strong>检验项目</strong><small>{{analytes.length}} 项</small><span class="grow"/><label v-if="alerts.length" class="alertFilter"><input type="checkbox" v-model="abnormalOnly"> 仅看原报告标记异常的结果（{{alerts.length}}）</label></div>
<section v-if="analytes.length" class="labTable">
<div class="labGrid labLegend"><span>项目</span><span>本次结果</span><span>参考范围</span><span>上次结果</span><span>近期趋势</span></div>
<div class="labGrid labRecord" v-for="{f,i} in analytes.filter(x=>!abnormalOnly||flagged(x.f))" :key="i" :class="{flagged:flagged(f)}">
<button class="field labRow" @click="detail('证据与纠错',i)">
<span>{{f.key.split('::').pop()}}<small>{{f.code}}</small></span>
<span><strong>{{f.value||'—'}}</strong> <b v-if="flagged(f)">{{f.abnormal}}</b><small>{{f.unit}}</small></span>
<span>{{reference(f)}}</span>
<span>{{traces.get(i)?.last?.value||'—'}}<small>{{traces.get(i)?.last?.date.slice(0,10)}}</small></span>
</button>
<button class="spark" :aria-label="f.key+'趋势'" :title="f.key+' · 按检测顺序，点击查看完整时间趋势'" @click="showTrend(f)">
<svg v-if="traces.get(i)?.path" viewBox="0 0 72 26" fill="none" aria-hidden="true"><path d="M3 24h66" stroke="#d4e5e2" stroke-dasharray="2 3"/><path :d="traces.get(i)?.path" stroke="currentColor" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/><circle cx="69" :cy="traces.get(i)?.end" r="2.7" fill="currentColor"/></svg><Icon v-else name="trend"/>
</button></div>
</section>
<button class="field" v-for="{f,i} in prose.filter(x=>!abnormalOnly||flagged(x.f))" :key="i" @click="detail('证据与纠错',i)"><small>{{f.key.split('::').pop()}}</small><span>{{f.value}} {{f.unit}} <b v-if="flagged(f)">{{f.abnormal}}</b><small v-if="f.value===f.raw&&(f.lower||f.upper)" class="range">参考 {{reference(f)}} {{f.unit}}</small></span><span>›</span></button>
</template>
<template v-else-if="mode==='原件'"><a v-if="original&&mime==='application/pdf'" :href="original" target="_blank" rel="noopener noreferrer">单独打开 PDF ↗</a><iframe v-if="original&&mime==='application/pdf'" :src="original" title="报告原件"/><img v-else-if="original&&mime.startsWith('image/')" :src="original" alt="报告原件"><pre v-else-if="plain">{{plain}}</pre><a v-else-if="original" :href="original" :download="item.filename">下载原件</a></template>
<div class="trace" v-else>
<select aria-label="反馈字段" :value="selected" :disabled="sending" @change="selectField"><option v-for="(f,i) in item.fields" :value="i">{{f.key}}</option></select>
<p>{{item.fields[selected]?.value}} {{item.fields[selected]?.unit}}</p>
<small>原值　{{item.fields[selected]?.raw}} {{item.fields[selected]?.original_unit}}　·　{{item.fields[selected]?.source}}</small>
<p><button @click="detail('原件')">核对原件 ↗</button> {{item.filename}}</p>
<p>签发　{{dateText(item.signed||item.day)}}　首次可见　{{dateText(item.available)}}</p>
<h3>版本记录</h3><p v-for="h in history">v{{h.version}}　{{h.action}}　{{h.values[selected]}}　<small>{{h.created}} UTC</small></p>
<template v-if="session.write"><textarea v-model="reason" maxlength="400" placeholder="描述需要核对的问题"/><div class="row"><label><input type="checkbox" v-model="identity"> 疑似患者错绑</label><span class="grow"/><button :disabled="sending||!reason.trim()" class="primary" @click="submit">提交复核</button></div></template>
</div></article></div></div>
</template>
<style scoped>
.foldRail{display:none}.plot{overflow:auto}.plot svg{min-width:560px}.chart circle:hover{fill:var(--tea)}
@media(max-width:780px){
.foldRail{display:flex;align-items:center;gap:8px;background:#f3f7f8;color:#395967;width:100%;margin-top:6px}
.foldRail svg{width:16px}.rail.folded{display:none}
}

fieldset.filters{padding:0;border:0;margin:0;min-width:0}.filters>*{min-width:0}.count{margin-top:8px}.summary{width:100%;text-align:left}.summary strong,.range{display:block}.range{margin-top:4px}.alertFilter{display:block;padding:12px 8px;color:#964d23}.trace select{max-width:100%}.chart select{max-width:100%}
.tools,.sub{gap:4px}.on,.chosen,.summary{background:var(--wash);color:var(--tea)}.on{font-weight:bold}.workspace{display:grid;grid-template-columns:318px minmax(0,1fr);gap:30px;margin-top:24px}.filters{display:grid;grid-template-columns:1fr 1fr;gap:8px}.filters input{grid-column:1/-1}.rail{max-height:62vh;overflow:auto;margin-top:12px;padding-right:10px;scrollbar-width:thin}.rail h4{margin:16px 0 5px;color:#486562;font-size:13px}.rail button{text-align:left;width:100%;border-left:2px solid var(--line);border-radius:0;padding:11px 16px;line-height:1.6}.rail button.chosen{border-color:var(--tea)}.rail b{display:block;font-weight:500}.rail small,.meta{font-size:13px;color:var(--muted)}article{padding:5px 0 0 28px;border-left:1px solid var(--line);overflow-wrap:anywhere}h2{font-size:21px;margin:0}.sub{border-bottom:1px solid var(--line);padding-bottom:10px;margin-bottom:8px}.summary{white-space:pre-line;line-height:1.85;padding:18px;margin:15px 0;border-radius:6px}.field,.measure{display:grid;grid-template-columns:28% 1fr 15px;text-align:left;gap:12px;width:100%;border-bottom:1px solid var(--line);padding:14px 9px;line-height:1.6;white-space:pre-wrap;overflow-wrap:anywhere}.field b{color:#a04821}.measure{grid-template-columns:2fr 2fr 2fr 1fr}.trace{line-height:1.65}.trace textarea{width:100%;font:inherit;min-height:82px;padding:12px;border:1px solid var(--line);margin:14px 0}.chart{padding:22px 0}.chart svg{display:block;margin:12px auto;max-height:315px;width:100%;font-size:14px;fill:var(--ink)}.empty{padding:60px;text-align:center;color:var(--muted)}iframe{width:100%;height:70vh;border:0}img{max-width:100%}pre{white-space:pre-wrap}
@media(max-width:780px){.workspace{grid-template-columns:1fr;gap:22px}.rail{max-height:220px}article{border:0;padding:0}.measure{grid-template-columns:1fr 1fr}.field{grid-template-columns:32% 1fr 10px}}
</style>
