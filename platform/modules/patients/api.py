import sqlite3, os
from datetime import date
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, ConfigDict, field_validator

class Patient(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    code: str = Field(default='',max_length=40,pattern=r'^[a-zA-Z0-9_-]*$')
    name: str = Field(min_length=1,max_length=40)
    sex: Literal['男','女','未知']
    born: date | None = None
    diagnosis: str = Field(default='',max_length=160)

    @field_validator('born')
    @classmethod
    def valid_date(cls,value):
        if value and (value > date.today() or value.year<1850):
            raise ValueError('出生日期超出范围')
        return value

class Change(Patient):
    version: int = Field(ge=1)

def initial(c):
    c.execute("""CREATE TABLE patients(
        id INTEGER PRIMARY KEY, org TEXT NOT NULL, code TEXT NOT NULL COLLATE NOCASE,
        name TEXT NOT NULL, sex TEXT NOT NULL, born TEXT, diagnosis TEXT,
        version INTEGER NOT NULL DEFAULT 1, updated TEXT DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(org,code))""")
    if os.getenv('ECFL_SEED')=='1':
        for i,name in enumerate('张建国 李秀英 王志强 赵明华 陈桂兰 刘文清 周晓梅 罗晓平 林建华 张建国 邵佳 孙文华'.split()):
            c.execute('INSERT INTO patients(org,code,name,sex,born,diagnosis) VALUES (?,?,?,?,?,?)',
                ('a',f'P{127-i:06}',name,'男女'[i%2],f'{1961+i:04}-03-12',
                ['食管鳞状细胞癌','食管腺癌',''][i%3]))

def install(app,core):
    from backend.identifiers import install_number
    core.migrate('patients',[initial,lambda c:install_number(c,'patients','patient_no','P',8)])
    router=APIRouter(prefix='/api/v1/patients',tags=['患者'])
    access=Depends(core.access)

    def get(c,s,pid):
        row=c.execute('SELECT * FROM patients WHERE org=? AND id=?',(s['org'],pid)).fetchone()
        if not row:
            raise HTTPException(404,'未找到患者')
        return dict(row)

    def identity(c,s,pid):
        row=get(c,s,pid)
        return {k:row[k] for k in ('id','code','name','version','sex','born','patient_no')}
    core.providers['patient.identity.v1']=identity
    def roster(c,s):
        return [dict(r) for r in c.execute('SELECT id,code,name,sex,born,patient_no,version FROM patients WHERE org=? ORDER BY code',(s['org'],))]
    core.providers['patient.roster.v1']=roster

    def internal(c,s,name,sex,born,code=''):
        key=c.execute("""INSERT INTO patients(org,code,name,sex,born,diagnosis)
            VALUES(?,?,?,?,?,'')""",(s['org'],code,name,sex,born)).lastrowid
        if not code:c.execute('UPDATE patients SET code=patient_no WHERE id=?',(key,))
        core.audit(c,s,'patients.create',key)
        return key
    core.providers['patient.create_internal.v1']=internal

    def resolve(c,s,code,name='',sex='未知',create=False):
        row=c.execute('SELECT * FROM patients WHERE org=? AND code=?',(s['org'],code)).fetchone()
        if row:
            if (name and name!=row['name']) or (sex!='未知' and row['sex'] not in (sex,'未知')):
                raise HTTPException(409,'患者身份冲突')
            return row['id']
        if not create or not name:raise HTTPException(409,'院内编号未登记')
        patient=Patient(code=code,name=name,sex=sex)
        key=c.execute('INSERT INTO patients(org,code,name,sex) VALUES (?,?,?,?)',
                      (s['org'],patient.code,patient.name,patient.sex)).lastrowid
        core.audit(c,s,'patients.index',key)
        return key
    core.providers['patient.resolve.v1']=resolve

    @router.get('')
    def search(q:str=Query('',max_length=80),sex:Literal['','男','女','未知']='',
               order:Literal['recent','code']='recent', page:int=Query(1,ge=1,le=1000000),s=access):
        where=" FROM patients WHERE org=? AND (?='' OR sex=?) AND (instr(name,?)>0 OR code=? OR patient_no=?)"
        args=(s['org'],sex,sex,q.strip(),q.strip(),q.strip().upper())
        sort='updated DESC,id DESC' if order=='recent' else 'code ASC'
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            total=c.execute('SELECT count(*)'+where,args).fetchone()[0]
            rows=c.execute('SELECT *'+where+' ORDER BY '+sort+' LIMIT 10 OFFSET ?',(*args,10*(page-1)))
            items=[dict(r) for r in rows]
            overview=core.providers.get('course.summary.v1')
            if overview:
                for item in items:item['course']=overview(c,s,item['id'])
            core.audit(c,s,'patients.search')
        return dict(total=total,items=items)

    @router.get('/{pid}')
    def detail(pid:int,s=access):
        with core.connect() as c:
            row=get(c,s,pid)
            core.audit(c,s,'patients.read',pid)
            return row

    def save(data,s,pid=None):
        fields=data.model_dump(mode='json')
        fields['code']=fields['code'].upper()
        fields['org']=s['org']
        with core.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            try:
                if pid is None:
                    if not fields['code']:
                        if not fields['born'] or fields['sex']=='未知':
                            raise HTTPException(422,'无院内编号时请填写性别和出生日期')
                        if c.execute('SELECT 1 FROM patients WHERE org=:org AND name=:name AND sex=:sex AND born=:born',fields).fetchone():
                            raise HTTPException(409,'存在相同身份信息，请核对已有档案')

                    pid=c.execute("""INSERT INTO patients(org,code,name,sex,born,diagnosis)
                        VALUES (:org,:code,:name,:sex,:born,:diagnosis)""",fields).lastrowid
                    if not fields['code']:c.execute('UPDATE patients SET code=patient_no WHERE id=?',(pid,))
                    action='patients.create'
                else:
                    existing=get(c,s,pid)
                    if not fields['code']:fields['code']=existing['code']
                    fields['id']=pid
                    result=c.execute("""UPDATE patients SET code=:code,name=:name,sex=:sex,
                        born=:born,diagnosis=:diagnosis,updated=CURRENT_TIMESTAMP,version=version+1
                        WHERE org=:org AND id=:id AND version=:version""",fields)
                    if not result.rowcount:
                        raise HTTPException(409,'记录已更新，请关闭编辑并重新打开患者')
                    action='patients.edit'
            except sqlite3.IntegrityError as exc:
                raise HTTPException(409,'该院内编号已存在') from exc
            core.audit(c,s,action,pid)
            reconcile=core.providers.get('identity.reconcile.v1')
            if reconcile:reconcile(c,s)
            return get(c,s,pid)

    @router.post('',status_code=201)
    def create(data:Patient,s=access):
        return save(data,s)

    @router.put('/{pid}')
    def update(pid:int,data:Change,s=access):
        return save(data,s,pid)

    app.include_router(router)
