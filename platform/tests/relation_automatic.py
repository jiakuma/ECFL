"""Verify the identity-to-relation handoff without manually starting relation jobs."""
from pathlib import Path
import os,sys,time,tempfile
from threading import Event
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from backend.main import create
from modules.governance import ownership
from modules.governance import api as governance_api

def check(folder):
    native=dict(file_type='dcm',content={'00100020':{'Value':['PACS000001']}})
    raw=dict(document=native,meta=dict(code='G2701050001',issuer='H01',index_name='新批样本',sex='男',born='1970-01-02'))
    identity=ownership.evidence(raw,'')
    assert identity['codes']==['G2701050001']
    assert 'DICOM|H01|patient|PACS000001' in identity['refs']
    raw['meta'].pop('issuer')
    assert ownership.evidence(raw,'')['codes']==['G2701050001','PACS000001']
    os.environ.update(ECFL_DB=str(folder/'automatic.sqlite'),ECFL_SEED='0')
    app=create()
    core=app.state.core
    headers={'X-ECFL':'demo','X-Context':'chen:a'}
    def login(client):
        client.post('/api/v1/login?actor=chen').raise_for_status()
    def upload(client,name,code):
        identity=f'\n姓名：{name} 性别：男 出生日期：1970-01-02\n'
        texts=['内镜检查报告'+identity+f'检查号：{code}\n检查日期：2026-01-01\n病灶 A：距门齿30cm 活检',
               '病理申请单'+identity+f'取材检查号：{code}\n申请号：R{code}\n取材号 R{code}A S{code} A 活检 3 块',
               '病理报告'+identity+f'申请号：R{code}\n取材日期：2026-01-01\n标本号：S{code}\n病理诊断：鳞癌']
        plan=client.post('/api/v1/batches/plan',json=dict(name='自动流转-'+code,
            paths=[code+str(i)+'.txt' for i in range(3)],confirm=True)).raise_for_status().json()
        keys=[client.put('/api/v1/batches/lines/'+str(line['id']),content=text.encode()).raise_for_status().json()['material']
              for line,text in zip(plan['items'],texts)]
        client.post('/api/v1/reviews/intake/'+str(plan['id'])+'/parse').raise_for_status()
        for _ in range(200):
            values=client.get('/api/v1/reviews/identity').raise_for_status().json()['items']
            matched=[row for row in values if row['id'] in keys and row['patient_no']]
            if len(matched)==3:return plan['id'],matched[0]['patient_no'],keys
            time.sleep(.1)
        raise AssertionError('Identity assignment did not finish')
    initial=TestClient(app,headers=headers)
    login(initial)
    finished=Event()
    original_drain=governance_api.drain
    def old_import(*args):
        try:original_drain(*args)
        finally:finished.set()
    governance_api.drain=old_import
    try:
        old_batch,old_number,_=upload(initial,'历史样本','OLD1')
        assert finished.wait(20),'The historical fixture import must finish before testing startup'
    finally:governance_api.drain=original_drain
    with core.connect() as c:c.execute('DELETE FROM relation_pending')
    with TestClient(app,headers=headers) as client:
        login(client)
        batch,number,keys=upload(client,'新批样本','NEW1')
        def wait_job(previous=None):
            for _ in range(600):
                result=client.get('/api/v1/relations/patients/'+number+'/workspace').raise_for_status().json()
                if result['job'] and result['job']!=previous and not result['processing']:
                    return result
                if result.get('processing_error'):raise AssertionError(result['processing_error'])
                time.sleep(.1)
            raise AssertionError('Automatic relation handoff did not finish')
        result=wait_job()
        assert len({n['material'] for n in result['nodes']})==3 and result['edges']
        overview=client.get('/api/v1/relations/overview?batch='+str(batch)).raise_for_status().json()
        assert overview['data']['patients']==1 and overview['data']['files']==3
        assert not overview['processing']
        assert client.get('/api/v1/relations/patients/'+old_number+'/workspace').json()['job'] is None
        detail=client.get('/api/v1/reviews/identity/'+str(keys[-1])).raise_for_status().json()
        client.post('/api/v1/reviews/identity/decision',json=dict(action='解绑',note='验证自动重算',
            items=[dict(material=keys[-1],version=detail['version'])])).raise_for_status()
        next_job=wait_job(result['job'])
        assert keys[-1] not in {n['material'] for n in next_job['nodes']}
    with TestClient(create(),headers=headers) as restarted:
        login(restarted)
        assert restarted.get('/api/v1/relations/patients/'+old_number+'/workspace').json()['job'] is None
    print('PASS automatic handoff, batch scope, unbind recomputation, old batches remain untouched')

if __name__=='__main__':
    root=Path(tempfile.gettempdir())/'ECFL'
    root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as directory:check(Path(directory))
