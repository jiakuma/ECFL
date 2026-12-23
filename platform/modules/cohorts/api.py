from datetime import datetime,timedelta
import json,math
from typing import Literal
from fastapi import Depends
from pydantic import BaseModel,Field
from backend.research import require,provider,dump,digest,check_preview,project_access,validate

class Condition(BaseModel):
    code:str
    op:Literal['有值','缺失','≥','≤','>','<','等于','出现','未出现']
    value:str=Field(default='',max_length=40)

class Rule(BaseModel):
    name:str=Field(min_length=1,max_length=60)
    index:Literal['内镜','病理','CT','诊断','手术','随访','检验']
    days:int=Field(ge=1,le=3650)
    mode:Literal['全部','任一']
    conditions:list[Condition]=Field(max_length=12)
    exclude:list[Condition]=Field(default_factory=list,max_length=12)
    start:str=''
    end:str=''

class Freeze(BaseModel):
    rule:Rule
    preview:str

def stamp(x):
    try:
        if not x or len(x)<16:return None
        t=datetime.fromisoformat(x)
        return t if not t.tzinfo else None
    except (TypeError,ValueError):return None

def numeric(v):
    try:return math.isfinite(float(v))
    except (ValueError,TypeError):return False

def schema(c):
    c.execute("""CREATE TABLE cohort_versions(id INTEGER PRIMARY KEY,project INTEGER,version INTEGER,
               name TEXT,plan INTEGER,body TEXT,actor TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP,
               UNIQUE(project,name,version))""")

def public(data):
    return {k:v for k,v in data.items() if k not in ('refs','facts')}

def install(app,core):
    core.migrate('cohorts',[schema])
    def read(c,s,p,key):
        r=c.execute('SELECT body FROM cohort_versions WHERE project=? AND id=?',(p['id'],key)).fetchone()
        require(r,'队列不存在',404)
        data=json.loads(r[0])
        validate(core,c,s,p,data)
        return data
    core.providers['cohorts.read.v1']=read

    def compute(c,s,p,rule):
        require(rule.name.strip(),'请填写队列名称')
        for bound in [rule.start,rule.end]:
            if bound:require(len(bound)==10 and stamp(bound+'T00:00'),'日期无效')
        require(not rule.start or not rule.end or rule.start<=rule.end,'起始日期晚于结束日期')
        v,spec,people=provider(core,'registry.snapshot.v1')(c,s)
        fields={d['code']:d for d in spec if d['enabled']}
        kinds=['内镜','病理','诊断','CT','手术','问卷','随访','检验','治疗记录']
        for cond in rule.conditions+rule.exclude:
            if cond.op in ('出现','未出现'):require(cond.code in kinds,'检查类型无效')
            else:
                require(cond.code in fields,'字段已停用或不存在')
                if cond.op in ('≥','≤','>','<'):require(fields[cond.code]['lab'] and numeric(cond.value),'数值条件仅支持定量检验')
                if cond.op=='等于':require(cond.value.strip(),'请输入比较值')
        live=provider(core,'projects.sources.v1')(c,s,p)
        lookup={x['id']:x for x in people}
        cases=[];refs={};facts={}
        for alias,(pid,docs) in live.items():
            if not docs:continue
            refs[alias]=sorted([[r['id'],r['version']] for r in docs])
            events={}
            for r in docs:
                when,seen,signed=map(stamp,(r['when'],r['available'],r['signed']))
                if not when or not seen or seen<when or (r['signed'] and (not signed or signed>seen)):continue
                events[r['id']]=dict(kind=r['kind'],at=when.isoformat(),seen=seen.isoformat(),rid=r['id'],revision=r['version'])
            anchors=[r for r in events.values() if r['kind']==rule.index]
            if not anchors:
                cases.append(dict(case=alias,included=False,reason='无时间完整的索引事件',date='',evidence=[]))
                continue
            anchor=min(anchors,key=lambda x:(x['at'],x['rid']))
            cutoff=stamp(anchor['seen'])
            low=(cutoff-timedelta(days=rule.days)).isoformat()
            visible={rid:e for rid,e in events.items() if low<=e['at'] and e['seen']<=anchor['seen']}
            cells=[row for row in lookup[pid]['rows'] if row['rid'] in events and row['state']=='有值']
            reasons=[];evidence=[anchor];measurements=[]
            def test(cond):
                op=cond.op
                if op in ('出现','未出现'):
                    hits=[x for x in visible.values() if x['kind']==cond.code]
                    passed=bool(hits)==(op=='出现')
                    name=cond.code
                else:
                    name=fields[cond.code]['label']
                    matches=[x for x in cells if x['rid'] in visible and x['code']==cond.code]
                    def ok(x):
                        if op=='等于':
                            if fields[cond.code]['lab'] and numeric(x['value']) and numeric(cond.value):
                                return float(x['value'])==float(cond.value)
                            return x['value']==cond.value.strip()
                        if op in ('≥','≤','>','<'):
                            if not numeric(x['value']):return False
                            a,b=float(x['value']),float(cond.value)
                            return {'≥':a>=b,'≤':a<=b,'>':a>b,'<':a<b}[op]
                        return True
                    eligible=[x for x in matches if ok(x)]
                    hits=[events[x['rid']] for x in eligible]
                    if matches and fields[cond.code]['lab']:
                        example=max(eligible or matches,key=lambda x:(events[x['rid']]['at'],events[x['rid']]['seen'],x['rid']))
                        measurements.append(dict(label=name,value=example['value'],unit=example['unit'],
                            rid=example['rid'],revision=example['revision'],seen=events[example['rid']]['seen']))
                    passed=bool(hits)!=(op=='缺失')
                if hits:evidence.append(max(hits,key=lambda x:x['seen']))
                reasons.append(name+' '+op+cond.value+(' ✓' if passed else ' ×'))
                return passed
            inc=[test(x) for x in rule.conditions]
            exc=[test(x) for x in rule.exclude]
            day=anchor['seen'][:10]
            in_dates=(not rule.start or day>=rule.start) and (not rule.end or day<=rule.end)
            passed=not inc or (all(inc) if rule.mode=='全部' else any(inc))
            included=bool(in_dates and passed and not any(exc))
            reason='入组' if included else '索引日期超窗' if not in_dates else '命中排除条件' if any(exc) else '未满足入组条件'
            cases.append(dict(case=alias,included=included,date=anchor['seen'],reason=reason,tests=reasons,measurements=measurements,
                              evidence=list({e['rid']:e for e in evidence}.values())))
            if included:
                labs=[dict(**events[x['rid']],code=x['code'],value=x['value'],unit=x['unit']) for x in cells
                      if fields[x['code']]['lab'] and numeric(x['value'])]
                facts[alias]=dict(labs=labs,events=list(events.values()))
        return dict(rule=rule.model_dump(),plan=p['plan'],dictionary=v,rows=cases,refs=refs,facts=facts,
                    labs={k:dict(label=d['key'].split('::')[-1],unit=d['unit']) for k,d in fields.items() if d['lab']},
                    included=sum(x['included'] for x in cases))

    def evaluate(c,s,p,conditions):
        return compute(c,s,p,Rule.model_validate(conditions))
    core.providers['cohorts.evaluate.v1']=evaluate
    base='/api/v1/research/{project}/cohorts'
    @app.get(base)
    def listing(project:int,s=Depends(core.access)):
        with core.connect() as c:
            p=project_access(core,c,s,project)
            return [dict(r) for r in c.execute("""SELECT id,version,name,created,actor,plan,json_extract(body,'$.included') AS total
               FROM cohort_versions WHERE project=? AND plan=? ORDER BY id DESC""",(project,p['plan']))]

    @app.get(base+'/fields')
    def options(project:int,s=Depends(core.access)):
        with core.connect() as c:
            project_access(core,c,s,project)
            v,spec,_=provider(core,'registry.snapshot.v1')(c,s)
            return dict(version=v,fields=[d for d in spec if d['enabled']])

    @app.post(base+'/preview')
    def preview(project:int,rule:Rule,s=Depends(core.access)):
        with core.connect() as c:
            p=project_access(core,c,s,project)
            data=compute(c,s,p,rule)
            core.audit(c,s,'cohort.preview',project)
            return dict(**public(data),preview=digest(data))

    @app.post(base)
    def freeze(project:int,body:Freeze,s=Depends(core.access)):
        with core.connect() as c:
            p=project_access(core,c,s,project)
            data=compute(c,s,p,body.rule)
            check_preview(body.preview,data)
            require(data['included'],'空队列不能冻结')
            name=body.rule.name.strip()
            n=c.execute('SELECT coalesce(max(version),0)+1 FROM cohort_versions WHERE project=? AND name=?',(project,name)).fetchone()[0]
            key=c.execute('INSERT INTO cohort_versions(project,version,name,plan,body,actor) VALUES(?,?,?,?,?,?)',
                          (project,n,name,p['plan'],dump(data),s['actor'])).lastrowid
            core.audit(c,s,'cohort.freeze',key)
            return dict(id=key,version=n)

    @app.get(base+'/{key}')
    def detail(project:int,key:int,compare:int=0,s=Depends(core.access)):
        with core.connect() as c:
            p=project_access(core,c,s,project)
            data=read(c,s,p,key)
            diff={}
            if compare:
                old=read(c,s,p,compare)
                members=lambda d:{x['case'] for x in d['rows'] if x['included']}
                a,b=members(data),members(old)
                diff=dict(added=sorted(a-b),removed=sorted(b-a),same=len(a&b),before=old['rule'])
            core.audit(c,s,'cohort.read',key)
            return dict(**public(data),diff=diff)
