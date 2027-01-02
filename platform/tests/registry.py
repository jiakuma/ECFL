"""Run against a disposable copy of the unmodified course-16 demo."""
from collections import Counter
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import os, sys, sqlite3, io
from fastapi.testclient import TestClient
from PIL import Image

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from snapshot import copy
from modules.registry.events import timepoints

def edge_cases():
    r=dict(id=1,material=1,version=2,kind='CT',title='CT',stage='治疗',media=False,
           when='2025-01-01T09:00',available='2025-01-04T16:00',day='2025-01-04',
           signed='2025-01-04T15:00',encounter='v',event='b/1',accession='X',dicom={},digest='a')
    f=dict(r,id=2,material=2,media=True,kind='CT 切片',dicom={'SeriesInstanceUID':'s','SOPInstanceUID':'z'},digest='b')
    def points(*items):return timepoints('H01',1,items,lambda x:True)
    assert points(r,f)[0]['paired'] and points(r,f)[0]['at']==r['when']
    assert points(r,dict(f,event='doc-2'))[0]['paired']
    assert len(points(r,f,dict(r,id=3,event='b/2',accession='Y')))==2
    assert '影像缺少报告' in points(f)[0]['issues']
    assert '报告缺少影像' in points(r)[0]['issues']
    assert '时间缺失或无效' in points(dict(r,when=None),f)[0]['issues']
    assert '时间顺序冲突' in points(dict(r,available='2024-01-01T00:00'),f)[0]['issues']
    assert '发生日期冲突' in points(r,dict(f,when='2025-01-02T09:00'))[0]['issues']
    assert '重复影像' in points(r,f,dict(f,id=3))[0]['issues']
    assert not any(e['paired'] for e in points(r,dict(f,event='doc-2',accession=None)))
    assert not any(e['paired'] for e in points(r,dict(f,event='doc-2'),dict(r,id=3,event='b/2')))
    assert '影像无法读取' in timepoints('H01',1,[r,f],lambda x:False)[0]['issues']

def client(actor='chen',org='H01'):
    t=TestClient(app,headers={'X-ECFL':'demo','X-Context':actor+':'+org})
    t.post('/api/v1/login?actor='+actor).raise_for_status()
    if actor=='chen':t.post('/api/v1/switch?org='+org).raise_for_status()
    return t

def read(t):
    return t.get('/api/v1/registry').raise_for_status().json()

def check():
    url='/api/v1/reviews/workbench'
    for role in ('yu','admin'):
        assert client(role).get(url).status_code==403
    reviewer=client('review')
    assert any(i['review'] for t in reviewer.get(url).raise_for_status().json()['tasks'] for i in t['items'])
    totals=Counter()
    for org,counts in [('H01',(6,292,13,11)),('H02',(5,239,12,8)),('H03',(5,134,12,3))]:
        t=client(org=org)
        tasks=t.get(url).raise_for_status().json()['tasks']
        assert sum(len(a['items']) for a in tasks)==counts[1]
        assert all(i['review'] is None for a in tasks for i in a['items'])
        assert t.get(url).raise_for_status().json()['tasks']==tasks
        endpoint=url+'/'+str(tasks[0]['id'])
        detail=t.get(endpoint).raise_for_status().json()
        assert detail['changes'] and detail['summary']['published']==counts[1]
        assert len(detail['links'])==counts[2]+12*counts[3]
        assert reviewer.get(endpoint).status_code==404
        if org=='H01':
            assert client(org='H02').get(endpoint).status_code==404
            for n in (1,2):
                saved=t.post(endpoint+'/recheck').raise_for_status().json()
                assert saved['versions'][0]['version']==n
            assert len(t.get(endpoint).json()['versions'])==2
        d=read(t)
        assert d['org']==org and read(t)['revision']==d['revision']
        rows=d['catalog']['rows']
        frames=[r for r in rows if r['kind']=='内镜关键帧']
        assert len(rows)==counts[1]
        assert sum('鳞癌' in r['labels'] for r in frames)=={'H01':5,'H02':3,'H03':3}[org]
        if org=='H02':
            repeat=sorted([r for r in frames if r['code'].endswith('000002')],key=lambda r:r['at'])
            assert not repeat[0]['labels'] and repeat[0]['sites']
            assert [p['tube'] for p in repeat[1]['paths']]==['SIM-261234-000002-S02']
        count=Counter()
        for p in d['people']:
            for e in p['events']:
                assert not e['issues'],(e['event'],e['issues'])
                count['files']+=len(e['reports'])+len(e['frames'])
                if e['domain'] not in ('内镜','CT'):continue
                assert e['paired'] and len(e['reports'])==1
                count[e['domain']]+=1
                assert len(e['frames'])==(12 if e['domain']=='CT' else 1)
                report=e['reports'][0]
                t.get('/api/v1/registry/original/{}/{}/{}'.format(p['id'],report['id'],report['version'])).raise_for_status()
                for f in e['frames']:
                    assert f['readable'] and f['event']==report['event'] and f['accession']==report['accession']
                    path='/api/v1/imaging/{}/{}/{}'.format(p['id'],f['id'],f['version'])
                    img=t.get(path).raise_for_status()
                    Image.open(io.BytesIO(img.content)).verify()
                    count[f['kind']]+=1
        assert (len(d['people']),count['files'],count['内镜'],count['CT'])==counts
        totals.update(count)
        print(org,dict(count))
    assert totals['CT 切片']==264 and totals['内镜关键帧']==37
    for role in ('yu','review','admin'):assert client(role).get('/api/v1/registry').status_code==403
    a,b=client(),client(org='H02')
    frame=next(r for r in read(a)['catalog']['rows'] if '鳞癌' in r['labels'])
    report=frame['paths'][0]
    a.post('/api/v1/publications/{}/{}/feedback'.format(frame['pid'],report['report']),
           json=dict(version=report['version'],field=0,reason='撤回活检')).raise_for_status()
    updated=next(r for r in read(a)['catalog']['rows'] if r['id']==frame['id'])
    assert updated['pair'] and not updated['labels'] and not updated['paths']
    p=next(x for x in read(a)['people'] if any(e['domain']=='CT' for e in x['events']))
    e=next(e for e in p['events'] if e['domain']=='CT')
    f,r=e['frames'][0],e['reports'][0]
    asset='/api/v1/imaging/{}/{}/{}'.format(p['id'],f['id'],f['version'])
    doc='/api/v1/registry/original/{}/{}/{}'.format(p['id'],r['id'],r['version'])
    assert b.get(asset).status_code==404 and b.get(doc).status_code==404
    assert a.get(asset,headers={'X-Context':'chen:H02'}).status_code==409
    a.post('/api/v1/publications/{}/{}/feedback'.format(p['id'],r['id']),json=dict(version=r['version'],field=0,reason='测试撤回')).raise_for_status()
    assert a.get(doc).status_code==404
    def current():
        return next(y for x in read(a)['people'] for y in x['events'] if y['id']==e['id'])
    after=current()
    assert '影像缺少报告' in after['issues'] and not after['paired'] and not after['reports']
    body=dict(pid=p['id'],revision=after['revision'],previous=0,note='核实来源',close=True)
    links='/api/v1/registry/links'
    assert b.post(links,json=body).status_code==404
    a.post(links,json=body).raise_for_status()
    assert a.post(links,json=body).status_code==409
    assert not current()['paired']
    body.update(previous=current()['logs'][0]['id'],close=False)
    a.post(links,json=body).raise_for_status()
    assert current()['logs'][0]['closed']==0
    with closing(sqlite3.connect(db)) as c, c:
        c.execute("UPDATE reviews SET state='待复核' WHERE id=?",(f['id'],))
    assert a.get(asset).status_code==404
    assert a.post(links,json=body).status_code==409
    data=read(a)
    cell=next(x for p in data['people'] for x in p['rows'] if x['problem'] and not x['closed'])
    decision=dict(cell,version=data['version'],previous=0,close=True,note='复核原值')
    def problems():
        return {i['subject'] for task in a.get(url).raise_for_status().json()['tasks'] for i in task['issues']}
    subject='field:{}:{}:{}:{}:{}'.format(data['version'],cell['rid'],cell['revision'],cell['code'],cell['index'])
    assert subject in problems()
    a.post('/api/v1/registry/quality',json=decision).raise_for_status()
    assert subject not in problems()
    assert a.post('/api/v1/registry/quality',json=decision).status_code==409
    def match(snapshot):
        return [x for patient in snapshot['people'] for x in patient['rows']
                if all(x[k]==cell[k] for k in ('pid','rid','code','index'))]
    assert match(read(a))[0]['closed']
    rule=next(x for x in data['spec'] if x['code']==cell['code'])
    edit=dict(rule,version=data['version'],reason='测试字典',enabled=False)
    a.post('/api/v1/registry/dictionary',json=edit).raise_for_status()
    assert not match(read(a))
    assert match(a.get('/api/v1/registry?version=1').json())
    print('PASS clinical events, images, roles, withdrawal, concurrent reviews, dictionary')

if __name__=='__main__':
    edge_cases()
    with TemporaryDirectory() as tmp:
        db=Path(tmp)/'ecfl.sqlite'
        copy(root/'.runtime/ecfl.sqlite',db)
        os.environ.update(ECFL_DB=str(db),ECFL_CLINICAL_DEMO='1',ECFL_SEED='0')
        from backend.main import create
        app=create()
        check()
