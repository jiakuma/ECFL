<script setup lang="ts">
import {ref,onMounted,computed} from 'vue'
import {api,type Session} from './api'
const props=defineProps<{session:Session}>()
const rows=ref<{id:number;actor:string;action:string;target:string;at:string}[]>([]),q=ref(''),error=ref('')
const person=ref(''),loading=ref(false)
async function load(){if(loading.value)return;loading.value=true;try{rows.value=await api('audit','GET',undefined,'admin:'+props.session.org);error.value=''}catch(e:any){error.value=e.message}finally{loading.value=false}}
onMounted(load)
const category=ref('')
const labels:Record<string,string>={overview:'数据总览',patients:'患者',materials:'资料',governance:'数据治理',reviews:'复核',publication:'发布',course:'病程',imaging:'影像',ct:'CT',slides:'数字病理',registry:'专病库',project:'项目',cohort:'队列',dataset:'数据集',assistant:'科研助手',session:'账户',audit:'审计'}
const verbs:Record<string,string>={drill:'查看统计明细',list:'查看列表',read:'查阅记录',original:'查阅原件',open:'打开资料',start:'登录',end:'退出',ingest:'接收资料',search:'检索',index:'登记',enqueue:'提交解析',history:'查看历史',preview:'预览',build:'生成版本',freeze:'冻结版本',plan:'保存方案',observe:'保存观察',notes:'查阅观察',view:'查阅',samples:'查看公开样本',frame:'查看图像',report:'查阅报告',volume:'体重建',download:'下载',feedback:'反馈纠错',detail:'查阅版本','model.start':'发起本地检索','model.finish':'完成本地检索','grant.yu':'授权研究员','revoke.yu':'撤销研究员权限'}
const actors:Record<string,string>={admin:'系统管理员',chen:'陈医生',yu:'余研究员',lin:'林医生',review:'沈审核员'}
const records=computed(()=>rows.value.map(r=>{
 const [module,...parts]=r.action.split('.'),verb=parts.join('.')
 return {...r,group:labels[module]||module,person:actors[r.actor]||r.actor,operation:verbs[verb]||verb}
}))
const matches=computed(()=>records.value.filter(r=>(!person.value||r.actor===person.value)&&[r.group,r.operation,r.actor,r.person,r.action,r.target,String(r.id)].some(v=>String(v).toLowerCase().includes(q.value.toLowerCase().trim()))))
const filtered=computed(()=>matches.value.filter(r=>!category.value||r.group===category.value))
const topGroups=computed(()=>{
 const tally=new Map<string,number>()
 for(const r of matches.value)tally.set(r.group,(tally.get(r.group)||0)+1)
 return [...tally].sort((a,b)=>b[1]-a[1]).slice(0,4)
})
</script>
<template>
<div class="row studioHeading"><img class="pageArt" src="/studio/H04.webp" alt=""><h1>操作审计</h1><small>最近 200 条</small><span class="grow"/><button :disabled="loading" @click="load">刷新</button></div>
<div class="row criteria"><input type="search" v-model="q" aria-label="搜索审计记录" placeholder="账号、操作或记录编号"><select v-model="person" aria-label="审计操作人"><option value="">全部操作人</option><option v-for="(name,key) in actors" :value="key">{{name}}</option></select><select v-model="category" aria-label="审计模块"><option value="">全部模块</option><option v-for="k in [...new Set(records.map(x=>x.group))]">{{k}}</option></select><small role="status">{{loading?'加载中…':'匹配 '+filtered.length+' 条'}}</small><button v-if="person||category||q" @click="person=category=q=''">清除筛选</button></div>
<p role="alert" v-if="error">{{error}}</p>
<div v-if="!error&&topGroups.length" class="auditChart" role="group" aria-label="按操作量筛选模块">
<button v-for="[name,n] in topGroups" :key="name" :aria-pressed="category===name" @click="category=category===name?'':name"><span>{{name}}</span><b>{{n}} 次</b><i><em :style="{width:n/matches.length*100+'%'}"/></i></button>
</div>
<div class="record legend"><span>时间（本地）</span><span>操作人</span><span>模块</span><span>操作</span><span>记录编号</span></div>
<details v-for="r in filtered" :key="r.id"><summary class="record"><small>{{new Date(r.at.replace(' ','T')+'Z').toLocaleString('zh-CN',{hour12:false})}}</small><span>{{r.person}}</span><span class="auditGroup">{{r.group}}</span><b>{{r.operation}}</b><span>#{{r.id}}　⌄</span></summary>
<div class="payload"><code>{{r.actor}}　/　{{r.action}}</code><p v-if="r.target">{{r.target}}</p></div></details>
<p v-if="!loading&&!filtered.length&&!error">没有符合条件的审计记录</p>
</template>
<style scoped>
.criteria{margin:20px 0;flex-wrap:wrap}.record{display:grid;grid-template-columns:1.5fr 1fr 1fr 1.3fr 1fr;gap:8px;align-items:center;padding:13px 16px;border-bottom:1px solid var(--line);overflow-wrap:anywhere}.legend{color:var(--muted);background:#f4f7f7}summary{cursor:pointer}summary:hover,details[open]{background:var(--wash)}.payload{padding:16px 20px;overflow-wrap:anywhere}.payload p{margin-bottom:0}
@media(max-width:700px){.record{grid-template-columns:1fr 1fr 1fr;padding:10px}.record small{grid-column:span 2}.legend{display:none}}
</style>
