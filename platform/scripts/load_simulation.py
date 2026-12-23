"""Read only a simulator input/ folder. Never import targets or open an existing DB."""
import argparse,json,os,sys
from pathlib import Path
from collections import defaultdict,Counter
import openpyxl
from fastapi import FastAPI
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.platform import Platform,SITES
from modules.patients import api as patients
from modules.materials import api as materials
from modules.materials.batch import begin,line,process
from modules.governance import api as gov

def register_index(core,s,people):
    with core.connect() as c:
        for code,p in people.items():
            if p['医院编码']!=s['org']:raise ValueError('Site mismatch')
            profile=patients.Patient(code=code,name=p['姓名'],sex=p['性别'],born=p['出生日期'])
            key=core.providers['patient.resolve.v1'](c,s,code,profile.name,profile.sex,create=True)
            if profile.born and c.execute('UPDATE patients SET born=? WHERE id=? AND born IS NULL',
                                         (profile.born.isoformat(),key)).rowcount:
                core.audit(c,s,'patients.index.birth',key)

def import_sim(folder,directory):
    from datetime import date,datetime
    from hashlib import sha256
    directory.mkdir(parents=True,exist_ok=False)
    os.environ['ECFL_SEED']='0'
    os.environ.pop('ECFL_LOCAL_MODEL',None)
    os.environ.pop('ECFL_OCR_CACHE',None)
    db=directory/'stages.sqlite'
    core=Platform(db)
    app=FastAPI()
    for module in (patients,materials,gov):module.install(app,core)
    stats=Counter()
    expected={}
    indexes=sorted(folder.glob('H*/00_批次汇总.xlsx'))
    if not indexes:raise ValueError('No site indexes')
    for x in indexes:
        w=openpyxl.load_workbook(x,read_only=True,data_only=True)
        org=x.parent.name.split('-')[0]
        if org not in SITES:raise ValueError(org)
        def rows(name):
            it=iter(w[name].values)
            head=next(it)
            for j,row in enumerate(it,2):
                yield dict(zip(head,row),row=j)
        s=dict(actor='chen',org=org)
        with core.connect() as c:
            batch=begin(c,s,'仿真 '+x.parent.name)
        people={p['患者ID']:p for p in rows('患者清单')}
        register_index(core,s,people)
        labs=defaultdict(list)
        for lab in rows('检验明细'):
            labs[lab['事件编号']].append(lab)
        digest=sha256(x.read_bytes()).hexdigest()
        for d in rows('报告清单'):
            code=d['患者ID'];p=people[code]
            if d['医院编码']!=org or p['医院编码']!=org or p['姓名']!=d['姓名']:raise ValueError('Identity mismatch')
            f=(x.parent/d['相对路径']).resolve()
            if not f.is_relative_to(x.parent.resolve()):raise ValueError('Path outside pack')
            event=d['事件编号']
            if not d['文件名']==f.name:raise ValueError('File mismatch')
            day=date.fromisoformat(d['报告日期'])
            birth=date.fromisoformat(p['出生日期'])
            age=day.year-birth.year-int((day.month,day.day)<(birth.month,birth.day))
            meta=dict(sex=p['性别'],age=age,index=x.name,index_digest=digest,row=d['row'],
                 stage=d.get('诊疗阶段'),title=d.get('单据名称'),accession=d.get('流水号'),dept=d.get('申请科室'),
                 encounter=d['就诊编号'],event=event,when=d['发生时间'],signed=d['签发时间'],available=d['首次可见时间'],
                 labs=labs.pop(event,[]) if d['报告类型']=='检验' else [])
            if not meta['when']<=meta['signed']<=meta['available']:raise ValueError('Invalid time')
            with core.connect() as c:
                key=line(c,batch,d['相对路径'],code,p['姓名'],d['报告类型'],d['报告日期'])
            result=process(core,s,key,f.read_bytes(),meta,create=True)
            if result['state']!='已导入':raise ValueError((key,result['issue'],f.name))
            expected[result['material']]=(org,code,event)
            stats['files']+=1
            stats['labs']+=len(meta['labs'])
        w.close()
        if labs:raise ValueError('Unmatched laboratory results')
        print(org,dict(stats),flush=True)
    for org in SITES:
        s=dict(actor='review',org=org,review=True)
        gov.enqueue(core,s)
        gov.drain(core,s)
        print('Reviewed queue',org,flush=True)
    with core.connect() as c:
        stats['people']=c.execute('select count(*) from patients').fetchone()[0]
        for row in c.execute("""select r.material,r.org,r.person,r.state,r.parsed,m.evidence from reviews r
                       join materials m on r.material=m.id"""):
            if row['state']!='待复核':raise ValueError((row['material'],row['state']))
            p=json.loads(row['person']);m=json.loads(row['evidence'])
            if expected[row['material']]!=(row['org'],p['code'],m['event']):raise ValueError('Wrong assignment')
            parsed=json.loads(row['parsed'])
            stats['verified']+=1
            stats['review_flags']+=int(bool(parsed['flags']))
            stats[parsed['method']]+=1
            stats['lab_fields']+=sum(bool(v.get('dictionary')) for v in parsed['fields'])
    if stats['verified']!=len(expected) or stats['labs']!=stats['lab_fields']:raise ValueError('Incomplete review')
    (directory/'result.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),'utf8')
    print(dict(stats))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--run',required=True)
    a=p.parse_args()
    if not a.run.replace('-','').replace('_','').isalnum():p.error('Invalid run name')
    import_sim(a.folder.resolve(),ROOT/'.runtime'/('sim-'+a.run))
