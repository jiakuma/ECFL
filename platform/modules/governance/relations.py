"""Versioned, patient-scoped relation analysis over immutable parsed documents."""
import json
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, ConfigDict
from . import relation_search as search
from . import relation_structure as structure


def migrate(c):
    c.execute("""CREATE TABLE relation_jobs(
        id INTEGER PRIMARY KEY, org TEXT NOT NULL, actor TEXT NOT NULL, pid INTEGER NOT NULL,
        snapshot TEXT NOT NULL, semantic TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP)""")
    c.execute('CREATE INDEX relation_patient ON relation_jobs(org,actor,pid,id)')
    c.execute("""CREATE TABLE relation_clues(
        id INTEGER PRIMARY KEY, job INTEGER NOT NULL, material INTEGER NOT NULL,
        revision INTEGER NOT NULL, kind TEXT, identifiers TEXT, dates TEXT, passages TEXT,
        UNIQUE(job,material))""")
    c.execute("""CREATE TABLE relation_objects(
        id INTEGER PRIMARY KEY, job INTEGER NOT NULL, material INTEGER NOT NULL,
        kind TEXT, label TEXT, line INTEGER, text TEXT)""")
    c.execute('CREATE INDEX relation_nodes ON relation_objects(job,material)')
    c.execute("""CREATE TABLE relation_candidates(
        id INTEGER PRIMARY KEY, job INTEGER NOT NULL, src INTEGER NOT NULL, dst INTEGER NOT NULL,
        kind TEXT, evidence TEXT, conflicts TEXT, score INTEGER, version INTEGER DEFAULT 1,
        decision TEXT DEFAULT '待核对', inherited INTEGER, UNIQUE(job,src,dst,kind))""")
    c.execute('CREATE INDEX relation_rank ON relation_candidates(job,score DESC,id)')
    c.execute("""CREATE TABLE relation_edges(
        id INTEGER PRIMARY KEY, candidate INTEGER NOT NULL, method TEXT,
        created TEXT DEFAULT CURRENT_TIMESTAMP, ended TEXT)""")
    c.execute('CREATE UNIQUE INDEX relation_active ON relation_edges(candidate) WHERE ended IS NULL')
    c.execute("""CREATE TABLE relation_reviews(
        id INTEGER PRIMARY KEY, candidate INTEGER NOT NULL, version INTEGER NOT NULL, actor TEXT,
        decision TEXT, note TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(candidate,version))""")


class Analysis(BaseModel):
    model_config=ConfigDict(extra='forbid')
    patient_no:str=Field(min_length=1,max_length=80)
    semantic:bool=True


class Decision(BaseModel):
    model_config=ConfigDict(extra='forbid')
    version:int=Field(ge=1)
    action:Literal['确认','排除','待补充','解除']
    note:str=Field(min_length=1,max_length=500)


def dump(value):
    return json.dumps(value,ensure_ascii=False,default=str)


def sources(c,s,pid,full=False,ready=True):
    fields=""",d.document,m.evidence,m.filename,coalesce(nullif(r.category,''),
        (SELECT json_extract(value,'$.value') FROM json_each(r.parsed,'$.fields')
         WHERE json_extract(value,'$.key')='报告类型' LIMIT 1),'其他') kind""" if full else ''
    return c.execute(f"""SELECT m.id,d.revision,m.digest,r.version {fields}
        FROM materials m JOIN reviews r ON r.material=m.id AND r.org=m.org AND r.digest=m.digest
        LEFT JOIN source_documents d ON d.material=m.id AND d.revision=r.document_revision AND d.digest=m.digest
        JOIN patients p ON p.id=m.patient_id AND p.org=m.org
        LEFT JOIN identity_matches x ON x.material=m.id
        WHERE m.org=? AND m.actor=? AND m.patient_id=? AND r.disposition=''
        AND r.state IN ('待复核','已发布') AND json_extract(r.person,'$.id')=p.id
        AND json_extract(r.person,'$.name')=p.name AND json_extract(r.person,'$.code')=p.code
        AND coalesce(x.status,'已关联')='已关联'
        AND (?=0 OR d.material IS NOT NULL)
        AND NOT EXISTS(SELECT 1 FROM material_holds WHERE material=m.id)
        AND NOT EXISTS(SELECT 1 FROM json_each(r.parsed,'$.flags')
           WHERE value IN ('身份冲突','归属隔离','编号变更','登记号冲突','姓名与患者不符','分类待确认'))
        ORDER BY m.id""",(s['org'],s['actor'],pid,int(ready))).fetchall()


def prepare_sources(core,s,pid):
    from . import documents
    with core.connect() as c:
        missing=[dict(row) for row in sources(c,s,pid,ready=False) if row['revision'] is None]
    for row in missing:
        with core.connect() as c:
            raw=core.providers['materials.source.v1'](c,s,row['id'])
        try:
            revision,_=documents.fetch(core,raw)
        except Exception as error:
            raise HTTPException(409,'原件尚未形成可用解析结果，请先完成数据解析') from error
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            current=next((r for r in sources(c,s,pid,ready=False) if r['id']==row['id']),None)
            if not current or current['digest']!=row['digest'] or current['version']!=row['version']:
                raise HTTPException(409,'生成解析结果期间资料已变化，请重新获取')
            c.execute("""UPDATE reviews SET document_revision=?,version=version+1
                WHERE material=? AND org=? AND version=?""",
                (revision,row['id'],s['org'],row['version']))
            core.audit(c,s,'relations.prepare',row['id'])


def snapshot(rows):
    return dump({r['id']:[r['revision'],r['digest'],r['version']] for r in rows})


def lookup(c,s,number):
    p=c.execute('SELECT id FROM patients WHERE org=? AND patient_no=?',(s['org'],number)).fetchone()
    if not p:raise HTTPException(404,'未找到患者')
    return p[0]


def latest(c,s,pid):
    return c.execute("""SELECT * FROM relation_jobs WHERE org=? AND actor=? AND pid=?
        ORDER BY id DESC LIMIT 1""",(s['org'],s['actor'],pid)).fetchone()


def validate(c,s,job):
    row=c.execute('SELECT * FROM relation_jobs WHERE id=? AND org=? AND actor=?',
                  (job,s['org'],s['actor'])).fetchone()
    if not row:raise HTTPException(404,'无此任务')
    if row['model']!=structure.MODEL or latest(c,s,row['pid'])['id']!=job or snapshot(sources(c,s,row['pid']))!=row['snapshot']:
        raise HTTPException(409,'患者资料或任务已更新，请重新获取分析结果')
    return row


def previous(c,job):
    if not job:return {}
    result={}
    for r in c.execute("""
        SELECT a.material a,b.material b,a.kind ak,a.label al,a.line an,
        b.kind bk,b.label bl,b.line bn,k.kind,k.evidence,k.conflicts,k.decision,k.id,k.version
        FROM relation_candidates k JOIN relation_objects a ON a.id=k.src
        JOIN relation_objects b ON b.id=k.dst WHERE k.job=?
        AND (k.version>1 OR json_extract(k.evidence,'$.manual')=1)""",(job['id'],)):
        proof=json.loads(r['evidence'])
        if proof.get('manual'):
            proof['locations']=[[r['ak'],r['al'],r['an']],[r['bk'],r['bl'],r['bn']]]
        result[(r['a'],r['b'],r['kind'],dump(proof),r['conflicts'])]=r
    return result


def unchanged(before,after,materials):
    # Review publication changes do not alter the immutable parsed source.
    return all(str(mid) in before and str(mid) in after and
               before[str(mid)][:2]==after[str(mid)][:2] for mid in materials)


def manual_items(c,old,files,before,after):
    if not old:return []
    objects={}
    for f in files:
        for source in f['objects']:
            objects[(f['mid'],source['kind'],source['label'],source['line'],source['text'])]=source.get('canonical',source)
    prior={row['id']:dict(row) for row in c.execute(
        'SELECT * FROM relation_objects WHERE job=?',(old['id'],))}
    result=[]
    for row in c.execute("SELECT * FROM relation_candidates WHERE job=? AND json_extract(evidence,'$.manual')=1",(old['id'],)):
        ends=[prior[row[key]] for key in ('src','dst')]
        if not unchanged(before,after,[o['material'] for o in ends]):continue
        matched=[objects.get((o['material'],o['kind'],o['label'],o['line'],o['text'])) for o in ends]
        if all(matched) and matched[0] is not matched[1]:
            result.append((*matched,row['kind'],json.loads(row['evidence']),json.loads(row['conflicts']),row['score'],False))
    return result


def persist(c,s,pid,rows,files,items,model,examinations,members):
    old=latest(c,s,pid)
    snap=snapshot(rows)
    if old and old['model']==structure.MODEL and old['snapshot']==snap and old['semantic']==model:return old['id']
    prior=previous(c,old)
    before=json.loads(old['snapshot']) if old else {}
    after=json.loads(snap)
    items=list({(id(x),id(y),kind):(x,y,kind,proof,issues,rank,auto)
        for x,y,kind,proof,issues,rank,auto in [*items,*manual_items(c,old,files,before,after)]}.values())
    job=c.execute("""INSERT INTO relation_jobs(org,actor,pid,snapshot,semantic,model)
        VALUES(?,?,?,?,?,?)""",(s['org'],s['actor'],pid,snap,model,structure.MODEL)).lastrowid
    structure.persist(c,job,examinations,members)
    stored=set()
    for row,f in zip(rows,files):
        c.execute("""INSERT INTO relation_clues(job,material,revision,kind,identifiers,dates,passages)
            VALUES(?,?,?,?,?,?,?)""",(job,f['mid'],row['revision'],f['kind'],
            dump(dict(scope=f['scope'],values=f['ids'])),dump(f['days']),dump(f['passages'][:12])))
        for obj in f['objects']:
            obj=obj.get('canonical',obj)
            if id(obj) in stored:continue
            stored.add(id(obj))
            obj['material']=f['mid']
            obj['id']=c.execute("""INSERT INTO relation_objects(job,material,kind,label,line,text,sources)
                VALUES(?,?,?,?,?,?,?)""",(job,obj['material'],obj['kind'],obj['label'],obj['line'],obj['text'],dump(obj['sources']))).lastrowid
    for x,y,kind,proof,issues,rank,auto in items:
        proof=dict(proof,locations=[[o['kind'],o['label'],o['line']] for o in (x,y)])
        key=(x['material'],y['material'],kind,dump(proof),dump(issues))
        last=prior.get(key)
        used=[*key[:2],*(v['material'] for v in proof.get('via',[]))]
        keep=last and unchanged(before,after,used)
        decision=last['decision'] if keep else '确认' if auto else '待核对'
        cid=c.execute("""INSERT INTO relation_candidates(job,src,dst,kind,evidence,conflicts,score,decision)
            VALUES(?,?,?,?,?,?,?,?)""",(job,x['id'],y['id'],kind,key[3],key[4],rank,decision)).lastrowid
        if keep:
            c.execute('UPDATE relation_candidates SET version=?,inherited=? WHERE id=?',
                      (last['version'],last['id'],cid))
        if decision=='确认':
            c.execute('INSERT INTO relation_edges(candidate,method) VALUES(?,?)',(cid,'人工' if keep else '自动'))
    if old:
        c.execute("""UPDATE relation_edges SET ended=CURRENT_TIMESTAMP WHERE ended IS NULL
            AND candidate IN (SELECT id FROM relation_candidates WHERE job=?)""",(old['id'],))
    return job


def analyze_patient(core,s,pid,semantic=True,allow_empty=False):
    prepare_sources(core,s,pid)
    with core.connect() as c:
        rows=sources(c,s,pid,True)
    if not rows and not allow_empty:
        raise HTTPException(409,'暂无可关联的已归属资料')
    files=[search.inspect(r) for r in rows]
    examinations,members,assigned=structure.build(files,s['org'])
    for file in files:file['examination']=assigned.get(file['mid'])
    items,model=search.analyze(files,semantic) if files else ([], '未启用')
    items=structure.normalize(items,assigned)
    with core.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        if snapshot(rows)!=snapshot(sources(c,s,pid)):
            raise HTTPException(409,'分析期间资料已变化')
        job=persist(c,s,pid,rows,files,items,model,examinations,members)
        core.audit(c,s,'relations.analyze',job)
        return counts(c,latest(c,s,pid))

def counts(c,job):
    return dict(job_id=job['id'],semantic=job['semantic'],created=job['created'],
        files=len(json.loads(job['snapshot'])),counts=dict(c.execute(
        'SELECT decision,count(*) FROM relation_candidates WHERE job=? GROUP BY decision',(job['id'],))))


def describe(row):
    data=dict(row)
    for k in ('evidence','conflicts'):data[k]=json.loads(data[k])
    return data


def candidate(c,s,cid):
    r=c.execute('SELECT * FROM relation_candidates WHERE id=?',(cid,)).fetchone()
    if not r:raise HTTPException(404,'无此候选')
    validate(c,s,r['job'])
    return r


NODES="""SELECT o.*,l.revision,l.kind file_kind,m.file_no,m.filename FROM relation_objects o
    JOIN relation_clues l ON l.job=o.job AND l.material=o.material JOIN materials m ON m.id=o.material"""


def attach(app,core):
    router=APIRouter(prefix='/api/v1/relations',tags=['关联治理'])
    def require_modules(s=Depends(core.access)):
        if not {'patient.identity.v1','materials.source.v1'}<=core.providers.keys():
            raise HTTPException(503,'患者或资料模块未启用')
        return s
    access=Depends(require_modules)

    @router.post('/jobs')
    def run(body:Analysis,s=access):
        with core.connect() as c:
            pid=lookup(c,s,body.patient_no)
        return analyze_patient(core,s,pid,body.semantic)

    @router.get('/jobs/{job_id}')
    def status(job_id:int,s=access):
        with core.connect() as c:
            core.audit(c,s,'relations.status',job_id)
            return counts(c,validate(c,s,job_id))

    @router.get('/jobs/{job_id}/candidates')
    def listing(job_id:int,material:int|None=None,kind:str='',offset:int=Query(0,ge=0),
                limit:int=Query(50,ge=1,le=100),s=access):
        with core.connect() as c:
            core.audit(c,s,'relations.list',job_id)
            validate(c,s,job_id)
            rows=c.execute("""SELECT k.*,a.material source_material,b.material target_material
                FROM relation_candidates k JOIN relation_objects a ON a.id=k.src JOIN relation_objects b ON b.id=k.dst
                WHERE k.job=? AND (? IS NULL OR ? IN (a.material,b.material)) AND (?='' OR k.kind=?)
                ORDER BY k.score DESC,k.id LIMIT ? OFFSET ?""",
                (job_id,material,material,kind,kind,limit+1,offset)).fetchall()
            return dict(items=[describe(r) for r in rows[:limit]],more=len(rows)>limit)

    @router.get('/candidates/{candidate_id}')
    def detail(candidate_id:int,s=access):
        with core.connect() as c:
            core.audit(c,s,'relations.detail',candidate_id)
            row=candidate(c,s,candidate_id)
            data=describe(row)
            data['objects']=[dict(r) for r in c.execute(NODES+' WHERE o.id IN (?,?)',(row['src'],row['dst']))]
            data['history']=[dict(r) for r in c.execute(
                """WITH RECURSIVE chain(id) AS (SELECT ? UNION ALL
                    SELECT k.inherited FROM relation_candidates k JOIN chain ON k.id=chain.id
                    WHERE k.inherited IS NOT NULL)
                    SELECT * FROM relation_reviews WHERE candidate IN chain ORDER BY version DESC""",(candidate_id,))]
            return data

    @router.post('/candidates/{candidate_id}/review')
    def review(candidate_id:int,body:Decision,s=access):
        if not body.note.strip():raise HTTPException(422,'请填写核对依据')
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            row=candidate(c,s,candidate_id)
            if row['version']!=body.version:raise HTTPException(409,'核对版本已更新')
            if (row['decision']=='确认')!=(body.action=='解除') or row['decision']==body.action:
                raise HTTPException(409,'当前关系无法执行此操作')
            rid=c.execute("""INSERT INTO relation_reviews(candidate,version,actor,decision,note)
                VALUES(?,?,?,?,?)""",(candidate_id,body.version,s['actor'],body.action,body.note.strip())).lastrowid
            c.execute('UPDATE relation_candidates SET decision=?,version=version+1 WHERE id=?',(body.action,candidate_id))
            if body.action=='确认':
                c.execute("INSERT INTO relation_edges(candidate,method) VALUES(?,'人工')",(candidate_id,))
            elif body.action=='解除':
                c.execute('UPDATE relation_edges SET ended=CURRENT_TIMESTAMP WHERE candidate=? AND ended IS NULL',(candidate_id,))
            core.audit(c,s,'relations.review',rid)
            from .relation_workspace import touch
            touch(c,row['job'])
            return dict(review_id=rid,decision=body.action,version=body.version+1)

    @router.get('/patients/{patient_no}/graph')
    def graph(patient_no:str,candidates:bool=False,level:Literal['文件','全部']='全部',s=access):
        with core.connect() as c:
            pid=lookup(c,s,patient_no)
            core.audit(c,s,'relations.graph',pid)
            job=latest(c,s,pid)
            if not job:return dict(patient_no=patient_no,job_id=None,nodes=[],edges=[])
            validate(c,s,job['id'])
            nodes=[dict(r) for r in c.execute(NODES+' WHERE o.job=? ORDER BY o.id',(job['id'],))
                   if level=='全部' or r['kind']=='文件']
            visible={n['id'] for n in nodes}
            edges=[dict(r) for r in c.execute("""SELECT k.id candidate_id,k.src,k.dst,k.kind,k.decision,e.method
                FROM relation_candidates k LEFT JOIN relation_edges e ON e.candidate=k.id AND e.ended IS NULL
                WHERE k.job=? AND (e.id IS NOT NULL OR (? AND k.decision IN ('待核对','待补充')))""",
                (job['id'],candidates)) if r['src'] in visible and r['dst'] in visible]
            return dict(patient_no=patient_no,job_id=job['id'],nodes=nodes,edges=edges,**structure.data(c,job['id']))

    from . import relation_workspace
    relation_workspace.attach(router,core)
    app.include_router(router)
