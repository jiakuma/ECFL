import json
from fastapi import Depends,HTTPException,Response
from pydantic import BaseModel,Field
from .dictionary import initial,extract
from .events import timepoints,fingerprint,date_value

class Change(BaseModel):
    version:int
    code:str
    label:str=Field(min_length=1,max_length=40)
    required:bool
    enabled:bool
    reason:str=Field(min_length=1,max_length=240)

class Decision(BaseModel):
    version:int
    pid:int
    rid:int
    revision:int
    code:str
    index:int
    previous:int
    note:str=Field(min_length=1,max_length=240)
    close:bool

def schema(c):
    c.execute("""CREATE TABLE registry_dictionary(org TEXT,version INTEGER,spec TEXT,reason TEXT,actor TEXT,
                 changed TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(org,version))""")
    c.execute("""CREATE TABLE registry_actions(id INTEGER PRIMARY KEY,org TEXT,version INTEGER,pid INTEGER,
                 rid INTEGER,revision INTEGER,code TEXT,position INTEGER,note TEXT,actor TEXT,closed INTEGER,
                 created TEXT DEFAULT CURRENT_TIMESTAMP)""")

class LinkDecision(BaseModel):
    pid:int
    revision:str
    previous:int
    note:str=Field(min_length=1,max_length=240)
    close:bool

def links_schema(c):
    c.execute("""CREATE TABLE registry_links(id INTEGER PRIMARY KEY,org TEXT,pid INTEGER,revision TEXT,
               note TEXT,actor TEXT,closed INTEGER,created TEXT DEFAULT CURRENT_TIMESTAMP)""")
    c.execute("CREATE INDEX registry_links_scope ON registry_links(org,pid,revision)")

def install(app,core):
    from . import identity,catalog,course_links
    core.migrate('registry',[schema,links_schema,identity.schema])
    core.providers['registry.resolve.v1']=identity.resolve
    def service(name):
        if name not in core.providers:raise HTTPException(503,'请安装患者、资料及治理模块')
        return core.providers[name]

    def dictionary(c,org,version=0):
        c.execute("INSERT OR IGNORE INTO registry_dictionary(org,version,spec,reason,actor,changed) VALUES(?,1,?,'食管癌初始字段表','系统','')",
                  (org,json.dumps(initial(),ensure_ascii=False)))
        history=[dict(x) for x in c.execute('SELECT version,reason,actor,changed,created FROM registry_dictionary WHERE org=? ORDER BY version DESC',(org,))]
        v=version or history[0]['version']
        row=c.execute('SELECT spec FROM registry_dictionary WHERE org=? AND version=?',(org,v)).fetchone()
        if not row:raise HTTPException(404,'字典版本不存在')
        return v,json.loads(row[0]),history

    def build_events(c,s,pid,sources):
        decoder=core.providers.get('imaging.readable.v1')
        events=timepoints(s['org'],pid,sources,lambda r:bool(decoder and decoder(c,s,pid,r)))
        logs={}
        for a in c.execute("SELECT * FROM registry_links WHERE org=? AND pid=? ORDER BY id DESC",(s['org'],pid)):
            logs.setdefault(a['revision'],[]).append(dict(a))
        for e in events:e['logs']=logs.get(e['revision'],[])
        return events

    def project(c,s,v,spec,pid=None,full=False,cutoff=''):
        people=service('patient.roster.v1')(c,s)
        rules={}
        for d in spec:
            if d['enabled']:rules.setdefault(d['kind'],[]).append(d)
        text={k for k,ds in rules.items() if any(d['key']=='正文' or d['code']=='scope' for d in ds)}
        actions={}
        for a in c.execute('SELECT * FROM registry_actions WHERE org=? AND version=? ORDER BY id DESC',(s['org'],v)):
            key=(a['pid'],a['rid'],a['revision'],a['code'],a['position'])
            actions.setdefault(key,[]).append(dict(a))
        for person in people:
            if pid is not None and pid!=person['id']:continue
            rows=[]
            sources=service('governance.events.v1')(c,s,person['id'],text_kinds=text|({'病理','补充报告','病历'} if full else set()),include_digest=full)
            if cutoff:
                sources=[r for r in sources if date_value(r['available']) and date_value(r['available'])<=date_value(cutoff)]
            if full:
                course_links.apply(s,person,sources)
                events=build_events(c,s,person['id'],sources)
                person=dict(person,events=events,inventory=catalog.assets(sources,events))
            for r in sources:
                if r['media']:continue
                for d in rules.get(r['kind'],[]):
                    for cell in extract(d,r):
                        key=(person['id'],r['id'],r['version'],d['code'],cell['index'])
                        logs=actions.get(key,[])
                        rows.append(dict(pid=person['id'],code=d['code'],rid=r['id'],revision=r['version'],
                                         title=r['title'],event=r['event'],date=r['when'] or r['day'] or '',
                                         stage=r['stage'],logs=logs,closed=bool(logs and logs[0]['closed']),**cell))
            yield dict(**person,rows=sorted(rows,key=lambda a:a['date'],reverse=True))

    def snapshot(c,s,version=0):
        v,spec,_=dictionary(c,s['org'],version)
        return v,spec,list(project(c,s,v,spec))
    core.providers['registry.snapshot.v1']=snapshot
    core.providers['registry.spec.v1']=lambda c,s:dictionary(c,s['org'])[:2]

    def full_snapshot(c,s,version=0,internal=False,cutoff=''):
        v,spec,history=dictionary(c,s['org'],version)
        people=list(project(c,s,v,spec,full=True,cutoff=cutoff))
        cat,inventory=catalog.assemble(c,s,people,v,cutoff)
        revision=fingerprint([s['org'],v,spec,people,cat['revision']])
        return dict(version=v,spec=spec,history=history,people=people,org=s['org'],revision=revision,catalog=cat,**({'inventory':inventory} if internal else {}))

    catalog.attach(app,core,full_snapshot)

    core.providers['registry.snapshot.v2']=full_snapshot

    @app.post('/api/v1/registry/links')
    def review_link(body:LinkDecision,s=Depends(core.access)):
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if not body.note.strip():raise HTTPException(422,'请填写核对依据')
            sources=service('governance.events.v1')(c,s,body.pid,include_digest=True)
            event=next((e for e in build_events(c,s,body.pid,sources) if e['revision']==body.revision and e['issues']),None)
            if not event:raise HTTPException(409,'检查来源已变化，请刷新')
            last=event['logs'][0] if event['logs'] else {'id':0,'closed':0}
            if last['id']!=body.previous or body.close==bool(last['closed']):
                raise HTTPException(409,'核对状态已变化，请刷新')
            c.execute('INSERT INTO registry_links(org,pid,revision,note,actor,closed) VALUES(?,?,?,?,?,?)',
                      (s['org'],body.pid,body.revision,body.note.strip(),s['actor'],body.close))
            core.audit(c,s,'registry.link.close' if body.close else 'registry.link.reopen',body.revision)
            return {'ok':True}

    @app.get('/api/v1/registry')
    def view(version:int=0,cutoff:str='',s=Depends(core.access)):
        if cutoff and not date_value(cutoff):raise HTTPException(422,'截止时间无效')
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            data=full_snapshot(c,s,version,cutoff=cutoff)
            if cutoff:
                core.audit(c,s,'registry.cutoff',cutoff)
                return {'rows':data['catalog']['rows'],'revision':data['catalog']['revision'],'rule':data['catalog']['rule']}
            core.audit(c,s,'registry.view',data['version'])
            return data

    @app.post('/api/v1/registry/dictionary')
    def release(body:Change,s=Depends(core.access)):
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            v,spec,_=dictionary(c,s['org'])
            if v!=body.version:raise HTTPException(409,'字典已更新，请刷新')
            d=next((x for x in spec if x['code']==body.code),None)
            if not d or not body.reason.strip() or not body.label.strip():raise HTTPException(422,'请核对字段和发布依据')
            if any(x!=d and x['label']==body.label.strip() and x['group']==d['group'] for x in spec):
                raise HTTPException(422,'同组字段名称重复')
            edits=dict(label=body.label.strip(),required=body.required,enabled=body.enabled)
            def summary(x):
                return x['label']+' · '+('停用' if not x['enabled'] else '必填' if x['required'] else '选填')
            diff=summary(d)+' → '+summary(edits)
            if all(d[k]==val for k,val in edits.items()):raise HTTPException(422,'字段没有变化')
            d.update(edits)
            c.execute('INSERT INTO registry_dictionary(org,version,spec,reason,actor,changed) VALUES(?,?,?,?,?,?)',
                      (s['org'],v+1,json.dumps(spec,ensure_ascii=False),body.reason.strip(),s['actor'],body.code+' · '+diff))
            core.audit(c,s,'registry.release',str(v+1)+'/'+body.code)
            return dict(version=v+1)

    @app.post('/api/v1/registry/quality')
    def decide(body:Decision,s=Depends(core.access)):
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            v,spec,_=dictionary(c,s['org'])
            if v!=body.version:raise HTTPException(409,'请切换到最新字典')
            person=next(project(c,s,v,spec,body.pid),None)
            if not person:raise HTTPException(404,'无此患者')
            row=next((r for r in person['rows'] if r['rid']==body.rid and r['revision']==body.revision and
                      r['code']==body.code and r['index']==body.index and r['problem']),None)
            if not row or (row['logs'][0]['id'] if row['logs'] else 0)!=body.previous or body.close==row['closed']:
                raise HTTPException(409,'来源或处置状态已变化，请刷新')
            if not body.note.strip():raise HTTPException(422,'请填写核对依据')
            c.execute('INSERT INTO registry_actions(org,version,pid,rid,revision,code,position,note,actor,closed) VALUES(?,?,?,?,?,?,?,?,?,?)',
                      (s['org'],v,body.pid,body.rid,body.revision,body.code,body.index,body.note.strip(),s['actor'],body.close))
            core.audit(c,s,'registry.close' if body.close else 'registry.reopen',str(body.rid)+'/'+body.code)
            return {'ok':True}

    @app.get('/api/v1/registry/original/{pid}/{rid}/{revision}')
    def original(pid:int,rid:int,revision:int,s=Depends(core.access)):
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            _,raw=service('governance.read.v1')(c,s,pid,rid,revision)
            if raw['mime'] not in ('application/pdf','image/png','image/jpeg','text/plain'):raise HTTPException(415,'暂不支持此格式')
            core.audit(c,s,'registry.original',f'{pid}/{rid}/{revision}')
            return Response(raw['original'],media_type=raw['mime'],headers={'X-Content-Type-Options':'nosniff'})
