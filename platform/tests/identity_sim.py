"""Replay identity inputs against an empty platform DB. Truth never enters the API."""
import json
import os
from pathlib import Path
import sys
import tempfile
from collections import Counter

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.main import create


def check(root):
    answers = json.loads((root/'truth'/'answers.json').read_text('utf8'))
    expected = {r['path']:r for r in answers['files']}
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(ECFL_DB=str(Path(tmp)/'ecfl.sqlite'), ECFL_SEED='0')
        app = create()
        client = TestClient(app, headers={'X-ECFL':'demo', 'X-Context':'chen:H01'})
        client.post('/api/v1/login?actor=chen').raise_for_status()
        base = '/api/v1/batches/'
        result = Counter()
        seen = set()
        for folder in sorted((root/'input').glob('*/*')):
            org = folder.name
            client.post('/api/v1/switch?org='+org).raise_for_status()
            client.headers['X-Context'] = 'chen:'+org
            excel = folder/'00_批次汇总.xlsx'
            index = client.post(base+'index', content=excel.read_bytes()).raise_for_status().json() if excel.exists() else []
            paths = sorted(x.relative_to(folder).as_posix() for x in folder.rglob('*') if x.is_file() and x!=excel)
            batch = client.post(base+'plan',json=dict(paths=paths,index=index,confirm=True)).raise_for_status().json()
            for line in batch['items']:
                file = folder/line['path']
                rel = file.relative_to(root/'input').as_posix()
                row = expected[rel]
                assert not line['issue'], (rel,line)
                ret = client.put(base+'lines/'+str(line['id']),content=file.read_bytes()).raise_for_status().json()
                want = {'损坏文件':'异常', '重复上传':'已跳过'}.get(row['case'],'已导入')
                assert ret['state']==want, (rel,ret,want)
                result[want] += 1
                seen.add(rel)
            print(folder.parent.name,org,len(paths),flush=True)
        assert seen==set(expected)
        with app.state.core.connect() as c:
            assert c.execute('SELECT COUNT(*) FROM batches').fetchone()[0]==15
            assert c.execute('SELECT COUNT(*) FROM materials').fetchone()[0]==result['已导入']
            assert c.execute('SELECT COUNT(*) FROM patients').fetchone()[0]==0
        print('PASS',dict(result))


if __name__=='__main__':
    check(Path(sys.argv[1]))
