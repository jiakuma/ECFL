<script setup lang="ts">
// Original stylised cross section. The geometry has no diagnostic scale.
const turn=2*Math.PI
function xy(a:number,r:number){
 return [(r*Math.cos(a)).toFixed(1),(r*.955*Math.sin(a)).toFixed(1)].join(' ')
}
function wall(a:number,t:number){
 const fold=Math.cos(6*a+.49*Math.sin(3*a)+.32*Math.sin(5*a))
 return 41+164*t+(28*fold+6*Math.cos(12*a))*Math.pow(1-t,2.4)
   +6*Math.sin(3*a+2*t)+5*Math.cos(2*a-2*t)+2*Math.sin(9*a+4*t)
}
const at=(a:number,t:number)=>xy(a,wall(a,t))
const line=(n:number,f:(i:number)=>string)=>'M'+Array.from({length:n+1},(_,i)=>f(i)).join('L')
const outline=(t:number)=>line(256,i=>at(turn*i/256,t))+'Z'
const strands=(from:number,to:number,n:number,twist:number)=>
 Array.from({length:n},(_,i)=>line(9,j=>{
 const a=turn*i/n,t=j/9
 return at(a+twist*t+.014*Math.sin(t*5+7*a),from+(to-from)*t)
 })).join('')
const ticks=Array.from({length:120},(_,i)=>line(1,j=>xy(turn*i/120,226+j*(i%10?3:10)))).join('')
const bands=[
 {t:1,fill:'#1d5859',stroke:'#88cabc',n:12},
 {t:.82,fill:'#12484c',stroke:'#6fc1b6',n:9},
 {t:.63,fill:'#35746f',stroke:'#a0d6bc',n:7},
 {t:.42,fill:'#cc9474',stroke:'#ffdab1',n:9},
 {t:.22,fill:'#e9bfa1',stroke:'#fff1cd',n:6}
].map((b,k,all)=>({...b,outer:outline(b.t),inner:Array.from({length:b.n},(_,i)=>outline(b.t-(i+1)*(b.t-(all[k+1]?.t||0))/(b.n+1))).join('')}))
const fibers=[strands(.83,1,245,.1),strands(.64,.81,230,-.14),strands(.435,.62,148,.04),strands(.23,.41,174,-.02),strands(.01,.21,145,.008)]
</script>
<template>
<svg class="plate" viewBox="-260 -260 520 520" aria-hidden="true" fill="none">
<g stroke="#97c9bc" opacity=".65" stroke-width=".8">
<path :d="ticks"/><ellipse rx="219" ry="209" stroke-dasharray="1 4"/>
<path d="M-249 0h35M249 0h-35M0 -242v39M0 242v-39"/>
</g>
<g v-for="(b,i) in bands" :key="i">
<path :d="b.outer" :fill="b.fill" :stroke="b.stroke" stroke-width="1.6"/>
<path :d="b.inner" :stroke="b.stroke" :opacity="i===2 ? .3 : .55" stroke-width=".65"/>
<path :d="fibers[i]" :stroke="i<3?b.stroke:'#7a483e'" :opacity="i===2 ? .57 : .43" stroke-width=".8"/>
</g>
<path :d="outline(0)" fill="#10343a" stroke="#fff0c8" stroke-width="2.3"/>
<g v-for="(a,i) in [0.24,1.28,2.46,2.87,3.94,4.42,5.52,5.94]" :key="a" :transform="'translate('+at(a,.525)+') rotate('+(a*360/turn+12)+')'" stroke="#e1e6bf">
 <ellipse rx="5" ry="9" :fill="i%2?'#205358':'#bb765b'"/><ellipse rx="2.3" ry="5.8" fill="none"/>
 <ellipse cx="6" cy="11" rx="3" ry="4" fill="#2d5f60"/>
</g>
</svg></template>
