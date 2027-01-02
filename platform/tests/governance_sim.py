"""Score governance exports against private expectations in an isolated database."""
from pathlib import Path
import os
import sys
import tempfile
from collections import Counter

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.seed_relations import batch, fresh, load


def check(root):
    os.environ.pop('ECFL_LOCAL_MODEL',None)
    answers = load(root/'truth'/'answers.json')
    revisions = {}
    with tempfile.TemporaryDirectory() as tmp:
        core = fresh(Path(tmp)/'gov')
        for n in range(1,6):
            batch(core,root/'input',n,governance=True)
            with core.connect() as c:
                if n==1:
                    print([tuple(r) for r in c.execute("SELECT state,json_extract(parsed,'$.flags'),count(*) FROM reviews GROUP BY 1,2")])
                for org in ('H01','H02','H03'):
                    cat = core.providers['registry.snapshot.v2'](c,dict(org=org,actor='chen'))['catalog']
                    cases = {k:v for k,v in answers.items() if v['org']==org}
                    rows = cat['rows']
                    assert {r['code'] for r in rows} == set(cases)
                    if n==5:
                        assert revisions[org]==cat['revision']
                    revisions[org] = cat['revision']
                    for code,answer in cases.items():
                        case = [r for r in rows if r['code']==code]
                        frames = [r for r in case if r['kind']=='内镜关键帧']
                        assert len(frames)==6 and all(r['pair'] for r in frames),code
                        found = sorted(r['meta']['frame'] for r in frames if '鳞癌' in r['labels'])
                        assert found==['F04','F05','F06'][:answer['scc'][n-1]],(n,code,found)
                        scenario = answer['scenario']
                        if scenario==1:
                            assert not any(r['labels'] for r in frames)
                        if scenario==4:
                            assert frames and all(r['gap']=='病理结论冲突' for r in frames if r['meta']['target']=='B')
                        if scenario==5:
                            assert any('层间距异常或缺层' in r['issues'] for r in case)
                        else:
                            assert any(f.get('code')=='HGB' and float(f['value'])==answer['hgb']
                                       for r in case for f in r['fields']),code
                    print(n,org,len(rows),Counter(t for r in rows for t in r['labels']))
    print('PASS governance evidence, mixed samples, conflicts, lab units, CT gaps and replay')


if __name__=='__main__':
    check(Path(sys.argv[1]))
