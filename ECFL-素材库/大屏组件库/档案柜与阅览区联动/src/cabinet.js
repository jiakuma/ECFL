import {h,ref,shallowReactive,createApp,nextTick} from 'vue'
import Cabinet,{styleText as cabinet} from './FileCabinet.vue'
import {styleText as drawer} from './FileDrawer.vue'
import {styleText as model} from './DrawerVisual.vue'
import css from './cabinet.css'
import samples,{logo} from './samples'
import {byId} from './model'

export const stages=['早筛','诊断','治疗','随访']
const categories=[...new Set(samples.map(d=>d.cat))]
const records=samples.map(d=>({id:d.id,category:d.cat,stage:d.stage,title:d.name,stamp:d.date}))
export function mountArchive(actions){
 const host=document.querySelector('#archive'),root=host.attachShadow({mode:'open'})
 const style=document.createElement('style')
 style.textContent=[cabinet,drawer,model,css].join('\n')
 const body=document.createElement('div')
 root.append(style,body)
 const scene=ref(),message=ref('')
 let timer,origin
 function warn(text){message.value=text;clearTimeout(timer);timer=setTimeout(()=>message.value='',2300)}
 function switchMode(read){
   if(read)scene.value.suspend()
   host.hidden=read
   document.querySelector('#app').inert=!read
   if(!read)scene.value.resume()
 }
 function motion(node,r,reverse=false,delay=0){
  if(!node||!r?.width||matchMedia('(prefers-reduced-motion: reduce)').matches)return
  const b=node.getBoundingClientRect()
  const a={transform:'translate('+(r.left+r.width/2-b.left-b.width/2)+'px,'+(r.top+r.height/2-b.top-b.height/2)+'px) scale('+Math.min(1,r.width/b.width)+')',opacity:.16}
  return node.animate([a,{transform:'none',opacity:1}],{duration:290,delay,direction:reverse?'reverse':'normal',fill:'backwards',easing:'cubic-bezier(.22,.74,.22,1)'})
 }
 function view(file,tag,compare=false){
  const rect=tag?.getBoundingClientRect()
  const rows=Array.from(root.querySelectorAll('dialog[open] .chip, .home .chip')).filter(e=>e.getBoundingClientRect().width).slice(-bridge.ids.length)
  const positions=rows.map(e=>e.getBoundingClientRect())
  if(file&&!actions.canOpen(file.id)){warn('已打开四份文件，请先在阅览区关闭一份');return}
  origin=file?{file,tag}:null
  switchMode(true)
  const panes=actions.view(file,compare)
  if(file)motion(panes[0],rect)
  if(compare)panes.forEach((p,i)=>motion(p,positions[i],false,i*35))
 }
 const bridge=shallowReactive({ids:[],open:view,collect:async(f,button)=>{
   const adding=!bridge.ids.includes(f.id)
   if(adding&&bridge.ids.length===4){warn('阅览篮已满，请先移出一份');return}
   const a=button?.getBoundingClientRect()
   actions.toggle(f.id)
   await nextTick()
   if(adding&&a){
    const chip=root.querySelector('dialog[open] [data-chip="'+f.id+'"]')
    motion(chip,a)
   }
 }})
 const readButton=()=>h('button',{class:'read',onClick:()=>view()},'阅览区　→')
 function tray(){
  const ids=bridge.ids
  return h('div',{class:'tray'},[
   message.value?h('div',{class:'notice',role:'status'},message.value):null,
   h('b','阅览篮'),h('small',ids.length+' / 4'),
   ...ids.map(id=>{const d=byId.get(id)
    return h('div',{class:'chip','data-chip':id,key:id},[
     h('img',{src:d.thumbs[0],alt:''}),h('span',[d.stage+' · '+d.cat,h('small',d.date)]),
     h('button',{'aria-label':'移出'+d.name,onClick:()=>bridge.collect(d)},'×')])}),
   h('div',{class:'space'}),h('button',{class:'compare',disabled:!ids.length,onClick:()=>view(null,null,true)},ids.length===1?'打开文件':'并排查看'),
   readButton()
  ])
 }
 const app=createApp({render(){return h('section',[
  h('div',{class:'heading'},[h('img',{src:logo}),h('b','ECFL'),h('strong','患者档案柜'),h('span',{class:'space'}),h('span','高建芳'),h('small','仿真档案')]),
  h(Cabinet,{ref:scene,owner:'高建芳',files:records,stages,categories},{tray}),
  h('div',{class:'home'},[tray()])
 ])}})
 app.provide('workspace',bridge)
 app.mount(body)
 return {
   sync(ids){bridge.ids=[...ids]},
   back(pane,id){
    const rect=pane?.getBoundingClientRect()
    switchMode(false)
    if(origin?.tag?.isConnected){
     const entry=root.querySelector('[data-entry="'+origin.file.id+'"] button')
     entry?.focus({preventScroll:true})
     if(origin.file.id===id&&rect?.width&&!matchMedia('(prefers-reduced-motion: reduce)').matches){
      const sheet=document.createElement('img')
      sheet.src=byId.get(id).thumbs[0]
      Object.assign(sheet.style,{position:'fixed',pointerEvents:'none',left:rect.left+'px',top:rect.top+'px',width:rect.width+'px',height:rect.height+'px',objectFit:'contain',zIndex:3})
      root.querySelector('dialog[open]').append(sheet)
      const anim=motion(sheet,origin.tag.getBoundingClientRect(),true)
      if(anim)anim.finished.finally(()=>sheet.remove())
      else sheet.remove()
     }
    }
   }
 }
}
