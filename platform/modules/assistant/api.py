"""All answers are recalculated in project scope. No model-generated clinical values."""
from datetime import datetime,timedelta
from statistics import mean,median
from fastapi import Depends
from pydantic import BaseModel,Field
from backend.research import project_access,provider,require,digest,dump
from .language import parse,EXAMPLES
from .semantic import rank,MODEL

class Question(BaseModel):
    question:str=Field(min_length=1,max_length=180)
    name:str=Field(default='',max_length=60)

def catalog(spec):
    return list(dict.fromkeys(EXAMPLES+['首次内镜前30天'+d['label']+('的平均值是多少' if d['lab'] else '有值的有多少人')
                for d in spec if d['enabled']]))

def quality(c,s,p,core,people,fields,plan):
    live=provider(core,'projects.sources.v1')(c,s,p)
    index={x['id']:x['rows'] for x in people}
    groups={}
    for alias,(pid,docs) in live.items():
        approved={(r['id'],r['version']) for r in docs}
        for x in index[pid]:
            if (x['rid'],x['revision']) not in approved:continue
            if plan['code'] and x['code']!=plan['code']:continue
            if plan['state']:
                if x['state']!=plan['state']:continue
            elif not x['problem'] or x['closed']:continue
            code=x['code']
            group=groups.setdefault(code,dict(code=code,label=fields[code]['label'],items=[]))
            group['items'].append(dict(case=alias,state=x['state'],closed=x['closed'],date=x['date'],rid=x['rid'],revision=x['revision']))
    out=sorted(groups.values(),key=lambda x:-len(x['items']))
    return dict(groups=out,total=sum(len(g['items']) for g in out),patients=len({i['case'] for g in out for i in g['items']}))

def stats(data,plan):
    items=[]
    for entry in data['rows']:
        if not entry['included']:continue
        alias,t=entry['case'],entry['date']
        start=(datetime.fromisoformat(t)-timedelta(days=data['rule']['days'])).isoformat()
        lab=max((x for x in data['facts'][alias]['labs'] if x['code']==plan['code'] and start<=x['at']<=x['seen']<=t),
                key=lambda x:(x['at'],x['seen'],x['rid']),default=None)
        if lab:items.append(dict(case=alias,value=lab['value'],seen=lab['seen'],rid=lab['rid'],revision=lab['revision']))
    values=[float(x['value']) for x in items]
    func={'最大值':max,'最小值':min,'中位数':median}.get(plan['stat'],mean)
    return dict(items=items,value=round(func(values),3) if values else None,**data['labs'][plan['code']])

def install(app,core):
    base='/api/v1/research/{project}/assistant'
    @app.get(base)
    def hints(project:int,s=Depends(core.access)):
        with core.connect() as c:
            project_access(core,c,s,project)
            return EXAMPLES

    @app.post(base)
    def ask(project:int,body:Question,s=Depends(core.access)):
        q=body.question.strip()
        require(q,'请输入研究问题')
        with core.connect() as c:
            p=project_access(core,c,s,project)
            v,spec=provider(core,'registry.spec.v1')(c,s)
            plan=parse(q,spec)
            prompts=catalog(spec)
            access=(p['plan'],p['epoch'])
            core.audit(c,s,'assistant.model.start',dump(dict(project=project,model=MODEL,parser=1)))
        # No database lock while the local CPU ranks candidate questions.
        try:
            suggestions=rank(q,prompts)
            engine=MODEL
        except Exception:
            suggestions=EXAMPLES[:4]
            engine='示例模式 · 模型不可用'
        with core.connect() as c:
            p=project_access(core,c,s,project)
            require(access==(p['plan'],p['epoch']),'授权或方案发生变化，请重新查询',409)
            v,spec=provider(core,'registry.spec.v1')(c,s)
            require(plan==parse(q,spec) and prompts==catalog(spec),'字段已变化，请重试',409)
            fields={d['code']:d for d in spec if d['enabled']}
            kind=plan['type'] if plan else 'clarify'
            result=dict(type=kind,engine=engine,suggestions=[x for x in suggestions if x!=q][:3],
                        dictionary=v,plan=p['plan'],epoch=p['epoch'])
            if kind=='quality':
                _,_,people=provider(core,'registry.snapshot.v1')(c,s)
                result.update(quality(c,s,p,core,people,fields,plan),state=plan['state'])
            if kind=='ideas':
                ideas=[]
                for question in (EXAMPLES[0],EXAMPLES[1],EXAMPLES[4]):
                    parsed=parse(question,spec)
                    if not parsed:continue
                    trial=provider(core,'cohorts.evaluate.v1')(c,s,p,parsed['rule'])
                    if trial['included']:
                        ideas.append(dict(question=question,count=trial['included'],total=len(trial['rows'])))
                result['ideas']=ideas
            if kind in ('count','stat'):
                rule=plan['rule']
                if body.name.strip():rule['name']=body.name.strip()
                data=provider(core,'cohorts.evaluate.v1')(c,s,p,rule)
                result.update(rule=data['rule'],rows=data['rows'],included=data['included'],preview=digest(data),
                    labels={d['code']:d['label']+(' ('+d['unit']+')' if d['unit'] else '') for d in spec if d['enabled']})
                if kind=='stat':result.update(stats=stats(data,plan),metric=plan['stat'])
            core.audit(c,s,'assistant.model.finish',dump(dict(project=project,model=engine,task=kind,plan=p['plan'],dictionary=v,
                       status='ok' if engine==MODEL else 'fallback',preview=result.get('preview',''))))
            return result
