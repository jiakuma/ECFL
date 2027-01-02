"""Build and run the standalone ECFL desktop demo."""
import argparse
import hashlib
import os
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from assemble import DIST, assemble

ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / '.runtime'
DB = RUNTIME / 'ecfl.sqlite'
MODULES = 'overview patients materials governance course imaging registry projects cohorts datasets assistant'.split()
DIGEST = '82cfa3fc1183038de10b0699bad410af58e12ba27c145a5ea18f1b8aa1629326'

def initialize():
    RUNTIME.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=RUNTIME) as folder:
        tmp = Path(folder)
        archive = tmp / 'demo.tar.xz'
        with archive.open('wb') as out:
            for i in range(1,4):
                with (ROOT.parent / f'data/course-16.tar.xz.{i:03}').open('rb') as part:
                    shutil.copyfileobj(part,out)
        with archive.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=DIGEST:
                raise ValueError('Demo data checksum mismatch')
        with tarfile.open(archive) as pack:
            pack.extractall(tmp,filter='data')
        from scripts.load_simulation import import_sim
        import_sim(tmp/'input',tmp/'import')
        db = tmp / DB.name
        for name in ('seed_course','research_demo'):
            subprocess.run([sys.executable, 'scripts/'+name+'.py'],check=True,
                           env={**os.environ, 'ECFL_DB':str(db)})
        from snapshot import copy
        copy(db,DB)

if __name__=='__main__':
    os.chdir(ROOT)
    parser=argparse.ArgumentParser()
    parser.add_argument('--build',action='store_true')
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--port',type=int,default=8773)
    args=parser.parse_args()
    os.environ.update(ECFL_DB=str(DB), ECFL_SEED='0', ECFL_CLINICAL_DEMO='1')
    if args.build or not (DIST/'modules.json').exists():
        assemble(MODULES)
    if not DB.exists():
        initialize()
    from backend.main import create
    app=create()
    if args.check:
        from fastapi.testclient import TestClient
        with TestClient(app) as client:
            assert client.get('/').status_code==200
            assert client.get('/api/v1/health').json()['modules']==MODULES
        with sqlite3.connect(DB) as c:
            for name in ('patients','materials','research_projects'):
                print(name,c.execute('select count(*) from '+name).fetchone()[0])
    else:
        import uvicorn
        uvicorn.run(app,host='127.0.0.1',port=args.port,access_log=False)
