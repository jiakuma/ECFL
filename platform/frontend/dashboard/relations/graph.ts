import type {Kind,Node,Relation} from './types'
export const kinds:Record<Kind,{name:string;color:string;wash:string;icon:string}>={
 patient:{name:'患者',color:'#1c887c',wash:'#e4f3ef',icon:'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8M5 21v-2a7 7 0 0 1 14 0v2'},
 exam:{name:'检查',color:'#2d82b3',wash:'#e9f3fa',icon:'M6 3v5a6 6 0 0 0 12 0V3M4 3h4M16 3h4M12 14v3a4 4 0 0 0 8 0v-3M20 10a2 2 0 1 0 0 4 2 2 0 0 0 0-4'},
 series:{name:'影像序列',color:'#328a97',wash:'#e9f6f7',icon:'M3 5h15v12H3zM6 2h15v12M6 20h15M7 9h7M7 13h4'},
 report:{name:'报告',color:'#5278b1',wash:'#edf2fc',icon:'M6 3h9l4 4v14H6zM14 3v5h5M9 12h7M9 16h7'},
 image:{name:'图片',color:'#49998c',wash:'#eaf5f0',icon:'M3 4h18v16H3zM3 16l5-5 5 5 3-3 5 5M16 8h.01'},
 lesion:{name:'病灶',color:'#7a63b4',wash:'#f0ecf8',icon:'M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8M12 1v4M12 19v4M1 12h4M19 12h4'},
 specimen:{name:'标本',color:'#b78b44',wash:'#faf3e5',icon:'M8 3h8M9 3v7L4 19q-1 2 2 2h12q3 0 2-2l-5-9V3M7 15h10'},
 result:{name:'病理结果',color:'#6971ad',wash:'#f0f0fa',icon:'M5 3h14v18H5zM8 8h8M8 12h5M9 17l2 2 5-5'}
}

export type Link=Relation & {start?:string;end?:string;manual?:boolean}
export type Layout=Record<string,{x:number;y:number}>
export type State={links:Link[];layout:Layout}
export type RecordItem={time:string;note:string;changes:string[]}
export const clone=<T>(value:T):T=>JSON.parse(JSON.stringify(value))
export const locked=(r:Link,nodes:Map<string,Node>)=>!!r.system||nodes.get(r.from)?.kind==='patient'||nodes.get(r.from)?.kind==='result'
export function verb(a:Node,b:Node){
 if(a.kind==='exam' && (b.kind==='image'||(b.kind==='report'&&!b.deep)))return '包含'
 if(a.kind==='series'&&b.kind==='image'&&a.exam===b.exam)return '包含'
 if(['report','image'].includes(a.kind)&&['report','image'].includes(b.kind)&&a.id!==b.id)return '引用'
 if(a.exam&&b.exam&&a.exam!==b.exam)return ''
 if(a.kind==='image'&&b.kind==='lesion')return '对应'
 if(a.kind==='lesion'&&b.kind==='specimen')return '取材'
 if(a.kind==='specimen'&&b.kind==='result')return '对应'
 return ''
}
export function changes(before:State,after:State,title:(id:string)=>string){
 const items:string[]=[]
 const describe=(r:Link)=>title(r.from)+' 与 '+title(r.to)
 for(const r of before.links){
  const next=after.links.find(e=>e.id===r.id)
  if(!next)items.push((r.confirmed?'解除':'排除')+' · '+describe(r))
  else if(r.to!==next.to)items.push('改绑 · '+title(r.from)+' 从 '+title(r.to)+' 改为 '+title(next.to))
  else if(!r.confirmed&&next.confirmed)items.push('确认 · '+describe(r))
 }
 for(const r of after.links)if(!before.links.some(e=>e.id===r.id))items.push('新增 · '+describe(r))
 return items
}
