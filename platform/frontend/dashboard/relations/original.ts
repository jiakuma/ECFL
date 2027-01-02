export type Anchor={page:number;top:number;height:number;quote:string}
export type Original={title:string;frames:string[];names?:string[];file?:string;anchors?:Record<string,Anchor>;text?:string;mime?:string;loadFrame?:(page:number)=>Promise<string>}
export type Originals=Record<string,Original>
export type Target={id:string;label:string;file:Original;content:boolean;anchor?:Anchor;source?:string;quote?:string;node?:string}
