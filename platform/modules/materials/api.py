"""Single PDF per submission. Original bytes, ownership and audit commit together."""
import hashlib
from tempfile import SpooledTemporaryFile
from urllib.parse import unquote, quote
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, PositiveInt
from pypdf import PdfReader
from starlette.concurrency import run_in_threadpool

LIMIT=20*1024*1024
FIELDS='id, file_no, filename, patient_id, size, digest, created'

class Binding(BaseModel):
    patient_id: PositiveInt
    version: PositiveInt

def initial(c):
    c.execute("""CREATE TABLE materials(
        id INTEGER PRIMARY KEY, org TEXT NOT NULL, actor TEXT NOT NULL,
        patient_id INTEGER, filename TEXT NOT NULL, size INTEGER NOT NULL,
        digest TEXT NOT NULL, original BLOB NOT NULL,
        created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(org,actor,digest))""")
    c.execute('CREATE INDEX materials_owner ON materials(org,actor,patient_id,id)')

def parse(stream):
    stream.seek(0)
    if not stream.read(5)==b'%PDF-':
        raise HTTPException(422,'文件不是有效的 PDF')
    stream.seek(0)
    try:
        reader=PdfReader(stream,strict=True)
        if reader.is_encrypted:
            raise HTTPException(422,'暂不支持加密 PDF')
        if not len(reader.pages):
            raise HTTPException(422,'PDF 没有页面')
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422,'PDF 损坏或无法读取') from exc
    stream.seek(0)
    return stream.read()

def install(app,core):
    from . import batch
    def holds(c):
        c.execute('CREATE TABLE material_holds(material INTEGER PRIMARY KEY, reason TEXT NOT NULL)')
    def timeline(c):
        c.execute("ALTER TABLE batch_lines ADD COLUMN event_meta TEXT NOT NULL DEFAULT '{}'")
    def identifiers(c):
        from backend.identifiers import install_number
        install_number(c,'materials','file_no','F',10)
        install_number(c,'batches','batch_no','B',4)
    core.migrate('materials',[initial,batch.migrate,holds,timeline,batch.provenance,batch.resumable,identifiers])
    router=APIRouter(prefix='/api/v1',tags=['资料'])
    access=Depends(core.access)

    def identity(c,s,pid,version=None):
        lookup=core.providers.get('patient.identity.v1')
        if not lookup:
            raise HTTPException(503,'患者模块未启用，暂时无法核验归属')
        p=lookup(c,s,pid)
        if version is not None and p['version']!=version:
            raise HTTPException(409,'患者资料已更新，请重新打开患者')
        return p

    def owned(c,s,key,extra=''):
        row=c.execute(f'SELECT {FIELDS}{extra} FROM materials WHERE org=? AND actor=? AND id=?',
                      (s['org'],s['actor'],key)).fetchone()
        if not row:
            raise HTTPException(404,'未找到资料')
        if c.execute('SELECT 1 FROM material_holds WHERE material=?',(key,)).fetchone():
            raise HTTPException(403,'资料归属待核验')
        return dict(row)

    def describe(c,s,row):
        pid=row['patient_id']
        row['patient']=identity(c,s,pid) if pid else None
        status=core.providers.get('governance.status.v1')
        row['status']=(status(c,s,row['id']) if status else '待复核') if pid else '待关联'
        return row

    def persist(data,name,s,pid,version):
        digest=hashlib.sha256(data).hexdigest()
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if pid is not None:
                if version is None:
                    raise HTTPException(422,'缺少患者版本')
                identity(c,s,pid,version)
            previous=c.execute('SELECT id,patient_id FROM materials WHERE org=? AND actor=? AND digest=?',
                               (s['org'],s['actor'],digest)).fetchone()
            if previous:
                if previous['patient_id']!=pid:
                    message='文件已暂存，请从待关联资料中选择' if previous['patient_id'] is None else '该文件已有患者归属，请核对原文'
                    raise HTTPException(409,message)
                key=previous['id']
                core.audit(c,s,'materials.repeat',key)
            else:
                key=c.execute("""INSERT INTO materials(org,actor,patient_id,filename,size,digest,original)
                    VALUES(?,?,?,?,?,?,?)""",(s['org'],s['actor'],pid,name,len(data),digest,data)).lastrowid
                bid=batch.begin(c,s,name)
                line=batch.line(c,bid,name)
                c.execute("UPDATE batches SET source='单份上传' WHERE id=?",(bid,))
                c.execute("UPDATE batch_lines SET state='已导入',material=? WHERE id=?",(key,line))
                c.execute("UPDATE materials SET evidence=json_object('batch',?) WHERE id=?",(bid,key))
                core.audit(c,s,'materials.submit',key)
            return dict(describe(c,s,owned(c,s,key)),duplicate=bool(previous))

    @router.post('/imports')
    async def upload(request:Request,x_filename:str=Header(),patient_id:PositiveInt|None=None,
                     version:PositiveInt|None=None,s=access):
        name=unquote(x_filename).strip()
        if len(name)>180 or not name.lower().endswith('.pdf') or any(ch in '/\\:' or ord(ch)<32 for ch in name):
            raise HTTPException(422,'请选择文件名有效的 PDF')
        if request.headers.get('content-type','').split(';')[0]!='application/pdf':
            raise HTTPException(415,'仅支持 PDF')
        with SpooledTemporaryFile(max_size=1024*1024) as stream:
            async for chunk in request.stream():
                if stream.tell()+len(chunk)>LIMIT:
                    raise HTTPException(413,'文件不能超过 20 MB')
                stream.write(chunk)
            data=await run_in_threadpool(parse,stream)
        return await run_in_threadpool(persist,data,name,s,patient_id,version)

    @router.get('/imports')
    def listing(patient_id:PositiveInt|None=None,unbound:bool=False,s=access):
        with core.connect() as c:
            args=[s['org'],s['actor']]
            where='org=? AND actor=? AND id NOT IN (SELECT material FROM material_holds)'
            if patient_id:
                identity(c,s,patient_id)
                where+=' AND patient_id=?'
                args.append(patient_id)
            elif unbound or 'patient.identity.v1' not in core.providers:
                where+=' AND patient_id IS NULL'
            items=[describe(c,s,dict(row)) for row in c.execute(
                f'SELECT {FIELDS} FROM materials WHERE {where} ORDER BY id DESC',args)]
            core.audit(c,s,'materials.list')
            return dict(items=items,can_verify='patient.identity.v1' in core.providers)

    @router.get('/imports/{key}')
    def detail(key:int,s=access):
        with core.connect() as c:
            item=describe(c,s,owned(c,s,key))
            if batch.mime(item['filename'])=='application/dicom':
                data=owned(c,s,key,', original')['original']
                if hashlib.sha256(data).hexdigest()!=item['digest']:raise HTTPException(409,'原件摘要异常')
                item['dicom']=batch.validate(item['filename'],data)
            core.audit(c,s,'materials.read',key)
            return item

    @router.post('/imports/{key}/bind')
    def bind(key:int,body:Binding,s=access):
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            row=owned(c,s,key)
            if row['patient_id'] is not None:
                raise HTTPException(409,'资料已有归属，请刷新')
            person=identity(c,s,body.patient_id,body.version)
            guard=core.providers.get('governance.binding.v1')
            if guard:guard(c,s,key,person)
            c.execute('UPDATE materials SET patient_id=? WHERE id=?',(body.patient_id,key))
            core.audit(c,s,'materials.bind',f'{key}:{body.patient_id}')
            return describe(c,s,owned(c,s,key))

    @router.get('/files/{key}/content')
    def original(key:int,s=access):
        with core.connect() as c:
            row=describe(c,s,owned(c,s,key,', original'))
            data=row['original']
            if hashlib.sha256(data).hexdigest()!=row['digest']:
                raise HTTPException(409,'原件校验失败')
            core.audit(c,s,'materials.open',key)
        return Response(data,media_type=batch.mime(row['filename']),headers={
            'Content-Disposition':"inline; filename*=UTF-8''"+quote(row['filename']),
            'X-Content-Type-Options':'nosniff'})
    batch.attach(router,core)
    app.include_router(router)
