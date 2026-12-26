/// <reference types="vite/client" />
export type ArchiveFile={
 id:number|string
 title:string
 stamp:string
 category:string
 stage:string
 version?:number
 frames?:{id:number;version:number}[]
 summary?:string
}
export const finishes=[
 ['6599ed','285cae','e5efff'],['44beb1','09786f','ddf7f4'],['978beb','6450b7','eeeaff'],
 ['4aaad5','17688f','e0f5ff'],['ed9c62','a45222','fff0de'],['df849d','9b415e','fce7ef']
]
export function palette(i:number){return finishes[i%finishes.length]||finishes[0]}
export function theme(i:number){
 const [base,deep,light]=palette(i)
 return {'--base':'#'+base,'--deep':'#'+deep,'--light':'#'+light}
}
export function numberOf(i:number){return String(i+1).padStart(2,'0')}
export function duration(ms:number){return window.matchMedia('(prefers-reduced-motion: reduce)').matches?0:ms}
export function chronological(a:ArchiveFile,b:ArchiveFile){
 const key=(s:string)=>s?s.replace('T',' '):'~'
 return key(a.stamp).localeCompare(key(b.stamp))||String(a.id).localeCompare(String(b.id),'en',{numeric:true})
}
