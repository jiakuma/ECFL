import {build} from 'vite'
import vue from '@vitejs/plugin-vue'
import {mkdirSync,writeFileSync} from 'node:fs'
const path='../ECFL-素材库/大屏组件库'
mkdirSync(path,{recursive:true})
const result=await build({plugins:[vue()],configFile:false,define:{"process.env.NODE_ENV":JSON.stringify("production")},publicDir:false,build:{write:false,lib:{entry:'examples/dashboard/main.ts',formats:['iife'],name:'ECFLBoard'},cssCodeSplit:false,rollupOptions:{output:{inlineDynamicImports:true}}}})
const outputs=[result].flat().flatMap(r=>r.output)
const code=outputs.find(o=>o.type==='chunk').code,css=outputs.filter(o=>o.fileName.endsWith('.css')).map(o=>o.source).join('\n')
writeFileSync(path+'/打开大屏组件库.html','<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>ECFL · 数据大屏组件库</title><style>'+css+'</style><div id="app"></div><script>'+code.replace(/<\/script/gi,'<\\/script')+'</script></html>')

