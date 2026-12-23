"""Live dashboards. Details are re-projected at request time under the same access checks."""
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Literal
from fastapi import Depends, HTTPException, Query

CST = timezone(timedelta(hours=8))
KINDS = ['内镜','病理','CT','检验','手术','随访']
SITES = ['颈段','上段','中段','下段']
AGES = ['<40','40–49','50–59','60–69','70–79','≥80']


def age_label(born, today):
    try:
        b = date.fromisoformat(born)
    except (TypeError, ValueError):
        return None
    if b > today:
        return None
    age = today.year - b.year - ((today.month,today.day) < (b.month,b.day))
    return AGES[min(5,max(0,age//10-3))]


def stamp(e):
    for value in (e['when'],e['day']):
        if value:
            try:
                return datetime.fromisoformat(value).isoformat(timespec='minutes')
            except (ValueError,TypeError):
                continue
    return ''


def items(counts,limit=None):
    return [dict(name=k,value=v) for k,v in counts.most_common(limit)]


class Buckets:
    """Keep counts only, apart from one explicitly requested page of drill-down rows."""
    def __init__(self,group,key,page):
        self.counts=defaultdict(Counter)
        self.target=(group,key)
        self.start=(page-1)*20
        self.detail=[]

    def add(self,group,key,p,text='',value=1):
        bucket=self.counts[group]
        if self.target==(group,key) and self.start<=bucket[key]<self.start+20:
            self.detail.append(dict(id=p['id'],code=p['code'],text=text))
        bucket[key]+=value

    def values(self,group):
        return items(self.counts[group])


def clinical(core,c,s,people,events,b,months,page):
    doc_months=Counter()
    labels=[]
    cells=[]
    recent=[]
    undated=0
    for i,p in enumerate(people):
        b.add('metric','登记患者',p,p['sex'])
        covered=Counter()
        studies=set()
        for e in events[p['id']]:
            day=stamp(e)[:10]
            kind=e['kind']
            text=f"{day or '日期未录'} · {kind} · 发布 #{e['id']}"
            b.add('metric','已发布资料',p,text)
            if e['media']:
                b.add('metric','影像文件',p,text)
                b.add('media',kind,p,text)
                studies.add(e['event'])
                continue
            b.add('metric','临床文书',p,text)
            b.add('kind',kind,p,text)
            covered[kind]+=1
            if day:
                bucket=day[:7] if months else day[:4]+' Q'+str((int(day[5:7])-1)//3+1)
                doc_months[bucket]+=1
                b.add('month',bucket,p,text)
            else:
                undated+=1
        for event in sorted(studies):
            b.add('metric','影像事件',p,event)
        if (page-1)*6<=i<page*6:
            label=f'病例 {i+1:02}'
            labels.append(label)
            for x,k in enumerate(KINDS):
                n=covered[k]
                cells.append([x,i%6,min(n,3)])
                b.add('coverage',label+' · '+k,p,f'{k} · 已发布 {n} 份')
    # File status belongs to the submitting account, regardless of patient association.
    states=Counter({k:0 for k in ['已发布','待复核','待解析','解析中','已退回','解析失败','排队中','已撤回']})
    for r in c.execute("""SELECT m.id, m.created, coalesce(r.state,'待解析') state
          FROM materials m LEFT JOIN reviews r ON r.material=m.id AND r.org=m.org
          WHERE m.org=? AND m.actor=? AND NOT EXISTS
          (SELECT 1 FROM material_holds h WHERE h.material=m.id) ORDER BY m.id DESC""",(s['org'],s['actor'])):
        states[r['state']]+=1
        when=datetime.fromisoformat(r['created']).replace(tzinfo=timezone.utc).astimezone(CST)
        text=when.strftime('%Y-%m-%d %H:%M')+' · '+r['state']
        b.add('status',r['state'],dict(id=None,code=f"文件 #{r['id']}"),text)
        if len(recent)<5:
            recent.append(dict(id=str(r['id']),name=f"文件 #{r['id']}",status=r['state'],
                time=when.strftime('%m-%d %H:%M'),tone={'已发布':'ok','解析失败':'error','待复核':'warn'}.get(r['state'],'idle')))
    dates=[]
    if doc_months and months:
        y,m=map(int,max(doc_months).split('-'))
        for t in range(y*12+m-months,y*12+m):
            dates.append(f'{t//12:04}-{t%12+1:02}')
    elif doc_months:
        # Include empty quarters, but bound expansion for outlier dates.
        def ordinal(q):return int(q[:4])*4+int(q[-1])-1
        start,end=ordinal(min(doc_months)),ordinal(max(doc_months))
        dates=[f'{i//4:04} Q{i%4+1}' for i in range(start,end+1)] if end-start<80 else sorted(doc_months)
    return dict(metrics=[dict(title=t,value=b.counts['metric'][t],unit=u) for t,u in
                [('登记患者','人'),('已发布资料','份'),('临床文书','份'),('影像文件','份'),('影像事件','个')]],
        kinds=b.values('kind'),media=b.values('media'),states=[dict(name=k,value=v) for k,v in states.items()],recent=recent,
        total=len(people),undated=undated,trend=dict(labels=dates,series=[dict(name='文书数',type='bar',values=[doc_months[m] for m in dates])]),
        matrix=dict(columns=KINDS,rows=labels,levels=['无发布','1 份','2 份','≥3 份'],cells=cells))


def paths(p,docs,b,links):
    # At most three distinct document categories per patient. Never break time ties by row id.
    by_day=defaultdict(set)
    for e in docs:
        day=stamp(e)[:10]
        if day and e['kind'] in KINDS+['治疗记录','诊断','出院']:
            by_day[day].add(e['kind'])
    seen=set()
    seq=[]
    for day,kinds in sorted(by_day.items()):
        new=kinds-seen
        if not new:continue
        seen.update(new)
        label=next(iter(new)) if len(new)==1 else '同日多类'
        seq.append(('① ','② ','③ ')[len(seq)]+label)
        if len(seq)==3:break
    if len(seq)<2:return
    for n in seq:b.add('path',n,p,' → '.join(seq))
    for left,right in zip(seq,seq[1:]):
        links[left,right]+=1
        b.add('path',left+' → '+right,p,' → '.join(seq))


def research(core,c,s,events,b,sex,today):
    version,spec,snapshot=core.providers['registry.snapshot.v1'](c,s)
    people=[p for p in snapshot if p['rows'] and (not sex or p['sex']==sex)]
    fields={d['code']:d for d in spec if d['enabled']}
    births=dict(c.execute('SELECT id,born FROM patients WHERE org=?',(s['org'],)))
    links=Counter()
    for p in people:
        docs=[e for e in events[p['id']] if not e['media']]
        b.add('metric','有字段患者',p,f"{len(p['rows'])} 条字段")
        paths(p,docs,b,links)
        age=age_label(births[p['id']],today)
        if age and p['sex'] in ('男','女'):
            b.add('age',p['sex']+' · '+age,p,p['sex']+' · '+age)
        for kind,title in [('病理','有病理文书'),('随访','有随访文书')]:
            n=sum(d['kind']==kind for d in docs)
            if n:b.add('metric',title,p,f'{kind} · {n} 份')
        seen=set()
        for r in p['rows']:
            field=fields[r['code']]
            text=f"{r['date'][:10]} · {field['label']} · {r['state']} · 发布 #{r['rid']}"
            b.add('metric','字段记录',p,text)
            if r['problem'] and not r['closed']:
                b.add('metric','待核对',p,text)
                b.add('quality',field['group'],p,text)
            if r['state']!='有值':continue
            seen.add(field['group'])
            if r['code']=='site':
                value=r['value']
                positions=[v for v in SITES if value in (v,'食管'+v,'食管胸'+v,'胸'+v)]
                b.add('site',positions[0] if positions else '其他部位',p,text)
            if r['code']=='ctnm':b.add('stage',r['value'],p,text)
        for group in sorted(seen):
            b.add('fields',group,p,group+' · 至少一条有值记录')
    # Project totals follow the owner scope, independent of the clinical filters.
    for row in c.execute("""SELECT p.id, (SELECT name FROM research_plans WHERE project=p.id ORDER BY version DESC LIMIT 1) title
           FROM research_projects p WHERE org=? AND owner=?""",(s['org'],s['actor'])):
        ref=dict(id=None,code=f"项目 #{row['id']}")
        b.add('projects','科研项目',ref,row['title'])
        for table,label in [('cohort_versions','冻结队列版本'),('datasets','数据集版本')]:
            for v in c.execute(f'SELECT name,version FROM {table} WHERE project=?',(row['id'],)):
                b.add('projects',label,ref,f"{v['name']} · V{v['version']}")
    return dict(version=version,total=len(people),metrics=[dict(title=t,value=b.counts['metric'][t],unit=u)
        for t,u in [('有字段患者','人'),('有病理文书','人'),('有随访文书','人'),('字段记录','条'),('待核对','条')]],
        sexCount=sum(b.counts['age'].values()),pyramid=dict(labels=AGES,
          **{k:dict(name=v,values=[b.counts['age'][v+' · '+a] for a in AGES]) for k,v in [('left','男'),('right','女')]}),
        sites=[dict(name=k,value=b.counts['site'][k]) for k in SITES],other=b.counts['site']['其他部位'],
        stages=b.values('stage'),quality=b.values('quality'),
        groups=[dict(name=g,value=b.counts['fields'][g],total=len(people)) for g in dict.fromkeys(d['group'] for d in fields.values())],
        flow=dict(links=[dict(source=l,target=r,value=v) for (l,r),v in links.items()]),
        projects=[dict(name=k,value=b.counts['projects'][k]) for k in ['科研项目','冻结队列版本','数据集版本']])


def install(app,core):
    @app.get('/api/v1/overview')
    def get(board:Literal['clinical','research']='clinical',months:Literal['0','6','12','24']='0',
            sex:Literal['','男','女','未知']='',page:int=Query(1,ge=1),group:str=Query('',max_length=24),
            key:str=Query('',max_length=256),offset:int=Query(1,ge=1),s=Depends(core.access)):
        if s['actor'] not in ('chen','lin') or s['org']=='IDC':
            raise HTTPException(403,'无临床总览权限')
        b=Buckets(group,key,offset)
        now=datetime.now(CST)
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            people=core.providers['patient.roster.v1'](c,s)
            events={p['id']:core.providers['governance.events.v1'](c,s,p['id']) for p in people}
            if board=='clinical':
                data=clinical(core,c,s,people,events,b,int(months),page)
            else:
                data=research(core,c,s,events,b,sex,now.date())
            if group:
                if not group.isalpha() or not group.isascii():raise HTTPException(400,'无效的统计维度')
                data=dict(rows=b.detail,total=b.counts[group][key])
            core.audit(c,s,'overview.drill' if group else 'overview.view',board+'/'+group)
            return dict(**data,updated=now.strftime('%H:%M:%S'))


