"""Publish generated fixtures only into a fresh, isolated demonstration snapshot."""
import os,sys
from pathlib import Path
from fastapi.testclient import TestClient
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from snapshot import copy
def seed():
    db=Path(os.environ['ECFL_DB'])
    src=db.parent/'import'/'stages.sqlite'
    os.environ.update(ECFL_DB=str(db),ECFL_CLINICAL_DEMO='1',ECFL_SEED='0')
    from backend.main import create
    copy(src,db)
    app=create()
    for org in ('H01','H02','H03'):
        t=TestClient(app,headers={'X-ECFL':'demo','X-Context':'review:'+org})
        t.post('/api/v1/login?actor=review').raise_for_status()
        t.post('/api/v1/switch?org='+org).raise_for_status()
        rows=t.get('/api/v1/reviews').raise_for_status().json()
        for r in rows:
            if r['issues'] or r['state']!='待复核' or not r['patient']['code'].startswith('SIM-261234-'):
                raise ValueError(r['id'])
            url='/api/v1/reviews/'+str(r['id'])
            d=t.get(url).raise_for_status().json()
            response=t.post(url,json=dict(action='发布',version=d['version'],note='合成病例 · 软件联调自动发布',
                                            values=[f['value'] for f in d['fields']]))
            if not response.is_success:raise ValueError((r['id'],response.text))
        print(org,len(rows),flush=True)
        t.post('/api/v1/logout').raise_for_status()
if __name__=='__main__':seed()
