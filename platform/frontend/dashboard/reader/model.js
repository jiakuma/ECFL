export const archive=window.frameElement.workspace
export function escape(value){
 const span=document.createElement('span')
 span.textContent=value||''
 return span.innerHTML.replaceAll('"','&quot;').replaceAll("'",'&#39;')
}
export const samples=archive.files.map(f=>({
 ...f,cat:escape(f.cat),name:escape(f.title),date:escape(f.date.replace('T',' ')||'日期未明'),stage:escape(f.stage),thumbs:Array(f.pages).fill('')
}))
export const stages=[...new Set([...archive.stages.map(escape),...samples.map(f=>f.stage)])]
export const internalId=key=>samples.find(d=>d.key===key)?.id
export const byId=new Map(samples.map(d=>[d.id,d]))
export const groups=[...new Set(samples.map(d=>d.cat))]
export const tones=['#367af2','#16a78e','#855dda','#8860df','#e68946','#328abd','#358dc1','#5c75c4','#d56f91','#bf5b7b']
export const color=d=>tones[groups.indexOf(d.cat)%tones.length]
export const files=cat=>samples.filter(d=>d.cat===cat).sort((a,b)=>a.date.localeCompare(b.date)||Number(a.id)-Number(b.id))
export const layouts=[
 ['单页','Square',1],['左右双栏','Columns2',2],['上下双栏','Rows2',2],['三栏','Columns3',3],['一大两小','LayoutDashboard',3],['四宫格','Grid2X2',4]
]
export const defaults=[0,0,1,3,5]
export const pad=n=>String(n).padStart(2,'0')
export function DocumentThumbnail(doc,page=0){
 return `<span class="thumb" style="--tone:${color(doc)}"><img data-page="${doc.id}-${page}" draggable="false" ${doc.thumbs[page]?'src="'+doc.thumbs[page]+'"':''} alt=""></span>`
}
export function LayoutPicker(){
 return `<h3>阅览布局</h3><div class="layouts">${layouts.map(([name,,n],i)=>`<button data-act="layout:${i}"><span class="map m${i}">${'<i></i>'.repeat(n)}</span>${name}</button>`).join('')}</div>`
}
export function geometry(layout,x,y,x2){
 const cols=layout===3?[0,x,x2,1]:[0,x,1], rows=[0,y,1]
 const shapes=[[[0,0,2,2]],[[0,0,1,2],[1,0,2,2]],[[0,0,2,1],[0,1,2,2]],[[0,0,1,2],[1,0,2,2],[2,0,3,2]],[[0,0,1,2],[1,0,2,1],[1,1,2,2]],[[0,0,1,1],[1,0,2,1],[0,1,1,2],[1,1,2,2]]]
 return shapes[layout].map(([a,b,c,d])=>[cols[a],rows[b],cols[c]-cols[a],rows[d]-rows[b]])
}
