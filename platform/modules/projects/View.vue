<script setup lang="ts">
import ResearchWorkspace from '../../frontend/ResearchWorkspace.vue'
import ProjectAccess from '../../frontend/ProjectAccess.vue'
import {ref,computed} from 'vue'
import {protect,canLeave} from '../../frontend/leave'
import {api,type Session} from '../../frontend/api'
import {useProjects,describe,type Version,type Result} from '../../frontend/research'
const props=defineProps<{session:Session}>()
type Note={cohort:number;dataset:number;subject:string;version:number;body:string;actor:string;created:string}
const editing=ref(false),creating=ref(false),name=ref(''),purpose=ref(''),text=ref(''),cid=ref(0),did=ref(0),subject=ref('')
const cohorts=ref<Version[]>([]),sets=ref<Version[]>([]),rows=ref<Result[]>([]),notes=ref<Note[]>([])
const {links,items,id,active,busy,error,message,run,request,call,refresh}=useProjects(props.session,init,reset)
const changed=computed(()=>editing.value&&(name.value!==(creating.value?'':active.value?.plans[0].name)||purpose.value!==(creating.value?'':active.value?.plans[0].purpose)))
protect(()=>changed.value?'项目方案尚未保存':text.value.trim()?'样本观察尚未保存':'')
function changeProject(event:Event){
 const select=event.target as HTMLSelectElement,next=Number(select.value)
 select.value=String(id.value)
 openProject(next)
}
const section=ref('研究观察')
const entries=computed(()=>items.value.map(x=>({...x.plans[0],id:x.id,summary:x.member?'已授权':'未授权'})))
function openProject(next:number){
 if(canLeave())run(()=>refresh(next))
}
const owner=props.session.actor==='chen'
function reset(){editing.value=false;creating.value=false;notes.value=[];rows.value=[];cohorts.value=[];sets.value=[];text.value='';cid.value=0;did.value=0;subject.value=''}
async function init(){
 const {modules}=await api('health')
 if(modules.includes('datasets'))sets.value=await call('datasets')
 if(!modules.includes('cohorts'))return
 cohorts.value=await call('cohorts')
 notes.value=await request('projects/'+id.value+'/notes')
 if(cohorts.value.length){cid.value=cohorts.value[0].id;await choose()}
}
async function choose(){
 rows.value=[];did.value=0;subject.value='';text.value=''
 const data=await call('cohorts/'+cid.value)
 rows.value=data.rows.filter((x:Result)=>x.included)
 subject.value=rows.value[0]?.case||''
}
function edit(fresh:boolean){
 creating.value=fresh;editing.value=true;name.value=fresh?'':active.value!.plans[0].name;purpose.value=fresh?'':active.value!.plans[0].purpose
}
async function save(){
 const r=await request('projects'+(creating.value?'':'?project='+id.value),{name:name.value,purpose:purpose.value,version:creating.value?0:active.value!.plans[0].version})
 await refresh(r.id);message.value='方案已保存'
}
async function grant(){
 await request('projects/'+id.value+'/member',{epoch:active.value!.epoch,enabled:!active.value!.member})
 await refresh();message.value='成员权限已更新'
}
const version=computed(()=>notes.value.find(n=>n.subject===subject.value&&n.cohort===cid.value&&n.dataset===did.value)?.version||0)
async function observe(){
 await request('projects/'+id.value+'/notes',{cohort:cid.value,dataset:did.value,case:subject.value,version:version.value,text:text.value})
 notes.value=await request('projects/'+id.value+'/notes');text.value='';message.value='已保存观察版本'
}
</script>
<template>
<section class="research"><fieldset :disabled="busy">
<div class="row hero studioHeading"><img class="pageArt" src="/studio/G07.webp" alt=""><div><h1>科研项目</h1></div><span class="grow"/>
<select aria-label="当前项目" v-if="active" :value="id" @change="changeProject"><option v-for="x in items" :value="x.id">{{x.plans[0].name}}</option></select>
<button @click="canLeave()&&run(()=>refresh())">刷新</button><button v-if="owner" class="primary" v-show="!editing" @click="canLeave()&&edit(true)">新建项目</button></div>
<p v-if="error" role="alert">{{error}}</p><p v-if="message" class="info">{{message}}</p>
<article v-if="editing"><h2>{{creating?'新建项目':'修订方案'}}</h2><label>项目名称</label><input v-model="name" maxlength="60"><label>研究目的与方案</label><textarea v-model="purpose" maxlength="500"></textarea>
<p class="warning" v-if="!creating">修订后成员授权失效，原方案的队列和数据集停止使用，需要重新预览、冻结和授权。</p>
<div class="row buttons"><button class="primary" :disabled="!name.trim()||!purpose.trim()" @click="run(save)">保存方案</button><button @click="canLeave()&&(editing=false)">取消</button></div></article>
<ProjectAccess v-if="!active&&!busy&&!error&&!editing" :owner="session.actor==='chen'"/>
<ResearchWorkspace v-if="active&&!editing" kind="项目" section="项目详情" :entries="entries" :selected="id" @open="openProject">
<div class="projectSections"><h2>{{active.plans[0].name}}</h2><button v-for="tab in ['研究观察','研究方案','项目成员']" :aria-pressed="section===tab" @click="section=tab">{{tab}}</button></div>
<article v-if="section==='研究方案'"><h2>研究目的与方案</h2><p>{{active.plans[0].purpose}}</p>
<details v-if="active.plans.length>1"><summary>历史方案</summary><p v-for="p in active.plans.slice(1)">V{{p.version}}　{{p.name}}　{{p.purpose}}</p></details>
<button v-if="owner" class="buttons" @click="canLeave()&&edit(false)">修订方案</button></article>
<article v-else-if="section==='项目成员'"><h2>项目成员</h2><p class="line">陈医生　<span class="tag">负责人</span></p><div class="row line">余研究员 <span class="tag">{{active.member?'可研究及下载':'未授权'}}</span><span class="grow"/><button v-if="owner" @click="canLeave()&&run(grant)">{{active.member?'撤销授权':'授权加入'}}</button></div>
</article>
<div v-else class="grid workDetail"><article><h2>研究观察</h2><p v-if="!cohorts.length">在“队列”中冻结入组名单后即可记录观察。</p>
<template v-else><div class="row"><label>证据来源</label><span class="grow"/><button v-if="links?.has('cohorts')&&cid" @click="links?.open('cohorts',id,cid)">查看所选队列</button></div><select :disabled="!!text.trim()" aria-label="观察队列" v-model="cid" @change="run(choose)"><option v-for="v in cohorts" :value="v.id">{{describe(v)}}</option></select>
<div class="pair"><div><label>项目样本</label><select :disabled="!!text.trim()" v-model="subject" @change="text=''"><option v-for="r in rows">{{r.case}}</option></select></div>
<div><label>关联数据集</label><select :disabled="!!text.trim()" v-model="did" @change="text=''"><option :value="0">仅引用队列</option><option v-for="v in sets.filter(x=>x.cohort===cid)" :value="v.id">{{describe(v)}}</option></select></div></div>
<label>观察内容</label>
<textarea v-model="text" maxlength="500" placeholder="记录观察依据，不填写姓名、院内编号等身份信息"></textarea>
<button v-if="text.trim()" @click="canLeave()&&(text='')">放弃观察草稿</button><button class="primary buttons" :disabled="!subject||!text.trim()" @click="run(observe)">保存观察 V{{version+1}}</button></template></article>
<article><h2>观察记录 · {{notes.length}}</h2><p class="workEmpty" v-if="!notes.length">暂无观察记录</p><div class="line" v-for="n in notes"><div class="row"><code>{{n.subject}}</code><span class="tag">V{{n.version}}</span><small>队列 #{{n.cohort}}　{{n.dataset?'数据集 #'+n.dataset:''}}</small></div><p>{{n.body}}</p><small>{{n.actor}}　{{n.created}} UTC</small></div></article>
</div></ResearchWorkspace></fieldset></section>
</template>
