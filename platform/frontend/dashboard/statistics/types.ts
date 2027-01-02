export type Level='file'|'content'
export type RelationStat={id:string;from:string;to:string;level:Level;confirmed:number;pending:number}
export type RelationOverviewData={patients:number;files:number;rows:RelationStat[]}
