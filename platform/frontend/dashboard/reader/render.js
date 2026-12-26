import {getDocument,GlobalWorkerOptions} from 'pdfjs-dist/build/pdf.mjs'
import {archive} from './model'
GlobalWorkerOptions.workerSrc=archive.workerURL

// One frame owns one patient. Only the opened pages enter this bounded cache.
const cache=new Map()
const originals=new Map()
async function original(doc,n){
 if(doc.image)return archive.original(doc.key,n)
 if(!originals.has(doc.id)){
  originals.set(doc.id,archive.original(doc.key,0))
  if(originals.size>4)originals.delete(originals.keys().next().value)
 }
 try{return await originals.get(doc.id)}catch(error){originals.delete(doc.id);throw error}
}
function pageCount(doc,count){
 if(count!==doc.thumbs.length)doc.thumbs=Array.from({length:count},(_,i)=>doc.thumbs[i]||'')
}
async function render(doc,n){
 const blob=await original(doc,n)
 const type=blob.type.split(';')[0]
 if(['image/jpeg','image/png','image/webp'].includes(type)){
  return createImageBitmap(blob)
 }
 const canvas=document.createElement('canvas')
 if(type.startsWith('text/')){
  const lines=[]
  canvas.width=1420;canvas.height=2000
  const ctx=canvas.getContext('2d')
  ctx.fillStyle='white';ctx.fillRect(0,0,1420,2000)
  ctx.fillStyle='#15294b';ctx.font='29px "Microsoft YaHei"'
  for(const line of (await blob.text()).split(/\r?\n/)){
   let part='',width=0
   for(const char of line){
    const w=ctx.measureText(char).width
    if(width+w>1270){lines.push(part);part='';width=0}
    part+=char;width+=w
   }
   lines.push(part)
  }
  pageCount(doc,Math.max(1,Math.ceil(lines.length/40)))
  lines.slice(n*40,n*40+40).forEach((s,i)=>ctx.fillText(s,70,98+46*i))
  return canvas
 }
 if(type!=='application/pdf')throw Error('请返回抽屉，通过详情下载此格式的原件')
 const task=getDocument({data:new Uint8Array(await blob.arrayBuffer()),useWasm:false,isEvalSupported:false})
 try{
  const pdf=await task.promise
  pageCount(doc,pdf.numPages)
  const page=await pdf.getPage(n+1)
  const unit=page.getViewport({scale:1})
  const viewport=page.getViewport({scale:Math.min(2.8,3000/Math.max(unit.width,unit.height))})
  canvas.width=Math.ceil(viewport.width);canvas.height=Math.ceil(viewport.height)
  await page.render({canvas,viewport}).promise
  return canvas
 }finally{await task.destroy()}
}
function updateThumb(doc,n,image){
 const small=document.createElement('canvas')
 const ratio=Math.min(1,270/Math.max(image.width,image.height))
 small.width=Math.max(1,Math.round(image.width*ratio));small.height=Math.max(1,Math.round(image.height*ratio))
 small.getContext('2d').drawImage(image,0,0,small.width,small.height)
 doc.thumbs[n]=small.toDataURL('image/jpeg',.8)
 document.querySelectorAll('img[data-page="'+doc.id+'-'+n+'"]').forEach(img=>img.src=doc.thumbs[n])
}
const pending=new Map()
export async function thumbnail(doc,n){
 if(doc.thumbs[n])return
 const key=doc.id+'-'+n
 if(pending.has(key))return pending.get(key)
 const task=(async()=>{
  if(!doc.image)return raster(doc,n)
  const image=await createImageBitmap(await archive.original(doc.key,n,true))
  updateThumb(doc,n,image)
  image.close()
 })()
 pending.set(key,task)
 try{await task}finally{pending.delete(key)}
}
export async function raster(doc,n){
 const key=doc.id+'-'+n
 if(cache.has(key))return cache.get(key)
 const task=render(doc,n)
 cache.set(key,task)
 if(cache.size>6)cache.delete(cache.keys().next().value)
 try{
  const image=await task
  updateThumb(doc,n,image)
  return image
 }catch(error){cache.delete(key);throw error}
}
