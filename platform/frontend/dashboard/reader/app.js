const selected=new Set()
const accepts=d=>!selected.size||selected.has(d.stage)
const filtered=cat=>files(cat).filter(accepts)
import {samples,archive,stages,escape,internalId} from './model'
import css from './ui.css?inline'
import {thumbnail} from './render'
const style=document.createElement('style')
style.textContent=css
document.head.append(style)
import {byId,groups,color,files,layouts,defaults,pad,DocumentThumbnail,LayoutPicker,geometry} from './model'
import {DocumentViewer,LinkedViewer,DocumentMagnifier} from './viewer'
import {icon,button as btn} from './icons'
const $=s=>document.querySelector(s)
const clamp=(v,a,b)=>Math.min(b,Math.max(a,v))
const chosen=v=>v?'class="on"':''
$('#app').innerHTML=`<header>${btn('side','PanelLeftOpen','展开资料栏','', 'id="reopen"')}<b>ECFL</b><button id="back" data-act="archive">${icon('ChevronLeft',16)}档案柜</button>
 <div id="controls"></div><div id="right">${btn('layout','LayoutGrid','切换布局','布局'+icon('ChevronDown',14))}
 <div id="sync">${btn('link','Link2','同步阅览','同步')+btn('options','ChevronDown','同步设置')}</div>
 <em></em>${btn('full','Maximize','全屏阅览')}</div></header>
 <div id="desk"><aside><div id="person"><div>${escape(archive.owner[0])}</div><span>${escape(archive.owner.split("　")[0])}<small>${escape(archive.owner.split("　").slice(1).join(" "))}</small></span>${btn('side','PanelLeftClose','收起资料栏')}</div>
 <label id="find">${icon('Search',16)}<input placeholder="搜索文件、日期" aria-label="搜索文件"></label>
 <button id="stageFilter" data-act="stages"></button><div id="sub"><b>全部资料</b><small>${samples.length} 份</small></div><div id="library"></div> <footer><div id="dockTitle">${icon('Layers',19)}<b>阅览篮</b><small id="size"></small></div>
 <div id="dock"></div><div id="dockOps">${btn('basket','Plus','挑选文件','', 'class="placeholder"')}${btn('clear','Trash2','清空阅览篮')+btn('compare','Columns2','并排查看','并排查看','class="primary"')}</div></footer></aside><main><div id="board"></div></main></div>
 <div id="pop" hidden></div><div id="tip" hidden></div><div id="toast" role="status" hidden></div>`
const board=$('#board'),pop=$('#pop'),tip=$('#tip')
let timeout
function notify(s){
 clearTimeout(timeout);$('#toast').textContent=s;$('#toast').hidden=false
 timeout=setTimeout(()=>$('#toast').hidden=true,2400)
}
function DocumentStack(d,n){
 return `<span class="stack" style="--tone:${color(d)}">${n>1?'<i></i><i></i>':''}${DocumentThumbnail(d)}</span>`
}
function row(d,selected=false){
 return `<div class="docrow ${selected?'selected':''}" draggable="true" data-file="${d.id}" style="--tone:${color(d)}">
 <button data-act="pick:${d.id}">${DocumentThumbnail(d)}<span>${d.name}<small>${d.date}　·　${d.stage}</small></span></button>
 ${btn('collect:'+d.id,app.bag.includes(d.id)?'Check':'Plus',app.bag.includes(d.id)?'从阅览篮移除':'加入阅览篮','',chosen(app.bag.includes(d.id)))}</div>`
}
function DocumentSwitcher(docs,title,id){
 return `<h3>${title}<small>${docs.length} 份</small></h3><div class="choices">${docs.map(d=>row(d,id===d.id)).join('')}</div>`
}
function FloatingToolbar(p){
 const zoom=p?Math.round(p.factor()*100):100
 return `${btn('add','FilePlus2','添加文件','添加文件')}<em></em>
 ${btn('out','ZoomOut','缩小')}<button class="zoom" data-act="width" title="恢复适宽">${zoom}%</button>${btn('in','ZoomIn','放大')}
 ${btn('width','ScanLine','适应宽度','',chosen(p?.fit==='width'&&p?.zoom===1))}
 ${btn('fit','Scan','适应整页','',chosen(p?.fit==='page'))}
 ${btn('rotate','RotateCw','顺时针旋转')+btn('glass','Search','局部放大镜 · 按住 Alt 临时使用','',chosen(app.glass))}
 <em></em>${btn('swap','ArrowLeftRight','与下一窗口交换','',app.panes.length<2?'disabled':'')+btn('focus',app.focus?'Shrink':'Expand',app.focus?'退出专注':'专注当前文件','',chosen(app.focus))}
 ${'<em></em>'+btn('save',app.bag.includes(p?.doc?.id)?'Check':'Layers',app.bag.includes(p?.doc?.id)?'已在阅览篮':'当前文件加入阅览篮','',app.bag.includes(p?.doc?.id)?'class="saved"':'')}`
}
function ReadingDock(){
 archive.sync(app.bag.map(id=>byId.get(id).key))
 $('#size').textContent=app.bag.length+'/4'
 $('#dock').innerHTML=app.bag.map(id=>{
  const d=byId.get(id)
  return `<div class="dockItem" draggable="true" data-dock="${id}" style="--tone:${color(d)}"><button data-act="pick:${id}">${DocumentThumbnail(d)}<span>${d.stage} · ${d.cat}<small>${d.date}</small></span></button>${btn('collect:'+id,'X','移出阅览篮')}</div>`
 }).join('')
 $('footer').classList.toggle('unused',!app.bag.length)
 $('.placeholder').hidden=app.bag.length===4
 $('[data-act="compare"]').disabled=!app.bag.length
 $('[data-act="clear"]').disabled=!app.bag.length
}
function layoutPopup(){
 const s=LayoutPicker()
 return s.replace('data-act="layout:'+app.layout+'"','class="on" data-act="layout:'+app.layout+'"')
}
function syncPopup(){
 const f=app.link.flags
 return '<h3>同步设置</h3>'+Object.entries({scroll:'同步滚动',zoom:'同步缩放',page:'同步翻页'}).map(([k,v])=>`<label class="option">${v}<input type="checkbox" data-flag="${k}" ${f[k]?'checked':''}></label>`).join('')+
 btn('align','AlignVerticalJustifyCenter','与当前窗口对齐','与当前窗口对齐')+
 '<p>按住 Shift 滚动可单独校准。固定的文件不参与同步。</p>'
}
class ResizableSplitPane{
 constructor(app){this.app=app;this.reset()}
 reset(){this.x=this.app.layout===3?1/3:this.app.layout===4?.555:.5;this.y=.5;this.x2=2/3}
 draw(){
  const mode=this.app.layout
  board.querySelectorAll('.divider').forEach(e=>e.remove())
  const keys=[[],['x'],['y'],['x','x2'],['x','y'],['x','y']][mode]
  keys.forEach(k=>{
   const d=document.createElement('div');d.className='divider '+(k==='y'?'horizontal':'vertical')
   d.dataset.axis=k;d.title='拖动调整大小，双击复位';d.innerHTML='<i></i>'
   d.onpointerdown=e=>{d.setPointerCapture(e.pointerId);board.classList.add('resizing')}
   d.onpointermove=e=>{
    if(!d.hasPointerCapture(e.pointerId))return
    const r=board.getBoundingClientRect(),hor=k==='y',min=hor?Math.min(.32,155/r.height):Math.min(.27,235/r.width)
    let v=hor?(e.clientY-r.top)/r.height:(e.clientX-r.left)/r.width
    for(const stop of [1/3,.5,2/3])if(Math.abs(stop-v)<.013)v=stop
    this[k]=clamp(v,k==='x2'?this.x+min:min,mode===3&&k==='x'?this.x2-min:1-min)
    this.position()
   }
   d.onlostpointercapture=()=>board.classList.remove('resizing')
   d.ondblclick=()=>{this.reset();this.position()}
   board.append(d)
  })
  this.position()
 }
 position(){
  const a=this.app,rects=geometry(a.layout,this.x,this.y,this.x2)
  a.panes.forEach((p,i)=>{
   const [x,y,w,h]=a.focus?[0,0,1,1]:rects[i]
   p.el.hidden=a.focus&&p!==a.active
   Object.assign(p.el.style,{left:x*100+'%',top:y*100+'%',width:'calc('+w*100+'% - 10px)',height:'calc('+h*100+'% - 10px)'})
  })
  board.querySelectorAll('.divider').forEach(el=>{
   const k=el.dataset.axis
   el.hidden=a.focus
   if(k==='y'){el.style.top='calc('+this.y*100+'% - 10px)';el.style.left=a.layout===4?this.x*100+'%':'0'}
   else el.style.left='calc('+this[k]*100+'% - 10px)'
  })
  a.tools()
 }
}
class MultiDocumentViewer{
 constructor(){
  this.board=board;this.panes=[];this.bag=[];this.offsets={};this.drag=null
  this.reduced=matchMedia('(prefers-reduced-motion: reduce)').matches
  this.link=new LinkedViewer(this);this.lens=new DocumentMagnifier()
  this.split=new ResizableSplitPane(this)
 }
 setLayout(index,ids){
  const n=layouts[index][2]
  if(!ids&&this.panes.filter(p=>p.pin).length>n){notify('请先解除部分固定');return}
  this.focus=false;this.layout=index
  if(ids){
   const old=this.panes.slice()
   this.panes=ids.map(id=>{
    const i=old.findIndex(p=>p.doc?.id===id)
    return i<0?new DocumentViewer(this,id):old.splice(i,1)[0]
   })
   old.forEach(p=>p.destroy())
  }else if(this.panes.length>n){
   const keep=[...new Set([...this.panes.filter(p=>p.pin),this.active,...this.panes])].slice(0,n)
   for(const p of this.panes)if(!keep.includes(p))p.destroy()
   this.panes=this.panes.filter(p=>keep.includes(p))
  }
  while(this.panes.length<n){
   const i=this.panes.length
   const next=ids?ids[i]:this.bag.find(id=>!this.panes.some(q=>q.doc?.id===id))
   this.panes.push(new DocumentViewer(this,next))
  }
  this.split.reset()
  this.activate(this.panes.includes(this.active)?this.active:this.panes[0],true)
  this.split.draw()
 }
 activate(p,force=false){
  if(!p||this.active===p&&!force)return
  this.active=p
  document.querySelectorAll('#library .group').forEach(el=>el.classList.toggle('current',groups[+el.dataset.group]===p.doc?.cat))
  this.panes.forEach(q=>q.el.classList.toggle('active',q===p));this.tools()
 }
 tools(){
  if(!this.active)return
  const empty=!this.panes.some(p=>p.doc)
  board.classList.toggle('unfilled',empty)
  $('#controls').hidden=empty
  $('[data-act=link]').setAttribute('aria-pressed',String(this.link.enabled))
  const html=FloatingToolbar(this.active)
  if(this.lastTools!==html){$('#controls').innerHTML=html;this.lastTools=html}
  for(const b of document.querySelectorAll('#controls button:not([data-act=add],[data-act=swap],[data-act=focus])'))b.disabled=!this.active.doc
  $('#sync').classList.toggle('enabled',this.link.enabled)
  $('#desk').classList.toggle('magnifying',!!this.glass)
 }
 swap(a,b){
  if(!a||!b||a===b)return
  const i=this.panes.indexOf(a),j=this.panes.indexOf(b)
  if(i<0||j<0)return
  this.panes[i]=b;this.panes[j]=a;this.split.position()
 }
 close(p){
  if(this.panes.length===1){p.load();this.tools();return}
  this.panes.splice(this.panes.indexOf(p),1);p.destroy()
  this.setLayout(defaults[this.panes.length])
 }
 pick(id,slot=this.active){
  if(!byId.has(id))return
  if(slot.pin){
   const other=this.panes.find(p=>!p.pin)
   if(!other){notify('请解除固定或添加窗口');return}
   slot=other
  }
  if(this.focus&&slot!==this.active)this.focus=false
  slot.load(id);this.activate(slot,true);this.split.position()
 }
 add(id){
  let free=!this.active.doc?this.active:this.panes.find(p=>!p.doc)
  if(!free){
   if(this.panes.length===4){notify('最多并排四份，可选择替换当前文件');return}
   this.setLayout(defaults[this.panes.length+1])
   free=this.panes.at(-1)
  }
  this.pick(id,free)
 }
 relative(step){
  const p=this.active
  if(!p?.doc||p.pin)return
  const list=p.group
  this.pick(list[(list.indexOf(p.doc)+step+list.length)%list.length].id)
 }
 begin(e,data){
  this.drag=data;e.dataTransfer.setData('text/plain','ECFL');e.dataTransfer.effectAllowed='copyMove';document.body.classList.add('dragging')
 }
 drop(p){
  if(this.drag?.pane)this.swap(this.drag.pane,p)
  else if(this.drag?.id){if(p.pin)notify('该窗口已固定');else this.pick(this.drag.id,p)}
 }
}
const app=new MultiDocumentViewer()
app.groupFor=doc=>accepts(doc)?filtered(doc.cat):files(doc.cat).filter(d=>d.stage===doc.stage)
function stageMenu(){
 return ['all',...stages].map(k=>{
  const on=k==='all'?!selected.size:selected.has(k)
  return '<button data-act="filter:'+stages.indexOf(k)+'" aria-pressed="'+on+'" '+chosen(on)+'>'+(k==='all'?'全部阶段':k)+(on?icon('Check',16):'')+'</button>'
 }).join('')
}
function refreshFilter(){
 app.offsets={}
 library()
 for(const p of app.panes)if(p.doc)p.header()
}
function library(){
 const q=$('#find input').value.toLowerCase().trim()
 $('#stageFilter').innerHTML=icon('SlidersHorizontal',15)+'<span>'+(selected.size?stages.filter(s=>selected.has(s)).join(' · '):'全部阶段')+'</span>'+icon('ChevronDown',15)
 $('#stageFilter').classList.toggle('on',!!selected.size)
 const count=samples.filter(d=>accepts(d)&&(d.cat+d.name+d.stage+d.date).toLowerCase().includes(q)).length
 $('#sub small').textContent=count+' 份'
 $('#sub b').textContent=selected.size||q?'筛选结果':'全部资料'
 $('#library').innerHTML=groups.map((cat,i)=>{
  const set=filtered(cat),shown=set.filter(d=>(cat+d.name+d.stage+d.date).toLowerCase().includes(q))
  if(!shown.length)return ''
  const doc=shown[(app.offsets[i]||0)%shown.length]
  return `<div class="group ${app.active?.doc?.cat===cat?'current':''}" data-group="${i}" data-file="${doc.id}" draggable="true" style="--tone:${color(doc)}">
   <button data-act="stack:${i}" title="展开${cat}，滚轮翻找或拖入窗口">${DocumentStack(doc,shown.length)}
   <span>${cat}<small>${shown.length} 份</small></span></button>${btn('stack:'+i,'ChevronRight','展开'+cat)}</div>`
 }).join('')||'<p>未找到匹配文件</p>'
}
function hide(){pop.hidden=true;tip.hidden=true;app.popup=null}
function popup(anchor,kind,html){
 if(app.popup===kind){hide();return}
 app.popup=kind;tip.hidden=true;pop.hidden=false;pop.className=kind.split(':')[0]
 pop.innerHTML=html
 const b=anchor.getBoundingClientRect(),side=kind.startsWith('stack')||kind==='basket'
 const x=side?b.right+12:b.left+b.width/2-pop.offsetWidth/2
 const y=side?b.top-12:b.bottom+pop.offsetHeight+14<innerHeight?b.bottom+9:b.top-pop.offsetHeight-9
 pop.style.left=clamp(x,12,innerWidth-pop.offsetWidth-12)+'px'
 pop.style.top=clamp(y,10,innerHeight-pop.offsetHeight-10)+'px'
 if(!app.reduced)pop.animate([{opacity:.5,transform:'translateY(5px)'},{opacity:1,transform:'none'}],{duration:160})
}
function collect(id,from,remove=true){
 if(!id)return
 const origin=from?.getBoundingClientRect()
 const index=app.bag.indexOf(id)
 if(index>=0){if(!remove){notify('已在阅览篮中');return}app.bag.splice(index,1)}
 else{
  if(app.bag.length>=4){notify('阅览篮已满，最多选择四份');return}
  $('#desk').classList.remove('closed')
  app.bag.push(id)
 }
 tip.hidden=true;ReadingDock();app.tools()
 pop.querySelectorAll('.docrow').forEach(el=>{
  const has=app.bag.includes(el.dataset.file)
  el.lastElementChild.outerHTML=btn('collect:'+el.dataset.file,has?'Check':'Plus',has?'从阅览篮移除':'加入阅览篮','',chosen(has))
 })
 if(index<0&&from&&!app.reduced){
  const target=$('#dock .dockItem:last-of-type .thumb'),doc=byId.get(id)
  const b=origin,t=target.getBoundingClientRect()
  const el=document.createElement('div');el.className='fly';el.innerHTML=DocumentThumbnail(doc)
  document.body.append(el)
  el.animate([{transform:`translate(${b.x}px,${b.y}px) scale(1.1)`},{transform:`translate(${(t.x+b.x)/2}px,${Math.min(t.y,b.y)-80}px) rotate(-12deg)`},{transform:`translate(${t.x}px,${t.y}px) scale(.62)`}],{duration:410,easing:'ease-in-out'}).finished.then(()=>el.remove())
 }
}

function promptFiles(el,type){

 popup(el,type,`<h3>${type==='add'?'添加到工作台':'加入阅览篮'}<small>${selected.size?'已筛选':'全部文件'}</small></h3><div class="choices">${samples.filter(accepts).map(d=>row(d,false)).join('')}</div>`)
}
function action(el){
 const [act,arg]=el.dataset.act.split(':'),p=app.active
 const old=app.popup
 if(old===el.dataset.act&&['options','switch','layout','stack','basket','add'].includes(act)){hide();return}
 if(!p.doc&&['in','out','width','fit','rotate','glass','save','align'].includes(act))return
 switch(act){
 case 'archive':hide();app.lens.hide();archive.back();return
 case 'stages':popup(el,'stages',stageMenu());return
 case 'filter':{
  const stage=stages[Number(arg)]
  if(!stage)selected.clear()
  else if(selected.has(stage))selected.delete(stage)
  else selected.add(stage)
  if(selected.size===stages.length)selected.clear()
  refreshFilter()
  pop.innerHTML=stageMenu()
  return
 }
 case 'stack':{
  const group=el.closest('.group'),d=byId.get(group.dataset.file),q=$('#find input').value.toLowerCase().trim()
  popup(group,'stack:'+arg,DocumentSwitcher(filtered(d.cat).filter(v=>(v.cat+v.name+v.stage+v.date).toLowerCase().includes(q)),d.cat,d.id));return
 }
 case 'switch':if(p.doc)popup(el,'switch',DocumentSwitcher(p.group,p.doc.cat,p.doc.id));return
 case 'options':popup(el,'options',syncPopup());return
 case 'layout':if(arg===undefined){popup(el,'layout',layoutPopup());return}break
 case 'basket':case 'add':promptFiles(el,act);return
 case 'collect':collect(arg,el);return
 case 'pick':if(old==='basket'){collect(arg,el);return}break
 }
 hide()
 switch(act){
 case 'layout':app.setLayout(+arg);break
 case 'pick':old==='add'?app.add(arg):app.pick(arg);break
 case 'pages':p.pages=!p.pages;p.header();break
 case 'page':app.link.page(p,+arg);break
 case 'prevpage':app.link.page(p,p.page-1);break
 case 'nextpage':app.link.page(p,p.page+1);break
 case 'prevdoc':app.relative(-1);break
 case 'nextdoc':app.relative(1);break
 case 'pin':p.pin=!p.pin;p.header();notify(p.pin?'已固定，暂停此文件的同步':'已解除固定');break
 case 'close':app.lens.hide();app.close(p);break
 case 'sync':case 'link':app.link.enabled=!app.link.enabled;app.tools();notify(app.link.enabled?'已开启同步阅览':'已关闭同步阅览');break
 case 'align':app.link.enabled=true;app.link.flags.scroll=true;app.link.align(p);app.tools();break
 case 'full':if(document.fullscreenElement)document.exitFullscreen();else document.documentElement.requestFullscreen().catch(()=>notify('当前环境不支持全屏'));break
 case 'glass':app.glass=!app.glass;app.lens.hide();app.tools();break
 case 'width':case 'fit':app.link.zoom(p,act==='fit'?'page':'width');break
 case 'in':case 'out':app.link.zoom(p,Math.round((p.factor()+(act==='in'?.15:-.15))*100)/100);break
 case 'rotate':p.rotate();break
 case 'focus':app.focus=!app.focus;app.split.position();break
 case 'swap':app.swap(p,app.panes[(app.panes.indexOf(p)+1)%app.panes.length]);break
 case 'save':collect(p.doc?.id,el,false);break
 case 'compare':if(app.bag.length)app.setLayout(defaults[app.bag.length],app.bag);break
 case 'clear':app.bag=[];ReadingDock();app.tools();break
 case 'side':$('#desk').classList.toggle('closed');break
 }
}
document.addEventListener('click',e=>{
 const el=e.target.closest('button[data-act]')
 if(el)action(el)
 else if(!pop.contains(e.target))hide()
})
document.addEventListener('pointerdown',e=>{
 if(!e.target.closest('#pop,button[data-act]'))hide()
})
$('#find input').oninput=()=>{app.offsets={};library();hide()}
pop.onchange=e=>{if(e.target.dataset.flag)app.link.flags[e.target.dataset.flag]=e.target.checked}
document.addEventListener('dragstart',e=>{
 const el=e.target.closest('[data-dock],[data-file]')
 if(el)app.begin(e,{id:el.dataset.dock||el.dataset.file,dock:!!el.dataset.dock})
 tip.hidden=true
})
function endDrag(){
 document.body.classList.remove('dragging')
 app.drag=null;document.querySelectorAll('.target').forEach(e=>e.classList.remove('target'))
 hide()
}
document.addEventListener('dragend',endDrag)
document.addEventListener('drop',endDrag)
$('footer').ondragover=e=>{if(app.drag)e.preventDefault()}
$('footer').ondrop=e=>{
 e.preventDefault();const drag=app.drag
 if(!drag)return
 if(drag.dock){
  const dest=e.target.closest('[data-dock]'),to=dest?app.bag.indexOf(dest.dataset.dock):app.bag.length-1
  app.bag.splice(app.bag.indexOf(drag.id),1);app.bag.splice(to,0,drag.id);ReadingDock()
 }else collect(drag.id||drag.pane?.doc?.id,null,false)
}
function preview(el){
 if(app.drag||!pop.hidden)return
 const d=byId.get(el.dataset.dock||el.dataset.file),b=el.getBoundingClientRect()
 tip.innerHTML=DocumentThumbnail(d)+'<strong>'+d.name+'</strong><small>'+d.date+'　·　'+d.stage+'</small>'
 if(!d.thumbs[0])thumbnail(d,0).catch(()=>{})
 tip.hidden=false

 tip.style.left=clamp(b.right+14,12,innerWidth-228)+'px'
 tip.style.top=clamp(b.y-70,10,innerHeight-tip.offsetHeight-10)+'px'
}
let hover
document.addEventListener('mouseover',e=>{
 const el=e.target.closest('[data-dock],.group')
 if(!el||el.contains(e.relatedTarget))return
 clearTimeout(hover);hover=setTimeout(()=>{if(el.isConnected&&el.matches(':hover'))preview(el)},350)
})
document.addEventListener('mouseout',e=>{
 const el=e.target.closest('[data-dock],.group')
 if(el&&!el.contains(e.relatedTarget)){clearTimeout(hover);tip.hidden=true}
})
let wheelAt=0
$('#library').addEventListener('wheel',e=>{
 const el=e.target.closest('.group')
 if(!el||!el.querySelector('.stack i')||(!e.target.closest('.stack')&&!e.shiftKey))return
 e.preventDefault()
 if(performance.now()-wheelAt<140)return
 wheelAt=performance.now()
 const i=+el.dataset.group,set=filtered(groups[i]).filter(d=>(d.cat+d.name+d.stage+d.date).toLowerCase().includes($('#find input').value.toLowerCase().trim()))
 const pos=app.offsets[i]=((app.offsets[i]||0)+Math.sign(e.deltaY)+set.length)%set.length
 el.dataset.file=set[pos].id;el.querySelector('.stack').outerHTML=DocumentStack(set[pos],set.length)
 hide();preview(el)
},{passive:false})
window.addEventListener('resize',()=>{hide();app.tools()})
document.addEventListener('fullscreenchange',()=>{$('[data-act=full]').innerHTML=icon(document.fullscreenElement?'Minimize':'Maximize')})
document.addEventListener('keydown',e=>{
 if($('#app').inert)return
 if(e.key==='Escape'){
  e.preventDefault()
  if(!pop.hidden)hide()
  else if(app.glass){app.glass=false;app.lens.hide();app.tools()}
  else if(app.focus){app.focus=false;app.split.position()}
  else if(e.target.tagName==='INPUT')e.target.blur()
  else archive.back()
  return
 }
 if(e.target.tagName==='INPUT'||e.metaKey||e.ctrlKey)return
 if(e.key==='ArrowRight'||e.key==='ArrowLeft'){
  const step=e.key==='ArrowRight'?1:-1,p=app.active
  if(p.doc?.thumbs.length>1)app.link.page(p,p.page+step)
  else app.relative(step)
 }
 if(e.key==='Shift')app.link.manual=true
})
document.addEventListener('keyup',e=>{
 if(e.key==='Alt'&&!app.glass)app.lens.hide()
 if(e.key==='Shift')app.link.manual=false
})
window.onblur=()=>{app.link.manual=false;app.lens.hide();hide()}
document.addEventListener('wheel',e=>{
 const sc=e.target.closest('.scroll')
 if(sc&&e.shiftKey&&!e.ctrlKey){
  e.preventDefault();sc.scrollTop+=e.deltaY||e.deltaX
  const q=app.panes.find(p=>p.scroll===sc)
  if(q)q.last=q.ratios()
 }
},{passive:false,capture:true})
library();app.setLayout(0)


archive.display({
 canOpen(key){return app.panes.length<4||app.panes.some(p=>!p.doc||p.doc.key===key)},
 open(ids,key,compare){
  app.bag=ids.map(internalId).filter(Boolean)
  ReadingDock();app.tools()
  const file=byId.get(internalId(key))
  hide()
  if(file||compare){
   $('#find input').value=''
   selected.clear()
   if(file)selected.add(file.stage)
   else if(compare&&new Set(app.bag.map(id=>byId.get(id).stage)).size===1)selected.add(byId.get(app.bag[0]).stage)
   refreshFilter()
  }
  if(compare){
   app.setLayout(defaults[app.bag.length],app.bag)
   return app.panes.map(p=>p.el)
  }
  if(file){
   const exists=app.panes.find(p=>p.doc?.id===file.id)
   if(exists){app.focus=false;app.activate(exists);app.split.position()}
   else app.add(file.id)
   const item=$('#library .current')
   if(item){
    const list=filtered(file.category)
    app.offsets[groups.indexOf(file.category)]=list.findIndex(d=>d.id===file.id)
    library()
    $('#library .current')?.scrollIntoView({block:'nearest'})
   }
  }
  return [app.active.el]
 }
})
