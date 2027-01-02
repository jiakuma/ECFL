import type * as PdfJS from 'pdfjs-dist'
import type {TextItem} from 'pdfjs-dist/types/src/display/api'
import workerURL from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import type {Original,Target,Anchor} from '../../frontend/dashboard/relations/original'

export function originalLoader(job:number,context:string){
 let alive=true
 const urls=new Set<string>(),controllers=new Set<AbortController>()
 const tasks:PdfJS.PDFDocumentLoadingTask[]=[]
 async function load(target:Target):Promise<Original>{
  const controller=new AbortController()
  controllers.add(controller)
  try{
   const response=await fetch('/api/v1/relations/jobs/'+job+'/materials/'+target.source+'/original',
    {headers:{'X-ECFL':'demo','X-Context':context},signal:controller.signal})
   if(!response.ok){
    const error=await response.json().catch(()=>null)
    throw Error(error?.detail||'原件读取失败')
   }
   const blob=await response.blob()
   if(!alive)throw Error('患者已切换')
   const url=URL.createObjectURL(blob);urls.add(url)
   const result:Original={title:target.file.title,frames:[],file:url,mime:blob.type}
   if(blob.type.startsWith('image/')){
    result.frames=[url]
   }else if(blob.type==='application/pdf'){
    const pdfjs=await import('pdfjs-dist')
    pdfjs.GlobalWorkerOptions.workerSrc=workerURL
    const task=pdfjs.getDocument({data:new Uint8Array(await blob.arrayBuffer()),isEvalSupported:false})
    tasks.push(task)
    const pdf=await task.promise
    result.frames=Array(pdf.numPages).fill('')
    result.loadFrame=async page=>{
     const source=await pdf.getPage(page)
     const viewport=source.getViewport({scale:1.4})
     const canvas=document.createElement('canvas')
     canvas.width=Math.ceil(viewport.width);canvas.height=Math.ceil(viewport.height)
     const canvasContext=canvas.getContext('2d')!
     await source.render({canvas,canvasContext,viewport}).promise
     if(!alive)throw Error('患者已切换')
     return canvas.toDataURL('image/png')
    }
    const needle=target.quote?.replace(/\s/g,'')
    if(needle&&needle.length>=4){
     for(let number=1;number<=pdf.numPages&&alive;number++){
      const page=await pdf.getPage(number),viewport=page.getViewport({scale:1})
      const content=await page.getTextContent()
      const items=content.items.filter((v):v is TextItem=>'str' in v)
      const fragments=items.map(v=>v.str.replace(/\s/g,''))
      const start=fragments.join('').indexOf(needle)
      if(start<0)continue
      let offset=0
      const matched=items.filter((item,i)=>{
       const from=offset;offset+=fragments[i].length
       return offset>start&&from<start+needle.length
      })
      const bounds=matched.map(item=>{
       const transform=pdfjs.Util.transform(viewport.transform,item.transform)
       const height=Math.hypot(transform[2],transform[3])||item.height
       return {top:transform[5]-height,bottom:transform[5]}
      })
      if(bounds.length){
       const top=Math.max(0,Math.min(...bounds.map(b=>b.top)))
       const bottom=Math.min(viewport.height,Math.max(...bounds.map(b=>b.bottom)))
       const anchor:Anchor={page:number,top:100*top/viewport.height,
        height:Math.max(1,100*(bottom-top)/viewport.height),quote:target.quote!}
       result.anchors={[target.id]:anchor}
      }
      break
     }
    }
   }else if(/text\/|json|xml/.test(blob.type)||/\.(txt|csv|json|md|xml)$/i.test(result.title)){
    result.text=await blob.text()
   }
   if(!alive)throw Error('患者已切换')
   return result
  }finally{controllers.delete(controller)}
 }
 function dispose(){
  alive=false
  for(const controller of controllers)controller.abort()
  for(const task of tasks)task.destroy()
  for(const url of urls)URL.revokeObjectURL(url)
 }
 return {load,dispose}
}
