export type Kind='patient'|'exam'|'series'|'report'|'image'|'lesion'|'specimen'|'result'
export type Node={id:string;kind:Kind;title:string;subtitle?:string;x:number;y:number;exam?:string;exams?:string[];parent?:string;deep?:boolean;fields:[string,string][];source?:string;image?:string;quote?:string;sources?:{source:string;label:string;quote?:string}[]}
export type Relation={id:string;from:string;to:string;label:string;confirmed:boolean;evidence:string[];source?:string;system?:boolean}
export type GraphData={patient:string;number:string;nodes:Node[];relations:Relation[]}
