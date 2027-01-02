import type {GraphData,Node,Kind} from '../../frontend/dashboard/relations/types'
import type {Originals} from '../../frontend/dashboard/relations/original'
import type {State,RecordItem,Link} from '../../frontend/dashboard/relations/graph'

export type Source={material:number;line:number;text:string;label:string;mixed?:boolean}
export type NativeNode={id:number;material:number;kind:string;label:string;text:string;line:number;filename:string;file_kind:string;sources:Source[]}
export type NativeEdge={id:number;src:number;dst:number;kind:string;decision:string;version:number;method:string|null;evidence:Record<string,unknown>;conflicts:string[]}
export type Examination={id:number;kind:string;identifier:string;day:string}
export type Membership={id:number;examination:number;material:number;decision:string;version:number;client_id:string|null;series:string;evidence:{message?:string;via?:unknown;manual?:boolean}}
export type ImageSeries={id:string;examination:number;identifier:string;materials:number[]}
export type Workspace={person:{name:string;patient_no:string};job:number|null;nodes:NativeNode[];edges:NativeEdge[];
 examinations:Examination[];memberships:Membership[];series:ImageSeries[];processing:boolean;processing_error:string;
 clues:{material:number;kind:string;identifiers:{scope:string[];values:Record<string,Record<string,unknown>>};dates:Record<string,[string,number]>}[];
 revision:number;aliases:Record<string,string>;handles:Record<string,{start:string;end:string}>;layout:State['layout'];history:RecordItem[]}
export type PatientRow={id:number;name:string;patient_no:string;eligible:number;files:number;confirmed:number;pending:number;job:number|null;stale:boolean;groups:string[]}
export type Todo={id:number|string;job:number;patient_no:string;name:string;bucket:string;source:string;target:string;reason:string}
export const objectId=(id:number)=>'o:'+id
export const nativeId=(id:string)=>Number(id.slice(2))
const examId=(id:number)=>'e:'+id

function kind(node:NativeNode):Kind{
 if(node.kind==='文件')return /关键帧|切片/.test(node.file_kind)||/\.(png|jpe?g|webp|dcm)$/i.test(node.filename)?'image':'report'
 return ({病灶:'lesion',标本:'specimen',病理结果:'result'} as Record<string,Kind>)[node.kind]||'report'
}
function proof(edge:NativeEdge){
 const list:string[]=[]
 if(edge.evidence.note)list.push(String(edge.evidence.note))
 if(edge.evidence.quote)list.push(String(edge.evidence.quote))
 const numbers=edge.evidence.numbers as {type:string;value:string}[]|undefined
 if(numbers?.length)list.push(numbers.map(n=>n.type+'号 '+n.value).join('、'))
 if(edge.evidence.via)list.push('经取材记录或病理申请单追溯')
 if(edge.evidence.mixed)list.push('混合标本，诊断对应标本整体')
 list.push(...edge.conflicts)
 if(!list.length)list.push(edge.method==='人工'?'人工核对确认':'原件中的对象对应关系')
 return list
}
export function graphAdapter(input:Workspace){
 const originals:Originals={},files=input.nodes.filter(n=>n.kind==='文件')
 const native=new Map(input.nodes.map(n=>[n.id,n])),fileByMaterial=new Map(files.map(n=>[n.material,n]))
 const memberships=new Map<number,Membership[]>()
 for(const member of input.memberships){
  const rows=memberships.get(member.material)||[];rows.push(member);memberships.set(member.material,rows)
 }
 const mainExam=(material:number)=>{
  const values=memberships.get(material)||[]
  return values.find(row=>row.decision==='确认')?.examination||values[0]?.examination
 }
 const nodes:Node[]=[{id:'patient',kind:'patient',title:input.person.name,subtitle:input.person.patient_no,x:20,y:80,
  fields:[['系统编号',input.person.patient_no]]}]
 const columns:Record<Kind,number>={patient:20,exam:210,series:430,report:430,image:430,lesion:715,specimen:970,result:1225}
 for(const examination of input.examinations){
  const member=input.memberships.find(m=>m.examination===examination.id&&fileByMaterial.get(m.material)?.file_kind===examination.kind)
  nodes.push({id:examId(examination.id),kind:'exam',title:examination.kind+'检查 '+examination.identifier,x:210,y:80,
   source:member?String(member.material):undefined,fields:[['检查编号',examination.identifier],['检查日期',examination.day||'—']]})
 }
 for(const series of input.series){
  nodes.push({id:'series:'+series.id,kind:'series',title:'CT 影像序列',subtitle:series.materials.length+' 张切片',
   x:430,y:80,exam:examId(series.examination),sources:series.materials.map(material=>({
    source:String(material),label:fileByMaterial.get(material)?.filename||'切片'})),
   fields:[['序列编号',series.identifier],['文件数',String(series.materials.length)]]})
 }
 for(const n of input.nodes){
  const type=kind(n),examination=mainExam(n.material)
  const sources=(n.sources?.length?n.sources:[{material:n.material,line:n.line,text:n.text,label:n.label}])
   .map(source=>({source:String(source.material),label:fileByMaterial.get(source.material)?.filename||n.filename,quote:source.text||undefined}))
  originals[String(n.material)]={title:n.filename,frames:[]}
  for(const source of sources)originals[source.source]={title:source.label,frames:[]}
  const fields:[string,string][]=n.kind==='文件'?[['文件名称',n.filename],['资料类型',n.file_kind]]:
   [['内容类型',n.kind],['原文',n.text],['来源原件',sources.length+' 处']]
  const mixed=n.kind==='标本'&&n.sources.some(s=>s.mixed)
  if(mixed)fields.push(['取材类型','混合取材'])
  nodes.push({id:objectId(n.id),kind:type,title:n.kind==='文件'?n.filename:(mixed?'混合标本':n.kind)+' '+n.label,
   x:columns[type],y:80,exam:examination?examId(examination):undefined,
   exams:(memberships.get(n.material)||[]).map(m=>examId(m.examination)),
   deep:n.kind!=='文件',source:String(n.material),sources,fields,quote:n.text||undefined})
 }
 const database=new Map(nodes.map(node=>[node.id,node]))
 const links:Link[]=input.edges.map(edge=>{
  let from=native.get(edge.src)!,to=native.get(edge.dst)!
  if(kind(from)==='lesion'&&kind(to)==='image'||kind(from)==='specimen'&&kind(to)==='lesion'||kind(from)==='result'&&kind(to)==='specimen')[from,to]=[to,from]
  const id=input.aliases[String(edge.id)]||String(edge.id)
  return {id,from:objectId(from.id),to:objectId(to.id),label:edge.kind,confirmed:edge.decision==='确认',
   evidence:proof(edge),manual:edge.method==='人工',...input.handles[id]}
 })
 const structural:Link[]=[]
 for(const examination of input.examinations){
  structural.push({id:'system:patient:'+examination.id,from:'patient',to:examId(examination.id),
   label:'接受检查',confirmed:true,evidence:['当前患者的检查记录'],system:true})
 }
 for(const series of input.series){
  structural.push({id:'system:series:'+series.id,from:examId(series.examination),to:'series:'+series.id,
   label:'包含序列',confirmed:true,evidence:['原始 Study / Series 标识'],system:true})
 }
 for(const member of input.memberships){
  const file=fileByMaterial.get(member.material)
  if(!file)continue
  const series=input.series.find(s=>s.examination===member.examination&&s.materials.includes(member.material))
  const node=database.get(objectId(file.id))!
  if(series)node.parent='series:'+series.id
  structural.push({id:member.client_id||'m:'+member.id,from:series?'series:'+series.id:examId(member.examination),
   to:objectId(file.id),label:'包含资料',confirmed:member.decision==='确认',evidence:[member.evidence.message||'检查归属'],
   system:member.decision==='确认'&&member.version===1&&!member.evidence.manual,manual:!!member.evidence.manual||member.version>1})
 }
 for(const file of files){
  if(memberships.has(file.material))continue
  structural.push({id:'system:unassigned:'+file.id,from:'patient',to:objectId(file.id),label:'资料归属',
   confirmed:true,evidence:['资料已归属于当前患者，尚无明确检查编号'],system:true})
 }
 // Each examination forms a compact section. Content follows its relations, not its source file's row.
 let top=80
 const scopes=[...input.examinations.map(e=>examId(e.id)),undefined]
 for(const scope of scopes){
  const ownFiles=files.map(file=>database.get(objectId(file.id))!).filter(node=>node.exam===scope)
  const ownSeries=nodes.filter(node=>node.kind==='series'&&node.exam===scope)
  const order=(node:Node)=>{
   const category=native.get(nativeId(node.id))?.file_kind||''
   return node.kind==='image'?1:/取材/.test(category)?2:/申请/.test(category)?3:/病理/.test(category)?4:0
  }
  const plain=ownFiles.filter(node=>!node.parent).sort((a,b)=>order(a)-order(b)||a.title.localeCompare(b.title))
  let cursor=top
  for(const node of plain){node.x=430;node.y=cursor;cursor+=76}
  for(const series of ownSeries){
   const children=ownFiles.filter(node=>node.parent===series.id)
   for(const [i,node] of children.entries()){node.x=715;node.y=cursor+i*64}
   series.y=cursor+(children.length-1)*32;cursor+=Math.max(80,children.length*64)+28
  }
  for(const type of ['lesion','specimen','result'] as const){
   const placed:number[]=[]
   for(const node of nodes.filter(node=>node.kind===type&&node.exam===scope)){
    const neighbors=links.filter(link=>link.to===node.id||type==='lesion'&&link.from===node.id)
     .map(link=>database.get(link.to===node.id?link.from:link.to)!)
     .filter(n=>n.kind===(type==='lesion'?'image':type==='specimen'?'lesion':'specimen'))
    let y=neighbors.length?neighbors.reduce((sum,n)=>sum+n.y,0)/neighbors.length:top+placed.length*76
    while(placed.some(value=>Math.abs(value-y)<66))y+=76
    node.y=y;placed.push(y);cursor=Math.max(cursor,y+76)
   }
  }
  if(scope)database.get(scope)!.y=top+Math.max(0,cursor-top-76)/2
  top=cursor+120
 }
 database.get('patient')!.y=Math.max(80,(top-120)/2)
 const graph:GraphData={patient:input.person.name,number:input.person.patient_no,nodes,relations:[...structural,...links]}
 const layout=Object.fromEntries(nodes.map(node=>[node.id,input.layout[node.id]||{x:node.x*1.24-94,y:node.y*1.22-36}]))
 return {graph,originals,initial:{links:graph.relations,layout} as State}
}
