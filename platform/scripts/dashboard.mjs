import {build} from 'vite'
import vue from '@vitejs/plugin-vue'
import {mkdirSync,writeFileSync} from 'node:fs'
const path='../ECFL-素材库/大屏组件库'
mkdirSync(path,{recursive:true})
for(const [entry,title,file] of [['navigation','跳转组件','跳转组件'],['selection','资料与患者选择组件','资料与患者选择组件'],['identity','院内身份归集','院内身份归集'],['relation','患者资料关联','患者资料关联'],['rose','南丁格尔玫瑰图','南丁格尔玫瑰图'],['statistics','关联治理统计','关联治理统计'],['main','数据大屏组件库','打开大屏组件库'],['doodles','手绘动效','手绘动效']]){
const result=await build({plugins:[vue()],configFile:false,define:{"process.env.NODE_ENV":JSON.stringify("production")},publicDir:false,build:{write:false,lib:{entry:'examples/dashboard/'+entry+'.ts',formats:['iife'],name:'ECFLBoard'},cssCodeSplit:false,rollupOptions:{output:{inlineDynamicImports:true}}}})
const outputs=[result].flat().flatMap(r=>r.output)
const code=outputs.find(o=>o.type==='chunk').code,css=outputs.filter(o=>o.fileName.endsWith('.css')).map(o=>o.source).join('\n')
writeFileSync(path+'/'+file+'.html','<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>ECFL · '+title+'</title><style>'+(entry==='doodles'?'body{margin:0;padding:0 4vw;background:#f6f2e9;min-width:1024px}':'')+css+'</style><div id="app"></div><script>'+code.replace(/<\/script/gi,'<\\/script')+'</script></html>')

}
