const fs=require('fs'),{buildSync}=require('esbuild')
const text=f=>fs.readFileSync(f,'utf8')
const bundle=buildSync({entryPoints:['src/app.js'],bundle:true,minify:true,format:'iife',target:'es2022',write:false,define:{'import.meta.url':'document.baseURI'},legalComments:'inline'}).outputFiles[0].text
const worker=fs.readFileSync('node_modules/pdfjs-dist/build/pdf.worker.min.mjs').toString('base64')
const html='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><link rel="icon" href="data:,"><title>ECFL · 文档阅览台</title><style>'+text('src/ui.css')+'</style><body><div id="app"></div><script id="worker" type="text/plain">'+worker+'</script><script>'+bundle.replace(/<\/script/gi,'<\\/script')+'</script></body></html>'
fs.writeFileSync('preview/index.html',html)
fs.writeFileSync('preview/LICENSES.txt','PDF.js\n'+text('node_modules/pdfjs-dist/LICENSE')+'\nLucide\n'+text('node_modules/lucide/LICENSE'))
console.log(html.length)

const source=buildSync({entryPoints:['src/icons.js'],bundle:true,minify:true,format:'cjs',platform:'node',write:false}).outputFiles[0].text
const lib={}
new Function('module','require',source)(lib,require)
const {icons,icon}=lib.exports
const groups=['布局与分栏','文件与导航','同步与固定','整理与操作','缩放与定位','批注与引用']
const names=Object.keys(icons)
fs.mkdirSync('preview/svg',{recursive:true})
let cards=''
names.forEach((k,i)=>{
 const section=[0,10,24,34,42,52].indexOf(i)
 if(section>=0)cards+='<h2>'+groups[section]+'</h2>'
 const svg=icon(k,24).replace('<svg ','<svg xmlns="http://www.w3.org/2000/svg" ')
 fs.writeFileSync('preview/svg/'+k+'.svg',svg)
 cards+='<a download href="svg/'+k+'.svg">'+svg+'<span>'+k+'</span></a>'
})
fs.writeFileSync('preview/icons.html','<!doctype html><meta charset=utf-8><link rel="icon" href="data:,"><title>ECFL 阅览图标</title><style>body{margin:48px auto;max-width:1270px;font:15px Segoe UI,Microsoft Yahei;background:#f1f6fc;color:#17335c}main{display:grid;grid-template-columns:repeat(7,1fr);gap:10px}h2{grid-column:1/-1;font-size:18px;margin:24px 0 5px}a{display:grid;justify-items:center;gap:12px;background:white;padding:20px 6px;color:#2269df;border-radius:12px;text-decoration:none}span{font-size:13px;color:#49627e}a:hover{outline:2px solid #5997ff}</style><h1>ECFL · 阅览图标</h1>Lucide 线性图标　/　共 '+names.length+' 枚　/　点击下载 SVG<main>'+cards+'</main>')
console.log(names.length+' SVG')
