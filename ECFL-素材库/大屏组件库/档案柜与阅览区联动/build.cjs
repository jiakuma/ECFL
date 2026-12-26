const fs=require('fs'),path=require('path')
const find=require.resolve
const vue=require(find('@vue/compiler-sfc')), esbuild=require(find('esbuild'))
const read=f=>fs.readFileSync(f,'utf8')
const plugin={name:'vue',setup(build){
 build.onLoad({filter:/\.vue$/},({path:filename})=>{
 const {descriptor}=vue.parse(read(filename),{filename})
 const id='data-v-'+path.basename(filename,'.vue').toLowerCase()
 const script=vue.compileScript(descriptor,{id,inlineTemplate:true})
 const css=descriptor.styles.map(s=>vue.compileStyle({source:s.content,scoped:s.scoped,id,filename}).code).join('\n')
 return {loader:'ts',contents:'export const styleText='+JSON.stringify(css)+';\n'+script.content.replace('export default ','const component=')+'\ncomponent.__scopeId='+JSON.stringify(id)+'; export default component;'}
 })
}}
async function main(){
const result=await esbuild.build({entryPoints:['src/app.js'],bundle:true,plugins:[plugin],loader:{'.css':'text'},minify:true,format:'iife',target:'es2022',write:false,define:{'import.meta.url':'document.baseURI','process.env.NODE_ENV':'"production"',__VUE_OPTIONS_API__:'false',__VUE_PROD_DEVTOOLS__:'false',__VUE_PROD_HYDRATION_MISMATCH_DETAILS__:'false'},legalComments:'inline'})
const worker=fs.readFileSync(find('pdfjs-dist/build/pdf.worker.min.mjs')).toString('base64')
const html='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><link rel="icon" href="data:,"><title>ECFL · 患者档案柜与阅览区</title><style>'+read('src/ui.css')+'</style><body><div id="archive"></div><div id="app" inert></div><script id="worker" type="text/plain">'+worker+'</script><script>'+result.outputFiles[0].text.replace(/<\/script/gi,'<\\/script')+'</script></body></html>'
fs.writeFileSync('preview/index.html',html)
fs.writeFileSync('preview/LICENSES.txt',['vue','pdfjs-dist','lucide'].map(n=>n+'\n'+read(path.join(path.dirname(find(n+'/package.json')),'LICENSE'))).join('\n'))
console.log(html.length)
}
main().catch(e=>{console.error(e);process.exitCode=1})
