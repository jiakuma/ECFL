"""Batch-scoped intake. The original inventory stays immutable across review cycles."""
import json
import re
from . import ownership
from fastapi import Depends, HTTPException, Response
from pydantic import BaseModel, Field
from typing import Literal

TYPES={'门诊':'门诊病历','内镜':'内镜报告','病理':'病理报告','检验':'检验报告','CT':'CT 报告',
       '内镜关键帧':'内镜图片','CT 切片':'CT 影像','手术':'手术记录','出院':'出院小结',
       '随访':'随访记录','问卷':'早筛评估','治疗记录':'治疗记录',
       '病理申请单':'病理申请单','取材记录':'取材记录','补充报告':'病理补充报告'}
ALIASES={**{v:k for k,v in TYPES.items()},'影像':'CT','CT报告':'CT','图片':'内镜关键帧','断层':'CT 切片'}
TITLES={'门诊':'门诊病历','内镜':r'(胃镜|内镜)(检查)?报告','病理':r'病理(检查|诊断)?报告','检验':r'检验报告',
        'CT':r'CT\s*(检查|诊断)?报告','手术':'手术记录','出院':'出院小结','随访':'随访记录',
        '问卷':'早筛评估','治疗记录':'治疗记录','病理申请单':'病理申请单|病理送检单',
        '取材记录':'取材记录','补充报告':'病理补充报告'}

def migrate(c):
    c.execute("ALTER TABLE reviews ADD COLUMN category TEXT DEFAULT ''")
    c.execute("ALTER TABLE reviews ADD COLUMN disposition TEXT DEFAULT ''")
    c.execute("""CREATE TABLE intake_events(material INTEGER, actor TEXT, action TEXT, note TEXT,
                 created TEXT DEFAULT CURRENT_TIMESTAMP)""")
    c.execute("CREATE INDEX intake_log ON intake_events(material)")

def classify(raw,category):
    meta=raw['meta']
    original=meta.get('kind','')
    if category or original:
        meta['kind']=category or ALIASES.get(original,original)
    elif meta.get('dicom',{}).get('Modality')=='CT':
        meta['kind']='CT 切片'

def inspect(raw,result,category):
    meta=raw['meta']
    kind=meta.get('kind','')
    text=result['text']
    head='\n'.join(text.splitlines()[:12])
    matches=[k for k,p in TITLES.items() if re.search(p,head,re.I)]
    if not kind and len(matches)==1:
        kind=matches[0]
        result['fields'].insert(0,dict(key='报告类型',value=kind,source='文书标题',raw=kind,unit=''))
    if not category and (not kind or (matches and matches!=[kind])):
        result['flags'].append('分类待确认')
    e=result['identity']=ownership.evidence(raw,text)
    if raw['person'] and ownership.conflicts(e,raw['person']):
        result['flags'].append('身份冲突')
    result['flags']=list(dict.fromkeys(result['flags']))

def event(c,core,s,key,action,note):
    c.execute('INSERT INTO intake_events(material,actor,action,note) VALUES(?,?,?,?)',
              (key,s['actor'],action,note))
    core.audit(c,s,'intake.'+action,key)
    from .relation_automatic import request_material
    request_material(c,key)

class Decision(BaseModel):
    action:Literal['确认分类','隔离','排除','恢复','确认归属']
    version:int
    kind:str=''
    note:str=Field(default='',max_length=500)
    patient:int=0
    revision:int=0

def attach(router,core,start):
    access=Depends(core.access)
    def scope(s):
        return (s['org'],s['actor'],int(s['review']))
    def check_batch(c,s,bid):
        if bid and not c.execute('SELECT 1 FROM batches WHERE id=? AND org=? AND (actor=? OR ?)',
                                  (bid,*scope(s))).fetchone():
            raise HTTPException(404,'批次不存在')
    def binding(c,s,key,person):
        r=c.execute("SELECT r.*,m.patient_id FROM reviews r JOIN materials m ON m.id=r.material WHERE r.material=? AND r.org=?",(key,s['org'])).fetchone()
        if not r:
            meta=json.loads(c.execute('SELECT evidence FROM materials WHERE id=? AND org=?',(key,s['org'])).fetchone()[0])
            if meta.get('code') or meta.get('index_name') or meta.get('dicom'):
                raise HTTPException(409,'请先解析资料并核对原件身份')
            return
        if r['state']!='待关联' or r['disposition']:
            raise HTTPException(409,'请先完成解析和分类复核')
        parsed=json.loads(r['parsed'])
        if '分类待确认' in parsed['flags']:raise HTTPException(409,'请先确认分类')
        if c.execute("SELECT 1 FROM review_history WHERE review=?",(r['id'],)).fetchone():
            raise HTTPException(409,'已进入复核流程')
        if c.execute('SELECT paused FROM identity_matches WHERE material=? AND paused=1',(key,)).fetchone():
            raise HTTPException(409,'请先恢复关联')
        ownership.assign(c,core,s,r,person,'确认归属',person['patient_no'])
        ownership.reconcile(c,core,s)
    core.providers['governance.binding.v1']=binding

    @router.get('/intake')
    def batches(s=access):
        with core.connect() as c:
            data=[dict(r) for r in c.execute("""SELECT b.id,b.batch_no,b.name,b.actor,b.created,b.source,b.parent,
                count(l.id) total,sum(l.state='待上传') pending,sum(l.state='异常') errors,sum(l.state='已跳过') skipped
                FROM batches b LEFT JOIN batch_lines l ON l.batch=b.id WHERE b.org=? AND (b.actor=? OR ?)
                GROUP BY b.id ORDER BY b.id DESC""",scope(s))]
            legacy=c.execute("""SELECT count(*) FROM materials WHERE org=? AND (actor=? OR ?)
                AND json_extract(evidence,'$.batch') IS NULL""",scope(s)).fetchone()[0]
            if legacy:
                created=c.execute("""SELECT min(created) FROM materials WHERE org=? AND (actor=? OR ?)
                    AND json_extract(evidence,'$.batch') IS NULL""",scope(s)).fetchone()[0]
                data.append(dict(id=0,name='历史单独导入',source='',created=created,total=legacy,pending=0,errors=0,skipped=0))
            progress={r['batch']:dict(r) for r in c.execute("""SELECT coalesce(json_extract(m.evidence,'$.batch'),0) batch,
                count(m.id) imported,sum(r.state='已发布' AND coalesce(r.disposition,'')=''
                    AND NOT EXISTS(SELECT 1 FROM material_holds WHERE material=m.id)) published,
                sum(r.disposition='已排除') excluded,
                sum(CASE WHEN coalesce(r.state,'待解析')!='已发布' AND coalesce(r.disposition,'')!='已排除'
                    AND (coalesce(r.state,'待解析') IN ('待解析','解析失败','排队中','解析中')
                    OR EXISTS(SELECT 1 FROM json_each(json_extract(r.parsed,'$.flags')) WHERE value='分类待确认')) THEN 1 ELSE 0 END) parsing,
                sum(CASE WHEN coalesce(r.disposition,'')!='已排除'
                    AND ((coalesce(r.state,'待解析')!='已发布' AND m.patient_id IS NULL)
                    OR EXISTS(SELECT 1 FROM material_holds WHERE material=m.id)) THEN 1 ELSE 0 END) identifying
                FROM materials m LEFT JOIN reviews r ON r.material=m.id AND r.org=m.org
                WHERE m.org=? AND (m.actor=? OR ?) GROUP BY coalesce(json_extract(m.evidence,'$.batch'),0)""",scope(s))}
            for b in data:
                p=progress.get(b['id'],{})
                b.update(imported=p.get('imported',0),published=p.get('published',0) or 0,excluded=p.get('excluded',0) or 0)
                b['materials_ready']=bool(b['imported'] and b['published']+b['excluded']==b['imported']
                                         and not b['pending'] and not b['errors'])
                # Publication finishes material review, not the complete governance workflow.
                # No batch-level final governance conclusion is currently persisted by this system.
                b['completed']=False
                b['governance_status']='已完成' if b['completed'] else '未完成'
            core.audit(c,s,'intake.list')
            return dict(batches=data,types=TYPES)

    @router.get('/intake/{bid}')
    def items(bid:int,s=access):
        with core.connect() as c:
            check_batch(c,s,bid)
            rows=c.execute("""SELECT m.id,m.file_no,m.filename,m.size,m.created,m.patient_id,m.evidence,
              EXISTS(SELECT 1 FROM source_documents d WHERE d.material=m.id AND d.digest=m.digest) document_available,p.name,p.code,p.patient_no,p.sex,p.born,
              r.document_revision,x.status match_status,x.reason match_reason,x.candidates,x.supplement,
              r.id review,r.state,r.version,r.category,r.disposition,r.note,EXISTS(SELECT 1 FROM review_history WHERE review=r.id) locked,json_extract(r.parsed,'$.method') method,
              json_extract(r.parsed,'$.identity') identity,json_extract(r.parsed,'$.flags') flags,
              json_array_length(r.fields) fields,h.reason held,
              (SELECT value FROM json_each(r.fields) WHERE json_extract(value,'$.key')='报告类型' LIMIT 1) label
              FROM materials m LEFT JOIN reviews r ON r.material=m.id AND r.org=m.org
              LEFT JOIN identity_matches x ON x.material=m.id
              LEFT JOIN patients p ON p.id=m.patient_id AND p.org=m.org LEFT JOIN material_holds h ON h.material=m.id
              WHERE m.org=? AND (m.actor=? OR ?) AND coalesce(json_extract(m.evidence,'$.batch'),0)=?
              ORDER BY m.id""",(*scope(s),bid))
            out=[]
            for row in rows:
                d=dict(row)
                meta=json.loads(d.pop('evidence'))
                if d['held'] and not s['review']:
                    d.update(patient_no=None,sex=None,born=None,match_status=None,match_reason=None,candidates=None,supplement=None,name='',code='',patient_id=None,identity=None,flags=None,note='',method=None)
                d['candidates']=json.loads(d['candidates'] or '[]')
                d['supplement']=json.loads(d['supplement'] or '{}')
                label=json.loads(d.pop('label') or '{}')
                kind=label.get('value') or d['category'] or meta.get('kind','')
                d['kind']=ALIASES.get(kind,kind)
                d['identity']=json.loads(d['identity'] or '{}')
                d['flags']=json.loads(d['flags'] or '[]')
                d['series']=meta.get('dicom',{}).get('SeriesInstanceUID','')
                d['title']=meta.get('title','')
                d['day']=meta.get('day','')
                d['state']=d['state'] or '待解析'
                out.append(d)
            by_id={x['id']:x for x in out if not x['held'] or s['review']}
            for event_row in c.execute("""SELECT * FROM intake_events WHERE material IN
                    (SELECT value FROM json_each(?)) ORDER BY rowid DESC""",(json.dumps(list(by_id)),)):
                by_id[event_row['material']].setdefault('history',[]).append(dict(event_row))
            issues=[dict(r) for r in c.execute("SELECT path,issue,state FROM batch_lines WHERE batch=? AND state!='已导入'",(bid,))]
            core.audit(c,s,'intake.batch',bid)
            ids={d['patient_id'] for d in out if d['patient_id'] and d['method']
                 and not d['held'] and not d['disposition'] and '分类待确认' not in d['flags']}
            first=c.execute('SELECT created FROM batches WHERE org=? AND id=?',(s['org'],bid)).fetchone()
            new=set()
            existing=set()
            if ids:
                values=json.dumps(sorted(ids))
                for row in c.execute("""SELECT h.target,json_extract(m.evidence,'$.batch') batch
                    FROM identity_history h JOIN materials m ON m.id=h.material
                    WHERE m.org=? AND h.action='自动建档'
                      AND h.target IN (SELECT value FROM json_each(?))""",(s['org'],values)):
                    if row['batch']==bid:new.add(row['target'])
                    elif row['batch'] is not None and row['batch']<bid:existing.add(row['target'])
                if first:
                    existing.update(int(r[0]) for r in c.execute("""SELECT DISTINCT target FROM audit
                        WHERE org=? AND action IN ('patients.create','patients.index') AND at<?
                          AND CAST(target AS INTEGER) IN (SELECT value FROM json_each(?))""",
                        (s['org'],first[0],values)))
            existing-=new
            return dict(items=out,issues=issues,patient_summary=dict(
                new=len(new),existing=len(existing),unrecorded=len(ids-new-existing)))

    @router.post('/intake/{bid}/parse')
    def parse(bid:int,s=access):
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            check_batch(c,s,bid)
            keys=c.execute("""SELECT id FROM materials WHERE org=? AND (actor=? OR ?)
                AND coalesce(json_extract(evidence,'$.batch'),0)=?
                AND id NOT IN (SELECT material FROM material_holds)""",(*scope(s),bid)).fetchall()
            c.executemany("""INSERT INTO reviews(org,material) VALUES(?,?)
               ON CONFLICT(org,material) DO UPDATE SET state='排队中',note=''
               WHERE state='解析失败' AND disposition=''""",[(s['org'],r[0]) for r in keys])
            core.audit(c,s,'intake.parse',bid)
        start(dict(s,review=True))
        return {'ok':True}

    def record(c,s,key):
        row=c.execute("""SELECT r.*,m.patient_id,m.filename FROM materials m JOIN reviews r
                ON r.org=m.org AND r.material=m.id WHERE m.org=? AND (m.actor=? OR ?) AND m.id=?
                AND (NOT EXISTS(SELECT 1 FROM material_holds WHERE material=m.id) OR ?)""",
                (*scope(s),key,s['review'])).fetchone()
        if not row or not row['parsed']:raise HTTPException(404,'未找到解析结果')
        return row

    def document_source(c,s,key):
        if not c.execute("""SELECT 1 FROM materials m WHERE m.id=? AND m.org=? AND (m.actor=? OR ?)
            AND (NOT EXISTS(SELECT 1 FROM material_holds WHERE material=m.id) OR ?)""",
            (key,*scope(s),s['review'])).fetchone():
            raise HTTPException(404,'未找到资料')
        return core.providers['materials.source.v1'](c,dict(s,review=True,intake=True),key)

    def document_result(raw,revision,doc):
        from .document_markdown import render
        doc=json.loads(json.dumps(doc,ensure_ascii=False,default=str))
        return dict(available=True,revision=revision,filename=raw['filename'],document=doc,
                    markdown=render(doc,raw['filename']))

    @router.get('/intake/item/{key}/document')
    def document(key:int,s=access):
        with core.connect() as c:
            raw=document_source(c,s,key)
            row=c.execute('SELECT revision,document FROM source_documents WHERE material=? AND digest=? ORDER BY revision DESC LIMIT 1',
                          (key,raw['digest'])).fetchone()
            core.audit(c,s,'intake.document',key)
        if not row:return dict(available=False,filename=raw['filename'])
        return document_result(raw,row[0],json.loads(row[1]))

    @router.post('/intake/item/{key}/document')
    def generate_document(key:int,s=access):
        from . import documents
        with core.connect() as c:
            raw=document_source(c,s,key)
        try:
            revision,doc=documents.fetch(core,raw)
        except Exception as e:
            if isinstance(e,HTTPException):raise
            raise HTTPException(422,'解析原件失败，请核对文件完整性') from e
        with core.connect() as c:
            current=document_source(c,s,key)
            if current['digest']!=raw['digest']:raise HTTPException(409,'原件已变更，请重新打开')
            core.audit(c,s,'intake.document.parse',key)
        return document_result(raw,revision,doc)

    @router.get('/intake/item/{key}/detail')
    def detail(key:int,s=access):
        with core.connect() as c:
            r=record(c,s,key)
            log=[dict(x) for x in c.execute("SELECT * FROM intake_events WHERE material=? ORDER BY rowid DESC",(key,))]
            parsed=json.loads(r['parsed'])
            core.audit(c,s,'intake.detail',key)
            tags=json.loads(c.execute("SELECT evidence FROM materials WHERE id=?",(key,)).fetchone()[0]).get('dicom',{})
            text=parsed['text'] or '\n'.join(f'{k}：{v}' for k,v in tags.items())
            return dict(text=text,fields=json.loads(r['fields']),log=log,version=r['version'])

    @router.get('/intake/item/{key}/original')
    def original(key:int,preview:bool=False,s=access):
        with core.connect() as c:
            r=record(c,s,key)
            raw=core.providers['materials.source.v1'](c,dict(s,review=True,intake=True),key)
            if raw['digest']!=r['digest']:raise HTTPException(409,'原件已变更')
            core.audit(c,s,'intake.original',key)
            if preview and raw['mime']=='application/dicom' and raw['person']:
                from io import BytesIO
                try:
                    from ..imaging.api import decode
                    with decode(raw) as image:
                        buffer=BytesIO()
                        image.save(buffer,format='PNG')
                        return Response(buffer.getvalue(),media_type='image/png')
                except Exception:
                    # The immutable DICOM remains available even when preview is unsupported.
                    pass
            return Response(raw['original'],media_type=raw['mime'],headers={'X-Content-Type-Options':'nosniff'})

    @router.post('/intake/item/{key}/decision')
    def decide(key:int,body:Decision,s=access):
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            r=record(c,s,key)
            if r['version']!=body.version:raise HTTPException(409,'资料已更新，请刷新')
            if c.execute('SELECT 1 FROM material_holds WHERE material=?',(key,)).fetchone():
                raise HTTPException(409,'请先处理归属隔离')
            if r['state'] not in ('待关联','待复核') or c.execute(
                    'SELECT 1 FROM review_history WHERE review=?',(r['id'],)).fetchone():
                raise HTTPException(409,'已进入复核流程，不能变更')
            action=body.action
            if bool(r['disposition'])!=(action=='恢复'):raise HTTPException(409,'当前状态不允许此操作')
            if action=='确认归属':
                if not s['write'] or r['patient_id']:raise HTTPException(403,'无法调整归属')
                p=core.providers['patient.identity.v1'](c,s,body.patient)
                if p['version']!=body.revision:raise HTTPException(409,'患者已更新')
                binding(c,s,key,p)
                c.execute('UPDATE materials SET patient_id=? WHERE id=?',(p['id'],key))
            elif action=='确认分类':
                if body.kind in ('内镜关键帧','CT 切片'):
                    extensions=('.dcm',) if body.kind=='CT 切片' else ('.png','.jpg','.jpeg')
                    if not r['filename'].lower().endswith(extensions):raise HTTPException(422,'影像类型与原件格式不符')
                if body.kind not in TYPES:raise HTTPException(422,'请选择资料类型')
                c.execute("""UPDATE reviews SET category=?,state='排队中',parsed=NULL,fields=NULL,
                             version=version+1 WHERE id=?""",(body.kind,r['id']))
                event(c,core,s,key,action,body.kind)
            else:
                if not body.note.strip():raise HTTPException(422,'请填写处理依据')
                c.execute('UPDATE reviews SET disposition=?,version=version+1 WHERE id=?',
                         ('' if action=='恢复' else '已'+action,r['id']))
                event(c,core,s,key,action,body.note.strip())
        if action=='确认分类':start(dict(s,review=True))
        return {'ok':True}
