import {getDocument,GlobalWorkerOptions} from 'pdfjs-dist/build/pdf.mjs'
import {byId,color,files,pad,DocumentThumbnail} from './model'
import {icon,button as btn} from './icons'
const bytes=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0))
GlobalWorkerOptions.workerSrc=URL.createObjectURL(new Blob([bytes(document.querySelector('#worker').textContent)],{type:'text/javascript'}))
const clamp=(x,min,max)=>Math.min(max,Math.max(min,x))
const cache=new Map()
async function raster(d,index){
 const key=d.id+'-'+index
 if(cache.has(key))return cache.get(key)
 const job=(async()=>{
  if(d.data.startsWith('data:')){
   const im=new Image();im.src=d.data;await im.decode();return im
  }
  const task=getDocument({data:bytes(d.data),useWasm:false,isEvalSupported:false})
  try{
   const pdf=await task.promise,page=await pdf.getPage(index+1)
   const viewport=page.getViewport({scale:2.8}),canvas=document.createElement('canvas')
   canvas.width=Math.ceil(viewport.width);canvas.height=Math.ceil(viewport.height)
   await page.render({canvas,viewport}).promise
   return canvas
  }finally{await task.destroy()}
 })()
 cache.set(key,job)
 if(cache.size>6)cache.delete(cache.keys().next().value)
 try{return await job}catch(e){cache.delete(key);throw e}
}
export class LinkedViewer{
 constructor(app){this.app=app;this.flags={scroll:true,zoom:true,page:true};this.enabled=false}
 targets(p,k){return this.enabled&&this.flags[k]&&!p.pin?this.app.panes.filter(q=>q.doc&&!q.pin):[p]}
 scrolled(p){
  const cur=p.ratios(),delta=cur.map((v,i)=>v-p.last[i])
  p.last=cur
  if(!p.ready||!p.scroll.clientWidth||!this.enabled||!this.flags.scroll||p.pin||this.manual)return
  for(const other of this.targets(p,'scroll'))if(other!==p)other.to(...other.ratios().map((v,i)=>v+delta[i]))
 }
 zoom(p,n){
  for(const q of this.targets(p,'zoom')){
   const r=q.ratios()
   q.fit=n==='page'?'page':'width';q.zoom=typeof n==='number'?clamp(n,.4,4):1;q.resize(r)
  }
  this.app.tools()
 }
 page(p,n){
  for(const q of this.targets(p,'page'))q.setPage(clamp(n,0,q.doc.thumbs.length-1))
 }
 align(p){for(const q of this.targets(p,'scroll'))q.to(...p.ratios())}
}
export class DocumentMagnifier{
 constructor(){
  this.el=document.createElement('canvas');this.el.className='loupe';this.el.width=this.el.height=420;this.el.hidden=true
  document.body.append(this.el)
 }
 show(e,viewer){
  const el=viewer.canvas,r=el.getBoundingClientRect()
  if(!viewer.ready||e.clientX<r.left||e.clientY<r.top||e.clientX>r.right||e.clientY>r.bottom)return this.hide()
  const ctx=this.el.getContext('2d'),s=2.3*2
  this.el.hidden=false
  this.el.style.transform=`translate(${e.clientX-105}px,${e.clientY-105}px)`
  ctx.setTransform(1,0,0,1,0,0);ctx.fillStyle='white';ctx.fillRect(0,0,420,420)
  ctx.translate(210+(r.left+r.width/2-e.clientX)*s,210+(r.top+r.height/2-e.clientY)*s)
  ctx.rotate(viewer.angle*Math.PI/180);ctx.scale(s,s)
  ctx.drawImage(el,-el.offsetWidth/2,-el.offsetHeight/2,el.offsetWidth,el.offsetHeight)
 }
 hide(){this.el.hidden=true}
}
export function PageNavigator(doc,page){
 return doc.thumbs.map((_,i)=>`<button data-act="page:${i}" class="${page===i?'on':''}" title="第 ${i+1} 页">${DocumentThumbnail(doc,i)}<small>${i+1}</small></button>`).join('')
}
export class DocumentViewer{
 constructor(app,id){
  this.app=app;this.seq=0;this.last=[0,0];this.pin=false
  const el=this.el=document.createElement('section')
  el.className='pane'
  el.innerHTML='<div class="bar"></div><div class="area"><div class="navigator"></div><div class="scroll"><div class="stage"><canvas></canvas></div></div><div class="loading"></div></div><div class="empty"></div>'
  const find=s=>el.querySelector(s)
  this.canvas=find('canvas');this.scroll=find('.scroll');this.stage=find('.stage');this.nav=find('.navigator')
  this.bar=find('.bar');this.status=find('.loading');this.empty=find('.empty')
  this.observer=new ResizeObserver(()=>{if(this.ready){this.resize(this.last);if(this===app.active)app.tools()}})
  this.observer.observe(this.scroll)
  el.addEventListener('pointerdown',()=>app.activate(this),true)
  el.addEventListener('focusin',()=>app.activate(this))
  this.scroll.addEventListener('scroll',()=>app.link.scrolled(this))
  this.scroll.addEventListener('wheel',e=>{
    if(e.ctrlKey||e.metaKey){
     e.preventDefault();app.activate(this);app.link.zoom(this,this.factor()*(e.deltaY>0?.90:1.1))
    }
  },{passive:false})
  this.scroll.onpointerdown=e=>{
   if(e.button||!this.ready||app.glass||e.altKey)return
   this.pan=[e.clientX+this.scroll.scrollLeft,e.clientY+this.scroll.scrollTop]
   this.scroll.setPointerCapture(e.pointerId)
  }
  this.scroll.onpointermove=e=>{
   if(this.pan){this.scroll.scrollTo(this.pan[0]-e.clientX,this.pan[1]-e.clientY);return}
   if(app.glass||e.altKey)app.lens.show(e,this)
   else app.lens.hide()
  }
  this.scroll.onpointerleave=()=>app.lens.hide()
  this.scroll.onlostpointercapture=this.scroll.onpointerup=()=>{this.pan=null}
  this.scroll.ondblclick=()=>app.link.zoom(this,this.factor()>1.15?'width':1.5)
  el.ondragover=e=>{if(!app.drag)return;e.preventDefault();el.classList.add('target')}
  el.ondragleave=e=>{if(!el.contains(e.relatedTarget))el.classList.remove('target')}
  el.ondrop=e=>{e.preventDefault();el.classList.remove('target');app.drop(this)}
  app.board.append(el)
  this.load(id)
 }
 load(id){
  const doc=this.doc=byId.get(id);this.seq++;this.ready=false;this.angle=0;this.zoom=1;this.pin=false;this.last=[0,0];this.page=0
  this.el.classList.toggle('blank',!doc)
  if(!doc){
   this.bar.innerHTML='<span class="grow"></span>'+btn('close','X','关闭窗口')
   this.empty.innerHTML=btn('add','FilePlus2','选择文件','选择文件')+'<small>或将文件拖至此处</small>';return
  }
  this.fit=doc.data.startsWith('data:')?'page':'width'
  this.pages=doc.thumbs.length>1
  this.setPage(0,true)
 }
 get group(){return this.app.groupFor(this.doc)}
 header(){
  const d=this.doc
  if(!d)return
  const multi=d.thumbs.length>1,related=this.group.length>1
  this.el.style.setProperty('--tone',color(d))
  this.bar.innerHTML=`<div class="handle" draggable="true" title="拖动交换窗口">${icon('GripVertical',16)}</div>
   <span class="doc-icon">${icon(d.data.startsWith('data:')?'FileImage':'FileText',18)}</span>
   <button class="switch" data-act="switch" title="切换文件"><strong>${d.name}</strong><small>${d.date}　·　${d.stage}</small></button>
   ${btn('switch','ChevronDown','切换同类文件')}
   <span class="grow"></span>
   ${multi?btn('pages','PanelLeftOpen','页面导航','',this.pages?'class="on"':'')+btn('prevpage','ChevronLeft','上一页','',this.page?'':'disabled')+'<span class="counter">'+(this.page+1)+' / '+d.thumbs.length+'</span>'+btn('nextpage','ChevronRight','下一页','',this.page===d.thumbs.length-1?'disabled':''):related?btn('prevdoc','ChevronLeft','上一份','',this.pin?'disabled':'')+btn('nextdoc','ChevronRight','下一份','',this.pin?'disabled':''):''}
   ${btn('pin',this.pin?'PinOff':'Pin',this.pin?'解除固定':'固定为对照，不随其他窗口联动','',this.pin?'class="on"':'')}
   ${btn('close','X','关闭窗口')}`
  this.bar.querySelector('.handle').ondragstart=e=>this.app.begin(e,{pane:this})
  this.nav.hidden=!this.pages
  if(this.pages){
   this.nav.innerHTML=PageNavigator(d,this.page)
   const sel=this.nav.querySelector('.on')
   if(sel.offsetTop<this.nav.scrollTop||sel.offsetTop+sel.offsetHeight>this.nav.scrollTop+this.nav.clientHeight)this.nav.scrollTop=sel.offsetTop-10
  }
 }
 async setPage(n,force=false){
  if(!this.doc||n<0||n>=this.doc.thumbs.length||(!force&&n===this.page))return
  const id=++this.seq
  this.page=n;this.header();this.ready=false;this.stage.style.visibility='hidden'
  this.status.hidden=false;this.status.textContent='正在读取原件…'
  try{
   const image=await raster(this.doc,n)
   if(id!==this.seq)return
   this.canvas.width=image.width;this.canvas.height=image.height
   this.canvas.getContext('2d').drawImage(image,0,0)
   this.status.hidden=true;this.ready=true;this.resize([.5,0]);this.stage.style.visibility='visible'
   if(!this.app.reduced)this.stage.animate([{opacity:.2,transform:'translateY(8px)'},{opacity:1,transform:'none'}],{duration:210})
   this.app.tools()
  }catch(e){if(id===this.seq){this.status.textContent='原件暂时无法显示';console.error(e)}}
 }
 ratios(){
  const el=this.scroll,dx=el.scrollWidth-el.clientWidth,dy=el.scrollHeight-el.clientHeight
  return [dx?el.scrollLeft/dx:.5,dy?el.scrollTop/dy:0]
 }
 to(x,y){
  const el=this.scroll
  el.scrollLeft=x*(el.scrollWidth-el.clientWidth);el.scrollTop=y*(el.scrollHeight-el.clientHeight)
  this.last=this.ratios()
 }
 get dims(){
  const a=this.canvas.width,b=this.canvas.height
  return this.angle%180?[b,a]:[a,b]
 }
 factor(){
  if(this.fit==='width'||!this.ready)return this.zoom
  const [x,y]=this.dims
  return Math.min(1,(this.scroll.clientHeight-20)*x/y/Math.max(1,this.scroll.clientWidth-20))
 }
 resize(pos){
  if(!this.ready||!this.scroll.clientWidth)return
  const [x,y]=this.dims,scale=Math.max(1,this.scroll.clientWidth-20)*this.factor()/x
  this.stage.style.width=Math.round(x*scale)+'px';this.stage.style.height=Math.round(y*scale)+'px'
  this.canvas.style.width=Math.round(this.canvas.width*scale)+'px';this.canvas.style.height=Math.round(this.canvas.height*scale)+'px'
  this.canvas.style.transform=`translate(-50%,-50%) rotate(${this.angle}deg)`
  this.to(...pos)
 }
 rotate(){this.angle=(this.angle+90)%360;this.resize([.5,0]);this.app.tools()}
 destroy(){this.seq++;this.observer.disconnect();this.el.remove()}
}
