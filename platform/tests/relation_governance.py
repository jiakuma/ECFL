"""Integration test with the real batch parser, separate from the working database."""
from pathlib import Path
import os
import json
import sys
import tempfile
import time
from fastapi.testclient import TestClient

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.main import create
from modules.governance import relation_search as search

def boundaries():
    def source(mid,kind,text,**meta):
        return search.inspect(dict(id=mid,kind=kind,filename=str(mid),
            evidence=json.dumps(dict(system='ENDO',issuer='H01',accession='E123',
                when='2026-01-01',**meta)),document=json.dumps(dict(file_type='txt',content=text))))
    exam=source(1,'内镜','病灶 A：食管中段\n病灶 B：食管下段\n图像定位：A 对应 F01–F03，B 对应 F04–F06')
    image=source(2,'内镜关键帧','',frame='F04')
    mixed=source(3,'病理申请单','取材号 T001 S01 A、B 活检 3 块')
    items,_=search.analyze([exam,image,mixed],False)
    assert not any(k=='检查图片' for _,_,k,*_ in items)
    assert [x['label'] for x,_,k,*_ in items if k=='病灶图片']==['B']
    links=[r for r in items if r[2]=='病灶标本']
    assert len(links)==2 and all(r[3]['mixed'] and not r[-1] for r in links)
    duplicate=source(4,'内镜','另一检查')
    assert not any(r[-1] for r in search.analyze([exam,duplicate,image],False)[0])
    far=source(5,'病理','取材日期：2026-10-01')
    assert search.date_clue(exam,far)['window'] is None

def check(folder):
    os.environ.update(ECFL_DB=str(folder/'test.sqlite'),ECFL_SEED='0')
    app=create()
    core=app.state.core
    def login(org):
        client=TestClient(app,headers={'X-ECFL':'demo','X-Context':'chen:'+org})
        client.post('/api/v1/login?actor=chen').raise_for_status()
        if org!='a':client.post('/api/v1/switch?org='+org).raise_for_status()
        return client
    client=login('a')
    def upload(*texts):
        plan=client.post('/api/v1/batches/plan',json=dict(paths=[f'{i}.txt' for i in range(len(texts))],confirm=True)).raise_for_status().json()
        keys=[]
        for line,text in zip(plan['items'],texts):
            item=client.put('/api/v1/batches/lines/'+str(line['id']),content=text.encode()).raise_for_status().json()
            keys.append(item['material'])
        client.post('/api/v1/reviews/intake/'+str(plan['id'])+'/parse').raise_for_status()
        for _ in range(200):
            with core.connect() as c:
                if all(c.execute("SELECT 1 FROM identity_matches WHERE material=? AND status='已关联'",(k,)).fetchone() for k in keys):
                    return keys
            time.sleep(.05)
        with core.connect() as c:
            raise AssertionError(list(map(tuple,c.execute('SELECT material,state,note FROM reviews'))))
    header='\n姓名：测试甲 性别：男 出生日期：1970-01-02\n'
    endo='内镜检查报告'+header+'检查号：E0001\n检查日期：2026-01-01\n病灶 A：距门齿30cm 活检\n病灶 B：距门齿35cm 活检'
    request='病理申请单'+header+'取材检查号：E0001\n申请单号：R001\n取材号 R001A  S001  A  活检 3 块'
    path='病理报告'+header+'申请号：R001\n取材日期：2026-01-01\n标本号：S001\n病理诊断：鳞癌'
    a,b,other=upload(endo,request,path.replace('测试甲','测试乙'))
    def identity(k):
        return client.get('/api/v1/reviews/identity/'+str(k)).raise_for_status().json()
    pat=next(x['patient_no'] for x in client.get('/api/v1/reviews/identity').json()['items'] if x['id']==a)
    base='/api/v1/relations/'
    graph=base+'patients/'+pat+'/graph'
    def run():
        return client.post(base+'jobs',json=dict(patient_no=pat)).raise_for_status().json()
    first=run()
    assert first['files']==2
    extra='病理报告'+header+'送检材料：距门齿30cm 活检\n病理诊断：食管鳞癌'
    path_id,untraced=upload(path,extra)
    assert client.get(graph).status_code==409
    task=run()
    assert run()['job_id']==task['job_id']
    assert login('b').get(base+'jobs/'+str(task['job_id'])).status_code==404
    workspace_url=base+'patients/'+pat+'/workspace'
    current=client.get(workspace_url).raise_for_status().json()
    assert len(current['examinations'])==1
    members={r['material']:r for r in current['memberships'] if r['decision']=='确认'}
    assert members[a]['examination']==members[b]['examination']==members[path_id]['examination']
    assert untraced not in members
    specimens=[r for r in current['nodes'] if r['kind']=='标本']
    assert len(specimens)==1 and {r['material'] for r in specimens[0]['sources']}=={b,path_id}
    native={r['id']:r for r in current['nodes']}
    assert not any(native[e['src']]['kind']==native[e['dst']]['kind']=='文件' for e in current['edges'])
    candidates=client.get(base+'jobs/'+str(task['job_id'])+'/candidates').raise_for_status().json()['items']
    link=next(r for r in candidates if r['kind']=='病灶标本')
    assert link['decision']=='确认'
    url=base+'candidates/'+str(link['id'])
    original_count=len(client.get(graph).json()['edges'])
    def decide(action,version):
        return client.post(url+'/review',json=dict(action=action,version=version,note='对照申请单'))
    decide('解除',1).raise_for_status()
    assert decide('确认',1).status_code==409
    assert len(client.get(graph).json()['edges'])==original_count-1
    decide('待补充',2).raise_for_status()
    decide('确认',3).raise_for_status()
    assert len(client.get(graph).json()['edges'])==original_count
    decide('解除',4).raise_for_status()
    decide('排除',5).raise_for_status()
    assert len(client.get(url).json()['history'])==5
    upload('内镜报告'+header+'检查日期：2026-09-12\n检查号：E0002')
    new=run()
    assert new['counts']['排除']==1
    fresh=client.get(base+'jobs/'+str(new['job_id'])+'/candidates').raise_for_status().json()['items']
    inherited=next(r for r in fresh if r['decision']=='排除')
    assert len(client.get(base+'candidates/'+str(inherited['id'])).json()['history'])==5
    assert decide('确认',6).status_code==409
    current=client.get(workspace_url).raise_for_status().json()
    initial=client.get(base+'overview').raise_for_status().json()
    confirmed=sum(r['confirmed'] for r in initial['data']['rows'])
    files=[n for n in current['nodes'] if n['kind']=='文件']
    member_map={r['material']:r['examination'] for r in current['memberships'] if r['decision']=='确认'}
    pair=next((x['id'],y['id']) for x in files for y in files if x['id']<y['id'] and
              member_map.get(x['material'])!=member_map.get(y['material']))
    body=dict(revision=0,note='核对原件，手动建立跨检查资料关联',layout={'patient':dict(x=10,y=20)},
        links=[dict(id=str(e['id']),source=e['src'],target=e['dst'],confirmed=e['decision']=='确认')
               for e in current['edges']]+[dict(id='manual-test',source=pair[0],target=pair[1],confirmed=True)])
    endpoint=base+'jobs/'+str(new['job_id'])+'/workspace'
    saved=client.post(endpoint,json=body).raise_for_status().json()
    assert saved['revision']==1
    assert client.post(endpoint,json=body).status_code==409
    updated=client.get(workspace_url).raise_for_status().json()
    assert updated['layout']['patient']==dict(x=10,y=20)
    assert 'manual-test' in updated['aliases'].values()
    assert updated['history'][0]['note']==body['note']
    after=client.get(base+'overview').raise_for_status().json()
    assert sum(r['confirmed'] for r in after['data']['rows'])==confirmed+1
    assert login('b').get(workspace_url).status_code==404
    assert client.get(base+'jobs/'+str(new['job_id'])+'/materials/'+str(a)+'/original').content==endo.encode()
    assert client.get(base+'jobs/'+str(new['job_id'])+'/materials/'+str(other)+'/original').status_code==404
    readonly=TestClient(app,headers={'X-ECFL':'demo','X-Context':'lin:a'})
    readonly.post('/api/v1/login?actor=lin').raise_for_status()
    assert readonly.post(endpoint,json=dict(body,revision=1)).status_code==403
    bad=dict(body,revision=1,links=body['links']+[body['links'][-1]])
    assert client.post(endpoint,json=bad).status_code==422
    assert client.get(workspace_url).json()['revision']==1
    removed=dict(body,revision=1,links=body['links'][:-1],note='核对后解除该文件关联')
    client.post(endpoint,json=removed).raise_for_status()
    assert sum(r['confirmed'] for r in client.get(base+'overview').json()['data']['rows'])==confirmed
    # Human-created citations are independent of shared examination membership.
    same_exam=next((x['id'],y['id']) for x in files for y in files if x['id']<y['id'] and
                  member_map.get(x['material']) is not None and member_map.get(x['material'])==member_map.get(y['material']))
    duplicate=dict(removed,revision=2,links=removed['links']+[dict(id='duplicate-membership',
        source=same_exam[0],target=same_exam[1],confirmed=True)])
    client.post(endpoint,json=duplicate).raise_for_status()
    with core.connect() as c:c.execute('UPDATE reviews SET version=version+1 WHERE material=?',(a,))
    renewed=run()
    renewed_links=client.get(base+'jobs/'+str(renewed['job_id'])+'/candidates').json()['items']
    citations=[r for r in renewed_links if r['kind']=='资料引用' and r['decision']=='确认']
    assert len(citations)==1 and citations[0]['evidence']['manual']
    assert any(r['decision']=='排除' and r['kind']=='病灶标本' for r in renewed_links)
    with core.connect() as c:
        original_parsed=c.execute('SELECT parsed FROM reviews WHERE material=?',(a,)).fetchone()[0]
        c.execute('UPDATE reviews SET document_revision=0 WHERE material=?',(a,))
    assert client.get(graph).status_code==409
    run()
    with core.connect() as c:
        compatible=c.execute('SELECT document_revision,parsed FROM reviews WHERE material=?',(a,)).fetchone()
        assert compatible[0]>0 and compatible[1]==original_parsed
    client.post('/api/v1/reviews/identity/decision',json=dict(action='解绑',note='核对',items=[
        dict(material=path_id,version=identity(path_id)['version'])])).raise_for_status()
    assert client.get(graph).status_code==409
    run()
    assert not any(n['material']==path_id for n in client.get(graph).json()['nodes'])
    with core.connect() as c:c.execute("UPDATE reviews SET state='已撤回',version=version+1 WHERE material=?",(a,))
    assert client.get(graph).status_code==409
    run()
    assert not any(n['material']==a for n in client.get(graph).json()['nodes'])
    print('PASS shared examinations, merged sources, cross-batch lookup, review history, atomic edits and invalidation')

if __name__=='__main__':
    boundaries()
    temp=Path(tempfile.gettempdir())/'ECFL'
    temp.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=temp) as tmp:
        check(Path(tmp))
