"""Isolated regression test of batch scope, classification, binding and publication."""
import os
import sys
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.main import create


def check(folder):
    os.environ.update(ECFL_DB=str(folder/'test.sqlite'),ECFL_SEED='1')
    app=create()
    def user(actor):
        client=TestClient(app,headers={'X-ECFL':'demo','X-Context':actor+':a'})
        client.post('/api/v1/login?actor='+actor).raise_for_status()
        return client
    doctor=user('chen')
    reviewer=user('review')
    reader=user('lin')
    base='/api/v1/reviews/intake'
    def upload(title,text,parent=None):
        body=dict(paths=[title],source='内镜中心',name=title,parent=parent)
        url='/api/v1/batches/plan'
        assert doctor.post(url,json=body).raise_for_status().json()['id'] is None
        plan=doctor.post(url,json=dict(body,confirm=True)).raise_for_status().json()
        url='/api/v1/batches/lines/'+str(plan['items'][0]['id'])
        assert doctor.put(url,content=b'').raise_for_status().json()['retryable']
        line=doctor.put(url,content=text.encode()).raise_for_status().json()
        assert line['state']=='已导入'
        return plan['id'],line['material']
    first,key=upload('A.txt','姓名：张建国 性别：男\n院内编号：P000127\n报告日期：2026-12-10\n原文')
    second,_=upload('B.txt','电子胃镜检查报告',first)
    assert doctor.get(base).json()['batches'][0]['parent']==first
    overview={b['id']:b for b in doctor.get(base).json()['batches']}
    assert overview[first]['imported']==1 and not overview[first]['completed']
    assert overview[first]['governance_status']=='未完成'
    assert not overview[second]['completed']
    path=base+'/'+str(first)
    def row(url=path):
        return doctor.get(url).raise_for_status().json()['items'][0]
    def wait(state):
        for _ in range(150):
            item=row()
            if item['state']==state:return item
            time.sleep(.05)
        raise AssertionError(item)
    assert reader.get(path).status_code==404
    assert reader.post(path+'/parse').status_code==403
    doctor.post(path+'/parse').raise_for_status()
    item=wait('待关联')
    assert '分类待确认' in item['flags']
    assert row(base+'/'+str(second))['state']=='待解析'
    def decision(action,status=200,**data):
        result=doctor.post(base+'/item/'+str(key)+'/decision',json=dict(
            action=action,version=row()['version'],**data))
        assert result.status_code==status,result.text
    decision('确认归属',409,patient=1,revision=1)
    decision('隔离',note='检查')
    decision('确认分类',409,kind='病理')
    decision('恢复',note='原件可读')
    decision('确认分类',kind='病理')
    assert wait('待关联')['kind']=='病理'
    assert next(b for b in doctor.get(base).json()['batches'] if b['id']==first)['governance_status']=='未完成'
    decision('确认归属',409,patient=2,revision=1)
    decision('确认归属',patient=1,revision=1)
    item=wait('待复核')
    assert item['patient_id']==1
    assert next(b for b in doctor.get(base).json()['batches'] if b['id']==first)['governance_status']=='未完成'
    doctor.get('/api/v1/imports').raise_for_status()
    url='/api/v1/reviews/'+str(item['review'])
    review=reviewer.get(url).raise_for_status().json()
    payload=dict(action='发布',version=item['version'],values=[x['value'] for x in review['fields']],note='模拟复核')
    assert doctor.post(url,json=payload).status_code==403
    reviewer.post(url,json=payload).raise_for_status()
    doctor.post(path+'/parse').raise_for_status()
    assert row()['state']=='已发布'
    overview={b['id']:b for b in doctor.get(base).json()['batches']}
    assert not overview[first]['completed'] and overview[first]['published']==1
    assert overview[first]['materials_ready']
    assert overview[first]['governance_status']=='未完成'
    assert not overview[second]['completed']
    locked=doctor.post('/api/v1/reviews/identity/decision',json=dict(action='解绑',
        items=[dict(material=key,version=row()['version'])],note='复核后禁止改绑'))
    assert locked.status_code==409
    assert row()['patient_id']==1
    assert row(base+'/'+str(second))['state']=='待解析'
    doctor.post('/api/v1/switch?org=b').raise_for_status()
    doctor.headers['X-Context']='chen:b'
    assert doctor.get(path).status_code==404
    assert doctor.post(path+'/parse').status_code==404
    assert doctor.get(base+'/item/'+str(key)+'/detail').status_code==404
    time.sleep(.15)
    print('PASS batch isolation, retry, classification, identity, publication and roles')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp))
