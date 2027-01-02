from fastapi import APIRouter,Depends,HTTPException,Response
from pydantic import BaseModel,Field
from typing import Literal
from threading import Thread,Lock
from time import time
import json,sqlite3
from .extract import extract
from . import intake, documents, ownership, relations, relation_workspace, relation_automatic, relation_structure

def dump(x):return json.dumps(x,ensure_ascii=False)

def migration(c):
    c.execute("""CREATE TABLE reviews(id INTEGER PRIMARY KEY, org TEXT NOT NULL, material INTEGER NOT NULL,
        state TEXT DEFAULT '排队中', version INTEGER DEFAULT 0, person TEXT, digest TEXT, parsed TEXT,
        fields TEXT, note TEXT DEFAULT '', lease REAL DEFAULT 0, attempts INTEGER DEFAULT 0,
        UNIQUE(org,material))""")
    c.execute("""CREATE TABLE review_history(id INTEGER PRIMARY KEY, review INTEGER, version INTEGER,
        action TEXT, actor TEXT, note TEXT, fields TEXT, person TEXT, digest TEXT,
        created TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(review,version))""")

def provider(core,key):
    if key not in core.providers:raise HTTPException(503,'资料模块未启用')
    return core.providers[key]

def enqueue(core,s,retry=False):
    with core.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        ids=provider(core,'materials.candidates.v1')(c,s)
        c.executemany('INSERT OR IGNORE INTO reviews(org,material) VALUES(?,?)',[(s['org'],k) for k in ids])
        if retry:c.execute("UPDATE reviews SET state='排队中' WHERE state='解析失败' AND org=?",(s['org'],))
        core.audit(c,s,'reviews.enqueue',len(ids))

def cross_check(core,s):
    from .consistency import specimen_flags
    with core.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        rows=c.execute("""SELECT id,org,json_extract(person,'$.id'),json_extract(parsed,'$.text')
                         FROM reviews WHERE org=? AND json_extract(person,'$.id') IS NOT NULL AND parsed IS NOT NULL AND instr(parsed,'标本号')>0""",(s['org'],))
        for key,flag in specimen_flags(rows).items():
            c.execute("""UPDATE reviews SET parsed=json_insert(parsed,'$.flags[#]',?),version=version+1
                         WHERE id=? AND state='待复核' AND instr(json_extract(parsed,'$.flags'),?)=0""",
                         (flag,key,flag))

def drain(core,s):
    actors=set()
    processed=set()
    while True:
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute("""SELECT * FROM reviews WHERE org=? AND (state='排队中' OR
                (state='解析中' AND lease<?)) ORDER BY id LIMIT 1""",(s['org'],time())).fetchone()
            if not row:break
            rid=row['id']
            attempt=row['attempts']+1
            c.execute("UPDATE reviews SET state='解析中',lease=?,attempts=? WHERE id=?",(time()+300,attempt,rid))
        try:
            with core.connect() as c:
                raw=provider(core,'materials.source.v1')(c,dict(s,intake=True),row['material'])
            rev,raw["document"]=documents.fetch(core,raw)
            actors.add(raw["actor"])
            processed.add(row['material'])
            intake.classify(raw,row['category'])
            result=extract(raw)
            intake.inspect(raw,result,row['category'])
            state='待复核' if raw['person'] else '待关联'
            with core.connect() as c:
                c.execute("""UPDATE reviews SET document_revision=?,parsed=?,fields=?,person=?,digest=?,state=?,note='',version=version+1
                    WHERE id=? AND attempts=? AND state='解析中'""",
                    (rev,dump(result),dump(result['fields']),dump(raw['person']),raw['digest'],state,rid,attempt))
        except Exception as e:
            with core.connect() as c:
                c.execute("UPDATE reviews SET state='解析失败',note=? WHERE id=? AND attempts=?",
                     (e.detail if isinstance(e,HTTPException) else '解析失败 · '+type(e).__name__,rid,attempt))

    for actor in actors:
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            ownership.reconcile(c,core,dict(s,actor=actor))
    cross_check(core,s)
    if processed:
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            handoff=core.providers.get('relations.request.v1')
            if handoff:
                for actor in actors:
                    ids={r[0] for r in c.execute("""SELECT patient_id FROM materials
                        WHERE org=? AND actor=? AND id IN (SELECT value FROM json_each(?))""",
                        (s['org'],actor,json.dumps(list(processed))))}
                    handoff(c,dict(s,actor=actor),ids)

class Change(BaseModel):
    version:int
    action:Literal['保存','发布','退回','撤回','再审','确认原归属']
    values:list[str]=Field(default_factory=list,max_length=5000)
    note:str=Field(default='',max_length=500)

def install(app,core):
    core.migrate('governance',[migration,intake.migrate,documents.migrate,ownership.migrate,relations.migrate,relation_workspace.migrate,relation_automatic.migrate,relation_structure.migrate])
    relations.attach(app,core)
    relation_automatic.install(core)
    router=APIRouter(prefix='/api/v1/reviews',tags=['治理'])
    lock=Lock()
    def reviewer(s=Depends(core.access)):
        if not s['review']:raise HTTPException(403,'需要审核权限')
        return s
    def status(c,s,key):
        row=c.execute("SELECT coalesce(nullif(disposition,''),state) FROM reviews WHERE org=? AND material=?",(s['org'],key)).fetchone()
        return row[0] if row else '待解析'
    core.providers['governance.status.v1']=status

    def get(c,s,rid):
        r=c.execute('SELECT * FROM reviews WHERE org=? AND id=?',(s['org'],rid)).fetchone()
        if not r or r['disposition'] or not r['parsed']:raise HTTPException(404,'暂无复核记录')
        raw=provider(core,'materials.source.v1')(c,s,r['material'])
        if raw['digest']!=r['digest'] or raw['person']['id']!=json.loads(r['person'])['id']:
            raise HTTPException(409,'来源发生变化')
        return r,raw

    from . import workbench
    workbench.attach(app,core)
    from .published import attach
    attach(app,core,get)

    def start(s):
        def worker():
            with lock:drain(core,s)
        Thread(target=worker,daemon=True).start()

    def resume():
        if not {'materials.source.v1','patient.identity.v1'}<=core.providers.keys():return
        # One local worker process. A restart releases all of its abandoned leases.
        with core.connect() as c:
            c.execute("UPDATE reviews SET state='排队中',lease=0 WHERE state='解析中'")
            orgs=[r[0] for r in c.execute("SELECT DISTINCT org FROM reviews WHERE state='排队中'")]
        for org in orgs:start(dict(org=org,actor='review',review=True))
    core.startup.append(resume)

    intake.attach(router,core,start)
    ownership.attach(router,core)

    @router.post('/sync')
    def sync(s=Depends(reviewer)):
        enqueue(core,s,True)
        start(s)
        return {'ok':True}

    @router.get('')
    def listing(s=Depends(reviewer)):
        provider(core,'materials.source.v1')
        if 'patient.identity.v1' not in core.providers:raise HTTPException(503,'患者模块未启用')
        with core.connect() as c:
            rows=c.execute("""SELECT id,material,state,version,person,note,json_extract(parsed,'$.flags') flags,
                 json_extract(parsed,'$.method') method,json_array_length(fields) n,
                 CASE WHEN json_extract(parsed,'$.fields[0].key')='报告类型' THEN json_extract(parsed,'$.fields[0].value') ELSE '其他资料' END kind FROM reviews WHERE org=? AND disposition='' AND state!='待关联'
                 AND instr(coalesce(json_extract(parsed,'$.flags'),''),'分类待确认')=0 ORDER BY id""",(s['org'],))
            data=[dict(**dict(r),patient=json.loads(r['person'] or '{}'),issues=json.loads(r['flags'] or '[]')) for r in rows]
            core.audit(c,s,'reviews.list')
            return data

    @router.get('/{rid}')
    def detail(rid:int,s=Depends(reviewer)):
        with core.connect() as c:
            r,raw=get(c,s,rid)
            history=[dict(h) for h in c.execute('SELECT version,action,actor,note,created,fields FROM review_history WHERE review=? ORDER BY version DESC',(rid,))]
            core.audit(c,s,'reviews.read',rid)
            return dict(id=rid,state=r['state'],version=r['version'],parsed=json.loads(r['parsed']),
              person=raw['person'],filename=raw['filename'],mime=raw['mime'],digest=r['digest'],
              fields=json.loads(r['fields']),note=r['note'],history=history,
              evidence={k:v for k,v in raw['meta'].items() if k in ('path','index','row','index_digest','labs','mirror_file')})

    @router.get('/{rid}/original')
    def content(rid:int,s=Depends(reviewer)):
        with core.connect() as c:
            _,raw=get(c,s,rid)
            core.audit(c,s,'reviews.original',rid)
            return Response(raw['original'],media_type=raw['mime'],headers={'X-Content-Type-Options':'nosniff'})

    @router.post('/{rid}')
    def update(rid:int,body:Change,s=Depends(reviewer)):
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            r,raw=get(c,s,rid)
            if r['version']!=body.version:raise HTTPException(409,'版本已更新，草稿已保留')
            action=body.action
            allowed={'待复核':['保存','发布','退回','确认原归属'],'已发布':['撤回'],'已撤回':['再审'],'已退回':['再审']}
            if action not in allowed.get(r['state'],[]):raise HTTPException(409,'当前状态不允许此操作')
            draft=json.loads(r['fields'])
            parsed=json.loads(r['parsed'])
            if '分类待确认' in parsed['flags']:raise HTTPException(409,'请先确认分类')
            if action=='确认原归属':
                ownership.verify(c,r['material'],parsed,raw['person'])
                if '归属隔离' not in parsed['flags'] or not body.note.strip():
                    raise HTTPException(422,'请核对归属并填写依据')
                old=json.loads(r['person'])
                if any(raw['person'][k]!=old[k] for k in ('id','name','code')) or set(parsed['flags']) & {'姓名与患者不符','登记号冲突','编号变更'}:
                    raise HTTPException(409,'患者信息冲突，不能解除隔离')
                provider(core,'materials.release.v1')(c,s,r['material'])
                parsed['flags'].remove('归属隔离')
                c.execute('UPDATE reviews SET parsed=? WHERE id=?',(dump(parsed),rid))
            if action in ('保存','发布'):
                if len(body.values)!=len(draft):raise HTTPException(422,'字段数量不匹配')
                for field,v in zip(draft,body.values):
                    if len(v)>2000:raise HTTPException(422,'字段过长')
                    field['value']=v.strip()
            if action=='发布':
                ownership.verify(c,r['material'],parsed,raw['person'])
                from datetime import date
                for f in draft:
                    if f['key']=='报告日期':
                        try:date.fromisoformat(f['value'])
                        except ValueError:raise HTTPException(422,'报告日期需为有效日期')
                old=json.loads(r['person'])
                if any(raw['person'][k]!=old[k] for k in ('id','name','code')):raise HTTPException(409,'患者身份已变更，暂停发布')
                if not draft or any(not f['value'] for f in draft):raise HTTPException(409,'存在空字段')
                if set(parsed['flags']) & {'姓名与患者不符','登记号冲突','编号变更','归属隔离'}:raise HTTPException(409,'归属冲突，禁止发布')
            if (action in ('退回','撤回','再审') or (action=='发布' and parsed['flags']) or draft!=json.loads(r['fields'])) and not body.note.strip():
                raise HTTPException(422,'请填写复核依据')
            state={'保存':'待复核','退回':'已退回','发布':'已发布','撤回':'已撤回','再审':'待复核','确认原归属':'待复核'}[action]
            v=body.version+1
            c.execute('UPDATE reviews SET fields=?,state=?,version=?,note=? WHERE id=?',(dump(draft),state,v,body.note,rid))
            c.execute('INSERT INTO review_history(review,version,action,actor,note,fields,person,digest) VALUES(?,?,?,?,?,?,?,?)',
                      (rid,v,action,s['actor'],body.note,dump(draft),r['person'],r['digest']))
            core.audit(c,s,'reviews.'+action,f'{rid}:{v}')
            from .relation_automatic import request_material
            request_material(c,r['material'])
            return dict(version=v,state=state)
    app.include_router(router)

    @app.get('/api/v1/publications/{patient_id}')
    def published(patient_id:int,s=Depends(core.access)):
        lookup=core.providers.get('patient.identity.v1')
        if not lookup:raise HTTPException(503,'患者模块未启用')
        with core.connect() as c:
            patient=lookup(c,s,patient_id)
            out=[]
            for r in c.execute("""SELECT * FROM reviews WHERE org=? AND state='已发布'
                     AND json_extract(person,'$.id')=?""",(s['org'],patient_id)):
                if any(json.loads(r['person'])[k]!=patient[k] for k in ('id','name','code')):continue
                _,raw=get(c,s,r['id'])
                out.append(dict(id=r['id'],material=r['material'],version=r['version'],fields=json.loads(r['fields']),
                                filename=raw['filename'],digest=r['digest']))
            core.audit(c,s,'publication.read',patient_id)
            return out
