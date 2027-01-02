"""Batch planning, per-item transactions and original evidence access."""
from pathlib import PurePosixPath
from io import BytesIO
from hashlib import sha256
import json,zipfile
from fastapi import Depends,HTTPException,Request
from pydantic import BaseModel,Field
from PIL import Image
from openpyxl import load_workbook
from pydicom import dcmread
from docx import Document
from starlette.concurrency import run_in_threadpool

TYPES={'.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.pdf':'application/pdf',
       '.docx':'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
       '.dcm':'application/dicom','.csv':'text/csv','.json':'application/json','.txt':'text/plain','.xlsx':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}
def mime(name):
    return TYPES.get(PurePosixPath(name).suffix.lower(),'application/octet-stream')

def migrate(c):
    c.execute("ALTER TABLE materials ADD COLUMN evidence TEXT NOT NULL DEFAULT '{}'")
    c.execute("""CREATE TABLE batches(id INTEGER PRIMARY KEY,org TEXT,actor TEXT,name TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP)""")
    c.execute("""CREATE TABLE batch_lines(id INTEGER PRIMARY KEY,batch INTEGER REFERENCES batches(id),path TEXT,
              code TEXT,name TEXT,kind TEXT,day TEXT,state TEXT,issue TEXT,material INTEGER)""")

def provenance(c):
    c.execute("ALTER TABLE batches ADD COLUMN source TEXT DEFAULT ''")
    c.execute("ALTER TABLE batches ADD COLUMN parent INTEGER REFERENCES batches(id)")
    c.execute("CREATE INDEX batch_items ON batch_lines(batch,state)")

def resumable(c):
    c.execute('ALTER TABLE batch_lines ADD COLUMN retryable INTEGER DEFAULT 0')

def guard_zip(data):
    with zipfile.ZipFile(BytesIO(data)) as f:
        if sum(z.file_size for z in f.infolist())>64000000:raise ValueError('文件展开过大')

def validate(path,data):
    from .api import parse,LIMIT
    ext=PurePosixPath(path).suffix.lower()
    if not data or len(data)>LIMIT:raise HTTPException(413,'文件为空或超过 20 MB')
    if ext not in TYPES:raise HTTPException(415,'不支持此格式')
    stream=BytesIO(data)
    if ext=='.pdf':parse(stream)
    if ext in ('.jpg','.jpeg','.png'):
        with Image.open(stream) as im:
            if im.format not in ('PNG','JPEG') or im.width*im.height>30000000:raise ValueError()
            im.verify()
    if ext in ('.txt','.csv'):data.decode('utf-8-sig')
    if ext=='.json':json.loads(data.decode('utf-8-sig'))
    if ext=='.dcm':
        ds=dcmread(stream,stop_before_pixels=True)
        tags={k:str(ds[k].value) for k in ('StudyInstanceUID','SeriesInstanceUID','SOPInstanceUID','Modality','SeriesDescription','StudyDate','InstanceNumber','BurnedInAnnotation') if k in ds}
        for k in ('ImagePositionPatient','ImageOrientationPatient','PixelSpacing'):
            if k in ds:tags[k]=list(map(float,ds[k].value))
        if 'SliceThickness' in ds:tags['SliceThickness']=float(ds.SliceThickness)
        tags['sensitive_tags']=[k for k in ('PatientName','PatientID','PatientBirthDate','AccessionNumber','ReferringPhysicianName') if k in ds and str(ds[k].value)]
        tags['pixel_clearance']='未核验，禁止外发'
        return tags
    if ext in ('.docx','.xlsx'):
        guard_zip(data)
        if ext=='.docx':Document(stream)
        else:load_workbook(stream,read_only=True).close()
    return {}

def begin(c,s,name):
    return c.execute('INSERT INTO batches(org,actor,name) VALUES(?,?,?)',(s['org'],s['actor'],name)).lastrowid

EVENT_COLUMNS={'sex':'性别','born':'出生日期','event':'事件编号','encounter':'就诊编号','when':'发生时间','signed':'签发时间',
    'available':'首次可见时间','stage':'诊疗阶段','title':'单据名称','accession':'流水号','dept':'申请科室'}

EVENT_COLUMNS.update(system='来源系统',issuer='签发方',number='来源编号',type='编号类型',
                     object='来源对象号',frame='图片编号',target='病灶编号',location='病灶清单',
                     parent='取材检查号',collection='取材号',sample='标本瓶号',sites='取材病灶',
                     slide='切片号',label='病理结论')

def origin(meta):
    data={k:meta[k] for k in ('system','object','frame','target','parent','collection','sample','slide','label') if k in meta}
    if meta.get('location'):
        data['lesions']=dict(pair.split('=',1) for pair in meta['location'].split('|'))
    if meta.get('sites'):data['targets']=meta['sites'].split('|')
    return data

def resolve_source(core,c,s,meta):
    lookup=core.providers.get('registry.resolve.v1')
    if not lookup or not all(meta.get(k) for k in ('system','issuer','number','type')):
        raise HTTPException(409,'缺少来源映射信息')
    pid=lookup(c,s['org'],dict(meta,when=meta.get('when','')))
    if not pid:raise HTTPException(409,'来源编号或有效期待核对')
    return core.providers['patient.identity.v1'](c,s,pid)['code']

def event_meta(d):
    return {k:str(d[k]).strip() for k in EVENT_COLUMNS if d.get(k) and len(str(d[k]))<=180}

def line(c,b,path,code='',name='',kind='',day='',issue=''):
    return c.execute('INSERT INTO batch_lines(batch,path,code,name,kind,day,state,issue) VALUES(?,?,?,?,?,?,?,?)',
                     (b,path,code,name,kind,day,'异常' if issue else '待上传',issue)).lastrowid

def process(core,s,key,data,meta=None,create=False):
    meta=dict(meta or {})
    with core.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute("""SELECT l.* FROM batch_lines l JOIN batches b ON b.id=l.batch
             WHERE l.id=? AND b.org=? AND b.actor=?""",(key,s['org'],s['actor'])).fetchone()
        if not row:raise HTTPException(404,'未找到该项')
        if row['state']!='待上传' and not row['retryable']:return dict(row)
        meta.update(event_meta(json.loads(row['event_meta'])))
        c.execute('SAVEPOINT ingest')
        try:
            path=row['path']
            tags=validate(path,data)
            if tags:meta['dicom']=tags
            pid=None
            if row['code']:
                lookup=core.providers.get('patient.resolve.v1')
                if not lookup:raise HTTPException(409,'未启用患者模块')
                try:pid=lookup(c,s,row['code'],row['name'],meta.get('sex','未知'),create)
                except HTTPException as e:
                    if create or e.detail!='院内编号未登记':raise
            if meta.get('system') and meta.get('object'):
                meta['origin']=origin(meta)
            if meta.get('number'):
                if resolve_source(core,c,s,meta)!=row['code']:raise HTTPException(409,'来源编号已变化')
                if tags:meta['verified_dicom_id']=meta['number']
            if tags:
                ds=dcmread(BytesIO(data),stop_before_pixels=True)
                if pid and str(getattr(ds,'PatientID',''))!=meta.get('verified_dicom_id',row['code']):
                    raise HTTPException(409,'DICOM 患者冲突')
                if meta.get('origin') and meta.get('accession') and getattr(ds,'AccessionNumber','') and meta['accession']!=str(ds.AccessionNumber):
                    raise HTTPException(409,'DICOM 检查号冲突')
            digest=sha256(data).hexdigest()
            old=c.execute('SELECT id,patient_id FROM materials WHERE org=? AND actor=? AND digest=?',
                          (s['org'],s['actor'],digest)).fetchone()
            if old:
                if (pid or row['code']) and pid!=old['patient_id']:raise HTTPException(409,'相同文件归属不同')
                mid,state=old['id'],'已跳过'
            else:
                meta.update(path=path,index_name=row['name'],kind=row['kind'],day=row['day'],batch=row['batch'],code=row['code'])
                mid=c.execute("""INSERT INTO materials(org,actor,patient_id,filename,size,digest,original,evidence)
                   VALUES(?,?,?,?,?,?,?,?)""",(s['org'],s['actor'],pid,PurePosixPath(path).name,len(data),digest,data,
                   json.dumps(meta,ensure_ascii=False,default=str))).lastrowid
                state='已导入'
                core.audit(c,s,'materials.ingest',mid)
            c.execute("UPDATE batch_lines SET state=?,material=?,issue='',retryable=0 WHERE id=?",(state,mid,key))
        except Exception as exc:
            c.execute('ROLLBACK TO ingest')
            issue=exc.detail if isinstance(exc,HTTPException) else '文件损坏或内容不符合格式'
            c.execute("UPDATE batch_lines SET state='异常',issue=?,retryable=1 WHERE id=?",(issue,key))
            core.audit(c,s,'materials.reject',key)
        return dict(c.execute('SELECT l.*,m.file_no FROM batch_lines l LEFT JOIN materials m ON m.id=l.material WHERE l.id=?',(key,)).fetchone())

def index_rows(raw):
    try:
        if raw.startswith(b'PK'):
            guard_zip(raw)
            book=load_workbook(BytesIO(raw),read_only=True,data_only=True)
            sheet=book['报告清单'] if '报告清单' in book.sheetnames else book.active
            if (sheet.max_row or 0)>5001 or (sheet.max_column or 0)>100:raise ValueError()
            rows=iter(sheet.values)
            header=next(rows)
            data=[dict(zip(header,r)) for r in rows if any(r)]
            book.close()
        else:data=json.loads(raw.decode('utf-8-sig'))
        if not isinstance(data,list) or not data or len(data)>5000:raise ValueError()
        result=[]
        for d in data:
            path=str(d.get('相对路径') or d.get('文件名') or '').replace(chr(92),'/').strip()
            if not path:raise ValueError()
            result.append(dict(path=path,org=str(d.get('医院编码') or ''),code=str(d.get('患者ID') or d.get('院内编号') or '').strip(),
                name=str(d.get('姓名') or '').strip(),kind=str(d.get('报告类型') or ''),day=str(d.get('报告日期') or '')[:10],
                **event_meta({k:d.get(v) for k,v in EVENT_COLUMNS.items()})))
        return result
    except Exception as exc:raise HTTPException(422,'索引需包含相对路径或文件名，最多 5000 行') from exc

class Plan(BaseModel):
    paths:list[str]=Field(min_length=1,max_length=1000)
    index:list[dict]=Field(default_factory=list,max_length=5000)
    source:str=Field(default='',max_length=80)
    parent:int|None=None
    confirm:bool=False
    name:str=Field(default='文件批次',max_length=120)

def attach(router,core):
    access=Depends(core.access)
    def source(c,s,key):
        if not s.get('review') and c.execute('SELECT 1 FROM material_holds WHERE material=?',(key,)).fetchone():
            raise HTTPException(404,'无此原件')
        row=c.execute('SELECT * FROM materials WHERE id=? AND org=?',(key,s['org'])).fetchone()
        if not row or (row['actor']!=s['actor'] and not s.get('review')):
            raise HTTPException(404,'无此原件')
        if not row['patient_id'] and not (s.get('review') and s.get('intake')):raise HTTPException(409,'原件尚未关联')
        lookup=core.providers.get('patient.identity.v1')
        if not lookup:raise HTTPException(503,'患者模块未启用')
        p=lookup(c,s,row['patient_id']) if row['patient_id'] else {}
        if sha256(row['original']).hexdigest()!=row['digest']:raise HTTPException(409,'原件摘要异常')
        return dict(**dict(row),person=p,meta=json.loads(row['evidence']),mime=mime(row['filename']))
    core.providers['materials.source.v1']=source
    def material_index(c,s,pid):
        scope=s.get('research_materials')
        if scope is not None:
            # Server-side grant is specific to the approved source inventory.
            rows=c.execute("""SELECT id,filename,digest,evidence FROM materials WHERE patient_id=? AND org=?
                AND actor=? AND id NOT IN (SELECT material FROM material_holds)""",(pid,s['org'],s['research_owner']))
            return {r['id']:dict(filename=r['filename'],digest=r['digest'],meta=json.loads(r['evidence']))
                    for r in rows if scope.get(r['id'])==(pid,r['digest'])}
        rows=c.execute("""SELECT id,filename,digest,evidence FROM materials WHERE patient_id=? AND org=?
            AND (actor=? OR ?) AND id NOT IN (SELECT material FROM material_holds)""",
            (pid,s['org'],s['actor'],bool(s.get('review'))))
        return {r['id']:dict(filename=r['filename'],digest=r['digest'],meta=json.loads(r['evidence'])) for r in rows}
    def hold(c,s,keys):
        for key in keys:
            c.execute('INSERT OR IGNORE INTO material_holds SELECT id,? FROM materials WHERE id=? AND org=?',('归属待核',key,s['org']))
    core.providers['materials.index.v1']=material_index
    core.providers['materials.hold.v1']=hold
    def release(c,s,key):
        if not s.get('review'):raise HTTPException(403,'需要审核权限')
        c.execute('DELETE FROM material_holds WHERE material=? AND material IN (SELECT id FROM materials WHERE org=?)',(key,s['org']))
    core.providers['materials.release.v1']=release
    def candidates(c,s):
        return [x[0] for x in c.execute('SELECT id FROM materials WHERE patient_id IS NOT NULL AND org=?',(s['org'],))]
    core.providers['materials.candidates.v1']=candidates

    @router.post('/batches/index')
    async def index(request:Request,s=access):
        raw=await request.body()
        if len(raw)>5242880:raise HTTPException(413,'索引超过 5 MB')
        return await run_in_threadpool(index_rows,raw)

    @router.post('/batches/plan')
    def plan(body:Plan,s=access):
        from collections import Counter,defaultdict
        idx=defaultdict(list)
        for d in body.index:idx[str(d.get('path',''))].append(d)
        counts=Counter(body.paths)
        with core.connect() as c:
            if body.parent is not None and not c.execute('SELECT 1 FROM batches WHERE id=? AND org=? AND actor=?',
                    (body.parent,s['org'],s['actor'])).fetchone():
                raise HTTPException(404,'未找到原批次')
            batch=begin(c,s,body.name.strip() or '文件批次') if body.confirm else None
            if batch:c.execute('UPDATE batches SET source=?,parent=? WHERE id=?',(body.source.strip(),body.parent,batch))
            out=[]
            for path in list(counts)+[k for k in idx if k not in counts]:
                rows=idx[path]
                d=rows[0] if rows else {}
                issue=''
                code=str(d.get('code',''))
                name=str(d.get('name',''))
                if d.get('number'):
                    try:
                        mapped=resolve_source(core,c,s,event_meta(d))
                        if code and code!=mapped:raise HTTPException(409,'院内编号与来源冲突')
                        code=mapped
                    except HTTPException as e:issue=e.detail
                if issue:pass
                elif not counts[path]:issue='索引缺文件'
                elif counts[path]>1 or len(rows)>1:issue='路径重复'
                elif PurePosixPath(path).suffix.lower() not in TYPES:issue='不支持此格式'
                elif body.index and not rows:issue='文件未列入索引'
                elif d.get('org') and d['org']!=s['org']:issue='医院编码不符'
                elif code:
                    try:
                        if not core.providers.get('patient.resolve.v1'):raise HTTPException(409,'患者模块未启用')
                        core.providers['patient.resolve.v1'](c,s,code,name)
                    except HTTPException as e:
                        if e.detail!='院内编号未登记':issue=e.detail
                key=line(c,batch,path,code,name,str(d.get('kind','')),str(d.get('day','')),issue) if batch else None
                if key and not issue:
                    c.execute('UPDATE batch_lines SET event_meta=? WHERE id=?',(json.dumps(event_meta(d),ensure_ascii=False),key))
                out.append(dict(id=key,path=path,code=code,name=name,issue=issue,state='异常' if issue else '待上传'))
            if batch:core.audit(c,s,'batch.create',batch)
            return dict(id=batch,items=out,batch_no=c.execute('SELECT batch_no FROM batches WHERE id=?',(batch,)).fetchone()[0] if batch else None)

    @router.put('/batches/lines/{key}')
    async def put(key:int,request:Request,s=access):
        data=bytearray()
        async for block in request.stream():
            if len(data)+len(block)>20971520:raise HTTPException(413,'超过 20 MB')
            data.extend(block)
        return await run_in_threadpool(process,core,s,key,bytes(data))

    @router.get('/batches')
    def batches(s=access):
        with core.connect() as c:
            return [dict(r) for r in c.execute("""SELECT b.*,count(l.id) total,
              sum(l.state='异常') failures,sum(l.state='待上传') pending FROM batches b LEFT JOIN batch_lines l
              ON l.batch=b.id WHERE org=? AND actor=? GROUP BY b.id ORDER BY b.id DESC""",(s['org'],s['actor']))]
    @router.get('/batches/{bid}')
    def lines(bid:int,s=access):
        with core.connect() as c:
            return [dict(r) for r in c.execute("""SELECT l.* FROM batch_lines l JOIN batches b ON l.batch=b.id
              WHERE b.org=? AND b.actor=? AND b.id=? ORDER BY l.id""",(s['org'],s['actor'],bid))]
