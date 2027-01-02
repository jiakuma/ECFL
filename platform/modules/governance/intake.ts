export type Material={
 id:number;filename:string;title:string;history?:{created:string;action:string;actor:string;note:string}[];name:string;code:string;patient_id:number;review:number;version:number
 method:string;day:string;kind:string;disposition:string;held:string;state:string;locked:number
 size?:number;created?:string;document_available?:boolean;document_revision?:number
 file_no?:string;patient_no?:string;sex?:string;born?:string;match_status?:string;match_reason?:string;candidates?:number[]
 supplement?:Record<string,string>
 series:string;flags:string[];note:string;identity:{names?:string[];codes?:string[];sexes?:string[];births?:string[];refs?:string[]}
}

export const order=['内镜','病理','检验','CT','手术','出院','随访','问卷','治疗记录','内镜关键帧','CT 切片']
const palette=['#087f78','#3ba991','#4894cc','#4565ad','#9675bd','#ce769b','#e7a147','#95af51','#8396ab','#cf6851','#6959ac']
export const tone=(k:string)=>palette[order.indexOf(k)]||'#8294a9'
export const status=(x:Material)=>x.disposition||(x.held?'归属隔离':x.flags.includes('分类待确认')?'分类待确认':x.state)
export const person=(x:Material)=>x.name||x.identity.names?.join('、')||'—'
export const format=(x:Material)=>x.filename.split('.').pop()?.toUpperCase()
