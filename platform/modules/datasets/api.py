from fastapi import Depends,Response
from pydantic import BaseModel,Field
from typing import Literal
from datetime import datetime,timedelta
import csv,io,json,hashlib,zipfile
from backend.research import require,provider,dump,digest,check_preview,project_access,validate

class Design(BaseModel):
    name:str=Field(min_length=1,max_length=60)
    cohort:int
    features:list[str]=Field(min_length=1,max_length=16)
    label:str
    lookback:int=Field(ge=1,le=3650)
    horizon:int=Field(ge=1,le=3650)
    modality:Literal['无','内镜关键帧','CT 切片']='无'

class Build(BaseModel):
    design:Design
    preview:str

def schema(c):
    c.execute("""CREATE TABLE datasets(id INTEGER PRIMARY KEY,project INTEGER,plan INTEGER,cohort INTEGER,
                 name TEXT,version INTEGER,meta TEXT,package BLOB,checksum TEXT,actor TEXT,
                 created TEXT DEFAULT CURRENT_TIMESTAMP,UNIQUE(project,name,version))""")

def calculate(cohort,design):
    require(design.name.strip(),'请填写数据集名称')
    labs=cohort['labs']
    require(len(set(design.features))==len(design.features) and design.label not in design.features,'特征不能重复，标签不可作输入')
    require(all(k in labs for k in [*design.features,design.label]),'只允许冻结字典中的标准定量检验')
    subjects=sorted(cohort['refs'])
    require(len(subjects)==len(set(subjects)),'项目样本代号重复')
    rows=[];refs={};samples=[]
    for entry in cohort['rows']:
        if not entry['included']:continue
        key=entry['case']
        facts=cohort['facts'][key]
        refs[key]=cohort['refs'][key]
        t=entry['date']
        start=(datetime.fromisoformat(t)-timedelta(days=design.lookback)).isoformat()
        end=(datetime.fromisoformat(t)+timedelta(days=design.horizon)).isoformat()
        reason=[]
        selected=[]
        for code in design.features:
            available=[x for x in facts['labs'] if x['code']==code and start<=x['at']<=x['seen']<=t]
            if not available:reason.append('窗内无可用 '+labs[code]['label'])
            else:selected.append(max(available,key=lambda x:(x['at'],x['seen'],x['rid'])))
        later=[x for x in facts['labs'] if x['code']==design.label and t<x['at']<=x['seen']<=end]
        if not later:reason.append('未观察到窗内标签')
        target=min(later,key=lambda x:(x['at'],x['seen'],x['rid'])) if later else None
        if design.modality!='无' and not any(x['kind']==design.modality and start<=x['at']<=x['seen']<=t for x in facts['events']):
            reason.append('缺少可用'+design.modality)
        if target and any(x['rid']==target['rid'] or x['seen']>t for x in selected):reason.append('来源重叠或时间泄漏')
        # Stable within the authorized project roster, independent of exclusions.
        rank=subjects.index(key)
        split=['test','validation','train','train','train','train','train','train','train','train'][rank%10]
        if not reason:
            samples.append([key,split,*[x['value'] for x in selected],target['value']])
        evidence=[dict(code=x['code'],rid=x['rid'],revision=x['revision'],seen=x['seen']) for x in selected+([target] if target else [])]
        rows.append(dict(case=key,reason='、'.join(reason),split='' if reason else split,evidence=evidence))
    require(len(samples)==len({x[0] for x in samples}),'同一患者不能重复进入样本')
    return dict(plan=cohort['plan'],dictionary=cohort['dictionary'],design=design.model_dump(),rows=rows,
                samples=samples,refs=refs,total=len(samples),columns={k:labs[k] for k in [*design.features,design.label]})

def archive(result,version):
    design=result['design']
    buf=io.StringIO()
    writer=csv.writer(buf)
    writer.writerow(['subject','split',*design['features'],'target_'+design['label']])
    writer.writerows(result['samples'])
    files={'samples.csv':buf.getvalue().encode('utf-8-sig'),'fields.json':dump(result['columns']).encode()}
    sha=lambda b:hashlib.sha256(b).hexdigest()
    meta=dict(format=1,version=version,plan=result['plan'],dictionary=result['dictionary'],count=result['total'],
              settings={k:v for k,v in design.items() if k!='name'},files={k:sha(v) for k,v in files.items()},
              snapshot=digest(result),split='project roster alias order, per 10: test, validation, then train',
              policy='latest valid quantitative feature known by index, first subsequent quantitative label within horizon')
    files['manifest.json']=dump(meta).encode()
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as z:
        for k,v in files.items():z.writestr(zipfile.ZipInfo(k),v)
    return out.getvalue(),list(files)

def install(app,core):
    core.migrate('datasets',[schema])
    base='/api/v1/research/{project}/datasets'
    def read(c,s,p,key):
        row=c.execute('SELECT * FROM datasets WHERE project=? AND id=?',(p['id'],key)).fetchone()
        require(row,'数据集不可用',404)
        meta=json.loads(row['meta'])
        validate(core,c,s,p,meta)
        require(hashlib.sha256(row['package']).hexdigest()==row['checksum'],'归档校验失败',409)
        return row,meta

    def link(c,s,p,key,cohort,case):
        row,meta=read(c,s,p,key)
        require(row['cohort']==cohort and any(x['case']==case and not x['reason'] for x in meta['rows']),'该样本不在指定数据集')
    core.providers['datasets.link.v1']=link

    def visible(result):
        return {k:v for k,v in result.items() if k not in ('samples','refs')}

    @app.get(base)
    def listing(project:int,s=Depends(core.access)):
        with core.connect() as c:
            p=project_access(core,c,s,project)
            return [dict(**row,epoch=p['epoch']) for row in c.execute("""SELECT id,version,cohort,name,actor,created,checksum,
             json_extract(meta,'$.total') AS total FROM datasets WHERE project=? AND plan=? ORDER BY id DESC""",(project,p['plan']))]

    @app.post(base+'/preview')
    def preview(project:int,body:Design,s=Depends(core.access)):
        with core.connect() as c:
            p=project_access(core,c,s,project)
            result=calculate(provider(core,'cohorts.read.v1')(c,s,p,body.cohort),body)
            core.audit(c,s,'dataset.preview',project)
            return dict(**visible(result),preview=digest(result))

    @app.post(base)
    def build(project:int,body:Build,s=Depends(core.access)):
        with core.connect() as c:
            p=project_access(core,c,s,project)
            design=body.design
            result=calculate(provider(core,'cohorts.read.v1')(c,s,p,design.cohort),design)
            check_preview(body.preview,result)
            require(result['total'],'无符合条件的样本')
            name=design.name.strip()
            n=c.execute('SELECT coalesce(max(version),0)+1 FROM datasets WHERE project=? AND name=?',(project,name)).fetchone()[0]
            package,files=archive(result,n)
            result['files']=files
            checksum=hashlib.sha256(package).hexdigest()
            key=c.execute('INSERT INTO datasets(project,plan,cohort,name,version,meta,package,checksum,actor) VALUES(?,?,?,?,?,?,?,?,?)',
                          (project,p['plan'],design.cohort,name,n,dump(result),package,checksum,s['actor'])).lastrowid
            core.audit(c,s,'dataset.build',key)
            return dict(id=key,version=n,checksum=checksum)

    @app.get(base+'/{key}')
    def detail(project:int,key:int,s=Depends(core.access)):
        with core.connect() as c:
            p=project_access(core,c,s,project)
            row,meta=read(c,s,p,key)
            core.audit(c,s,'dataset.detail',key)
            return dict(**visible(meta),checksum=row['checksum'],epoch=p['epoch'])

    @app.get(base+'/{key}/download')
    def download(project:int,key:int,epoch:int,s=Depends(core.access)):
        with core.connect() as c:
            p=project_access(core,c,s,project)
            require(p['epoch']==epoch,'授权已变化，请刷新',403)
            row,_=read(c,s,p,key)
            core.audit(c,s,'dataset.download',key)
            return Response(row['package'],media_type='application/zip',headers={'Content-Disposition':f'attachment; filename="dataset-{key}.zip"'})
