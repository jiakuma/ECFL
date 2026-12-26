"""Local synthetic fixture only. Never auto-publish to the working database."""
import sys,os,json,hashlib,io,sqlite3,argparse
from pathlib import Path
from contextlib import closing
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ.update(ECFL_CLINICAL_DEMO='1',ECFL_SEED='0')
from backend.main import create
from modules.registry.identity import register,resolve
from modules.materials.batch import validate
from modules.governance.extract import text_of
from pydicom import dcmread
from PIL import Image

def dump(x):return json.dumps(x,ensure_ascii=False)
def load(f):return json.loads(f.read_text('utf8'))

def ingest(c,folder,r):
    org=folder.name
    key=(org,'chen',r['object'])
    old=c.execute('SELECT * FROM intake WHERE (org,actor,object)=(?,?,?) ORDER BY version DESC LIMIT 1',key).fetchone()
    if old and old['version']>=r['version']:return
    pid=resolve(c,org,r)
    def record(issue='',mid=None):
        c.execute('INSERT INTO intake(org,actor,object,version,pid,mid,issue,source) VALUES(?,?,?,?,?,?,?,?)',
                  (*key,r['version'],pid,mid,issue,dump(r)))
    if not pid:return record('旧号有效期待核对')
    if old and old['pid']!=pid:return record('来源归属冲突')
    if old and old['mid']:
        c.execute("UPDATE reviews SET state='已撤回',version=version+1 WHERE material=?",(old['mid'],))
        c.execute("""INSERT INTO review_history(review,version,action,actor,fields,person,digest)
            SELECT id,version,'撤回','chen',fields,person,digest FROM reviews WHERE material=?""",(old['mid'],))
        c.execute('INSERT OR IGNORE INTO material_holds VALUES(?,?)',(old['mid'],'来源更新'))
    if r.get('withdraw'):return record('撤回')
    f=(folder/r['file']).resolve()
    if f.parent!=folder.resolve():raise ValueError('invalid path')
    data=f.read_bytes()
    digest=hashlib.sha256(data).hexdigest()
    if digest!=r['digest']:return record('摘要异常')
    person=dict(c.execute('SELECT id,name,code,version FROM patients WHERE org=? AND id=?',(org,pid)).fetchone())
    meta=dict(origin=r,day=r['when'][:10],title=r['kind']+' '+(r.get('frame') or r.get('sample') or r['object'][-5:]),
              **{k:r[k] for k in ('kind','when','signed','available','accession') if k in r})
    try:
        meta['dicom']=validate(f.name,data)
        if meta['dicom']:
            ds=dcmread(io.BytesIO(data))
            if ds.PatientID!=r['number']:return record('DICOM 患者冲突')
            if ds.AccessionNumber!=r.get('accession'):return record('检查号冲突')
            meta['verified_dicom_id']=ds.PatientID
            _=ds.pixel_array
        if f.suffix=='.png':
            with Image.open(f) as im:r['resolution']=' × '.join(map(str,im.size))
        text,method=text_of(dict(meta=meta,filename=f.name,original=data))
    except Exception as exc:return record('解析失败 '+type(exc).__name__)
    def field(k,v,unit=''):return dict(key=k,value=v,unit=unit,source=method,raw=v)
    fields=[field('报告类型',r['kind']),field('报告日期',meta['day'])]
    if 'lab' in r:fields.append(dict(field(*r['lab'][:3]),code='ALB',reference=r['lab'][3]))
    if text:fields.append(field('正文',text))
    row=c.execute('SELECT id FROM materials WHERE org=? AND actor=? AND digest=?',(*key[:2],digest)).fetchone()
    if row:
        if not old or old['mid']!=row[0]:return record('内容重复待核对')
        mid=row[0]
        c.execute('DELETE FROM material_holds WHERE material=?',(mid,))
        c.execute('UPDATE materials SET evidence=? WHERE id=?',(dump(meta),mid))
    else:
        mid=c.execute("""INSERT INTO materials(org,actor,patient_id,filename,size,digest,original,evidence)
            VALUES(?,?,?,?,?,?,?,?)""",(*key[:2],pid,f.name,len(data),digest,data,dump(meta))).lastrowid
    c.execute("""INSERT INTO reviews(org,material,state,version,person,digest,parsed,fields)
        VALUES(?,?,'已发布',1,?,?,?,?) ON CONFLICT(org,material) DO UPDATE SET
        state='已发布',version=version+1,fields=excluded.fields,parsed=excluded.parsed""",
        (org,mid,dump(person),digest,dump(dict(text=text,method=method,flags=[],fields=fields)),dump(fields)))
    c.execute("""INSERT INTO review_history(review,version,action,actor,fields,person,digest)
        SELECT id,version,'发布','chen',fields,person,digest FROM reviews WHERE material=?""",(mid,))
    record(mid=mid)

def batch(core,root,num):
    with core.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        for org in ['H01','H02','H03']:
            folder=root/org
            for d in load(folder/'index.json'):
                c.execute('INSERT OR IGNORE INTO patients(org,code,name,sex,born) VALUES(?,?,?,?,?)',
                    (org,d['master'],d['name'],d['sex'],d['born']))
                pid=c.execute('SELECT id FROM patients WHERE org=? AND code=?',(org,d['master'])).fetchone()[0]
                register(c,org,d,pid)
            for r in load(folder/f'{num}.json'):ingest(c,folder,r)
        print(num,[tuple(x) for x in c.execute('SELECT issue,count(*) FROM intake GROUP BY issue')])

def fresh(folder,copy=False):
    folder.mkdir(exist_ok=False,parents=True)
    db=folder/'ecfl.sqlite'
    if copy:
        with closing(sqlite3.connect(ROOT/'.runtime/ecfl.sqlite')) as src,closing(sqlite3.connect(db)) as dest:
            src.backup(dest)
            dest.execute('DELETE FROM sessions');dest.commit()
    os.environ['ECFL_DB']=str(db.resolve())
    return create().state.core

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('input',type=Path)
    p.add_argument('folder',type=Path)
    p.add_argument('--copy',action='store_true')
    p.add_argument('--through',type=int,default=1,choices=range(1,6))
    args=p.parse_args()
    core=fresh(args.folder,args.copy)
    for i in range(1,args.through+1):batch(core,args.input,i)
