export interface Session {actor:string;name:string;org:string;orgs:Record<string,string>;write:boolean;review:boolean;admin:boolean}
export async function api(path:string, method='GET', body?:unknown, context=''){
  const r=await fetch('/api/v1/'+path,{method,headers:{'X-ECFL':'demo','X-Context':context,'Content-Type':'application/json'},body:JSON.stringify(body)})
  const data=await r.json().catch(()=>null)
  if(r.status===401 && path!=='session') window.dispatchEvent(new Event('expired'))
  if(!r.ok) throw Error(typeof data?.detail==='string'?data.detail:r.status===422?(path.startsWith('research/')?'请核对必填项、条件和时间范围':'请检查编号、姓名和出生日期'):'加载失败')
  return data
}
