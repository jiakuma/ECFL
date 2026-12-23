import {onBeforeUnmount} from 'vue'

type Check=()=>string
const checks=new Set<Check>()
function unload(event:BeforeUnloadEvent){
  if([...checks].some(check=>check())){event.preventDefault();event.returnValue=true}
}
export function protect(check:Check){
  checks.add(check)
  window.addEventListener('beforeunload',unload)
  onBeforeUnmount(()=>{
    checks.delete(check)
    if(!checks.size)window.removeEventListener('beforeunload',unload)
  })
}
export function canLeave(){
  const reason=[...checks].map(check=>check()).filter(Boolean).join('。')
  return !reason||window.confirm(reason+'。确认离开？')
}
