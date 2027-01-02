export type RoseItem={id:string;name:string;value:number;color?:string;group?:string}
export const roseColors=['#087f78','#3ba991','#4894cc','#4565ad','#9675bd','#ce769b','#e7a147','#95af51','#8396ab','#cf6851','#6959ac']

// 等角扇区扣除中心留白后的面积与数值成正比。
export function roseSector(i:number,n:number,fraction:number){
 if(n<1)return ''
 const inner=36,outer=104,step=2*Math.PI/n
 const p=(r:number,t:number)=>[110+r*Math.sin(t),110-r*Math.cos(t)].join(' ')
 const r=Math.sqrt(inner**2+(outer**2-inner**2)*Math.max(0,Math.min(1,fraction)))
 const gap=Math.min(.018,step/8),a=(i-.5)*step+gap,b=(i+.5)*step-gap
 const corner=Math.min(4,(r-inner)/3),delta=corner/r
 const large=b-a-2*delta>Math.PI?1:0,innerLarge=b-a>Math.PI?1:0
 return 'M'+p(inner,a)+' L'+p(r-corner,a)+' Q'+p(r,a)+' '+p(r,a+delta)+
 ' A'+r+' '+r+' 0 '+large+' 1 '+p(r,b-delta)+' Q'+p(r,b)+' '+p(r-corner,b)+
 ' L'+p(inner,b)+' A'+inner+' '+inner+' 0 '+innerLarge+' 0 '+p(inner,a)+'Z'
}
