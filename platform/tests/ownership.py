"""End-to-end identity matching, evidence retention and reversible corrections."""
from pathlib import Path
import os
import json
import sys
import tempfile
import time
from fastapi.testclient import TestClient

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.main import create


def check(folder):
    os.environ.update(ECFL_DB=str(folder/'test.sqlite'),ECFL_SEED='0')
    from modules.governance.ownership import evidence
    for kind,content in [('csv',[['姓名','性别','出生日期'],['测试甲','男','19700102']]),
                         ('xlsx',{'表一':[['姓名','性别','出生日期'],['测试甲','男','1970-01-02']]}),
                         ('json',dict(姓名='测试甲',性别='男',出生日期='1970/01/02'))]:
        e=evidence(dict(meta={},document=dict(file_type=kind,content=content)),'')
        assert e['names']==['测试甲'] and e['sexes']==['男'] and e['births']==['1970-01-02'],e
    app=create()
    def login(actor):
        client=TestClient(app,headers={'X-ECFL':'demo','X-Context':actor+':a'})
        client.post('/api/v1/login?actor='+actor).raise_for_status()
        return client
    client=login('chen')
    reviewer=login('review')
    base='/api/v1/reviews/identity/'
    def get(key):
        return client.get(base+str(key)).raise_for_status().json()
    def upload(*texts):
        paths=[str(i)+'.txt' for i in range(len(texts))]
        plan=client.post('/api/v1/batches/plan',json=dict(paths=paths,confirm=True)).raise_for_status().json()
        assert plan['batch_no'].startswith('B-')
        keys=[]
        for line,text in zip(plan['items'],texts):
            item=client.put('/api/v1/batches/lines/'+str(line['id']),content=text.encode()).raise_for_status().json()
            assert item['file_no'].startswith('F-')
            keys.append(item['material'])
        client.post('/api/v1/reviews/intake/'+str(plan['id'])+'/parse').raise_for_status()
        for _ in range(200):
            with app.state.core.connect() as c:
                if all(c.execute('select status from identity_matches where material=?',(k,)).fetchone() for k in keys):
                    return keys
            time.sleep(.05)
        raise AssertionError(keys)
    def act(action,*keys,status=200,**kwargs):
        items=[dict(material=k,version=get(k)['version']) for k in keys]
        res=client.post(base+'decision',json=dict(action=action,items=items,note='核对原件',**kwargs))
        assert res.status_code==status,res.text
    report='门诊病历\n姓名：测试甲 性别：男 出生日期：1970-01-02'
    early,blank=upload('内镜检查报告\n检查号：ABC123','病理报告\n样本一')
    assert get(early)['status']=='待关联'
    a,b=upload(report+'\n检查号：ABC123',report+'\n复诊')
    pid=get(a)['patient_id']
    assert pid and get(b)['patient_id']==pid and get(early)['status']=='待核实'
    def summary(key):
        with app.state.core.connect() as c:
            bid=c.execute("SELECT json_extract(evidence,'$.batch') FROM materials WHERE id=?",(key,)).fetchone()[0]
        return client.get('/api/v1/reviews/intake/'+str(bid)).raise_for_status().json()['patient_summary']
    assert summary(a)==dict(new=1,existing=0,unrecorded=0)
    later,=upload(report+'\n第三次复诊')
    assert get(later)['patient_id']==pid
    assert summary(later)==dict(new=0,existing=1,unrecorded=0)
    assert get(early)['related'][0]['id']==a
    assert client.get(base.rstrip('/'),params={'status':'待核实'}).raise_for_status().json()['items'][0]['id']==early
    assert get(early)['candidates'][0]['patient_no'].startswith('P-')
    bad,first,second=upload(report.replace('男','女'),report.replace('甲','乙')+' 院内编号：T1',
                           report.replace('甲','乙')+' 院内编号：T2')
    assert all(get(k)['status']=='冲突' for k in (bad,first,second))
    act('确认归属',early,bad,patient=pid,revision=1,status=409)
    assert not get(early)['patient_id']
    act('确认归属',early,patient=pid,revision=1)
    act('解绑',early)
    client.post(base+'recheck').raise_for_status()
    assert get(early)['status']=='暂缓'
    act('撤销',early,patient=pid,revision=1)
    assert get(early)['patient_id']==pid
    act('补充信息',blank,name='测试丙',sex='女',born='1980-02-02')
    other=get(blank)['patient_id']
    assert other and other!=pid
    act('改绑',early,patient=other,revision=1)
    act('撤销',early,patient=pid,revision=1)
    assert get(early)['patient_id']==pid
    assert reviewer.post(base+'recheck').status_code==403
    assert client.post(base+'decision',json=dict(items=[dict(material=a,version=0)],action='解绑',note='过期')).status_code==409
    with app.state.core.connect() as c:
        rows=c.execute('SELECT document FROM source_documents WHERE material=?',(blank,)).fetchall()
        assert len(rows)==1 and json.loads(rows[0][0])['content']=='病理报告\n样本一'
        assert c.execute('SELECT count(*) FROM patients').fetchone()[0]==2
    client.post('/api/v1/switch?org=b').raise_for_status()
    client.headers['X-Context']='chen:b'
    assert client.get(base+str(a)).status_code==404
    time.sleep(.2)
    print('PASS matching, conflicts, backtracking, atomic corrections, scope and immutable evidence')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp))
