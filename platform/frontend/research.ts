import {inject,ref,onMounted,onBeforeUnmount,computed} from 'vue'
import {api,type Session} from './api'
import './research.css'
type Project={id:number;owner:string;member:number;epoch:number;plans:{name:string;purpose:string;version:number;created:string}[]}
export function useProjects(session:Session,init:()=>Promise<void>,reset:()=>void){
 const links=inject<{has:(module:string)=>boolean;open:(module:string,project:number,cohort?:number)=>void;take:()=>{project:number;cohort:number}|undefined}>('research.links')
 const target=links?.take()
 const incoming=ref(target?.cohort||0)
 const ctx=session.actor+':'+session.org,key='project/'+ctx
 const items=ref<Project[]>([]),id=ref(target?.project||Number(sessionStorage.getItem(key))),busy=ref(false),error=ref(''),message=ref('')
 const active=computed(()=>items.value.find(p=>p.id===id.value))
 let alive=true,timer=0
 const request=(path:string,body?:unknown)=>api('research/'+path,body?'POST':'GET',body,ctx)
 const call=(path:string,body?:unknown)=>request(id.value+'/'+path,body)
 async function run(fn:()=>Promise<void>){
  if(busy.value)return
  busy.value=true;error.value='';message.value=''
  try{await fn()}catch(e:any){error.value=e.message}finally{busy.value=false}
 }
 async function refresh(next?:number){
  reset()
  items.value=await request('projects')
  id.value=next||id.value
  if(!active.value&&incoming.value){incoming.value=0;id.value=0;throw Error('原项目已不可用，请刷新项目权限')}
  if(!active.value)id.value=items.value[0]?.id||0
  sessionStorage.setItem(key,String(id.value))
  if(id.value)try{await init()}finally{incoming.value=0}
 }
 async function check(){
  if(busy.value||document.hidden)return
  try{
   const rows:Project[]=await request('projects')
   if(alive&&!busy.value&&JSON.stringify(rows)!==JSON.stringify(items.value))await run(()=>refresh())
  }catch{if(alive){reset();items.value=[];error.value='权限已变化，请刷新'}}
 }
 onMounted(()=>{run(()=>refresh());timer=window.setInterval(check,12000);window.addEventListener('focus',check)})
 onBeforeUnmount(()=>{alive=false;clearInterval(timer);window.removeEventListener('focus',check)})
 return {links,incoming,ctx,items,id,active,busy,error,message,run,request,call,refresh}
}
export type Version={id:number;name:string;version:number;total:number;created:string;cohort?:number;checksum?:string;epoch?:number}
export type Result={case:string;reason:string;date?:string;included?:boolean;tests?:string[];measurements?:{label:string;value:string;unit:string;rid:number;revision:number;seen:string}[];split?:string;evidence:{kind?:string;code?:string;rid:number;revision:number;seen:string}[]}
export const describe=(v:Version)=>v.name+' · V'+v.version+' · '+v.total+' 人'
