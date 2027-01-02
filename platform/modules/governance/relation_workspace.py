"""Batch-scoped overview and transactional persistence for the relation work area."""
import json
from urllib.parse import quote
from typing import Literal
from fastapi import Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field
from . import relations as rel
from . import relation_structure as structure


def migrate(c):
    c.execute("""CREATE TABLE relation_workspaces(
        job INTEGER PRIMARY KEY REFERENCES relation_jobs(id), revision INTEGER DEFAULT 0,
        layout TEXT DEFAULT '{}', aliases TEXT DEFAULT '{}', handles TEXT DEFAULT '{}')""")
    c.execute("""CREATE TABLE relation_edits(
        id INTEGER PRIMARY KEY, job INTEGER REFERENCES relation_jobs(id), revision INTEGER,
        actor TEXT, note TEXT, changes TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(job,revision))""")


class Link(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str = Field(min_length=1, max_length=100)
    source: int = Field(ge=1)
    target: int = Field(ge=1)
    confirmed: bool
    start: str = Field(default='right', max_length=12)
    end: str = Field(default='left', max_length=12)


class Position(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    x: float = Field(ge=-10000, le=100000)
    y: float = Field(ge=-10000, le=100000)


class Save(BaseModel):
    model_config = ConfigDict(extra='forbid')
    revision: int = Field(ge=0)
    links: list[Link] = Field(max_length=10000)
    layout: dict[str, Position] = Field(default_factory=dict, max_length=10000)
    note: str = Field(default='', max_length=500)
    memberships:list['MemberChange']|None=Field(default=None,max_length=10000)


class MemberChange(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:str=Field(min_length=1,max_length=100)
    examination:int=Field(ge=1)
    material:int=Field(ge=1)
    confirmed:bool


Save.model_rebuild()


def state(c, job):
    row = c.execute('SELECT * FROM relation_workspaces WHERE job=?', (job,)).fetchone()
    return dict(revision=row['revision'], layout=json.loads(row['layout']),
                aliases=json.loads(row['aliases']),handles=json.loads(row['handles'])) if row else dict(revision=0, layout={}, aliases={},handles={})


def touch(c, job):
    c.execute("""INSERT INTO relation_workspaces(job,revision) VALUES(?,1)
        ON CONFLICT(job) DO UPDATE SET revision=revision+1""", (job,))


def nodes(c, job):
    result=[dict(row) for row in c.execute(rel.NODES + ' WHERE o.job=? ORDER BY o.id', (job,))]
    for row in result:row['sources']=json.loads(row['sources'])
    return result


def candidates(c, job):
    return [rel.describe(row) for row in c.execute("""SELECT k.*,e.method
        FROM relation_candidates k LEFT JOIN relation_edges e
        ON e.candidate=k.id AND e.ended IS NULL WHERE k.job=? ORDER BY k.id""", (job,))]


def category(a, b):
    def label(n):
        return {'内镜关键帧':'内镜图片','CT 切片':'CT 影像'}.get(n['file_kind'],
            n['file_kind'] or '文件') if n['kind']=='文件' else n['kind']
    left, right = label(a), label(b)
    if a['kind']=='病灶' and b['kind']=='文件':
        left, right = right, left
    level = 'file' if a['kind']==b['kind']=='文件' else 'content'
    return dict(id=level+':'+left+'|'+right, level=level, **{'from':left,'to':right})


def link_kind(a, b):
    if a['id']==b['id']:
        raise HTTPException(422,'不允许对象与自身关联')
    pair = {a['kind'],b['kind']}
    if a['kind']==b['kind']=='文件':
        if a['material']==b['material']:
            raise HTTPException(422,'不允许同一文件与自身关联')
        return '资料引用'
    if pair=={'文件','病灶'}:
        image = a if a['kind']=='文件' else b
        if image['file_kind'] not in ('内镜关键帧','CT 切片'):
            raise HTTPException(422,'病灶应关联到图片或影像')
        return '病灶图片'
    if pair=={'病灶','标本'}:
        return '病灶标本'
    if pair=={'标本','病理结果'}:
        return '标本结果'
    raise HTTPException(422,'这两类对象暂不支持手动关联')


def apply_decision(c, row, decision, actor, note):
    if row['decision']==decision:
        return
    c.execute("""INSERT INTO relation_reviews(candidate,version,actor,decision,note)
        VALUES(?,?,?,?,?)""", (row['id'],row['version'],actor,decision,note))
    c.execute('UPDATE relation_candidates SET decision=?,version=version+1 WHERE id=?',
              (decision,row['id']))
    c.execute('UPDATE relation_edges SET ended=CURRENT_TIMESTAMP WHERE candidate=? AND ended IS NULL',
              (row['id'],))
    if decision=='确认':
        c.execute("INSERT INTO relation_edges(candidate,method) VALUES(?,'人工')", (row['id'],))


def attach(router, core):
    access = Depends(core.access)

    @router.get('/overview')
    def overview(batch: int | None = Query(None,ge=1), s=access):
        with core.connect() as c:
            if batch and not c.execute('SELECT 1 FROM batches WHERE id=? AND org=? AND actor=?',
                                      (batch,s['org'],s['actor'])).fetchone():
                raise HTTPException(404,'无此批次')
            scope = {r[0] for r in c.execute("""SELECT DISTINCT m.id FROM materials m
                JOIN batch_lines l ON l.material=m.id JOIN batches b ON b.id=l.batch
                WHERE m.org=? AND m.actor=? AND b.org=m.org AND b.actor=m.actor
                AND (? IS NULL OR b.id=?)""", (s['org'],s['actor'],batch,batch))}
            people = c.execute("""SELECT DISTINCT p.id,p.patient_no,p.name FROM patients p
                JOIN materials m ON m.patient_id=p.id AND m.org=p.org
                WHERE p.org=? AND m.actor=? ORDER BY p.patient_no""", (s['org'],s['actor'])).fetchall()
            directory, groups, todos, participating, patients = [], {}, [], set(), set()
            for person in people:
                eligible = rel.sources(c,s,person['id'],ready=False)
                from .relation_automatic import pending
                progress=pending(c,s,person['id'])
                if batch and not any(r['id'] in scope for r in eligible):
                    continue
                job = rel.latest(c,s,person['id'])
                stale = False
                if job:
                    try:
                        rel.validate(c,s,job['id'])
                    except HTTPException as error:
                        if error.status_code!=409:
                            raise
                        stale = True
                count, files, buckets = {'confirmed':0,'pending':0}, set(), set()
                files.update(r['id'] for r in eligible if not batch or r['id'] in scope)
                if files:patients.add(person['id'])
                if job and not stale:
                    objects = {n['id']:n for n in nodes(c,job['id'])}
                    for edge in candidates(c,job['id']):
                        if edge['decision'] not in ('确认','待核对','待补充'):
                            continue
                        a,b = objects[edge['src']],objects[edge['dst']]
                        if batch and not ({a['material'],b['material']} & scope):
                            continue
                        group = category(a,b)
                        bucket = groups.setdefault(group['id'],dict(group,confirmed=0,pending=0))
                        key = 'confirmed' if edge['decision']=='确认' else 'pending'
                        bucket[key] += 1
                        count[key] += 1
                        buckets.add(group['id'])
                        files.update((a['material'],b['material']))
                        patients.add(person['id'])
                        if key=='pending':
                            todos.append(dict(id=edge['id'],job=job['id'],patient_no=person['patient_no'],
                                name=person['name'],bucket=group['id'],source=a['label'],target=b['label'],
                                reason='、'.join(edge['conflicts']) or '请核对关联依据'))
                    exams={row['id']:row for row in structure.data(c,job['id'])['examinations']}
                    seen_members=set()
                    for member in structure.data(c,job['id'])['memberships']:
                        if batch and member['material'] not in scope:continue
                        exam=exams[member['examination']]
                        key='file:检查归属:'+exam['kind']
                        state='confirmed' if member['decision']=='确认' else 'pending'
                        groups.setdefault(key,dict(id=key,level='file',**{'from':exam['kind']+'检查','to':'资料'},confirmed=0,pending=0))[state]+=1
                        count[state]+=1;buckets.add(key)
                        if state=='confirmed' or member['material'] in seen_members:continue
                        seen_members.add(member['material'])
                        todos.append(dict(id=member['client_id'] or 'm:'+str(member['id']),job=job['id'],
                            patient_no=person['patient_no'],name=person['name'],bucket=key,
                            source=exam['kind']+' '+exam['identifier'],target=str(member['material']),
                            reason='检查归属存在多个候选'))
                participating.update(files)
                directory.append(dict(person,eligible=sum(not batch or r['id'] in scope for r in eligible),
                    files=len(files),**count,groups=sorted(buckets),job=job['id'] if job else None,stale=stale,**progress))
            core.audit(c,s,'relations.overview',batch or 'all')
            return dict(data=dict(patients=len(patients),files=len(participating),
                rows=sorted(groups.values(),key=lambda r:(r['level']!='file',-(r['confirmed']+r['pending'])))),
                patients=directory,todos=todos,processing=sum(row['processing'] for row in directory))

    @router.get('/patients/{patient_no}/workspace')
    def workspace(patient_no:str,s=access):
        with core.connect() as c:
            pid=rel.lookup(c,s,patient_no)
            person=dict(c.execute('SELECT name,patient_no FROM patients WHERE id=?',(pid,)).fetchone())
            job=rel.latest(c,s,pid)
            from .relation_automatic import pending
            progress=pending(c,s,pid)
            core.audit(c,s,'relations.workspace',pid)
            if job:
                try:rel.validate(c,s,job['id'])
                except HTTPException as error:
                    if error.status_code!=409:raise
                    job=None
            if not job:
                return dict(person=person,job=None,nodes=[],edges=[],clues=[],examinations=[],memberships=[],series=[],revision=0,layout={},aliases={},handles={},history=[],**progress)
            history=[dict(time=r['created'],note=r['note'],changes=json.loads(r['changes']))
                for r in c.execute('SELECT * FROM relation_edits WHERE job=? ORDER BY revision DESC',(job['id'],))]
            clues=[dict(material=r['material'],kind=r['kind'],identifiers=json.loads(r['identifiers']),
                        dates=json.loads(r['dates']))
                for r in c.execute('SELECT * FROM relation_clues WHERE job=?',(job['id'],))]
            return dict(person=person,job=job['id'],nodes=nodes(c,job['id']),
                        edges=[r for r in candidates(c,job['id']) if r['decision'] in ('确认','待核对','待补充')],
                        clues=clues,history=history,**state(c,job['id']),**structure.data(c,job['id']),**progress)

    @router.get('/jobs/{job_id}/materials/{material}/original')
    def original(job_id:int,material:int,s=access):
        with core.connect() as c:
            job=rel.validate(c,s,job_id)
            if str(material) not in json.loads(job['snapshot']):
                raise HTTPException(404,'原件不属于当前患者任务')
            raw=core.providers['materials.source.v1'](c,s,material)
            core.audit(c,s,'relations.original',material)
        return Response(raw['original'],media_type=raw['mime'],headers={
            'Content-Disposition':"inline; filename*=UTF-8''"+quote(raw['filename']),
            'X-Content-Type-Options':'nosniff'})

    @router.post('/jobs/{job_id}/workspace')
    def save(job_id:int,body:Save,s=access):
        if not s['write']:
            raise HTTPException(403,'需要资料处理权限')
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            rel.validate(c,s,job_id)
            prior=state(c,job_id)
            if prior['revision']!=body.revision:
                raise HTTPException(409,'关联关系已更新，请刷新后重新核对')
            objects={n['id']:n for n in nodes(c,job_id)}
            existing=candidates(c,job_id)
            by_id={prior['aliases'].get(str(r['id']),str(r['id'])):r for r in existing}
            active=[r for r in existing if r['decision'] in ('确认','待核对','待补充')]
            seen, identifiers, plans = set(), set(), []
            for link in body.links:
                if link.source not in objects or link.target not in objects:
                    raise HTTPException(422,'关联对象不属于当前患者任务')
                pair=tuple(sorted((link.source,link.target)))
                if pair in seen or link.id in identifiers:
                    raise HTTPException(422,'不允许重复关联')
                seen.add(pair);identifiers.add(link.id)
                old=by_id.get(link.id)
                same=old and {old['src'],old['dst']}==set(pair)
                a,b=objects[link.source],objects[link.target]
                kind=old['kind'] if same else link_kind(a,b)
                plans.append((link,old,same,kind))
            keep_ids={old['id'] for link,old,same,kind in plans if same}
            changed=any(r['id'] not in keep_ids for r in active) or any(
                not same or (old['decision']=='确认')!=link.confirmed for link,old,same,kind in plans)
            note=body.note.strip()
            if changed and not note:
                raise HTTPException(422,'请填写关联修改依据')
            changes=structure.save_members(c,job_id,body.memberships,note)
            aliases = {}
            for old in active:
                if old['id'] not in keep_ids:
                    decision='解除' if old['decision']=='确认' else '排除'
                    apply_decision(c,old,decision,s['actor'],note)
                    changes.append(decision+' · '+objects[old['src']]['label']+' 与 '+objects[old['dst']]['label'])
            for link,old,same,kind in plans:
                decision='确认' if link.confirmed else '待核对'
                if same:
                    if (old['decision']=='确认')!=link.confirmed or old['decision'] in ('解除','排除'):
                        apply_decision(c,old,decision,s['actor'],note)
                        changes.append(('确认' if link.confirmed else '待核对')+' · '+
                                       objects[link.source]['label']+' 与 '+objects[link.target]['label'])
                    cid=old['id']
                else:
                    found=c.execute("""SELECT * FROM relation_candidates WHERE job=?
                        AND ((src=? AND dst=?) OR (src=? AND dst=?)) AND kind=?""",
                        (job_id,link.source,link.target,link.target,link.source,kind)).fetchone()
                    if found:
                        cid=found['id']
                        apply_decision(c,dict(found),decision,s['actor'],note)
                    else:
                        cid=c.execute("""INSERT INTO relation_candidates(job,src,dst,kind,evidence,conflicts,score,decision)
                            VALUES(?,?,?,?,?,'[]',0,?)""",(job_id,link.source,link.target,kind,
                            rel.dump(dict(manual=True,note=note)),decision)).lastrowid
                        if decision=='确认':
                            c.execute("INSERT INTO relation_edges(candidate,method) VALUES(?,'人工')",(cid,))
                        c.execute("""INSERT INTO relation_reviews(candidate,version,actor,decision,note)
                            VALUES(?,0,?,?,?)""",(cid,s['actor'],decision,note))
                    changes.append('建立关联 · '+objects[link.source]['label']+' 与 '+objects[link.target]['label'])
                aliases[str(cid)]=link.id
            revision=prior['revision']+1
            layout={key:value.model_dump() for key,value in body.layout.items()}
            exam_ids={row[0] for row in c.execute('SELECT id FROM relation_examinations WHERE job=?',(job_id,))}
            if any(not (key=='patient' or key.startswith('exam:') or key.startswith('series:') or
                   key.startswith('e:') and key[2:].isdigit() and int(key[2:]) in exam_ids or
                   key.startswith('o:') and key[2:].isdigit() and int(key[2:]) in objects) for key in layout):
                raise HTTPException(422,'布局对象不属于当前患者')
            handles={link.id:dict(start=link.start,end=link.end) for link in body.links}
            c.execute("""INSERT INTO relation_workspaces(job,revision,layout,aliases,handles) VALUES(?,?,?,?,?)
                ON CONFLICT(job) DO UPDATE SET revision=excluded.revision,layout=excluded.layout,aliases=excluded.aliases,handles=excluded.handles""",
                (job_id,revision,rel.dump(layout),rel.dump(aliases),rel.dump(handles)))
            c.execute("""INSERT INTO relation_edits(job,revision,actor,note,changes) VALUES(?,?,?,?,?)""",
                (job_id,revision,s['actor'],note,rel.dump(changes or ['调整布局'])))
            core.audit(c,s,'relations.save',job_id)
            return dict(revision=revision,aliases=aliases)
