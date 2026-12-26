"""External scorer. Only this process reads the private answer key."""
import sys,time,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.seed_relations import batch,fresh,load,create
from fastapi.testclient import TestClient

def score(root,tmp):
    key=load(root/'truth'/'answers.json')
    core=fresh(tmp/'fixture')
    batch(core,root/'input',1)
    snap=core.providers['registry.snapshot.v2']
    for org in ['H01','H02','H03']:
        with core.connect() as c:
            t=time.perf_counter()
            data=snap(c,dict(org=org,actor='chen'))
            dt=time.perf_counter()-t
            people={p['code'] for p in data['people']}
            assert people=={x[org] for x in key['persons'].values() if org in x}
            rows=data['catalog']['rows']
            received={r['object'] for r in load(root/'input'/org/'1.json')}
            owners={(obj,code) for obj,(o,code) in key['owners'].items() if o==org and code and obj in received}
            actual={(o,code) for o,code in c.execute('SELECT object,code FROM intake LEFT JOIN patients ON pid=patients.id WHERE intake.org=?',(org,))}
            assert actual-{(o,None) for o,v in actual}==owners
            docs={r['event']:r['meta']['object'] for r in rows if not r['image']}
            pairs={(r['meta']['object'],docs[r['event']]) for r in rows if r['pair'] and r['image'] and r['meta']['object'] in key['pairs']}
            expected={(k,v) for k,v in key['pairs'].items() if key['owners'][k][0]==org}
            assert pairs==expected,(pairs^expected)
            if key['size']:
                assert len(rows)==5*len(people)
                assert sum('鳞癌' in r['labels'] for r in rows)==len(people)
            print(key['size'],org,len(people),'assets',len(rows),'identity',len(owners),'pair',len(pairs),'seconds',round(dt,3))
    if key['size']:return
    client=TestClient(create(),headers={'X-ECFL':'demo','X-Context':'chen:H01'})
    client.post('/api/v1/login?actor=chen').raise_for_status()
    client.post('/api/v1/switch?org=H01').raise_for_status()
    def read(extra=''):
        d=client.get('/api/v1/registry'+extra).raise_for_status().json()
        return d if extra else d['catalog']
    def group(cat,n):
        return [r for r in cat['rows'] if ['H01',r['code']] in key['groups'][f'G{n:02}']]
    def decide(cat,action,subject='',target=''):
        return client.post('/api/v1/registry/decision',json=dict(revision=cat['revision'],action=action,subject=subject,target=target,confirmed=[r['id'] for r in cat['rows']],note='合成核对测试'))
    d=read()
    assert len(d['aliases'][str(group(d,1)[0]['pid'])])==3
    assert len({r['pid'] for r in group(d,2)})==2
    assert len(d['pending'])==3
    assert sum('鳞癌' in r['labels'] for r in d['rows'])==3
    assert all(len(r['snippets'])==3 for r in group(d,5))
    ct=[r for r in group(d,6) if r['image']]
    assert len(ct)==12 and len({r['series'] for r in ct})==4 and len({r['event'] for r in ct})==2
    assert not any(r['pair'] for r in group(d,7)+group(d,11))
    missing=next(r for r in group(d,7) if r['image'])
    assert len(missing['candidates'])==1
    decide(d,'配对',missing['examSubject'],missing['candidates'][0]['key']).raise_for_status()
    assert all(x['pair'] for x in group(read(),7))
    decide(read(),'解除',missing['examSubject']).raise_for_status()
    assert not any(x['pair'] for x in group(read(),7))
    d=read()
    assert len(next(r['paths'] for r in group(d,9) if r['image']))==2
    assert len({r['event'] for r in group(d,10)})==2
    assert not group(read('?cutoff=2025-01-16T12:00'),12)
    assert group(read('?cutoff=2025-01-18T12:00'),12)
    a,b=sorted({r['pid'] for r in group(d,3)})
    decide(d,'合并','person:'+str(a),b).raise_for_status()
    assert read()['groups'][str(a)]==b
    decide(read(),'拆分','person:'+str(a),b).raise_for_status()
    assert read()['groups'][str(a)]==a
    def scc(cat):return [r for r in group(cat,8) if '鳞癌' in r['labels']]
    assert sorted(r['meta']['frame'] for r in scc(d))==['F04','F05','F06']
    subject=scc(d)[0]['subject']
    decide(read(),'解除',subject).raise_for_status()
    assert len(scc(read()))==2
    decide(read(),'确认',subject,'B').raise_for_status()
    d=read()
    decide(d,'保存快照').raise_for_status()
    assert read()['history'][0]['valid']
    manifest='/api/v1/registry/manifest/'+str(read()['history'][0]['id'])
    assert client.get(manifest).raise_for_status().json()['refs']
    for n,expected in enumerate(key['expected_scc'],1):
        if n>1:batch(core,root/'input',n)
        d=read()
        assert len(scc(d))==expected,(n,scc(d))
        if n>1:assert all(r['pair'] for r in group(d,7))
        if n==3:
            ref=next(r for r in group(d,8) if r['meta'].get('sample')=='S02')
            assert not d['history'][0]['valid']
            assert client.get(manifest).status_code==409
        if n==4:
            assert not group(d,12)
            assert client.get('/api/v1/registry/original/{pid}/{id}/{v}'.format(**ref)).status_code in (404,409)
            rev=d['revision']
        if n==5:assert rev==d['revision']
    decide(d,'合并','person:'+str(a),b).raise_for_status()
    d=read()
    keep=[r['id'] for r in group(d,3) if r['pid']==a]
    client.post('/api/v1/registry/decision',json=dict(revision=d['revision'],subject='person:'+str(a),
        action='拆分',target=b,note='待核对项隔离',confirmed=keep)).raise_for_status()
    assert all(r['pid']==a for r in group(read(),3))
    assert not client.get('/api/v1/registry/manifest/1').is_success
    # Exercise regular upload and separate reviewer publication, outside fixture ingestion.
    d=read()
    pid=group(d,1)[0]['pid']
    mapping=dict(system='EMR',number='E-102',type='病案号',issuer='院方')
    def bind(pid):
        return client.post('/api/v1/registry/decision',json=dict(revision=read()['revision'],subject='person:'+str(pid),target=0,
            action='登记编号',note='来源测试',mapping=mapping))
    bind(pid).raise_for_status()
    assert bind(a).status_code==409
    index=[dict(文件名='emr.txt',来源系统='EMR',来源对象号='001',来源编号='E-102',签发方='院方',编号类型='病案号',
        报告类型='病历',报告日期='2025-01-12',发生时间='2025-01-12 10:30',首次可见时间='2025-01-13 10:30')]
    items=client.post('/api/v1/batches/index',json=index).raise_for_status().json()
    plan=client.post('/api/v1/batches/plan',json=dict(paths=['emr.txt'],index=items,confirm=True)).raise_for_status().json()
    line=plan['items'][0]
    assert line['code']==group(d,1)[0]['code'],line
    uploaded=client.put('/api/v1/batches/lines/'+str(line['id']),content='模拟病历。未见转移。'.encode()).raise_for_status().json()
    assert uploaded['state']=='已导入',uploaded
    assert not any(r['mid']==uploaded['material'] for r in read()['rows'])
    from modules.governance.api import enqueue,drain
    session=dict(org='H01',actor='review',review=True)
    enqueue(core,session,False)
    drain(core,session)
    reviewer=TestClient(create(),headers={'X-ECFL':'demo','X-Context':'review:H01'})
    reviewer.post('/api/v1/login?actor=review').raise_for_status()
    reviewer.post('/api/v1/switch?org=H01').raise_for_status()
    with core.connect() as c:
        rid=c.execute('SELECT id FROM reviews WHERE material=?',(uploaded['material'],)).fetchone()[0]
    path='/api/v1/reviews/'+str(rid)
    review=reviewer.get(path).raise_for_status().json()
    reviewer.post(path,json=dict(version=review['version'],action='发布',values=[x['value'] for x in review['fields']],note='已检查模拟原件')).raise_for_status()
    assert any(x['pid']==pid and x['mid']==uploaded['material'] for x in read()['rows'])
    print('PASS S1/S2 and regular batch publication')
if __name__=='__main__':
    for path in sys.argv[1:]:
        with tempfile.TemporaryDirectory() as tmp:score(Path(path),Path(tmp))
