"""Parser-result viewing keeps source ownership and review state unchanged."""
import os
import sys
import tempfile
from pathlib import Path
from fastapi.testclient import TestClient

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.main import create


def check(folder):
    os.environ.update(ECFL_DB=str(folder/'test.sqlite'),ECFL_SEED='0')
    app=create()
    def login(actor,org='a'):
        c=TestClient(app,headers={'X-ECFL':'demo','X-Context':actor+':'+org})
        c.post('/api/v1/login?actor='+actor).raise_for_status()
        return c
    c=login('chen')
    plan=c.post('/api/v1/batches/plan',json=dict(paths=['样本.txt'],confirm=True)).raise_for_status().json()
    text='完整原文\n姓名字段不存在\n<script>alert(1)</script>\n![外链](https://example.invalid/x)'
    row=c.put('/api/v1/batches/lines/'+str(plan['items'][0]['id']),content=text.encode()).raise_for_status().json()
    key=row['material']
    url='/api/v1/reviews/intake/item/'+str(key)+'/document'
    with app.state.core.connect() as db:
        before=tuple(db.execute('SELECT patient_id,digest,evidence FROM materials WHERE id=?',(key,)).fetchone())
        assert db.execute('SELECT count(*) FROM reviews').fetchone()[0]==0
    assert not c.get(url).raise_for_status().json()['available']
    result=c.post(url).raise_for_status().json()
    assert result['available'] and result['revision']==1
    assert result['document']['content']==text
    assert '姓名字段不存在' in result['markdown']
    assert '\\<script\\>' in result['markdown']
    assert c.post(url).raise_for_status().json()==result
    assert c.get(url).raise_for_status().json()==result
    record=c.get('/api/v1/reviews/intake/'+str(plan['id'])).raise_for_status().json()['items'][0]
    assert record['size']==len(text.encode()) and record['created'] and record['document_available']
    with app.state.core.connect() as db:
        assert before==tuple(db.execute('SELECT patient_id,digest,evidence FROM materials WHERE id=?',(key,)).fetchone())
        assert db.execute('SELECT count(*) FROM source_documents').fetchone()[0]==1
        assert db.execute('SELECT count(*) FROM reviews').fetchone()[0]==0
        assert db.execute('SELECT count(*) FROM patients').fetchone()[0]==0
    reader=login('lin')
    assert reader.get(url).status_code==404
    assert reader.post(url).status_code==403
    c.post('/api/v1/switch?org=b').raise_for_status()
    c.headers['X-Context']='chen:b'
    assert c.get(url).status_code==404 and c.post(url).status_code==404
    from modules.governance.document_markdown import render
    md=render(dict(file_type='xlsx',content={'表一':[['姓名','日期'],['原值',None],['a|b','多行\n文字']]}),'表格.xlsx')
    assert '| 姓名 | 日期 |' in md and 'a\\|b' in md and '<br>' in md
    md=render(dict(file_type='pdf',content=dict(pages=[dict(text='第一页'),dict(text='',ocr=dict(text='扫描页'))],metadata={})), '报告.pdf')
    assert '第 1 页' in md and '第 2 页' in md and '扫描页' in md
    import json
    from modules.governance import documents,extract
    raw_ocr=dict(text='姓名： 测试甲',lines=[
        dict(text='姓名：',words=[dict(text='姓名：',box=[10,10,30,10])]),
        dict(text='测试甲',words=[dict(text='测试甲',box=[50,10,30,10])])])
    source=dict(file_type='png',content=dict(ocr=raw_ocr))
    unchanged=json.dumps(source,ensure_ascii=False)
    assert '姓名：测试甲' in documents.projection(source)[0]
    assert json.dumps(source,ensure_ascii=False)==unchanged
    parsed=extract.extract(dict(document=source,filename='frame.png',person=None,
        meta=dict(kind='内镜关键帧',day='2027-01-02')))
    assert parsed['method']=='影像索引' and '未核对姓名' not in parsed['flags']
    print('PASS parser cache, immutable source, permissions, metadata and Markdown conversion')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:check(Path(tmp))
