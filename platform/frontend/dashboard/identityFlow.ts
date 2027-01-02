export const identityCategories = {
  names:['检查与检验报告','病历与记录','图片与影像'],
  colors:['#069b9e','#e49a22','#5966cc']
} as const

export interface IdentityFlowData {
  counts: readonly number[]
  patients: number
  received: number
  patientSummary?: {new:number;existing:number;unrecorded:number}
}

// Keep SVG definitions, animation and styles local to each instance.
// Dynamic content is restricted to validated numbers and internal constants.
export function drawIdentityFlow(host:ShadowRoot,{counts,patients,received,patientSummary}:IdentityFlowData){
  if(counts.length!==3||![...counts,patients,received].every(n=>Number.isSafeInteger(n)&&n>=0))throw Error('归集数据无效')
  const total=counts.reduce((s,n)=>s+n,0)
  if(received<total||patients>total||(!patients&&total))throw Error('归集数量不一致')
  const pending=received-total
  if(patientSummary&&(!Object.values(patientSummary).every(n=>Number.isSafeInteger(n)&&n>=0)||
      patientSummary.new+patientSummary.existing+patientSummary.unrecorded!==patients))throw Error('档案统计不一致')
  const fmt=(n:number)=>n.toLocaleString('zh-CN')
  const {names,colors}=identityCategories
  const icons=[
   `<defs><linearGradient id="lab" x2=".65" y2="1"><stop stop-color="#57dfc9"/><stop offset="1" stop-color="#00878b"/></linearGradient></defs>
   <rect x="10" y="11" width="37" height="44" rx="5" fill="#06767c" transform="rotate(-13 29 33)"/>
   <g transform="translate(11 13) skewY(-10)">
   <rect width="39" height="46" rx="5" fill="#17ada8"/><rect x="2" y="-2" width="39" height="46" rx="5" fill="url(#lab)"/>
   <rect x="6" y="2" width="31" height="37" rx="3" fill="#f3fffe"/>
   <path d="M11 9h13M11 14h19" stroke="#88dcd2" stroke-width="3"/>
   <path d="M9 26h6l4-7 5 13 4-7h6" stroke="#019c94" stroke-width="3.5" fill="none"/></g>
   <circle cx="48" cy="45" r="12" fill="#07767c"/><circle cx="48" cy="43" r="12" fill="url(#lab)"/>
   <path d="M43 43h10M48 38v10" stroke="white" stroke-width="3.5"/>`,
   `<defs><linearGradient id="chart" x2=".55" y2="1"><stop stop-color="#ffce61"/><stop offset="1" stop-color="#ed8b0c"/></linearGradient></defs>
   <g transform="translate(1 12) skewY(-10)">
   <rect x="6" y="3" width="43" height="46" rx="5" fill="#b45d08"/>
   <rect x="10" y="1" width="42" height="44" rx="4" fill="#ffbd45"/>
   <rect x="14" y="5" width="40" height="42" rx="3" fill="#fff0c3"/>
   <rect x="17" y="9" width="40" height="40" rx="3" fill="#fffcf2"/>
   <rect x="10" y="12" width="46" height="41" rx="5" fill="#d47506"/>
   <rect x="12" y="10" width="46" height="41" rx="5" fill="url(#chart)"/>
   <path d="M20 10v41" stroke="#ffe38c" stroke-width="2"/>
   <path d="M33 26h12M39 20v12" stroke="white" stroke-width="4.5" stroke-linecap="butt"/>
   <path d="M30 40h18" stroke="#fff2cf" stroke-width="3"/></g>`,
   `<defs><linearGradient id="film" x2=".7" y2="1"><stop stop-color="#909eff"/><stop offset="1" stop-color="#4252b6"/></linearGradient></defs>
   <rect x="7" y="10" width="44" height="39" rx="5" fill="#6674d5" transform="rotate(-14 29 30)"/>
   <g transform="translate(10 17) skewY(-10)">
   <rect x="0" y="0" width="46" height="43" rx="5" fill="#344499"/>
   <rect x="2" y="-2" width="46" height="42" rx="5" fill="#d8e1ff"/>
   <rect x="5" y="1" width="46" height="40" rx="5" fill="url(#film)"/>
   <rect x="10" y="6" width="36" height="30" rx="3" fill="#ecf2ff"/>
   <circle cx="36" cy="14" r="4" fill="#8b9def"/>
   <path d="M10 30l9-12q2-3 5 0l12 16H10" fill="#8796ef"/>
   <path d="M21 36l13-13q2-2 4 0l8 8v3q0 2-2 2" fill="#5265cd"/></g>`
  ]
  const perc=(n:number)=>total?(100*n/total).toFixed(1).replace(/\.0$/,'')+'%':'—'
  const each=(f:(n:number,i:number,c:string)=>string)=>counts.map((n,i)=>f(n,i,colors[i])).join('')
  let pos=0
  const shine=(d:string,delay:number,width:number)=>'<path class="glint" style="animation-delay:-'+delay+'s" d="'+d+'" stroke-width="'+width+'"/>'
  const ribbons=each((n,i,c)=>{
    if(!n)return ''
    const scale=Math.min(104,54*total/Math.max(...counts)),h=scale*n/total,y=96+pos+h/2-scale/2,start=32+64*i
    pos+=h
    const curve=(offset:number)=>'M0 '+(start+offset)+' C128 '+(start+offset)+' 172 '+(y+offset)+' 316 '+(y+offset)+' H356'
    const threads=Array.from({length:Math.max(0,Math.floor(h/7)-1)},(_,j)=>'<path d="'+curve(h*((j+1)/Math.floor(h/7)-.5))+'" stroke="white" stroke-opacity=".42" fill="none" stroke-width=".95"/>').join('')
    return '<g data-id="'+i+'"><path fill="url(#r'+i+')" d="M0 '+(start-h/2)+' C128 '+(start-h/2)+' 172 '+(y-h/2)+' 316 '+(y-h/2)+' H356 v'+h+' H316 C172 '+(y+h/2)+' 128 '+(start+h/2)+' 0 '+(start+h/2)+'Z"/><path d="M0 '+(start-h/2)+'v'+h+'" stroke="'+c+'" stroke-width="6"/>'+threads+shine(curve(0),i*.7+.2,Math.min(2.8,h))+(h>20?shine(curve(h*.26),i*.7+1.15,1.65):'')+'</g>'
  })
  pos=0
  const ring=each((n,i,c)=>{
    if(!n)return ''
    const length=n*100/total,gap=n===total?0:Math.min(.6,length*.1)
    const arc='<circle data-id="'+i+'" cx="100" cy="100" r="84" fill="none" stroke="'+c+'" stroke-width="11" pathLength="100" stroke-dasharray="'+(length-gap)+' 100" stroke-dashoffset="'+(-pos-gap/2)+'" transform="rotate(-90 100 100)"/>'
    pos+=length
    return arc
  })
  host.innerHTML=`
<style>
*{box-sizing:border-box}
:host{display:block;min-width:0;container-type:inline-size;font-family:"Microsoft YaHei UI","Microsoft YaHei",sans-serif;color:#193555;font-variant-numeric:tabular-nums}
section{min-height:100%;background:white;border:1px solid #dbe5f0;border-radius:1.52cqw;padding:1.65cqw 2.2cqw 1.85cqw}
header,.source,.right,.count,button,.dest{display:flex;align-items:center}
header{gap:1cqw}
h2{font-size:2.08cqw;margin:0;line-height:1.3;letter-spacing:.03em}
header svg{width:3.15cqw}
.right{margin-left:auto;gap:1.3cqw;font-size:1.42cqw;color:#607590}
.right b{color:#223e60;font:600 1.67cqw Arial}
.right i{height:1.35cqw;width:1px;background:#dae3ef}
.count{gap:.52cqw}
main{margin-top:1.35cqw;display:grid;grid-template-columns:25.6% 23% 18% 10% 23.4%;align-items:center}
.source{height:16.25cqw;flex-direction:column;justify-content:space-around;padding-right:1.25cqw}
button{font:inherit;font-size:1.59cqw;font-weight:500;color:inherit;white-space:nowrap;width:100%;height:4.75cqw;gap:.88cqw;padding:0;border:0;background:none;cursor:pointer;outline-offset:.15cqw;border-radius:.7cqw}
button svg{width:4.35cqw;height:4.35cqw;flex:none;filter:drop-shadow(0 .18cqw .2cqw #1936571c);stroke-linecap:round;stroke-linejoin:round}
button b{font:600 2.04cqw Arial;margin-left:auto}
button[aria-pressed=true],button:hover{color:var(--ink)}
.track{display:block;width:114%;height:16.25cqw;overflow:hidden}
.hub{position:relative;aspect-ratio:1;display:grid;place-items:center;background:#fff;border-radius:50%}
.hub svg{width:100%;position:absolute;inset:0}
.label{display:grid;justify-items:center;position:relative;gap:.38cqw;font-size:1.52cqw;color:#4d637e}
.label b,.dest b{font:700 4.05cqw/1.05 Arial;color:#153758}
.bridge{width:132%;margin-left:-4%;overflow:visible}
.dest{justify-content:flex-end;gap:.5cqw}
.dest svg{width:10.1cqw;filter:drop-shadow(0 .42cqw .42cqw #254d9720)}
.dest div{display:grid;gap:.55cqw;white-space:nowrap;color:#4d637e;font-size:1.56cqw}
.dest b{color:#304895}
[data-id]{transition:opacity .16s}
.dest .new-count{font-size:1.2cqw;color:#078579;font-weight:500}
.dim{opacity:.19}
svg [data-id]{cursor:pointer}
/* SVG group outlines are clipped by the viewport. Keyboard focus stays visible on the category buttons. */
svg [data-id]:focus{outline:none}
.right .ratio{background:#e4f7f6;border-radius:2cqw;padding:.55cqw 1.07cqw;display:flex;align-items:center;gap:.5cqw;color:#007473}
.right .ratio b{color:inherit;font-size:1.51cqw}
.glint{stroke:#fff;fill:none;pointer-events:none;stroke-linecap:round;stroke-dasharray:20 9 3 148;opacity:0}
@media(prefers-reduced-motion:no-preference){
.glint{opacity:.88;animation:stream 2.4s linear infinite}
.track g.focus .glint{opacity:1;filter:drop-shadow(0 0 2px white)}
.bridge .glint{stroke-dasharray:14 6 2 98;animation-duration:1.2s;animation-name:outflow}
@keyframes stream{to{stroke-dashoffset:-180}}
@keyframes outflow{to{stroke-dashoffset:-120}}}
@container(max-width:900px){
section{padding:2cqw} button{font-size:1.68cqw} .right,.label{font-size:1.55cqw}
.source{padding-right:1cqw}}
</style>
<section aria-label="院内身份归集">
<header>
<svg viewBox="0 0 40 40" aria-hidden="true"><circle cx="14" cy="11" r="7" fill="#1ab0ad"/><circle cx="28" cy="12" r="6" fill="#96a2ed"/><path fill="#5867cd" d="M22 20Q38 17 38 34H24Z"/><path fill="#057f81" d="M2 34Q2 19 14 19T27 34Z"/></svg>
<h2>院内身份归集</h2>
<div class="right"><span class="count">已接收 <b>${fmt(received)}</b> 份</span><i></i><span class="count">待关联 <b style="color:${pending?'#b46212':'#607590'}">${fmt(pending)}</b> 份</span><span class="ratio">归集率 <b>${received?(total*100/received).toFixed(1).replace(/\.0$/, "")+"%":"—"}</b></span></div>
</header>
<main>
<div class="source">${each((n,i,c)=>'<button type="button" data-id="'+i+'" aria-pressed="false" aria-label="'+names[i]+' '+fmt(n)+' 份，占已归集文件 '+perc(n)+'" style="--ink:'+c+';--tint:'+c+'17"><svg viewBox="0 0 64 64" aria-hidden="true">'+icons[i]+'</svg>'+names[i]+'<b>'+fmt(n)+'</b></button>')}</div>
<svg class="track" viewBox="0 0 356 192" preserveAspectRatio="none" aria-hidden="true">
<defs>${each((n,i,c)=>'<linearGradient id="r'+i+'"><stop stop-color="'+c+'" stop-opacity=".72"/><stop offset="1" stop-color="'+c+'" stop-opacity=".34"/></linearGradient>')}</defs>${ribbons}</svg>
<div class="hub"><svg viewBox="0 0 200 200" aria-hidden="true"><circle cx="100" cy="100" r="96" stroke="#e5edf6" stroke-width=".9" fill="white"/><circle cx="100" cy="100" r="84" stroke="#eff3f9" fill="white" stroke-width="13"/>${ring}<circle cx="100" cy="100" r="73" stroke="#edf3fa" stroke-width="1" fill="#fafcff"/></svg><div class="label" aria-live="polite"><b class="label-value">${fmt(total)}</b><span>已归集文件</span></div></div>
<svg style="opacity:${total?1:0}" class="bridge" viewBox="0 0 136 64" aria-hidden="true"><defs><linearGradient id="archiveFlow"><stop stop-color="#0a9bad" stop-opacity=".35"/><stop offset="1" stop-color="#4659b7" stop-opacity=".65"/></linearGradient></defs><path fill="url(#archiveFlow)" d="M0 4 C56 4 72 20 136 20 L136 44 C72 44 56 60 0 60 Q8 32 0 4Z"/><path d="M4 14 C56 14 72 24 136 24 M5 23C56 23 72 28 136 28 M5 32H136 M5 41C56 41 72 36 136 36 M4 50C56 50 72 40 136 40" fill="none" stroke="white" stroke-opacity=".38"/>${total?shine('M4 14 C56 14 72 24 136 24',.35,1.7)+shine('M5 32H136',.8,2.6)+shine('M4 50 C56 50 72 40 136 40',.1,1.7):''}</svg>
<div class="dest"><svg aria-hidden="true" viewBox="25 5 218 200">
<defs>
<linearGradient id="cover" x2=".85" y2="1"><stop stop-color="#787fe2"/><stop offset="1" stop-color="#3546a6"/></linearGradient>
<linearGradient id="edge" x2="0" y2="1"><stop stop-color="#5364c1"/><stop offset="1" stop-color="#2e3486"/></linearGradient>
<linearGradient id="paper" x2="0" y2="1"><stop stop-color="white"/><stop offset="1" stop-color="#dcecff"/></linearGradient>
</defs>

<g transform="translate(22 26) skewY(-10)">
<path d="M36 151L18 46Q16 35 26 35H78L91 47H169Q176 47 177 55L174 150Z" fill="url(#edge)"/>
<path d="M43 132L32 35Q31 29 38 29H83L92 19H133Q141 19 141 28L153 135" fill="#83b4f7"/>
<path d="M53 136L46 45Q45 37 53 37H121L130 26H160Q168 26 168 34L170 133" fill="#b3d4ff"/>
<rect x="57" y="44" width="108" height="95" rx="7" fill="#81a5e2"/>
<rect x="61" y="40" width="109" height="98" rx="7" fill="url(#paper)"/>
<circle cx="86" cy="62" r="8" fill="#598edf"/><path d="M72 84Q72 72 86 72T100 84Z" fill="#598edf"/>
<path stroke="#adc8f2" stroke-width="4" stroke-linecap="round" d="M113 60H153M113 71H143"/>
<path d="M37 148L48 82Q49 74 56 74H100L110 86H191Q200 86 199 94L187 154Q185 163 178 163H45Q34 163 37 148" fill="#e2f0ff"/>
<path d="M35 149L47 86Q48 78 55 78H99L109 90H191Q200 90 198 99L187 157Q185 165 177 165H44Q33 165 35 149" fill="url(#cover)"/>
<rect x="67" y="111" width="56" height="22" rx="4" transform="skewX(-9) translate(19)" fill="#f1f7ff" opacity=".94"/>
<path d="M81 122H113" stroke="#5a8de0" stroke-width="3" stroke-linecap="round"/>
</g></svg>
<div><b>${fmt(patients)}</b>${patientSummary?'本批次患者档案':'院内患者档案'}${patientSummary&&!patientSummary.unrecorded?'<small class="new-count">本批次新建 '+fmt(patientSummary.new)+' 人</small>':''}</div></div>
</main></section>`
  const main=host.querySelector('main')!
  let active=-1
  function show(idx:number){
   main.querySelectorAll<HTMLElement|SVGElement>('[data-id]').forEach(el=>{el.classList.toggle('dim',idx!==-1&&Number(el.dataset.id)!==idx);el.classList.toggle('focus',idx===Number(el.dataset.id))})
   main.querySelectorAll('button').forEach((btn,i)=>btn.setAttribute('aria-pressed',String(i===active)))
   const num=main.querySelector('b.label-value')! as HTMLElement
   num.textContent=idx===-1?fmt(total):perc(counts[idx])
   num.style.color=colors[idx]||''
   num.style.fontSize=num.textContent.length>5?'2.9cqw':''
   main.querySelector('.label span')!.textContent=idx===-1?'已归集文件':'归集占比'
  }
  for(const el of Array.from(main.querySelectorAll<HTMLElement|SVGElement>('[data-id]'))){
   const i=Number(el.dataset.id)
   el.onfocus=()=>{if(el.matches(':focus-visible'))show(i)}
   el.onblur=()=>show(active)
   el.onpointerenter=e=>{if(e.pointerType!=='touch')show(i)}
   el.onpointerleave=()=>show(active)
   el.onclick=()=>{active=active===i?-1:i;show(active)}
  }
  main.onkeydown=e=>{if(e.key==='Escape'&&active!==-1){e.stopPropagation();active=-1;show(-1)}}
  show(-1)
}
