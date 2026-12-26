export interface Source {
 id:number;version:number;material:number;kind:string;title:string;at:string|null;day:string|null;available:string|null
 signed:string|null;accession:string|null;encounter:string|null;stage:string;event:string
}
export interface Frame extends Source {readable:boolean;series:string;order:number}
export interface Point {
 id:string;revision:string;domain:string;event:string;at:string|null;day:string|null;encounter:string|null
 stage:string;accession:string|null;reports:Source[];frames:Frame[];issues:string[];paired:boolean
 logs:{id:number;closed:number;actor:string;note:string;created:string}[]
}
export const domains=['临床','检验','内镜','CT','病理','治疗','随访']
export const headers=['临床文书','检验报告','内镜检查','CT 检查','病理报告','治疗记录','随访与结局']
export const unresolved=(e:Point)=>e.issues.length>0&&!e.logs[0]?.closed
export const dateLabel=(d:string|null)=>d?.replace('T',' ')||'时间未记录'
export function coverageCell(events:Point[],domain:string){
 const points=events.filter(e=>e.domain===domain)
 const alerts=points.filter(e=>e.issues.length)
 const reports=points.flatMap(e=>e.reports).filter(r=>domain!=='病理'||r.kind==='病理')
 const media=domain==='内镜'||domain==='CT'
 const count=media?points.filter(e=>e.reports.length).length:reports.length
 let detail=''
 if(media){
  const frames=points.filter(e=>e.paired).reduce((n,e)=>n+e.frames.length,0)
  detail=frames?frames+(domain==='内镜'?' 帧':' 张切片'):count?'仅报告':'仅影像'
  if(alerts.length&&!(alerts.every(e=>e.issues.length===1&&['报告缺少影像','影像缺少报告'].includes(e.issues[0]))&&!frames))
   detail=alerts.length+' 待核实'
 }
 const extra=domain==='病理'?points.flatMap(e=>e.reports).length-count:0
 return {label:!points.length?'':count?String(count)+(media?' 次':''):extra?'补充报告':'待关联',
  detail:extra?extra+' 份补充':detail,alert:alerts.length>0,
  hint:alerts.length?[...new Set(alerts.flatMap(e=>e.issues))].join('、'):undefined}
}
