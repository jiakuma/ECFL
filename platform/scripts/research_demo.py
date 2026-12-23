"""Allow only the original, locally verified course-16 material inventory."""
import os,sys,hashlib,json,sqlite3
from pathlib import Path
from fastapi.testclient import TestClient
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
db=Path(os.environ['ECFL_DB'])
os.environ.update(ECFL_DB=str(db),ECFL_CLINICAL_DEMO='1',ECFL_SEED='0')
from backend.main import create
app=create()

def init():
    with sqlite3.connect(db) as c:
        if c.execute('SELECT count(*) FROM research_scope').fetchone()[0] or c.execute('SELECT count(*) FROM research_projects').fetchone()[0]:return
        rows=c.execute("""SELECT p.org,p.code,m.digest,p.id,m.id FROM materials m JOIN patients p ON p.id=m.patient_id
                          WHERE p.org=m.org ORDER BY 1,2,3""").fetchall()
        expected='c20a7bde1a20897cd0f95e4c3d4c6c0b6cc32332f2c207758a10dc6d9ce54e6b'
        if hashlib.sha256(json.dumps([r[:3] for r in rows]).encode()).hexdigest()!=expected:
            raise ValueError('Unexpected demo inventory')
        c.executemany('INSERT INTO research_scope VALUES(?,?,?,?,?)',[(o,p,m,d,k) for o,k,d,p,m in rows])
    t=TestClient(app,headers={'X-Context':'chen:H01','X-ECFL':'demo'})
    t.post('/api/v1/login?actor=chen').raise_for_status()
    def post(path,obj):
        r=t.post('/api/v1/research/'+path,json=obj)
        if not r.is_success:raise RuntimeError(r.text)
        return r.json()
    key=post('projects',dict(name='初次内镜与血象随访',purpose='仿真方法验证。以初次内镜报告可见时间为界，观察后续首次血红蛋白记录，仅限本院模拟资料。'))['id']
    base=str(key)+'/'
    rule=dict(name='初次内镜队列',index='内镜',days=30,mode='全部',conditions=[dict(code='lab_WBC',op='有值')])
    for i in range(2):
        prev=post(base+'cohorts/preview',rule)
        print('preview',i+1,prev['included'])
        if not prev['included']:break
        cid=post(base+'cohorts',dict(rule=rule,preview=prev['preview']))['id']
        if not i:
            design=dict(name='血象随访教学样本',cohort=cid,features=['lab_WBC','lab_PLT'],label='lab_HGB',lookback=30,horizon=365,modality='无')
            result=post(base+'datasets/preview',design)
            print('samples',result['total'])
            if result['total']:
                dataset=post(base+'datasets',dict(design=design,preview=result['preview']))
                subject=next(x['case'] for x in result['rows'] if not x['reason'])
                post('projects/'+str(key)+'/notes',dict(text='已核对预测前检验与后续标签的取值顺序。仅供流程演示。',cohort=cid,dataset=dataset['id'],case=subject))
        rule['conditions'].append(dict(code='lab_HGB',op='≤',value='120'))
    t.post('/api/v1/logout').raise_for_status()
if __name__=='__main__':init()
