<script setup lang="ts">
import {ArchiveWorkspace,type ArchiveFile} from '../../frontend/dashboard'
import Icon from '../../frontend/Symbol.vue'
import {ref,computed,watch,onActivated,onDeactivated,onBeforeUnmount} from 'vue'
import {api,type Session} from '../../frontend/api'
type Field={key:string;value:string;unit:string;source:string;raw?:string;original_unit?:string;code?:string;dictionary?:string;abnormal?:string;lower?:string;upper?:string}
type Doc={id:number;version:number;title:string;filename:string;stage:string;kind:string;stamp:string;when:string;day:string;signed:string;available:string;images:number;event:string;encounter:string;dept:string;accession:string;fields:Field[]}
const props=defineProps<{session:Session;patient:{id:number;name:string;code:string};tabs:string[]}>()
const emit=defineEmits<{navigate:[string,string]}>()
const ctx=props.session.actor+':'+props.session.org,base='course/'+props.patient.id
const rows=ref<Doc[]>([]),picked=ref(0),mode=ref('报告'),error=ref(''),loading=ref(true)
const cabinetStages=['早筛','诊断','治疗','随访']
const categories=['门诊','检验','内镜','CT','病理','住院','其他文书']
function category(r:Doc){
 if(['门诊','检验','内镜','CT','病理'].includes(r.kind))return r.kind
 if(r.kind==='诊断'&&r.title.includes('门诊'))return '门诊'
 if(r.kind==='补充报告'&&r.title.includes('病理'))return '病理'
 if(['入院','出院','手术','住院'].includes(r.kind))return '住院'
 return '其他文书'
}
type Study={kind:string;stamp:string;event:string;reports:{id:number;version:number}[];series:{name:string;frames:{id:number;version:number}[]}[]}
const media=ref<ArchiveFile[]>([])
const files=computed<ArchiveFile[]>(()=>rows.value.map<ArchiveFile>(r=>({
 id:r.id,version:r.version,stage:r.stage||'未分期',category:category(r),title:r.title,stamp:r.stamp
})).concat(media.value))
const documents=computed(()=>new Map(rows.value.map(r=>[r.id,r])))
async function originalFile(file:ArchiveFile,page:number,signal:AbortSignal,thumb=false){
 const frame=file.frames?.[page]
 if(file.frames&&!frame)throw Error('影像页不存在')
 const url=frame?'imaging/'+props.patient.id+'/'+frame.id+'/'+frame.version+(thumb?'?thumb=true':''):base+'/'+file.id+'/'+file.version+'?original=true'
 const response=await fetch('/api/v1/'+url,{headers:{'X-Context':ctx},cache:'no-store',signal})
 if(response.status===401)window.dispatchEvent(new Event('expired'))
 if(!response.ok){refresh();throw Error('原件不可用，请重新核对发布状态')}
 return response.blob()
}
function selectArchive(file:ArchiveFile){
 if(file.frames){emit('navigate','imaging',file.summary||'');return}
 picked.value=Number(file.id)
 reset()
 notice.value=''
}
const item=computed(()=>documents.value.get(picked.value))
const selected=ref(0),notice=ref('')
const history=ref<{version:number;action:string;created:string;actor:string;values:string[]}[]>([])
const original=ref(''),mime=ref(''),plain=ref(''),pending=ref(false)
let seq=0,turn=0,timer=0,active=false
const abnormalOnly=ref(false)
const flagged=(f:Field)=>f.value===f.raw&&!!f.abnormal&&!['正常','N','-','—'].includes(f.abnormal.trim())
const fields=computed(()=>item.value?.fields.map((f,i)=>({f,i}))||[])
const alerts=computed(()=>fields.value.filter(({f})=>flagged(f)))
const metaKeys=['报告类型','报告日期','诊疗阶段','记录年龄']
const body=computed(()=>fields.value.filter(x=>!metaKeys.includes(x.f.key)&&x.i!==(item.value?headline(item.value):-1)))
const analytes=computed(()=>body.value.filter(x=>x.f.code&&x.f.dictionary))
const prose=computed(()=>body.value.filter(x=>!x.f.code||!x.f.dictionary))
function reference(f:Field){
 if(f.value!==f.raw)return '见原件'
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
 detail('指标趋势')
}
function clear(discard=true){
  ++turn
  if(original.value)URL.revokeObjectURL(original.value)
  original.value='';history.value=[];plain.value='';if(discard)abnormalOnly.value=false;pending.value=false
}
function reset(){clear();notice.value='';mode.value='报告';selected.value=0}
watch(()=>[item.value?.id,item.value?.version].join('/'),reset)
async function load(silent=false){
  const n=++seq
  if(!silent)loading.value=true
  try{
    const data:Doc[]=await api(base,'GET',undefined,ctx)
    if(n!==seq)return
    if(!silent||data.map(x=>x.id+'-'+x.version).join()!==rows.value.map(x=>x.id+'-'+x.version).join())rows.value=data
    if(props.tabs.includes('imaging')&&data.some(r=>r.images)){
      const studies=await api('imaging/'+props.patient.id,'GET',undefined,ctx).catch(()=>[]) as Study[]
      if(n!==seq)return
      media.value=studies.flatMap(study=>{
        const report=data.find(r=>study.reports.some(d=>d.id===r.id&&d.version===r.version))
        if(!report)return []
        return study.series.filter(s=>s.frames.length).map((s,i)=>({
          id:'image-'+s.frames[0].id,version:report.version,stage:report.stage||'未分期',category:study.kind+'影像',
          title:study.kind+'影像 · '+(s.name||'序列 '+(i+1))+'（'+s.frames.length+' 张）',stamp:report.stamp,
          frames:s.frames,summary:study.event
        }))
      })
    }else media.value=[]
    error.value=''
  }catch(e:any){if(n===seq){rows.value=[];media.value=[];reset();error.value=e.message}}
  finally{if(n===seq)loading.value=false}
}
function refresh(){if(active)load(true)}
onActivated(()=>{active=true;load();window.addEventListener('focus',refresh);timer=window.setInterval(refresh,15000)})
function close(){active=false;++seq;reset();window.clearInterval(timer);window.removeEventListener('focus',refresh)}
onDeactivated(close);onBeforeUnmount(close)
async function detail(tab:string,i=selected.value){
  const r=item.value
  if(!r)return
  clear(i!==selected.value);selected.value=i;mode.value=tab;notice.value=''
  if(tab==='报告'||tab==='指标趋势')return
  const token=turn,url=base+'/'+r.id+'/'+r.version
  pending.value=true
  try{
    if(tab==='原件'){
      const res=await fetch('/api/v1/'+url+'?original=true',{headers:{'X-Context':ctx},cache:'no-store'})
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
const metrics=computed(()=>{
  const m=new Map<string,string>()
  for(const r of rows.value)for(const f of r.fields)if(f.dictionary&&f.code)m.set(f.code+'|'+f.unit,f.key.split('::').pop()+' · '+f.code+'  '+f.unit)
  return m
})
const metric=ref('HGB|g/L')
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
function dateText(s:string){return s?s.replace('T',' '):'日期未明'}
function headline(r:Doc){return r.fields.findIndex(f=>['病理诊断','内镜诊断','诊断意见','影像诊断','出院诊断','补充意见'].includes(f.key))}
</script>
<template>
<div class="patient-files">
<p role="alert" v-if="error">{{error}}</p>
<p v-else-if="loading">正在加载患者档案…</p>
<p v-else-if="!files.length">暂无已发布的诊疗记录</p>
<ArchiveWorkspace v-else :original="originalFile" :files="files" :owner="patient.name+'　'+patient.code" :categories="categories" :stages="cabinetStages" @select="selectArchive" @release="reset">
<template #preview="{file}">
<template v-for="doc in [documents.get(Number(file.id))]" :key="file.id">
<template v-if="item&&doc&&doc.id===item.id&&doc.version===file.version">
<div class="file-actions">
<button :class="{on:mode==='报告'}" @click="detail('报告')">报告</button>
<button :class="{on:mode==='原件'}" @click="detail('原件')">原件</button>
<button v-if="analytes.length" :class="{on:mode==='指标趋势'}" @click="detail('指标趋势')">指标趋势</button>
<button v-if="doc.fields.length" :class="{on:mode==='资料来源'}" @click="detail('资料来源')">资料来源</button>
<button v-if="doc.images&&tabs.includes('imaging')" @click="emit('navigate','imaging',doc.event)">打开影像</button>
</div>
<p v-if="notice" role="alert">{{notice}}</p>
<p v-if="pending">正在读取…</p>
<template v-else-if="mode==='原件'">
<iframe v-if="original&&mime==='application/pdf'" :src="original" title="报告原件"/>
<img v-else-if="original&&['image/jpeg','image/png'].includes(mime)" :src="original" alt="报告原件">
<pre v-else-if="plain">{{plain}}</pre>
<a v-else-if="original" :href="original" :download="doc.filename">下载原件</a>
</template>
<div v-else-if="mode==='指标趋势'" class="chart">
<select aria-label="趋势指标" :value="metrics.has(metric)?metric:[...metrics.keys()][0]" @change="metric=($event.target as HTMLSelectElement).value"><option v-for="[k,v] of metrics" :value="k">{{v}}</option></select>
<div class="plot" v-if="points.length"><svg viewBox="0 0 800 204" role="img" aria-label="按检查时间排列的检验结果">
<defs><linearGradient id="trendWash" x1="0" x2="0" y1="0" y2="1"><stop stop-color="#388d81" stop-opacity=".18"/><stop offset="1" stop-color="#388d81" stop-opacity=".02"/></linearGradient></defs>
<polygon v-if="points.length>1" :points="[points[0].x+',166',...points.map(p=>p.x+','+p.y),points.at(-1)!.x+',166'].join(' ')" fill="url(#trendWash)"/>
<path v-for="y in [42,98,154]" :d="'M25 '+y+'H775'" stroke="#dfe9e7" stroke-dasharray="4 4"/>
<polyline :points="points.map(p=>p.x+','+p.y).join(' ')" stroke="var(--tea)" fill="none" stroke-width="2.5"/>
<g v-for="(p,i) in points" style="cursor:pointer"><circle :cx="p.x" :cy="p.y" r="5" fill="white" stroke-width="3" stroke="var(--tea)"/><text v-if="!i||p.x-points[i-1].x>45||Math.abs(p.y-points[i-1].y)>24" :x="p.x" :y="p.y-13" text-anchor="middle">{{p.f.value}}</text><title>{{dateText(p.r.stamp)}} · {{p.f.value}} {{p.f.unit}}</title></g>
<text x="28" y="192">{{points[0].r.stamp.slice(0,10)}}</text><text v-if="points.length>1" x="770" y="192" text-anchor="end">{{points.at(-1)?.r.stamp.slice(0,10)}}</text>
</svg></div><p v-else>无可绘制的定量结果</p>
<div class="measure" v-for="{r,f} in [...series].reverse()" :key="r.id"><span>{{dateText(r.stamp)}}</span><strong>{{f.value}} {{f.unit}}</strong><small>参考 {{f.lower||'—'}} ～ {{f.upper||'—'}}</small></div>
</div>
<template v-else-if="mode==='报告'">
<p class="file-meta">{{[doc.kind,doc.dept,doc.accession,'V'+doc.version].filter(Boolean).join('　·　')}}</p>
<button v-if="headline(item)>=0&&!abnormalOnly" class="summary" @click="detail('资料来源',headline(item))"><strong>{{item.fields[headline(item)].key}} ›</strong>{{item.fields[headline(item)].value}}</button>
<div class="labTools" v-if="analytes.length"><strong>检验项目</strong><small>{{analytes.length}} 项</small><span class="grow"/><label v-if="alerts.length" class="alertFilter"><input type="checkbox" v-model="abnormalOnly"> 仅看原报告标记异常的结果（{{alerts.length}}）</label></div>
<section v-if="analytes.length" class="labTable">
<div class="labGrid labLegend"><span>项目</span><span>本次结果</span><span>参考范围</span><span>上次结果</span><span>近期趋势</span></div>
<div class="labGrid labRecord" v-for="{f,i} in analytes.filter(x=>!abnormalOnly||flagged(x.f))" :key="i" :class="{flagged:flagged(f)}">
<button class="field labRow" @click="detail('资料来源',i)">
<span>{{f.key.split('::').pop()}}<small>{{f.code}}</small></span>
<span><strong>{{f.value||'—'}}</strong> <b v-if="flagged(f)">{{f.abnormal}}</b><small>{{f.unit}}</small></span>
<span>{{reference(f)}}</span>
<span>{{traces.get(i)?.last?.value||'—'}}<small>{{traces.get(i)?.last?.date.slice(0,10)}}</small></span>
</button>
<button class="spark" :aria-label="f.key+'趋势'" :title="f.key+' · 按检测顺序，点击查看完整时间趋势'" @click="showTrend(f)">
<svg v-if="traces.get(i)?.path" viewBox="0 0 72 26" fill="none" aria-hidden="true"><path d="M3 24h66" stroke="#d4e5e2" stroke-dasharray="2 3"/><path :d="traces.get(i)?.path" stroke="currentColor" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/><circle cx="69" :cy="traces.get(i)?.end" r="2.7" fill="currentColor"/></svg><Icon v-else name="trend"/>
</button></div>
</section>
<button class="field" v-for="{f,i} in prose.filter(x=>!abnormalOnly||flagged(x.f))" :key="i" @click="detail('资料来源',i)"><small>{{f.key.split('::').pop()}}</small><span>{{f.value}} {{f.unit}} <b v-if="flagged(f)">{{f.abnormal}}</b><small v-if="f.value===f.raw&&(f.lower||f.upper)" class="range">参考 {{reference(f)}} {{f.unit}}</small></span><span>›</span></button>
</template>
<div class="trace" v-else>
<select aria-label="查看字段" :value="selected" @change="selected=Number(($event.target as HTMLSelectElement).value)" ><option v-for="(f,i) in item.fields" :value="i">{{f.key}}</option></select>
<p>{{item.fields[selected]?.value}} {{item.fields[selected]?.unit}}</p>
<small>原值　{{item.fields[selected]?.raw}} {{item.fields[selected]?.original_unit}}　·　{{item.fields[selected]?.source}}</small>
<p><button @click="detail('原件')">查看原件</button> {{item.filename}}</p>
<p>签发　{{dateText(item.signed||item.day)}}　首次可见　{{dateText(item.available)}}</p>
<h3>版本记录</h3><p v-for="h in history">v{{h.version}}　{{h.action}}　{{h.values[selected]}}　<small>{{h.created}} UTC</small></p>
</div>
</template>
</template>
</template>
</ArchiveWorkspace>
</div>
</template>
<style scoped>
.patient-files{padding:6px 1.2%}
.file-actions{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:16px}
.file-actions button{border:1px solid #d7e4f3;padding:7px 13px;border-radius:8px;color:#275aa0}
.file-meta{color:#617792;font-size:14px}
.file-actions .on,.summary{background:var(--wash);color:var(--tea)}
.patient-files iframe{width:100%;height:54vh;border:0}
img{max-width:100%}pre{white-space:pre-wrap}
.field,.measure{display:grid;grid-template-columns:34% 1fr 16px;align-items:center;gap:8px;width:100%;text-align:left;padding:10px 6px;border-bottom:1px solid #e5edf8;white-space:pre-line}
.field:hover,.spark:hover{background:#edf5ff}
.field b{color:#a04821}
.summary{display:block;width:100%;text-align:left;white-space:pre-line;padding:16px;margin-bottom:12px}
.labGrid{display:grid;grid-template-columns:1.45fr 1fr 1fr 1fr 70px;align-items:center;font-size:13px}
.labGrid .labRow{grid-column:1/5;grid-template-columns:1.45fr 1fr 1fr 1fr}
.labGrid small{display:block;font-size:12px}
.spark svg{width:100%;max-height:25px}
.labTools{display:flex;gap:12px;align-items:center;margin-bottom:8px;font-size:13px}
.labLegend{background:#eef5fd;padding:8px 6px}
.measure{grid-template-columns:1.5fr 1fr 1fr}
.plot svg{width:100%;font-size:14px;fill:#1e456a}
.plot{margin:18px 0}
.trace select,.chart select{max-width:100%}
</style>
